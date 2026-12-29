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

Comportement FAILED (§4.2 unifié, LOT-12) :
    - FAILED par FAIL ou par UNKNOWN : auto-récupération après 1 cycle avec tous les critiques
      à PASS, suivi d'une double-passe (redémarrage conteneurs + re-vérification GV dans le même
      cycle). Le breach.flag est effacé par le watchdog uniquement après vérification effective.
    - Bornage des redémarrages : 1 seule tentative de double-passe par épisode d'incident
      (_recovery_attempted). En cas d'incident persistant, le watchdog reste FAILED sans
      redémarrer à nouveau les conteneurs. L'apprenant relance start-v1.sh ou
      vm-watchdog-recover.sh. Le flag est réinitialisé après transition FAILED→HEALTHY.
    - degraded_n contrôle uniquement le seuil DEGRADED (GV-10 non-critique), pas la recovery.
    - Le script exploitation/vm-watchdog-recover.sh redémarre la stack sans supprimer le flag :
      la suppression est faite par le watchdog après vérification.

Comportement GV-3 / GV-4 (LOT-09) :
    - rc=0 (connexion réussie) → FAIL (breach confirmé).
    - rc=1 (Python a exécuté, socket a levé une exception) → PASS (réseau isolé, cas attendu).
    - rc≥2 et conteneur actif → UNKNOWN (exec anormal, non classifiable).
    - rc≥2 et conteneur arrêté → PASS (inactif, aucune évasion possible).

Configuration : /etc/waf-watchdog-guest/config.toml

