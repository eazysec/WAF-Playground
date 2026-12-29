#!/usr/bin/env python3
"""
watchdog_host.py — Watchdog hôte WAF Playground (N1), LOT-05 T-05-F.

Architecture :
    - Niveau 1 (N1 — hôte) : lit le pipe série VirtualBox, analyse les trames heartbeat N2.
    - Arrête la VM via VBoxManage si l'état FAILED est détecté ou si le heartbeat expire.
    - Ne relance JAMAIS la VM automatiquement après un arrêt (fail-closed strict).
    - Principe de non-intrusivité (C-09) : le watchdog n'interrompt pas les runs
      expérimentaux et ne notifie plus le backend via HTTP. L'arrêt VM (fail-closed)
      reste le seul levier d'action N1. Les incidents sont journalisés localement.

Protocole heartbeat :
    Trame 26 octets (même format que watchdog_guest.py §11) :
      0-2   : magic "WAF"
      3     : version 0x01
      4-7   : session_id uint32 BE
      8-11  : seq uint32 BE
      12-19 : timestamp uint64 BE (ms depuis epoch)
      20    : state_code uint8 (0=UNKNOWN, 1=HEALTHY, 2=DEGRADED, 3=FAILED)
      21    : age_last_cycle uint8
      22-23 : controls_bitmask uint16 BE
      24-25 : CRC-16/CCITT sur octets 0-23

Configuration :
    Variable SERIAL_PIPE : chemin du pipe série (défaut /tmp/waf-serial-pipe).
    Variable VM_NAME     : nom VirtualBox de la VM (défaut waf-playground-vm).
"""
from __future__ import annotations

import argparse
import http.server
import json as _json
import logging
import os
import pathlib
import struct
import subprocess
import threading
import time
import uuid
from typing import Optional

# ── Constantes ────────────────────────────────────────────────────────────────

VERSION = "0.1.0"

HEARTBEAT_MAGIC = b"WAF"
HEARTBEAT_VERSION = 0x01
HEARTBEAT_FRAME_SIZE = 26

STATE_CODE_NAME = {0: "UNKNOWN", 1: "HEALTHY", 2: "DEGRADED", 3: "FAILED"}

DEFAULT_SERIAL_PIPE = "/tmp/waf-serial-pipe"
DEFAULT_VM_NAME = "waf-playground-vm"

# Nombre de trames invalides consécutives avant de passer à FAILED.
MAX_INVALID_FRAMES = 3

# Nombre maximal de tentatives d'arrêt VM depuis les gestionnaires d'exception de run()
_MAX_STOP_RETRIES = int(os.environ.get("WATCHDOG_STOP_RETRIES", "3"))

# Port du serveur HTTP de statut N1 (0 = désactivé).
# Sert au check_isolation_lot05.sh pour détecter N1 depuis la VM via GET /status.
HOST_STATUS_PORT = int(os.environ.get("HOST_STATUS_PORT", "9090"))
# Interface d'écoute du serveur statut : restreinte à l'interface host-only par défaut.
# 0.0.0.0 expose le port sur toutes les interfaces ; utiliser l'IP host-only uniquement.
HOST_STATUS_BIND = os.environ.get("HOST_STATUS_BIND", "192.168.56.1")

# Logging
_log_level = getattr(logging, os.environ.get("LOGLEVEL", "INFO").upper(), logging.INFO)
logging.basicConfig(
    level=_log_level,
    format="%(asctime)s [watchdog-host] %(levelname)s %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
)
log = logging.getLogger("watchdog-host")


# ── Serveur HTTP statut N1 ────────────────────────────────────────────────────

