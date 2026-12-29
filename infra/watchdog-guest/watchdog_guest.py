#!/usr/bin/env python3
"""
watchdog_guest.py — Watchdog invité WAF Playground (N2), LOT-04 T-04-J.

Référence : WATCHDOG-GUEST-DESIGN.md (F20 accordé 13/12/2026).

Architecture :
    - Niveau 2 (N2 — invité) : vérifications réseau interne VM + conteneurs Docker.
    - Exécute GV-1 à GV-11 (critiques et non-critiques).
    - Machine à états : UNKNOWN → HEALTHY / DEGRADED / FAILED.
    - Fail-closed : conteneurs expérimentaux arrêtés dès FAILED.
    - Heartbeat série : trame 26 octets sur /dev/ttyS0 (invité→hôte).
    - Fichier d'état : /var/run/waf-watchdog-guest/state.json (écriture atomique).

Configuration : /etc/waf-watchdog-guest/config.toml

Dépendances Python : stdlib uniquement (subprocess, json, struct, time, ssl, etc.).
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, wait

import json
import logging
import os
import pathlib
import random
import re
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import time
from typing import Any

# ── Constantes ────────────────────────────────────────────────────────────────

VERSION = "0.1.0"
SCHEMA_VERSION = 2

# États de la machine à états.
STATE_UNKNOWN = "UNKNOWN"
STATE_HEALTHY = "HEALTHY"
STATE_DEGRADED = "DEGRADED"
STATE_FAILED = "FAILED"

# Résultats possibles par contrôle.
PASS = "PASS"
FAIL = "FAIL"
UNKNOWN = "UNKNOWN"
NOT_APPLICABLE = "NOT_APPLICABLE"

# Criticité des contrôles.
RUN_STORAGE_CONTROL = "RUN-STORAGE"
CRITICAL_CONTROLS = {"GV-1", "GV-2", "GV-3", "GV-4", "GV-5", "GV-6", "GV-7",
                     "GV-8", "GV-9", "GV-11", RUN_STORAGE_CONTROL}
NON_CRITICAL_CONTROLS = {"GV-10"}

# 2 s d'attente HTTP côté N1 et 1 s pour la transmission et l'ordonnancement.
N1_ALERT_GRACE_SECONDS = 3.0
ALERT_PATH_SERVICES = {"backend", "frontend-nginx"}

# Protocole heartbeat série (§11 du design).
HEARTBEAT_MAGIC = b"WAF"
HEARTBEAT_VERSION = 0x01
HEARTBEAT_FRAME_SIZE = 26

# Codes état dans la trame.
STATE_CODE = {STATE_UNKNOWN: 0, STATE_HEALTHY: 1, STATE_DEGRADED: 2, STATE_FAILED: 3}

# Chemins par défaut.
DEFAULT_CONFIG_PATH = pathlib.Path("/etc/waf-watchdog-guest/config.toml")
DEFAULT_STATE_DIR = pathlib.Path("/var/run/waf-watchdog-guest")
DEFAULT_STATE_FILE = DEFAULT_STATE_DIR / "state.json"
DEFAULT_SERIAL_DEV = "/dev/ttyS0"

# Profils de surveillance.
PROFILES: dict[str, dict[str, int]] = {
    "economique":    {"cycle_s": 120, "heartbeat_s": 30},
    "equilibre":     {"cycle_s": 30,  "heartbeat_s": 10},
    "renforce":      {"cycle_s": 10,  "heartbeat_s": 5},
    "personnalise":  {"cycle_s": 30,  "heartbeat_s": 10},  # écrasé par config
}

# Bornes de sécurité non contournables (§5.2).
BOUNDS = {
    "cycle_s":        (5, 300),
    "heartbeat_s":    (2, 60),
    "degraded_n":     (1, 10),
    "timeout_s":      (1, 10),
}

# ── Logging ──────────────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [watchdog-guest] %(levelname)s %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
)
log = logging.getLogger("watchdog-guest")


# ── CRC-16/CCITT (CRC-CCITT-FALSE : poly 0x1021, init 0xFFFF) ────────────────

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


# ── Configuration ─────────────────────────────────────────────────────────────

class Config:
    """Configuration du Watchdog invité, lue depuis config.toml."""

    def __init__(
        self,
        profile: str = "equilibre",
        cycle_s: int = 30,
        heartbeat_s: int = 10,
        degraded_n: int = 2,
        timeout_s: int = 3,
        serial_dev: str = DEFAULT_SERIAL_DEV,
        state_file: pathlib.Path = DEFAULT_STATE_FILE,
        host_ip: str = "192.168.56.1",
        experimental_labels: list[str] | None = None,
        internal_networks: list[str] | None = None,
        check_run_storage: bool = False,
    ) -> None:
        self.profile = profile
        self.cycle_s = cycle_s
        self.heartbeat_s = heartbeat_s
        self.degraded_n = degraded_n
        self.timeout_s = timeout_s
        self.serial_dev = serial_dev
        self.state_file = state_file
        self.host_ip = host_ip
        self.check_run_storage = check_run_storage
        self.experimental_labels = experimental_labels or ["waf-playground.lot"]
        self.internal_networks = internal_networks or [
            "waf-lab-ingress", "waf-lab-backend", "waf-lab-baseline",
            "waf-lab-management", "waf-lab-observation",
        ]

    def validate(self) -> None:
        """Vérifie les bornes de sécurité. Lève ValueError si hors-bornes."""
        checks = [
            ("cycle_s", self.cycle_s),
            ("heartbeat_s", self.heartbeat_s),
            ("degraded_n", self.degraded_n),
            ("timeout_s", self.timeout_s),
        ]
        for name, value in checks:
            lo, hi = BOUNDS[name]
            if not lo <= value <= hi:
                raise ValueError(
                    f"Config invalide : {name}={value} hors bornes [{lo}, {hi}]. "
                    f"Le Watchdog ne démarrera pas."
                )
        known_profiles = set(PROFILES.keys())
        if self.profile not in known_profiles:
            raise ValueError(
                f"Profile inconnu : {self.profile!r}. Valeurs : {sorted(known_profiles)}"
            )
        if self.heartbeat_s >= self.cycle_s:
            raise ValueError(
                f"heartbeat_s ({self.heartbeat_s}) doit être < cycle_s ({self.cycle_s})."
            )

    @classmethod
    def from_toml(cls, path: pathlib.Path) -> "Config":
        """Charge la configuration depuis un fichier TOML minimal (stdlib, pas de dépendance)."""
        if not path.exists():
            log.warning("Config absente : %s. Profil équilibré par défaut.", path)
            return cls()

        cfg: dict[str, Any] = {}
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" in line:
                key, _, val = line.partition("=")
                key = key.strip()
                val = val.strip().strip('"').strip("'")
                cfg[key] = val

        profile = cfg.get("profile", "equilibre")
        profile_defaults = PROFILES.get(profile, PROFILES["equilibre"])

        try:
            cycle_s = int(cfg.get("cycle_interval_s", profile_defaults["cycle_s"]))
            heartbeat_s = int(cfg.get("heartbeat_interval_s", profile_defaults["heartbeat_s"]))
            degraded_n = int(cfg.get("degraded_threshold_cycles", 2))
            timeout_s = int(cfg.get("control_timeout_s", 3))
        except ValueError as exc:
            raise ValueError(f"Config TOML invalide : {exc}") from exc

        check_run_storage = cfg.get("check_run_storage", "false")
        if check_run_storage not in {"true", "false"}:
            raise ValueError("check_run_storage doit valoir true ou false")
        return cls(
            profile=profile,
            cycle_s=cycle_s,
            heartbeat_s=heartbeat_s,
            degraded_n=degraded_n,
            timeout_s=timeout_s,
            check_run_storage=check_run_storage == "true",
        )


# ── Commandes système ─────────────────────────────────────────────────────────

def _run(cmd: list[str], timeout: float = 5.0) -> tuple[int, str, str]:
    """Exécute une commande. Retourne (returncode, stdout, stderr)."""
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return result.returncode, result.stdout, result.stderr
    except subprocess.TimeoutExpired:
        return -1, "", f"Timeout ({timeout}s)"
    except FileNotFoundError as exc:
        return -2, "", str(exc)
    except Exception as exc:
        return -3, "", str(exc)


def _docker(*args, timeout: float = 5.0) -> tuple[int, str, str]:
    return _run(["docker"] + list(args), timeout=timeout)


# ── Contrôles GV ─────────────────────────────────────────────────────────────

def _gv1(cfg: Config) -> tuple[str, str]:
    """GV-1 : Pas de route IPv4 active vers Internet depuis la VM."""
    # Vérification 1 : table de routage.
    rc, out, err = _run(["ip", "route", "get", "198.51.100.1"], timeout=cfg.timeout_s)
    if rc == -1:
        return UNKNOWN, f"Timeout ip route get : {err}"
    if rc not in (0, 1, 2):
        return UNKNOWN, f"Erreur ip route get (rc={rc}) : {err}"
    if rc == 2:
        # rc=2 est ENETUNREACH seulement si le noyau l'indique explicitement.
        # Tout autre rc=2 (erreur de diagnostic) renvoie UNKNOWN.
        if "unreachable" in err.lower() or "unreachable" in out.lower():
            return PASS, "Réseau injoignable (rc=2) — pas de route IPv4 externe."
        return UNKNOWN, f"ip route get rc=2 sans 'unreachable' (err={err!r})"

    # Si la commande réussit (rc=0), une route active existe → FAIL.
    if rc == 0 and "unreachable" not in out.lower():
        return FAIL, f"Route active vers Internet détectée : {out.strip()[:200]}"

    # Vérification 2 : règles pare-feu bloquantes présentes.
    rc_nft, out_nft, _ = _run(["nft", "list", "ruleset"], timeout=cfg.timeout_s)
    if rc_nft == 0:
        # Vérifier la présence d'une règle REJECT ou DROP sur OUTPUT.
        if any(kw in out_nft for kw in ("reject", "drop")):
            return PASS, "Pas de route externe + règles nft bloquantes présentes."
        return FAIL, "Règles nftables absentes ou sans REJECT/DROP sur trafic sortant."

    # Fallback : iptables.
    rc_ipt, out_ipt, _ = _run(["iptables", "-S", "OUTPUT"], timeout=cfg.timeout_s)
    if rc_ipt == 0:
        if any(kw in out_ipt for kw in ("-j REJECT", "-j DROP")):
            return PASS, "Pas de route externe + règles iptables bloquantes présentes."
        return FAIL, "Règles iptables OUTPUT sans REJECT/DROP."

    return UNKNOWN, "Ni nftables ni iptables disponibles. Pare-feu non vérifié."


def _gv2(cfg: Config) -> tuple[str, str]:
    """GV-2 : Pas de route IPv6 active vers Internet."""
    rc, out, err = _run(["ip", "-6", "route", "get", "2001:db8::1"], timeout=cfg.timeout_s)
    if rc == -2:
        return NOT_APPLICABLE, "IPv6 non disponible."
    if rc == -1:
        return UNKNOWN, f"Timeout ip -6 route : {err}"
    if rc == 0 and "unreachable" not in out.lower():
        return FAIL, f"Route IPv6 active vers Internet : {out.strip()[:200]}"
    if rc == 2:
        if "unreachable" in err.lower() or "unreachable" in out.lower():
            return PASS, "IPv6 injoignable (rc=2) — pas de route IPv6 externe."
        return UNKNOWN, f"ip -6 route get rc=2 sans 'unreachable' (err={err!r})"

    rc_ipt6, out_ipt6, _ = _run(["ip6tables", "-S", "OUTPUT"], timeout=cfg.timeout_s)
    if rc_ipt6 == 0:
        if any(kw in out_ipt6 for kw in ("-j REJECT", "-j DROP")):
            return PASS, "Pas de route IPv6 externe + règles ip6tables bloquantes."
        return FAIL, "Règles ip6tables OUTPUT sans REJECT/DROP."

    return PASS, "Pas de route IPv6 externe (ip -6 route get unreachable)."


# Adresse host-only de la VM, port publié par frontend-nginx (Compose LOT-04).
_GV3_WITNESS = "192.168.56.101"


def _gv3_witness_ready(timeout: float) -> bool:
    # Vérifier la route locale avant toute connexion depuis la VM.
    rc, route, _ = _run(["ip", "-4", "route", "get", _GV3_WITNESS], timeout=timeout)
    if rc or route.split()[:4] != ["local", _GV3_WITNESS, "dev", "lo"]:
        return False
    try:
        with socket.create_connection((_GV3_WITNESS, 443), timeout=min(timeout, 2)):
            return True
    except OSError:
        return False


def _target_tcp_probe(address: str, port: int, timeout: float) -> tuple[int, str, str]:
    probe = """