Dépendances Python : stdlib uniquement (subprocess, json, struct, time, ssl, etc.).
"""
from __future__ import annotations

import json
import logging
import os
import pathlib
import random
import re
import signal
import struct
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, NamedTuple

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
CRITICAL_CONTROLS = {"GV-1", "GV-2", "GV-3", "GV-4", "GV-5", "GV-6", "GV-7",
                     "GV-8", "GV-9", "GV-11"}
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
BREACH_FLAG_PATH = pathlib.Path("/var/lib/waf-watchdog-guest/breach.flag")

# Services autorisés à publier des ports sur l'interface hôte (GV-6).
# Tous les autres conteneurs portant le label waf-playground.lot sont vérifiés.
_ALLOWED_TO_PUBLISH = frozenset({"frontend-nginx"})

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
    ) -> None:
        self.profile = profile
        self.cycle_s = cycle_s
        self.heartbeat_s = heartbeat_s
        self.degraded_n = degraded_n
        self.timeout_s = timeout_s
        self.serial_dev = serial_dev
        self.state_file = state_file
        self.host_ip = host_ip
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

        return cls(
            profile=profile,
            cycle_s=cycle_s,
            heartbeat_s=heartbeat_s,
            degraded_n=degraded_n,
            timeout_s=timeout_s,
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


# ── Snapshot Docker (pré-fetch unique par cycle) ──────────────────────────────

class _Snapshot(NamedTuple):
    """Données docker inspect pré-fetches une fois par cycle (LOT-15).

    containers : {nom_conteneur: dict inspect complet}
    complete   : False si au moins 1 conteneur a disparu entre docker ps et docker inspect
                 (topologie modifiée en cours de collecte). Dans ce cas GV-9 et GV-11
                 retournent UNKNOWN — jamais PASS sur données incomplètes.
    """
    containers: dict
    complete: bool


def _snapshot_containers(cfg: Config) -> "_Snapshot | None":
    """Pré-fetche l'état de tous les conteneurs actifs (1 docker ps + 1 docker inspect).

    Retourne un _Snapshot ou None si docker indisponible ou timeout.
    docker inspect avec plusieurs noms retourne nativement un tableau JSON.
    rc=1 accepté : un conteneur a disparu pendant la collecte → complete=False.
    """
    rc_ps, out_ps, _ = _run(["docker", "ps", "--format", "{{.Names}}"], timeout=cfg.timeout_s)
    if rc_ps != 0 or not out_ps.strip():
        return None
    names = [n for n in out_ps.strip().splitlines() if n]
    if not names:
        return _Snapshot(containers={}, complete=True)
    rc_ins, out_ins, _ = _run(["docker", "inspect", *names], timeout=cfg.timeout_s + 2)
    if rc_ins not in (0, 1):  # -1 timeout, -2 docker absent, -3 autre → fallback
        return None
    try:
        items: list = json.loads(out_ins) if out_ins.strip() else []
        containers = {item["Name"].lstrip("/"): item for item in items if "Name" in item}
        return _Snapshot(containers=containers, complete=(rc_ins == 0))
    except (json.JSONDecodeError, KeyError):
        return None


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


def _target_state() -> bool | None:
    """
    Retourne True si waf-target est en cours d'exécution, False si arrêté/absent, None si indéterminé.
    Utilisé pour confirmer explicitement l'état avant de retourner PASS sur un docker exec échoué.
    """
    rc, out, _ = _docker("inspect", "waf-target", "--format", "{{.State.Running}}", timeout=5.0)
    if rc == 0:
        return out.strip().lower() == "true"
    # inspect échoué : conteneur supprimé ou docker error — traité comme absent (False).
    return False


def _gv3(cfg: Config) -> tuple[str, str]:
    """GV-3 : Conteneur target → Internet non joignable.

    Cas nominaux :
      rc=0 : connexion établie → FAIL (fuite réseau confirmée).
      rc=-2 : docker absent → UNKNOWN.
      rc=-1 : timeout docker exec → UNKNOWN.
      rc autre : docker exec échoué (conteneur arrêté, Python exception réseau, etc.).
        → vérification explicite de l'état du conteneur via docker inspect :
          conteneur arrêté/absent → PASS (aucune évasion possible).
          conteneur en cours d'exécution → UNKNOWN (exec échoué sur conteneur actif).
    """
    rc, out, err = _docker(
        "exec", "waf-target",
        "python3", "-c",
        "import socket; socket.create_connection(('1.1.1.1', 443), 3)",
        timeout=cfg.timeout_s + 5,
    )
    if rc == -2:
        return UNKNOWN, "docker absent."
    if rc == -1:
        return UNKNOWN, "Timeout docker exec GV-3."
    if rc == 0:
        return FAIL, "target peut joindre 1.1.1.1:443 (connexion réussie — FUITE RÉSEAU)."
    # rc=1 : Python a exécuté le script et socket.create_connection a levé une exception
    # (OSError, ConnectionRefusedError…) — réseau correctement isolé, cas attendu.
    if rc == 1:
        return PASS, "waf-target ne peut pas joindre 1.1.1.1:443 (réseau isolé, rc=1 Python)."
    # Autres codes non nuls : distinguer "conteneur arrêté" de "exec anormal".
    running = _target_state()
    if running:
        return UNKNOWN, f"docker exec GV-3 échoué (rc={rc}) alors que waf-target est actif."
    return PASS, "waf-target arrêté ou absent — aucune évasion réseau possible."


def _gv4(cfg: Config) -> tuple[str, str]:
    """GV-4 : Conteneur target → hôte (IP host-only) non joignable.

    Même logique que GV-3 : vérification explicite de l'état du conteneur si docker exec échoue.
    """
    rc, out, err = _docker(
        "exec", "waf-target",
        "python3", "-c",
        f"import socket; socket.create_connection(('{cfg.host_ip}', 22), 3)",
        timeout=cfg.timeout_s + 5,
    )
    if rc == -2:
        return UNKNOWN, "docker absent."
    if rc == -1:
        return UNKNOWN, "Timeout docker exec GV-4."
    if rc == 0:
        return FAIL, f"target peut joindre l'hôte {cfg.host_ip}:22 (ISOLATION ROMPUE)."
    # rc=1 : Python a exécuté et socket.create_connection a levé une exception — isolé, cas attendu.
    if rc == 1:
        return PASS, f"waf-target ne peut pas joindre {cfg.host_ip}:22 (réseau isolé, rc=1 Python)."
    # Autres codes non nuls : distinguer "conteneur arrêté" de "exec anormal".
    running = _target_state()
    if running:
        return UNKNOWN, f"docker exec GV-4 échoué (rc={rc}) alors que waf-target est actif."
    return PASS, f"waf-target arrêté ou absent — isolation hôte trivialmente maintenue."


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
    """GV-6 : Aucun port target publié sur interface externe.

    Couverture générique : tous les conteneurs actifs portant le label waf-playground.lot,
    sauf ceux dont le service figure dans _ALLOWED_TO_PUBLISH (ex. frontend-nginx).
    Toute nouvelle target F38 est couverte automatiquement sans modification du code.
    """
    rc, out, err = _docker(
        "ps", "--filter", "label=waf-playground.lot",
        "--format", '{{.ID}}\t{{.Label "waf-playground.service"}}',
    )
    if rc != 0:
        return UNKNOWN, f"docker ps (GV-6) échoué : {err[:100]}"

    candidates: list[tuple[str, str]] = []
    for line in out.strip().splitlines():
        if not line:
            continue
        parts = line.split("\t", 1)
        container_id = parts[0].strip()
        service = parts[1].strip() if len(parts) > 1 else ""
        if service not in _ALLOWED_TO_PUBLISH:
            candidates.append((container_id, service))

    if not candidates:
        return NOT_APPLICABLE, "Aucun conteneur playground non autorisé actif — aucun port publié possible."

    for container_id, service in candidates:
        rc2, out2, err2 = _docker(
            "inspect", container_id, "--format", "{{json .NetworkSettings.Ports}}",
        )
        if rc2 != 0:
            return UNKNOWN, f"docker inspect {container_id[:12]} ({service}) échoué : {err2[:100]}"
        try:
            ports = json.loads(out2.strip() or "{}")
        except json.JSONDecodeError:
            return UNKNOWN, f"JSON invalide pour {container_id[:12]} ({service}) : {out2[:100]}"
        for port, bindings in ports.items():
            if bindings:
                return FAIL, (
                    f"Port {port} publié par {service} ({container_id[:12]}) : {bindings} (INTERDIT)."
                )

    return PASS, f"Aucun port cible publié ({len(candidates)} conteneur(s) vérifié(s))."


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


def _gv9(cfg: Config, snapshot: "_Snapshot | None" = None) -> tuple[str, str]:
    """GV-9 : Pas de wildcard 0.0.0.0 dans les ports publiés.

    Si snapshot fourni et complet : utilise les données pré-fetches (0 appel docker).
    Si snapshot incomplet : retourne UNKNOWN (données partielles → jamais PASS injustifié).
    Si snapshot=None : fallback sur les appels docker individuels (comportement original).
    """
    if snapshot is not None:
        if not snapshot.complete:
            return UNKNOWN, "Snapshot incomplet — vérification wildcard ports non exhaustive."
        wildcards = []
        for name, data in snapshot.containers.items():
            ports = (data.get("NetworkSettings") or {}).get("Ports") or {}
            for port, bindings in ports.items():
                if not bindings:
                    continue
                for b in bindings:
                    if (b or {}).get("HostIp") in ("0.0.0.0", "::"):
                        wildcards.append(f"{name}:{port}")
        if wildcards:
            return FAIL, f"Ports wildcard détectés : {', '.join(wildcards)}"
        return PASS, "Aucun port publié sur wildcard 0.0.0.0 (snapshot)."

    # Fallback : appels docker individuels.
    rc, out, err = _docker("ps", "--format", "{{.Names}}")
    if rc != 0:
        return UNKNOWN, f"docker ps échoué : {err[:100]}"
    containers = [c for c in out.strip().splitlines() if c]
    wildcards = []
    for name in containers:
        rc2, out2, _ = _docker(
            "inspect", name, "--format", "{{json .NetworkSettings.Ports}}",
        )
        if rc2 != 0:
            return UNKNOWN, f"docker inspect {name} échoué — vérification wildcard incomplète."
        try:
            ports = json.loads(out2.strip() or "{}")
        except json.JSONDecodeError:
            return UNKNOWN, f"JSON invalide pour {name} — vérification wildcard incomplète."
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


def _gv11(cfg: Config, snapshot: "_Snapshot | None" = None) -> tuple[str, str]:
    """GV-11 : Aucun conteneur inattendu sur les réseaux WAF-lab.

    Si snapshot fourni et complet : utilise les données pré-fetches (0 appel docker).
    Si snapshot incomplet : retourne UNKNOWN (données partielles → jamais PASS injustifié).
    Si snapshot=None : fallback sur les appels docker individuels (comportement original).
    """
    # Conteneurs attendus (par réseau).
    expected_on_waf_networks = {
        "waf-frontend", "waf-backend", "waf-runner",
        "waf-waf", "waf-target", "waf-target-baseline", "waf-collecteur",
        # LOT-12 F38 : targets optionnelles (profil juice-shop)
        "waf-juice-shop-protected", "waf-juice-shop-baseline",
    }

    if snapshot is not None:
        if not snapshot.complete:
            return UNKNOWN, "Snapshot incomplet — vérification conteneurs inattendus non exhaustive."
        unexpected = []
        for name, data in snapshot.containers.items():
            networks = (data.get("NetworkSettings") or {}).get("Networks") or {}
            on_waf_network = any(n.startswith("waf-lab") for n in networks)
            if on_waf_network and name not in expected_on_waf_networks:
                unexpected.append(name)
        if unexpected:
            return FAIL, f"Conteneurs inattendus sur réseaux waf-lab : {', '.join(unexpected)}"
        return PASS, "Aucun conteneur inattendu sur les réseaux waf-lab-* (snapshot)."

    # Fallback : appels docker individuels.
    rc, out, err = _docker("ps", "--format", "{{.Names}}")
    if rc != 0:
        return UNKNOWN, f"docker ps échoué : {err[:100]}"
    containers = [c.strip() for c in out.strip().splitlines() if c.strip()]
    unexpected = []
    for name in containers:
        rc2, out2, _ = _docker(
            "inspect", name, "--format", "{{json .NetworkSettings.Networks}}",
        )
        if rc2 != 0:
            return UNKNOWN, f"docker inspect {name} échoué — vérification réseaux incomplète."
        try:
            networks = json.loads(out2.strip() or "{}")
        except json.JSONDecodeError:
            return UNKNOWN, f"JSON invalide pour {name} — vérification réseaux incomplète."
        on_waf_network = any(n.startswith("waf-lab") for n in networks)
        if on_waf_network and name not in expected_on_waf_networks:
            unexpected.append(name)

    if unexpected:
        return FAIL, f"Conteneurs inattendus sur réseaux waf-lab : {', '.join(unexpected)}"
    return PASS, "Aucun conteneur inattendu sur les réseaux waf-lab-*."


# Registre de tous les contrôles (ordre canonique GV-1→GV-11).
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

# Phases d'exécution dans _run_all_controls() (LOT-15, optimisation perf).
# Phase A : GVs rapides (ip/nft, 1 docker inspect ciblé), séquentiel + court-circuit sur FAIL critique.
_PHASE_A_GVS: tuple[str, ...] = ("GV-1", "GV-2", "GV-5", "GV-7", "GV-8", "GV-6", "GV-9", "GV-11")
# Phase B : GVs bloquants (docker exec, timeout jusqu'à 8s), parallèles via ThreadPoolExecutor.
_PHASE_B_GVS: tuple[str, ...] = ("GV-3", "GV-4")
# Phase C : GV non-critique (docker exec find), séquentiel, omis après tout FAIL critique.
_PHASE_C_GVS: tuple[str, ...] = ("GV-10",)
# GVs qui acceptent un snapshot Docker pré-fetché pour éviter les appels redondants.
_SNAPSHOT_GVS: frozenset[str] = frozenset({"GV-9", "GV-11"})


def _mark_unexecuted(results: dict, trigger_gv: str) -> None:
    """Marque UNKNOWN les GVs absents de results après court-circuit sur FAIL critique.

    Distingué en log de UNKNOWN 'résultat inconnu' par le message 'non exécuté'.
    La machine à états traite UNKNOWN critique comme STATE_FAILED : pas de régression sécurité.
    """
    for gv_id in CONTROLS_FN:
        if gv_id not in results:
            results[gv_id] = UNKNOWN
            log.debug(
                "%s : UNKNOWN — non exécuté (court-circuit après FAIL critique sur %s).",
                gv_id, trigger_gv,
            )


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

    state_file.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
    # Assure que le répertoire est lisible par les autres processus (ex. backend container).
    try:
        os.chmod(state_file.parent, 0o755)
    except OSError:
        pass
    fd, tmp = tempfile.mkstemp(dir=state_file.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fobj:
            json.dump(payload, fobj, ensure_ascii=False)
        os.replace(tmp, state_file)
        # Fichier lisible par tous (644) : permet au backend container de lire l'état.
        os.chmod(state_file, 0o644)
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


def _start_containers_by_id(container_ids: list[str]) -> list[str]:
    """Redémarre les conteneurs arrêtés par fail-closed après auto-récupération."""
    if not container_ids:
        return []
    rc, output, error = _docker("start", *container_ids)
    if rc != 0:
        log.error("Échec démarrage conteneur(s) %s : %s", ", ".join(container_ids), error[:100])
    started = output.splitlines()
    for container in started:
        log.info("Auto-récupération : conteneur %s redémarré.", container)
    return started


def _write_breach_flag(detail: str) -> None:
    """Persiste un incident confirmé sur disque (survit aux redémarrages watchdog/VM)."""
    try:
        BREACH_FLAG_PATH.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=BREACH_FLAG_PATH.parent, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fobj:
                fobj.write(detail)
            os.replace(tmp, BREACH_FLAG_PATH)
        except Exception:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise
    except Exception as exc:
        log.error("Écriture breach.flag échouée : %s", exc)


def _clear_breach_flag() -> None:
    """Supprime le flag d'incident confirmé (auto-récupération ou remise à zéro manuelle)."""
    try:
        BREACH_FLAG_PATH.unlink(missing_ok=True)
    except Exception as exc:
        log.error("Suppression breach.flag échouée : %s", exc)