class _StatusHandler(http.server.BaseHTTPRequestHandler):
    """Handler HTTP minimal : GET /status → {"status": "running"}."""

    def do_GET(self) -> None:
        if self.path == "/status":
            body = _json.dumps({"status": "running"}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        pass  # silence les logs HTTP dans la sortie watchdog


def _start_status_server(port: int, bind: str = "192.168.56.1") -> None:
    """Démarre le serveur HTTP de statut N1 sur bind:port dans un thread daemon.

    PORT=0 désactive le serveur (pas de socket ouvert).
    BIND est restreint à l'interface host-only (192.168.56.1) par défaut :
    le port n'est pas exposé sur les interfaces publiques ou le loopback.
    Les erreurs de bind sont loggées en WARNING et n'arrêtent pas N1.
    """
    if port == 0:
        return
    try:
        server = http.server.HTTPServer((bind, port), _StatusHandler)
        t = threading.Thread(target=server.serve_forever, daemon=True, name="n1-status")
        t.start()
        log.info("Serveur statut N1 démarré sur %s:%d (GET /status).", bind, port)
    except OSError as exc:
        log.warning(
            "Impossible de démarrer le serveur statut N1 sur %s:%d : %s — vérification G14-2 désactivée.",
            bind,
            port,
            exc,
        )


# ── CRC-16/CCITT (même algo que watchdog_guest.py) ────────────────────────────

def _crc16_ccitt(data: bytes) -> int:
    """CRC-16/CCITT-FALSE sur `data`. Retourne un entier 16 bits."""
    crc = 0xFFFF
    for byte in data:
        crc ^= (byte << 8)
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc


# ── API public ────────────────────────────────────────────────────────────────

def parse_heartbeat_frame(data: bytes) -> dict:
    """Valide et parse une trame heartbeat.

    Retourne un dict avec les champs décodés et valid=True.
    Lève ValueError si la trame est invalide (taille, magic, version, CRC).
    """
    if len(data) != HEARTBEAT_FRAME_SIZE:
        raise ValueError(
            f"Taille incorrecte : {len(data)} octets (attendu {HEARTBEAT_FRAME_SIZE})"
        )
    if data[0:3] != HEARTBEAT_MAGIC:
        raise ValueError(
            f"Magic absent : {data[0:3]!r} (attendu {HEARTBEAT_MAGIC!r})"
        )
    if data[3] != HEARTBEAT_VERSION:
        raise ValueError(
            f"Version inconnue : {data[3]} (attendu {HEARTBEAT_VERSION})"
        )

    # Vérification CRC sur les 24 premiers octets.
    payload = data[0:24]
    crc_received = struct.unpack(">H", data[24:26])[0]
    crc_computed = _crc16_ccitt(payload)
    if crc_received != crc_computed:
        raise ValueError(
            f"CRC invalide : reçu 0x{crc_received:04X}, calculé 0x{crc_computed:04X}"
        )

    session_id = struct.unpack(">I", data[4:8])[0]
    seq = struct.unpack(">I", data[8:12])[0]
    timestamp_ms = struct.unpack(">Q", data[12:20])[0]
    state_code = data[20]
    age_last_cycle = data[21]
    controls_bitmask = struct.unpack(">H", data[22:24])[0]

    state_name = STATE_CODE_NAME.get(state_code, "UNKNOWN")

    return {
        "valid": True,
        "session_id": session_id,
        "seq": seq,
        "timestamp_ms": timestamp_ms,
        "state_code": state_code,
        "state": state_name,
        "age_last_cycle": age_last_cycle,
        "controls_bitmask": controls_bitmask,
    }


def check_heartbeat_freshness(
    last_ts: float,
    interval: float,
    multiplier: int = 3,
) -> bool:
    """Retourne True si le heartbeat est frais (reçu dans multiplier*interval secondes).

    Args:
        last_ts: timestamp UNIX (secondes) du dernier heartbeat reçu.
        interval: intervalle attendu entre heartbeats (secondes).
        multiplier: facteur de tolérance (défaut 3).

    Returns:
        True si (now - last_ts) <= multiplier * interval.
        False si le délai est dépassé.
    """
    now = time.time()
    age = now - last_ts
    return age <= (multiplier * interval)


def should_stop_vm(state: str) -> bool:
    """Retourne True si N1 doit arrêter la VM.

    - FAILED → arrêt immédiat.
    - HEALTHY, DEGRADED, UNKNOWN → pas d'arrêt (UNKNOWN : N1 attend confirmation).
    """
    return state == "FAILED"


def _stop_vm(vm_name: str, dry_run: bool = False) -> bool:
    """Arrête la VM via VBoxManage poweroff.

    Ne relance PAS la VM après l'arrêt (fail-closed strict).

    Args:
        vm_name: nom ou UUID de la VM VirtualBox.
        dry_run: si True, simule sans appeler VBoxManage.

    Returns:
        True si l'arrêt a réussi (ou dry_run=True).
        False en cas d'erreur.
    """
    if dry_run:
        log.info("[dry-run] _stop_vm(%s) appelé — aucune action réelle.", vm_name)
        return True

    cmd = ["VBoxManage", "controlvm", vm_name, "poweroff"]
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=30,
        )
        if result.returncode == 0:
            log.warning("VM %s arrêtée via VBoxManage poweroff.", vm_name)
            return True
        log.error(
            "VBoxManage poweroff échoué (rc=%d) : %s",
            result.returncode,
            result.stderr[:200],
        )
        return False
    except FileNotFoundError:
        log.error("VBoxManage introuvable. Arrêt VM impossible.")
        return False
    except subprocess.TimeoutExpired:
        log.error("VBoxManage timeout. Arrêt VM non confirmé.")
        return False
    except Exception as exc:
        log.error("Erreur inattendue _stop_vm : %s", exc)
        return False