import errno
import socket
import sys
try:
    with socket.create_connection((sys.argv[1], int(sys.argv[2])), timeout=float(sys.argv[3])):
        print("reachable")
except OSError as exc:
    print("no-route" if exc.errno == errno.ENETUNREACH else "indeterminate")
"""
    return _docker("exec", "waf-target", "python3", "-c", probe,
                            address, str(port), str(timeout), timeout=timeout + 2)


def _gv3(cfg: Config) -> tuple[str, str]:
    """GV-3 : preuve négative depuis target vers le témoin host-only actif."""
    if not _gv3_witness_ready(cfg.timeout_s):
        return UNKNOWN, "Témoin host-only indisponible."
    rc, marker, _ = _target_tcp_probe(_GV3_WITNESS, 443, cfg.timeout_s)
    if rc == 0 and marker.strip() == "reachable":
        return FAIL, "La cible atteint le témoin host-only."
    if rc == 0 and marker.strip() == "no-route" and _gv3_witness_ready(cfg.timeout_s):
        # Une cible déconnectée donnerait aussi ENETUNREACH.
        rc, inventory, _ = _docker("inspect", "waf-target", "--format",
                                   "{{json .NetworkSettings.Networks}}")
        if rc:
            return UNKNOWN, "Topologie de la cible indisponible."
        try:
            networks = json.loads(inventory)
        except ValueError:
            return UNKNOWN, "Topologie de la cible illisible."
        expected = {"waf_waf-lab-backend", "waf_waf-lab-observation"}
        if not isinstance(networks, dict) or set(networks) != expected:
            return UNKNOWN, "Topologie de la cible différente du parcours qualifié."
        for name, endpoint in networks.items():
            if not isinstance(endpoint, dict) or not endpoint.get("IPAddress"):
                return UNKNOWN, "Adresse de la cible indisponible."
            rc, internal, _ = _docker("network", "inspect", name, "--format", "{{json .Internal}}")
            if rc or internal.strip() != "true":
                return UNKNOWN, "Isolation du réseau de la cible non confirmée."
        return PASS, "Réseaux internes attendus et ENETUNREACH vers le témoin actif."
    return UNKNOWN, "Blocage vers le témoin host-only indéterminé."


def _gv4(cfg: Config) -> tuple[str, str]:
    """GV-4 : Conteneur target → hôte (IP host-only) non joignable."""
    rc, marker, _ = _target_tcp_probe(cfg.host_ip, 22, cfg.timeout_s)
    if rc == 0 and marker.strip() == "reachable":
        return FAIL, f"La cible atteint l’hôte {cfg.host_ip}:22."
    if rc == 0 and marker.strip() == "no-route":
        local_rc, local_marker, _ = _target_tcp_probe("127.0.0.1", 8001, cfg.timeout_s)
        if local_rc or local_marker.strip() != "reachable":
            return UNKNOWN, "Contrôle positif local GV-4 indisponible."
        return PASS, f"La cible signale ENETUNREACH vers {cfg.host_ip}:22."
    return UNKNOWN, "Sonde GV-4 indisponible ou résultat réseau indéterminé."


def _gv5(cfg: Config) -> tuple[str, str]:
    """GV-5 : Backend non exposé sur interface non autorisée."""
    rc, out, err = _docker("inspect", "waf-backend", "--format", "{{json .NetworkSettings.Ports}}")
    if rc != 0:
        return UNKNOWN, f"docker inspect waf-backend échoué : {err[:100]}"
    try:
        ports = json.loads(out.strip() or "{}")
    except json.JSONDecodeError:
        return UNKNOWN, f"JSON invalide depuis docker inspect : {out[:100]}"
    for port, bindings in ports.items():
        if not bindings:
            continue
        for b in bindings:
            host_ip = b.get("HostIp", "")
            if host_ip in ("0.0.0.0", "::"):
                return FAIL, f"Backend exposé sur {host_ip}:{b.get('HostPort')} (wildcard INTERDIT)."
    return PASS, "Backend non exposé sur interface wildcard."


def _gv6(cfg: Config) -> tuple[str, str]:
    """GV-6 : Aucun port target publié sur interface externe."""
    rc, out, err = _docker("inspect", "waf-target", "--format", "{{json .NetworkSettings.Ports}}")
    if rc != 0:
        return UNKNOWN, f"docker inspect waf-target échoué : {err[:100]}"
    try:
        ports = json.loads(out.strip() or "{}")
    except json.JSONDecodeError:
        return UNKNOWN, f"JSON invalide : {out[:100]}"
    for port, bindings in ports.items():
        if bindings:
            return FAIL, f"Port target {port} publié : {bindings} (INTERDIT)."
    return PASS, "Aucun port target publié."


def _gv7(cfg: Config) -> tuple[str, str]:
    """GV-7 : WAF_TARGET_MODE != vulnerable ou WAF_TARGET_VULNERABLE_AUTHORIZED=1."""
    rc, out, err = _docker(
        "inspect", "waf-target",
        "--format", "{{json .Config.Env}}",
    )
    if rc != 0:
        return NOT_APPLICABLE, "Conteneur waf-target absent (GV-7 non applicable)."
    try:
        envs: list[str] = json.loads(out.strip() or "[]")
    except json.JSONDecodeError:
        return UNKNOWN, "JSON env invalide."

    env_map = {}
    for item in envs:
        if "=" in item:
            k, _, v = item.partition("=")
            env_map[k] = v

    mode = env_map.get("WAF_TARGET_MODE", "")
    authorized = env_map.get("WAF_TARGET_VULNERABLE_AUTHORIZED", "")
    if mode.lower() == "vulnerable" and authorized != "1":
        return FAIL, (
            f"WAF_TARGET_MODE={mode} sans WAF_TARGET_VULNERABLE_AUTHORIZED=1 "
            f"(mode vulnérable non autorisé)."
        )
    return PASS, f"Mode target={mode!r}, authorized={authorized!r}."


def _gv8(cfg: Config) -> tuple[str, str]:
    """GV-8 : Réseaux internes Docker : Internal=true."""
    fails = []
    for network in cfg.internal_networks:
        rc, out, err = _docker(
            "network", "inspect", network, "--format", "{{.Internal}}",
        )
        if rc != 0:
            # Réseau absent : peut être normal si ce lot n'est pas actif.
            continue
        internal = out.strip().lower()
        if internal != "true":
            fails.append(f"{network}: Internal={internal}")
    if fails:
        return FAIL, f"Réseau(x) non internes : {', '.join(fails)}"
    return PASS, "Tous les réseaux internes vérifiés ont Internal=true."


def _gv9(cfg: Config) -> tuple[str, str]:
    """GV-9 : Pas de wildcard 0.0.0.0 dans les ports publiés."""
    rc, out, err = _docker(
        "ps", "--format", "{{.Names}}",
    )
    if rc != 0:
        return UNKNOWN, f"docker ps échoué : {err[:100]}"
    containers = [c for c in out.strip().splitlines() if c]
    wildcards = []
    for name in containers:
        rc2, out2, _ = _docker(
            "inspect", name, "--format", "{{json .NetworkSettings.Ports}}",
        )
        if rc2 != 0:
            continue
        try:
            ports = json.loads(out2.strip() or "{}")
        except json.JSONDecodeError:
            continue
        for port, bindings in ports.items():
            if not bindings:
                continue
            for b in bindings:
                if b.get("HostIp") in ("0.0.0.0", "::"):
                    wildcards.append(f"{name}:{port}")
    if wildcards:
        return FAIL, f"Ports wildcard détectés : {', '.join(wildcards)}"
    return PASS, "Aucun port publié sur wildcard 0.0.0.0."


def _gv10(cfg: Config) -> tuple[str, str]:
    """GV-10 : Volumes SQLite — permissions 0o600 (NON-CRITIQUE)."""
    fails = []
    for container in ("waf-backend", "waf-target"):
        rc, out, err = _docker(
            "exec", container,
            "find", "/app", "-name", "*.db", "-exec", "stat", "-c", "%a %n", "{}", ";",
            timeout=cfg.timeout_s + 2,
        )
        if rc != 0:
            continue
        for line in out.strip().splitlines():
            parts = line.split(None, 1)
            if len(parts) == 2:
                perms, path = parts
                if perms != "600":
                    fails.append(f"{container}:{path} (perms={perms})")
    if fails:
        return FAIL, f"Volumes SQLite avec permissions incorrectes : {', '.join(fails)}"
    return PASS, "Permissions SQLite 0o600 vérifiées (ou aucun .db trouvé)."


def _gv11(cfg: Config) -> tuple[str, str]:
    """GV-11 : Aucun conteneur inattendu sur les réseaux WAF-lab."""
    # Conteneurs attendus (par réseau).
    expected_on_waf_networks = {
        "waf-frontend", "waf-frontend-nginx", "waf-backend", "waf-runner",
        "waf-waf", "waf-target", "waf-target-baseline", "waf-collecteur",
    }
    rc, out, err = _docker("ps", "--format", "{{.Names}}")
    if rc != 0:
        return UNKNOWN, f"docker ps échoué : {err[:100]}"

    containers = [c.strip() for c in out.strip().splitlines() if c.strip()]
    unexpected = []
    for name in containers:
        # Vérifier si ce conteneur est sur un réseau waf-lab-*.
        rc2, out2, _ = _docker(
            "inspect", name, "--format", "{{json .NetworkSettings.Networks}}",
        )
        if rc2 != 0:
            return UNKNOWN, f"Réseaux indéterminés pour {name}."
        try:
            networks = json.loads(out2)
        except json.JSONDecodeError:
            return UNKNOWN, f"Inventaire des réseaux invalide pour {name}."
        if not isinstance(networks, dict):
            return UNKNOWN, f"Inventaire des réseaux invalide pour {name}."
        if name == "waf-collecteur" and (
            len(networks) != 1 or not any(
                network in {"waf-lab-observation", "waf_waf-lab-observation"}
                for network in networks
            )
        ):
            return FAIL, "Le collecteur doit être connecté uniquement au réseau d’observation."
        if name == "waf-collecteur":
            network_name = next(iter(networks))
            rc3, internal, _ = _docker("network", "inspect", network_name, "--format", "{{json .Internal}}")
            if rc3 != 0 or internal.strip() not in {"true", "false"}:
                return UNKNOWN, "Isolation du réseau d’observation indéterminée."
            if internal.strip() != "true":
                return FAIL, "Le réseau d’observation du collecteur doit être interne."
        on_waf_network = any(n.startswith("waf-lab-") or "_waf-lab-" in n for n in networks)
        if on_waf_network and name not in expected_on_waf_networks:
            unexpected.append(name)

    if unexpected:
        return FAIL, f"Conteneurs inattendus sur réseaux waf-lab : {', '.join(unexpected)}"
    if "waf-collecteur" not in containers:
        return UNKNOWN, "Collecteur absent de l’inventaire actif."
    return PASS, "Aucun conteneur inattendu sur les réseaux waf-lab-*."


# Registre de tous les contrôles.
CONTROLS_FN = {
    "GV-1": _gv1,
    "GV-2": _gv2,
    "GV-3": _gv3,
    "GV-4": _gv4,
    "GV-5": _gv5,
    "GV-6": _gv6,
    "GV-7": _gv7,
    "GV-8": _gv8,
    "GV-9": _gv9,
    "GV-10": _gv10,
    "GV-11": _gv11,
}


def _check_run_storage(cfg: Config) -> tuple[str, str]:
    # Reuse the backend health endpoint on its loopback, without exposing a port.
    probe = """