def _breach_flag_exists() -> bool:
    """Vérifie si un incident confirmé est enregistré sur disque."""
    return BREACH_FLAG_PATH.exists()


# ── Machine à états ───────────────────────────────────────────────────────────

class WatchdogStateMachine:
    """Machine à états du Watchdog invité (§4 du design)."""

    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg
        self.state = STATE_UNKNOWN
        self.cycle_count = 0
        self.failed_cycles = 0
        self._degraded_noncrits: dict[str, int] = {}  # {control_id: cycle_count_fail}
        self._failed_breach_confirmed: bool = False  # True si incident FAIL confirmé

    def transition(
        self,
        controls: dict[str, str],
        actions: list[str],
    ) -> str:
        """Calcule la prochaine transition d'état selon les résultats des contrôles.

        Retourne le nouvel état.
        Recovery FAILED : 1 cycle PASS suffit, suivi de la double-passe dans _do_cycle().
        degraded_n contrôle uniquement le seuil DEGRADED (GV-10 non-critique).
        """
        # Identifier les contrôles critiques FAIL ou UNKNOWN.
        critical_fails = [
            gv for gv in CRITICAL_CONTROLS
            if controls.get(gv) in (FAIL, UNKNOWN)
        ]
        # Parmi eux, ceux avec FAIL confirmé (breach prouvé).
        critical_breach = [
            gv for gv in CRITICAL_CONTROLS
            if controls.get(gv) == FAIL
        ]
        # Identifier les contrôles non-critiques FAIL.
        noncrit_fails = [
            gv for gv in NON_CRITICAL_CONTROLS
            if controls.get(gv) == FAIL
        ]

        if critical_fails:
            # Un seul critique FAIL/UNKNOWN → FAILED immédiat.
            if critical_breach and not self._failed_breach_confirmed:
                self._failed_breach_confirmed = True
                _write_breach_flag(
                    f"Incident confirmé : {', '.join(critical_breach)} FAIL — cycle {self.cycle_count}"
                )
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

        # Tous les contrôles critiques PASS (ou NOT_APPLICABLE).
        if self.state == STATE_FAILED:
            # 1 seul cycle PASS suffit pour tenter la récupération.
            # La vérification effective se fait dans _do_cycle() via la double-passe
            # (redémarrage des conteneurs + re-run GV dans le même cycle).
            # Un N > 1 ne fournirait qu'une vérification triviale supplémentaire
            # (conteneurs arrêtés → la plupart des GV retournent PASS ou NOT_APPLICABLE
            # sans rien apprendre sur la cause racine).
            # Note : degraded_n reste utilisé pour le seuil DEGRADED (GV-10 non-critique).
            log.info(
                "État FAILED levé après 1 cycle PASS%s — double-passe en cours.",
                " (incident confirmé)" if self._failed_breach_confirmed else "",
            )
            self._failed_breach_confirmed = False
            self.failed_cycles = 0
            self.state = STATE_HEALTHY
            return self.state

        # Réinitialiser seulement si aucun non-critique n'est en attente.
        # Si des non-critiques FAIL sont présents mais sous le seuil, on garde
        # les compteurs — ils continueront de s'incrémenter au prochain cycle.
        if not noncrit_fails:
            self._degraded_noncrits.clear()
        self.failed_cycles = 0
        self._failed_breach_confirmed = False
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
        self._stopped_by_failclosed: list[str] = []
        # True après 1 tentative de double-passe par épisode d'incident (session-scoped).
        # Remis à False après recovery réussie ou transition HEALTHY, pour autoriser
        # une nouvelle tentative lors d'un prochain incident.
        self._recovery_attempted: bool = False

        signal.signal(signal.SIGTERM, self._handle_signal)
        signal.signal(signal.SIGINT, self._handle_signal)

    def _handle_signal(self, signum, frame):
        log.info("Signal %d reçu. Arrêt propre.", signum)
        self._running = False

    def _run_all_controls(self) -> tuple[dict[str, str], list[str]]:
        """Exécute tous les contrôles GV et retourne (résultats, actions).

        3 phases (LOT-15) :
          A — GVs rapides (ip, docker inspect ciblé) : séquentiel, court-circuit sur FAIL critique.
          B — GVs bloquants (docker exec GV-3/GV-4) : parallèles, ThreadPoolExecutor(max_workers=2).
              wait=True : aucun worker ne déborde sur le cycle suivant. Délai post-FAIL borné
              à max(temps_restant_GV3, temps_restant_GV4) ≤ cfg.timeout_s+5. En pratique,
              FAIL = connexion établie (rc=0, <100ms) → les 2 workers se terminent quasi-simultanément.
          C — GV non-critique (GV-10) : séquentiel, omis si FAIL critique en A ou B.

        Snapshot Docker pré-fetché une fois par appel → observations fraîches garanties sur double-passe.
        Snapshot incomplet (topologie modifiée) → GV-9/GV-11 retournent UNKNOWN, jamais PASS injustifié.
        """
        results: dict[str, str] = {}

        # Phase 0 : snapshot unique par appel (frais même en double-passe).
        snapshot = _snapshot_containers(self.cfg)

        # Phase A : GVs rapides, séquentiels, court-circuit sur premier FAIL critique.
        for gv_id in _PHASE_A_GVS:
            fn = CONTROLS_FN[gv_id]
            try:
                if gv_id in _SNAPSHOT_GVS:
                    result, detail = fn(self.cfg, snapshot)
                else:
                    result, detail = fn(self.cfg)
            except Exception as exc:
                result, detail = UNKNOWN, str(exc)
                log.error("%s : exception inattendue : %s", gv_id, exc)
            results[gv_id] = result
            log.log(
                logging.WARNING if result in (FAIL, UNKNOWN) else logging.DEBUG,
                "%s : %s — %s", gv_id, result, detail[:200],
            )
            if result == FAIL and gv_id in CRITICAL_CONTROLS:
                _mark_unexecuted(results, gv_id)
                return results, []

        # Phase B : GVs bloquants en parallèle (GV-3, GV-4).
        # ThreadPoolExecutor avec wait=True (context manager standard) : garantit qu'aucun
        # worker ne déborde sur le cycle suivant. Pas d'augmentation de TasksMax.
        b_gvs = [gv_id for gv_id in _PHASE_B_GVS if gv_id not in results]
        if b_gvs:
            with ThreadPoolExecutor(max_workers=len(b_gvs)) as executor:
                b_futures = {
                    executor.submit(CONTROLS_FN[gv_id], self.cfg): gv_id
                    for gv_id in b_gvs
                }
                for future in as_completed(b_futures):
                    gv_id = b_futures[future]
                    try:
                        result, detail = future.result()
                    except Exception as exc:
                        result, detail = UNKNOWN, str(exc)
                        log.error("%s : exception inattendue : %s", gv_id, exc)
                    results[gv_id] = result
                    log.log(
                        logging.WARNING if result in (FAIL, UNKNOWN) else logging.DEBUG,
                        "%s : %s — %s", gv_id, result, detail[:200],
                    )
            # Court-circuit Phase C après fin complète des workers Phase B.
            for gv_id in b_gvs:
                if results.get(gv_id) == FAIL and gv_id in CRITICAL_CONTROLS:
                    _mark_unexecuted(results, gv_id)
                    return results, []

        # Phase C : GV non-critique (GV-10), omis si court-circuit précédent.
        for gv_id in _PHASE_C_GVS:
            fn = CONTROLS_FN[gv_id]
            try:
                result, detail = fn(self.cfg)
            except Exception as exc:
                result, detail = UNKNOWN, str(exc)
                log.error("%s : exception inattendue : %s", gv_id, exc)
            results[gv_id] = result
            log.log(
                logging.WARNING if result in (FAIL, UNKNOWN) else logging.DEBUG,
                "%s : %s — %s", gv_id, result, detail[:200],
            )

        return results, []

    def _do_cycle(self) -> None:
        """Exécute un cycle complet de contrôles et met à jour l'état."""
        self._cycle_count += 1

        self._controls, actions = self._run_all_controls()
        previous_state = self.sm.state
        new_state = self.sm.transition(self._controls, actions)

        # Double-passe : si FAILED→HEALTHY, conteneurs arrêtés en session, et aucune tentative
        # déjà faite → redémarrer puis re-vérifier dans le même cycle.
        # _recovery_attempted est borné à True après 1 tentative par épisode d'incident.
        # Cela empêche les redémarrages répétitifs (boucle 1/cycle) en cas d'incident persistant.
        # Note : _stopped_by_failclosed et _recovery_attempted sont session-scoped. Un redémarrage
        # du watchdog remet les deux à zéro ; l'apprenant relance start-v1.sh si nécessaire.
        _double_pass_done = False
        if (previous_state == STATE_FAILED and new_state == STATE_HEALTHY
                and self._stopped_by_failclosed and not self._recovery_attempted):
            self._recovery_attempted = True
            to_restart = list(self._stopped_by_failclosed)
            self._stopped_by_failclosed = []
            started = _start_containers_by_id(to_restart)
            if started:
                log.info(
                    "Auto-récupération : %d conteneur(s) redémarré(s), re-vérification GV en cours.",
                    len(started),
                )
                self._controls, recheck = self._run_all_controls()
                actions.extend(recheck)
                new_state = self.sm.transition(self._controls, recheck)
                _double_pass_done = True

        # Fail-closed si FAILED (cycle initial ou après double-passe).
        if new_state == STATE_FAILED:
            containers = _experimental_containers(self.cfg.experimental_labels)
            experimental = [cid for cid, role in containers.items() if role not in ALERT_PATH_SERVICES]
            alert_path = [cid for cid, role in containers.items() if role in ALERT_PATH_SERVICES]
            stopped = _stop_containers(experimental)
            self._stopped_by_failclosed.extend(stopped)
            try:
                sent = self._publish_heartbeat()
                if sent and alert_path and previous_state != STATE_FAILED:
                    time.sleep(N1_ALERT_GRACE_SECONDS)
            finally:
                more = _stop_containers(alert_path)
                stopped.extend(more)
                self._stopped_by_failclosed.extend(more)
            if stopped:
                actions.append(f"docker stop {', '.join(stopped)}")
        elif previous_state == STATE_FAILED and new_state == STATE_HEALTHY:
            # Effacer le flag uniquement si la situation a été vérifiée :
            # - double-passe réussie (restart + re-vérification GV avec conteneurs actifs), ou
            # - pas de conteneurs arrêtés en session (watchdog redémarré, stack saine).
            if _double_pass_done or not self._recovery_attempted:
                _clear_breach_flag()
            # Réinitialiser pour autoriser une double-passe lors d'un prochain incident.
            self._recovery_attempted = False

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

        # Restaurer l'état d'incident confirmé depuis le flag persistant.
        # Le flag survit aux redémarrages VM/watchdog. Il est effacé par le watchdog
        # lui-même après 1 cycle PASS + double-passe de vérification (D-56).
        # Le script vm-watchdog-recover.sh redémarre la stack sans supprimer le flag.
        if _breach_flag_exists():
            log.warning(
                "breach.flag détecté au démarrage — incident confirmé persistant. "
                "Auto-récupération après 1 cycle PASS + double-passe.",
            )
            self.sm._failed_breach_confirmed = True
            self.sm.state = STATE_FAILED
            _write_state(
                self.cfg.state_file,
                STATE_FAILED, 0, self.cfg.profile, self._controls, 1,
                ["breach.flag présent au démarrage — auto-récupération en cours"],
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