# ── Journal d'incidents hôte ──────────────────────────────────────────────────

_INCIDENT_DIR = pathlib.Path(
    os.environ.get(
        "WATCHDOG_INCIDENT_DIR",
        pathlib.Path.home() / ".local" / "state" / "waf-playground" / "watchdog" / "incidents",
    )
)


def _ensure_incident_dir() -> bool:
    """Crée le répertoire de journaux si nécessaire (mode 0o700).

    Retourne True si le répertoire est utilisable, False en cas d'erreur.
    """
    try:
        _INCIDENT_DIR.mkdir(parents=True, exist_ok=True)
        _INCIDENT_DIR.chmod(0o700)
        return True
    except OSError as exc:
        log.warning("Impossible de créer le répertoire d'incidents %s : %s", _INCIDENT_DIR, exc)
        return False


def _write_incident_journal(
    incident_id: str,
    reason: str,
    vm_name: str,
    dry_run: bool,
    status: str,
    alert_status_code: Optional[int] = None,
    alert_error: Optional[str] = None,
) -> None:
    """Écrit ou met à jour atomiquement le fichier JSON de l'incident.

    - Écriture initiale avec status='pending' avant la tentative d'alerte.
    - Mise à jour avec le résultat réel après la tentative.
    - dry_run=True : marqué dans le fichier, exclu du rejeu manuel.
    - Écriture atomique via fichier temporaire + os.replace.
    """
    target = _INCIDENT_DIR / f"{incident_id}.json"
    tmp = _INCIDENT_DIR / f"{incident_id}.tmp"
    record = {
        "incident_id": incident_id,
        "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "reason": reason,
        "vm_name": vm_name,
        "dry_run": dry_run,
        "status": status,
        "alert_status_code": alert_status_code,
        "alert_error": alert_error,
    }
    try:
        tmp.write_text(_json.dumps(record, indent=2))
        os.replace(tmp, target)
    except OSError as exc:
        log.warning("Écriture journal incident %s : %s", incident_id, exc)


def _notify_incident_before_stop(
    incident_id: str,
    reason: str,
    vm_name: str,
    dry_run: bool,
    budget_s: float = 2.0,  # conservé pour compatibilité de signature, non utilisé
) -> None:
    """Journalise l'incident avant le poweroff (C-09 : pas de notification HTTP).

    L'arrêt de la VM est déclenché à l'issue, quel que soit l'état du journal.
    """
    journal_ready = _ensure_incident_dir()
    if journal_ready:
        status = "dry_run" if dry_run else "logged"
        _write_incident_journal(incident_id, reason, vm_name, dry_run, status)


def _replay_incident(incident_id: str, vm_name: str) -> None:
    """Affiche le contenu d'un journal d'incident local.

    La notification HTTP backend a été supprimée (C-09 — non-intrusivité).
    Cette commande permet uniquement de consulter le journal existant.
    """
    incident_id = str(uuid.UUID(incident_id))
    record = _json.loads((_INCIDENT_DIR / f"{incident_id}.json").read_text())
    if record.get("incident_id") != incident_id or record.get("vm_name") != vm_name:
        raise ValueError("Le journal ne correspond pas à l'incident et à la VM demandés.")
    log.info("Incident %s : statut=%s raison=%s", incident_id, record.get("status"), record.get("reason"))