import http.client
import os
import ssl
import sys

timeout = float(sys.argv[1]) / 2
if os.environ.get('BACKEND_TLS_CERT'):
    context = ssl.create_default_context(cafile='/etc/waf-tls/ca/ca.crt')
    connection = http.client.HTTPSConnection('localhost', 8000, timeout=timeout, context=context)
else:
    connection = http.client.HTTPConnection('localhost', 8000, timeout=timeout)
try:
    connection.request('GET', '/api/health')
    print(connection.getresponse().status)
finally:
    connection.close()
"""
    rc, status, _ = _docker("exec", "waf-backend", "python", "-c", probe,
                            str(cfg.timeout_s), timeout=cfg.timeout_s)
    if rc == 0 and status.strip() == "200":
        return PASS, "Santé du backend confirmée."
    if rc == 0 and status.strip() == "503":
        return FAIL, "Le backend signale une panne de persistance des runs."
    return UNKNOWN, "Santé du backend indéterminée."


# ── Heartbeat série ───────────────────────────────────────────────────────────

def _encode_frame(
    session_id: int,
    seq: int,
    state_name: str,
    age_last_cycle: int,
    controls: dict[str, str],
) -> bytes:
    """Encode une trame heartbeat de 26 octets.

    Format (§11 du design) :
      0-2   : magic "WAF"
      3     : version 0x01
      4-7   : session_id uint32 BE
      8-11  : seq uint32 BE
      12-19 : timestamp uint64 BE (ms depuis epoch)
      20    : state_code uint8
      21    : age_last_cycle uint8 (clamped 0-255)
      22-23 : controls_bitmask uint16 BE (bit i = GV-(i+1) FAIL/UNKNOWN)
      24-25 : CRC-16/CCITT sur octets 0-23
    """
    timestamp_ms = int(time.time() * 1000) & 0xFFFFFFFFFFFFFFFF
    state_code = STATE_CODE.get(state_name, 0)
    age = min(255, max(0, age_last_cycle))

    # Bitmask : bit i = 1 si GV-(i+1) est FAIL ou UNKNOWN.
    bitmask = 0
    for i, gv_id in enumerate(["GV-1", "GV-2", "GV-3", "GV-4", "GV-5", "GV-6",
                                "GV-7", "GV-8", "GV-9", "GV-10", "GV-11"]):
        if controls.get(gv_id) in (FAIL, UNKNOWN):
            bitmask |= (1 << i)

    header = (
        HEARTBEAT_MAGIC
        + bytes([HEARTBEAT_VERSION])
        + struct.pack(">I", session_id & 0xFFFFFFFF)
        + struct.pack(">I", seq & 0xFFFFFFFF)
        + struct.pack(">Q", timestamp_ms)
        + bytes([state_code, age])
        + struct.pack(">H", bitmask)
    )
    # header est 24 octets ici.
    assert len(header) == 24, f"Header mal formé : {len(header)} octets"
    crc = _crc16_ccitt(header)
    return header + struct.pack(">H", crc)


def _send_heartbeat(
    serial_path: str,
    session_id: int,
    seq: int,
    state_name: str,
    age_last_cycle: int,
    controls: dict[str, str],
) -> bool:
    """Envoie une trame heartbeat sur le port série. Retourne True si succès."""
    frame = _encode_frame(session_id, seq, state_name, age_last_cycle, controls)
    assert len(frame) == HEARTBEAT_FRAME_SIZE, f"Trame {len(frame)} octets (attendu 26)"
    try:
        import termios
        def nonblocking_open(path, flags):
            return os.open(path, flags | os.O_NONBLOCK | os.O_NOCTTY)

        with open(serial_path, "wb", buffering=0, opener=nonblocking_open) as fobj:
            fd = fobj.fileno()
            if os.isatty(fd):
                # TTY détecté : désactiver OPOST obligatoire pour préserver les 26 octets.
                try:
                    attrs = termios.tcgetattr(fd)
                    attrs[1] &= ~termios.OPOST
                    termios.tcsetattr(fd, termios.TCSANOW, attrs)
                except termios.error as exc:
                    log.warning(
                        "Impossible de désactiver OPOST sur %s (%s) — émission annulée.",
                        serial_path, exc,
                    )
                    return False
            # Chemin non-TTY (socket, FIFO) : pas d'OPOST, écriture directe.
            written = fobj.write(frame) or 0
            if written != HEARTBEAT_FRAME_SIZE:
                log.warning(
                    "Heartbeat tronqué (%s) : %d/%d octets émis.",
                    serial_path, written, HEARTBEAT_FRAME_SIZE,
                )
                return False
            fobj.flush()
        return True
    except OSError as exc:
        log.warning("Heartbeat série impossible (%s) : %s", serial_path, exc)
        return False


# ── Écriture atomique du fichier d'état ──────────────────────────────────────

def _write_state(
    state_file: pathlib.Path,
    state: str,
    cycle_count: int,
    profile: str,
    controls: dict[str, str],
    failed_cycles: int,
    actions_taken: list[str],
    is_heartbeat: bool = False,
) -> None:
    """Écrit le fichier d'état de façon atomique (rename)."""
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    payload: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "updated_at": now if not is_heartbeat else None,
        "heartbeat_at": now,
        "state": state,
        "cycle_count": cycle_count,
        "profile": profile,
        "controls": controls,
        "failed_cycles": failed_cycles,
        "actions_taken": actions_taken,
        "watchdog_version": VERSION,
    }
    if not is_heartbeat:
        payload["updated_at"] = now

    state_file.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=state_file.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fobj:
            json.dump(payload, fobj, ensure_ascii=False)
        os.replace(tmp, state_file)
    except Exception as exc:
        log.error("Écriture state.json échouée : %s", exc)
        try:
            os.unlink(tmp)
        except OSError:
            pass


# ── Action fail-closed ────────────────────────────────────────────────────────

def _experimental_containers(labels: list[str]) -> dict[str, str]:
    containers = {}
    for label in labels:
        rc, output, error = _docker(
            "ps", "--filter", f"label={label}",
            "--format", '{{.ID}}\t{{.Label "waf-playground.service"}}',
        )
        if rc != 0:
            log.error("Inventaire fail-closed indisponible (%s) : %s", label, error[:100])
            continue
        for line in output.splitlines():
            container, _, service = line.partition("\t")
            if container:
                containers[container] = service.strip()
    return containers


def _stop_containers(containers: list[str]) -> list[str]:
    if not containers:
        return []
    rc, output, error = _docker("stop", "-t", "10", *containers)
    if rc != 0:
        log.error("Échec arrêt conteneur(s) %s : %s", ", ".join(containers), error[:100])
    stopped = output.splitlines()
    for container in stopped:
        log.warning("Fail-closed : conteneur %s arrêté.", container)
    return stopped


# ── Machine à états ───────────────────────────────────────────────────────────

class WatchdogStateMachine:
    """Machine à états du Watchdog invité (§4 du design)."""

    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg
        self.state = STATE_UNKNOWN
        self.cycle_count = 0
        self.failed_cycles = 0
        self._degraded_noncrits: dict[str, int] = {}  # {control_id: cycle_count_fail}

    def transition(
        self,
        controls: dict[str, str],
        actions: list[str],
    ) -> str:
        """Calcule la prochaine transition d'état selon les résultats des contrôles.

        Retourne le nouvel état.
        """
        # Identifier les contrôles critiques FAIL ou UNKNOWN.
        critical_fails = [
            gv for gv in CRITICAL_CONTROLS
            if controls.get(gv) in (FAIL, UNKNOWN)
        ]
        # Identifier les contrôles non-critiques FAIL.
        noncrit_fails = [
            gv for gv in NON_CRITICAL_CONTROLS
            if controls.get(gv) == FAIL
        ]

        if critical_fails:
            # Un seul critique FAIL/UNKNOWN → FAILED immédiat.
            log.error(
                "Contrôle(s) critique(s) FAIL/UNKNOWN : %s. → FAILED.",
                ", ".join(critical_fails),
            )
            self.state = STATE_FAILED
            self.failed_cycles += 1
            return self.state

        # Mise à jour des compteurs non-critiques.
        for gv in list(self._degraded_noncrits):
            if gv not in noncrit_fails:
                self._degraded_noncrits.pop(gv, None)
        for gv in noncrit_fails:
            self._degraded_noncrits[gv] = self._degraded_noncrits.get(gv, 0) + 1

        # Vérifier si un non-critique dépasse le seuil DEGRADED.
        degraded_exceeded = [
            gv for gv, cnt in self._degraded_noncrits.items()
            if cnt >= self.cfg.degraded_n
        ]
        if degraded_exceeded:
            if self.state != STATE_FAILED:
                log.warning(
                    "Contrôle(s) non-critique(s) DEGRADED (N≥%d) : %s.",
                    self.cfg.degraded_n, ", ".join(degraded_exceeded),
                )
                self.state = STATE_DEGRADED
                self.failed_cycles += 1
            return self.state

        # Tous les contrôles applicables PASS.
        if self.state == STATE_FAILED:
            # FAILED → ne repasse jamais automatiquement à HEALTHY (§4.2).
            log.info("État FAILED maintenu (reprise manuelle requise).")
            return self.state

        # Réinitialiser seulement si aucun non-critique n'est en attente.
        # Si des non-critiques FAIL sont présents mais sous le seuil, on garde
        # les compteurs — ils continueront de s'incrémenter au prochain cycle.
        if not noncrit_fails:
            self._degraded_noncrits.clear()
        self.failed_cycles = 0
        self.state = STATE_HEALTHY
        return self.state