# ── Boucle principale N1 ──────────────────────────────────────────────────────

class WatchdogHost:
    """Watchdog hôte (N1) : lit le pipe série et réagit aux trames N2."""

    def __init__(
        self,
        serial_pipe: str = DEFAULT_SERIAL_PIPE,
        vm_name: str = DEFAULT_VM_NAME,
        heartbeat_interval: float = 10.0,
        dry_run: bool = False,
        cycle_timeout: float | None = None,
    ) -> None:
        self.serial_pipe = serial_pipe
        self.vm_name = vm_name
        self.cycle_timeout = min(254, 3 * heartbeat_interval) if cycle_timeout is None else cycle_timeout
        if not 0 < self.cycle_timeout < 255:
            raise ValueError("Le délai de fraîcheur du cycle doit être compris entre 0 et 255 s (exclus).")
        self._cycle_reference = time.monotonic()
        self.heartbeat_interval = heartbeat_interval
        self.dry_run = dry_run
        self._startup_time = self._cycle_reference
        self._session_id = None
        self._last_seq = -1
        self._last_heartbeat_ts: Optional[float] = None
        self._invalid_frame_count: int = 0
        self._vm_stopped: bool = False
        self._running: bool = True
        # Identifiant d'incident généré au 1er déclenchement d'arrêt ; stable
        # sur toutes les tentatives de la même mise en sécurité (retries inclus).
        self._incident_id: Optional[str] = None

    def _handle_frame(self, data: bytes) -> None:
        """Traite une trame reçue du pipe série."""
        try:
            frame = parse_heartbeat_frame(data)
        except ValueError as exc:
            self._invalid_frame_count += 1
            log.warning(
                "Trame invalide (#%d) : %s", self._invalid_frame_count, exc
            )
            if self._invalid_frame_count >= MAX_INVALID_FRAMES:
                log.error(
                    "%d trames invalides consécutives → arrêt VM.",
                    MAX_INVALID_FRAMES,
                )
                self._do_stop_vm("trames invalides consécutives")
            return

        # Trame valide : reset compteur d'invalides.
        if self._session_id is not None and frame["session_id"] != self._session_id:
            self._do_stop_vm("session N2 modifiée")
            return
        if self._last_seq != -1 and not 0 < (frame["seq"] - self._last_seq) % (2**32) < 2**31:
            return
        self._invalid_frame_count = 0
        self._last_seq = frame["seq"]
        self._session_id = frame["session_id"]
        self._last_heartbeat_ts = time.monotonic()

        age = frame["age_last_cycle"]
        if age < 255:
            self._cycle_reference = time.monotonic() - age
        elif frame["state"] != "UNKNOWN":
            self._do_stop_vm("âge du cycle saturé")
            return

        state = frame["state"]
        log.info("Heartbeat N2 : état=%s seq=%d", state, frame["seq"])

        if should_stop_vm(state):
            log.error("Heartbeat N2 : état FAILED → arrêt VM.")
            self._do_stop_vm(f"heartbeat state={state}")

    def _do_stop_vm(self, reason: str) -> None:
        """Arrête la VM (idempotent).

        Si l'arrêt réussit : la boucle de surveillance s'arrête.
        Si l'arrêt échoue : N1 continue de surveiller et alerte — l'opérateur doit
        intervenir manuellement. _vm_stopped est réinitialisé pour permettre une
        nouvelle tentative au prochain déclenchement (F).
        """
        if self._vm_stopped:
            return
        self._vm_stopped = True
        # Générer l'incident_id une seule fois par mise en sécurité.
        # _vm_stopped peut être remis à False sur échec de poweroff (retry) ;
        # _incident_id reste fixe pour que les retries utilisent le même identifiant.
        if self._incident_id is None:
            self._incident_id = str(uuid.uuid4())
        log.warning("Arrêt VM déclenché (raison : %s, incident=%s).", reason, self._incident_id)
        # Notifier le backend et journaliser avant le poweroff (budget 2 s).
        try:
            _notify_incident_before_stop(
                self._incident_id, reason, self.vm_name, self.dry_run, budget_s=2.0
            )
        except Exception:
            log.exception("Impossible de traiter l'alerte avant l'arrêt de la VM.")
        success = _stop_vm(self.vm_name, dry_run=self.dry_run)
        if success:
            self._running = False
        else:
            # Arrêt échoué : réinitialiser pour permettre une nouvelle tentative.
            self._vm_stopped = False
            log.error(
                "Arrêt VM ÉCHOUÉ (raison : %s). N1 continue de surveiller. "
                "Intervention manuelle requise.",
                reason,
            )

    def _check_freshness(self) -> None:
        """Vérifie la fraîcheur du dernier heartbeat reçu.

        Si aucun heartbeat n'a encore été reçu, le délai est compté depuis le démarrage
        de N1. Dépasser 3×intervalle sans aucun heartbeat déclenche l'arrêt VM (F).
        """
        if time.monotonic() - self._cycle_reference > self.cycle_timeout and self._last_heartbeat_ts is not None:
            self._do_stop_vm("cycle de contrôle périmé")
            return
        if self._last_heartbeat_ts is None:
            # Pas encore de heartbeat : compter depuis le démarrage.
            elapsed = time.monotonic() - self._startup_time
            if elapsed > 3 * self.heartbeat_interval:
                log.error(
                    "Aucun heartbeat reçu depuis le démarrage (> 3×%ds) → arrêt VM.",
                    int(self.heartbeat_interval),
                )
                self._do_stop_vm("aucun heartbeat initial")
            return
        if time.monotonic() - self._last_heartbeat_ts > 3 * self.heartbeat_interval:
            log.error(
                "Heartbeat expiré (> 3×%ds) → arrêt VM.", int(self.heartbeat_interval)
            )
            self._do_stop_vm("heartbeat timeout")

    def _fail_closed(self, reason: str) -> None:
        """Arrête la VM avec retries. sys.exit(2) si toutes les tentatives échouent.

        Utilisé par _run_pipe() et _run_socket() pour centraliser la logique
        fail-closed sans dupliquer le code de retry.
        """
        for _attempt in range(_MAX_STOP_RETRIES + 1):
            self._do_stop_vm(
                reason if _attempt == 0 else f"{reason}-retry-{_attempt}"
            )
            if self._vm_stopped:
                return
            if _attempt < _MAX_STOP_RETRIES:
                time.sleep(1)
        log.critical(
            "VM non arrêtée après %d tentatives (%s). Intervention manuelle requise.",
            _MAX_STOP_RETRIES + 1,
            reason,
        )
        import sys
        sys.exit(2)

    def _run_pipe(self) -> None:
        """Lit depuis un FIFO ou fichier (open/select). Comportement fail-closed."""
        import select
        try:
            with open(self.serial_pipe, "rb") as pipe:
                pipe_fd = pipe.fileno()
                while self._running:
                    ready, _, _ = select.select([pipe_fd], [], [], 1.0)
                    if ready:
                        data = pipe.read(HEARTBEAT_FRAME_SIZE)
                        if data:
                            self._handle_frame(data)
                    self._check_freshness()
        except FileNotFoundError:
            log.error(
                "Pipe série introuvable : %s → arrêt VM (fail-closed).", self.serial_pipe
            )
            self._fail_closed("pipe-indisponible")
        except Exception as exc:
            log.error("Erreur fatale boucle pipe : %s → arrêt VM (fail-closed).", exc)
            self._fail_closed("erreur-fatale-pipe")

    def _run_socket(self) -> None:
        """Lit depuis un socket Unix (VirtualBox mode serveur).

        VirtualBox crée le socket et N1 s'y connecte en tant que client.
        recv() peut livrer des trames partielles ou groupées : un buffer accumule
        les octets jusqu'à complétion d'une trame de 26 octets avant de l'envoyer
        à _handle_frame(). Fail-closed sur perte de connexion ou expiration heartbeat.
        """
        import select
        import socket as _socket

        sock = _socket.socket(_socket.AF_UNIX, _socket.SOCK_STREAM)
        try:
            sock.connect(self.serial_pipe)
        except (ConnectionRefusedError, FileNotFoundError) as exc:
            log.error(
                "Connexion socket refusée : %s → arrêt VM (fail-closed).", exc
            )
            sock.close()
            self._fail_closed("socket-connexion-refusee")
            return
        except OSError as exc:
            log.error(
                "Erreur socket à la connexion : %s → arrêt VM (fail-closed).", exc
            )
            sock.close()
            self._fail_closed("socket-erreur-connexion")
            return

        log.info("Connecté au socket VirtualBox %s.", self.serial_pipe)
        buf = b""
        sock_fd = sock.fileno()

        try:
            while self._running:
                ready, _, _ = select.select([sock_fd], [], [], 1.0)
                if ready:
                    chunk = sock.recv(256)
                    if not chunk:
                        # EOF : VirtualBox a fermé la connexion (VM éteinte ou crash).
                        log.error(
                            "Socket fermé par VirtualBox (EOF) → arrêt VM (fail-closed)."
                        )
                        self._fail_closed("socket-ferme-eof")
                        return
                    buf += chunk
                    # Extraire toutes les trames complètes de 26 octets du buffer.
                    while self._running and len(buf) >= HEARTBEAT_FRAME_SIZE:
                        if self._session_id is None and not buf.startswith(HEARTBEAT_MAGIC):
                            offset = buf.find(HEARTBEAT_MAGIC, 1, HEARTBEAT_FRAME_SIZE + 2)
                            if offset > 0:
                                self._handle_frame(buf[:offset])
                                buf = buf[offset:]
                                continue
                        frame_data, buf = buf[:HEARTBEAT_FRAME_SIZE], buf[HEARTBEAT_FRAME_SIZE:]
                        self._handle_frame(frame_data)
                self._check_freshness()
        except OSError as exc:
            log.error(
                "Erreur fatale socket : %s → arrêt VM (fail-closed).", exc
            )
            self._fail_closed("socket-erreur-fatale")
        finally:
            try:
                sock.close()
            except Exception:
                pass

    def run(self) -> None:
        """Boucle principale : attend la ressource série, détecte son type, délègue."""
        import stat as _stat

        log.info(
            "Watchdog hôte v%s démarré (pipe=%s, vm=%s, interval=%ds).",
            VERSION, self.serial_pipe, self.vm_name, int(self.heartbeat_interval),
        )

        # Attendre que la ressource série soit disponible.
        # VirtualBox (mode serveur) crée le socket après le démarrage de la VM,
        # ce qui peut survenir après le démarrage de N1.
        deadline = time.time() + 30
        while not os.path.exists(self.serial_pipe):
            if time.time() > deadline:
                log.error(
                    "Ressource série absente : %s (> 30s) → arrêt VM (fail-closed).",
                    self.serial_pipe,
                )
                self._fail_closed("ressource-serie-absente")
                return
            time.sleep(0.5)

        is_socket = _stat.S_ISSOCK(os.stat(self.serial_pipe).st_mode)
        if is_socket:
            log.info("Ressource série : socket Unix (VirtualBox mode serveur).")
            self._run_socket()
        else:
            log.info("Ressource série : FIFO/fichier.")
            self._run_pipe()


# ── Point d'entrée ────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(description="Watchdog hôte WAF Playground")
    parser.add_argument("--replay-incident", metavar="UUID", help="Réconcilier un incident journalisé")
    args = parser.parse_args()
    serial_pipe = os.environ.get("SERIAL_PIPE", DEFAULT_SERIAL_PIPE)
    vm_name = os.environ.get("VM_NAME", DEFAULT_VM_NAME)
    if args.replay_incident:
        try:
            _replay_incident(args.replay_incident, vm_name)
        except (OSError, ValueError, KeyError) as exc:
            parser.exit(1, f"Rejeu de l'incident impossible : {exc}\n")
        return
    interval = float(os.environ.get("HEARTBEAT_INTERVAL", "10"))
    dry_run = os.environ.get("DRY_RUN", "0") == "1"

    host = WatchdogHost(
        serial_pipe=serial_pipe,
        vm_name=vm_name,
        heartbeat_interval=interval,
        cycle_timeout=float(os.environ.get("CYCLE_TIMEOUT_SECONDS", min(254, 3 * interval))),
        dry_run=dry_run,
    )
    _start_status_server(HOST_STATUS_PORT, HOST_STATUS_BIND)
    host.run()


if __name__ == "__main__":
    main()