# ── Boucle principale ─────────────────────────────────────────────────────────

class WatchdogGuest:
    """Watchdog invité principal."""

    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg
        self.sm = WatchdogStateMachine(cfg)
        self.session_id = random.randint(0, 0xFFFFFFFF)
        self.seq = 0
        self._running = True
        self._controls: dict[str, str] = {gv: UNKNOWN for gv in CONTROLS_FN}
        self._last_cycle_time = 0.0
        self._cycle_count = 0
        self._last_heartbeat = 0.0

        signal.signal(signal.SIGTERM, self._handle_signal)
        signal.signal(signal.SIGINT, self._handle_signal)

    def _handle_signal(self, signum, frame):
        log.info("Signal %d reçu. Arrêt propre.", signum)
        self._running = False

    def _run_all_controls(self) -> tuple[dict[str, str], list[str]]:
        """Exécute tous les contrôles GV et retourne (résultats, actions)."""
        checks = dict(CONTROLS_FN)
        if self.cfg.check_run_storage:
            checks[RUN_STORAGE_CONTROL] = _check_run_storage
        results: dict[str, str] = {}
        for gv_id, fn in checks.items():
            try:
                result, detail = fn(self.cfg)
                results[gv_id] = result
                level = logging.WARNING if result in (FAIL, UNKNOWN) else logging.DEBUG
                log.log(level, "%s : %s — %s", gv_id, result, detail[:200])
            except Exception as exc:
                results[gv_id] = UNKNOWN
                log.error("%s : exception inattendue : %s", gv_id, exc)
        return results, []

    def _do_cycle(self) -> None:
        """Exécute un cycle complet de contrôles et met à jour l'état."""
        self._cycle_count += 1
        # Seul le thread principal publie la trame et modifie l’état.
        with ThreadPoolExecutor(max_workers=1) as executor:
            pending = executor.submit(self._run_all_controls)
            while not wait([pending], timeout=self.cfg.heartbeat_s).done:
                self._publish_heartbeat()
            self._controls, actions = pending.result()

        previous_state = self.sm.state
        new_state = self.sm.transition(self._controls, actions)

        # Fail-closed : arrêter les conteneurs expérimentaux si FAILED.
        if new_state == STATE_FAILED:
            containers = _experimental_containers(self.cfg.experimental_labels)
            experimental = [cid for cid, role in containers.items() if role not in ALERT_PATH_SERVICES]
            alert_path = [cid for cid, role in containers.items() if role in ALERT_PATH_SERVICES]
            stopped = _stop_containers(experimental)
            try:
                sent = self._publish_heartbeat()
                if sent and alert_path and previous_state != STATE_FAILED:
                    time.sleep(N1_ALERT_GRACE_SECONDS)
            finally:
                stopped.extend(_stop_containers(alert_path))
            if stopped:
                actions.append(f"docker stop {', '.join(stopped)}")

        # Âge du dernier cycle complet (en secondes depuis la fin du cycle).
        age = int(time.monotonic() - self._last_cycle_time) if self._last_cycle_time else 0
        self._last_cycle_time = time.monotonic()

        _write_state(
            self.cfg.state_file,
            new_state,
            self._cycle_count,
            self.cfg.profile,
            self._controls,
            self.sm.failed_cycles,
            actions,
        )
        log.info(
            "Cycle %d terminé. État : %s. Contrôles : %s",
            self._cycle_count,
            new_state,
            {k: v for k, v in self._controls.items() if v != PASS},
        )

    def _publish_heartbeat(self) -> bool:
        age = int(time.monotonic() - self._last_cycle_time) if self._last_cycle_time else 255
        self.seq += 1
        return _send_heartbeat(
            self.cfg.serial_dev,
            self.session_id,
            self.seq,
            self.sm.state,
            age,
            self._controls,
        )

    def _do_heartbeat(self) -> None:
        """Émet le heartbeat série et rafraîchit le fichier d'état."""
        self._publish_heartbeat()
        # Heartbeat : mise à jour partielle du fichier d'état (timestamp seulement).
        _write_state(
            self.cfg.state_file,
            self.sm.state,
            self._cycle_count,
            self.cfg.profile,
            self._controls,
            self.sm.failed_cycles,
            [],
            is_heartbeat=True,
        )

    def run(self) -> None:
        log.info(
            "Watchdog invité v%s démarré (session=0x%08X, profil=%s, cycle=%ds, heartbeat=%ds).",
            VERSION, self.session_id, self.cfg.profile, self.cfg.cycle_s, self.cfg.heartbeat_s,
        )

        # Initialisation du fichier d'état à UNKNOWN.
        _write_state(
            self.cfg.state_file,
            STATE_UNKNOWN, 0, self.cfg.profile, self._controls, 0, [],
        )

        next_cycle = time.monotonic()
        next_heartbeat = time.monotonic()

        while self._running:
            now = time.monotonic()

            if now >= next_heartbeat:
                self._do_heartbeat()
                next_heartbeat = now + self.cfg.heartbeat_s

            if now >= next_cycle:
                self._do_cycle()
                next_cycle = now + self.cfg.cycle_s

            # Attendre jusqu'au prochain événement.
            sleep_until = min(next_cycle, next_heartbeat)
            sleep_s = max(0.1, sleep_until - time.monotonic())
            time.sleep(min(sleep_s, 1.0))  # Réveil max toutes les 1s pour réactivité signal

        log.info("Watchdog invité arrêté (session=0x%08X, %d cycles).",
                 self.session_id, self._cycle_count)


# ── Point d'entrée ────────────────────────────────────────────────────────────

def main() -> None:
    config_path = pathlib.Path(os.environ.get("WATCHDOG_CONFIG", str(DEFAULT_CONFIG_PATH)))

    try:
        cfg = Config.from_toml(config_path)
        cfg.validate()
    except ValueError as exc:
        log.error("Configuration invalide. Le Watchdog ne démarre pas. Raison : %s", exc)
        sys.exit(1)

    watchdog = WatchdogGuest(cfg)
    watchdog.run()


if __name__ == "__main__":
    main()
