"""
collecteur.py — Collecteur d'observations WAF (T-04-F).

Serveur HTTPS mTLS :
    - Port 8003 (WAF_COLLECTOR_PORT)
    - Cert serveur : WAF_COLLECTOR_TLS_CERT / WAF_COLLECTOR_TLS_KEY
    - Vérification client : WAF_COLLECTOR_CA (CERT_REQUIRED)
    - Refus strict si cert client absent ou invalide (pas de fallback silencieux)

Garanties (spec T-04-F) :
    - Validation JSON à l'entrée (schéma, types, champs requis)
    - Écritures atomiques (write .tmp → rename)
    - Répertoire 0o750, fichiers 0o600
    - Quota : WAF_COLLECTOR_MAX_VOLUME_MB (défaut 500)
    - Rotation : suppression des plus anciens si quota dépassé
    - Dédoublonnage : observation_id déjà présent → rejeté (HTTP 409) avec log
    - Reprise après interruption : index rechargé au démarrage

API :
    GET  /health    → {"status": "healthy", "mtls": true, ...}
    POST /observations → {"status": "accepted", "observation_id": "..."}
"""
from __future__ import annotations

import hashlib
import http.server
import json
import logging
import os
import pathlib
import re
import shutil
import ssl
import struct
import tempfile
import threading
import time
from typing import Any

# ── Configuration ─────────────────────────────────────────────────────────────

PORT = int(os.environ.get("WAF_COLLECTOR_PORT", "8003"))
DATA_DIR = pathlib.Path(os.environ.get("WAF_COLLECTOR_DATA_DIR", "/data/observations"))
MAX_VOLUME_MB = float(os.environ.get("WAF_COLLECTOR_MAX_VOLUME_MB", "500"))
TLS_CERT = os.environ.get("WAF_COLLECTOR_TLS_CERT", "/etc/waf-tls/collecteur/server.crt")
TLS_KEY = os.environ.get("WAF_COLLECTOR_TLS_KEY", "/etc/waf-tls/collecteur/server.key")
CA_CERT = os.environ.get("WAF_COLLECTOR_CA", "/etc/waf-tls/ca/ca.crt")

DEDUP_INDEX_PATH = DATA_DIR / ".dedup_index.json"
MAX_BODY_BYTES = 512 * 1024  # 512 Ko par observation
QUOTA_BYTES = int(MAX_VOLUME_MB * 1024 * 1024)

# Champs obligatoires dans une observation.
REQUIRED_FIELDS: set[str] = {
    "observation_id",
    "event_id",
    "source",
    "event_type",
    "timestamp",
    "native_data",
}

# Sources autorisées (membres de waf-lab-observation).
ALLOWED_SOURCES: set[str] = {"waf", "target"}

# Format horodatage : ISO 8601 basique (YYYY-MM-DDTHH:MM:SS[.f][Z|±HH:MM])
_TS_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})?$"
)

# ── Logging ──────────────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [collecteur] %(levelname)s %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
)
log = logging.getLogger("collecteur")


# ── Index de dédoublonnage ────────────────────────────────────────────────────

class DedupIndex:
    """Index persisté des observation_id déjà reçus. Thread-safe."""

    def __init__(self, path: pathlib.Path) -> None:
        self._path = path
        self._lock = threading.Lock()
        self._index: dict[str, str] = {}  # {observation_id: timestamp_reçu}
        self._load()

    def _load(self) -> None:
        if self._path.exists():
            try:
                data = json.loads(self._path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    self._index = data
                log.info("Index dédoublonnage chargé (%d entrées).", len(self._index))
            except (json.JSONDecodeError, OSError) as exc:
                log.warning("Index dédoublonnage illisible, réinitialisé : %s", exc)
                self._index = {}

    def _save(self) -> None:
        """Sauvegarde atomique de l'index."""
        tmp = self._path.with_suffix(".tmp")
        try:
            tmp.write_text(
                json.dumps(self._index, ensure_ascii=False),
                encoding="utf-8",
            )
            tmp.replace(self._path)
        except OSError as exc:
            log.error("Échec sauvegarde index dédoublonnage : %s", exc)

    def seen(self, observation_id: str) -> bool:
        with self._lock:
            return observation_id in self._index

    def mark(self, observation_id: str, received_at: str) -> None:
        with self._lock:
            self._index[observation_id] = received_at
            self._save()


# ── Gestion du volume ─────────────────────────────────────────────────────────

def _volume_bytes(directory: pathlib.Path) -> int:
    """Taille totale du répertoire d'observations (fichiers .json uniquement)."""
    total = 0
    try:
        for f in directory.glob("*.json"):
            try:
                total += f.stat().st_size
            except OSError:
                pass
    except OSError:
        pass
    return total


def _rotate_oldest(directory: pathlib.Path, target_bytes: int) -> int:
    """Supprime les fichiers .json les plus anciens jusqu'à atteindre target_bytes.

    Retourne le nombre de fichiers supprimés.
    """
    files = sorted(
        directory.glob("*.json"),
        key=lambda f: f.stat().st_mtime,
    )
    deleted = 0
    current = _volume_bytes(directory)
    for f in files:
        if current <= target_bytes:
            break
        try:
            size = f.stat().st_size
            f.unlink()
            current -= size
            deleted += 1
            log.info("Rotation : suppression de %s (quota dépassé).", f.name)
        except OSError as exc:
            log.error("Échec suppression %s : %s", f.name, exc)
    return deleted


# ── Validation du schéma ──────────────────────────────────────────────────────

def _validate(payload: Any) -> str | None:
    """Valide le payload d'une observation.

    Retourne None si valide, sinon un message d'erreur.
    """
    if not isinstance(payload, dict):
        return "Le corps doit être un objet JSON."

    missing = REQUIRED_FIELDS - payload.keys()
    if missing:
        return f"Champs obligatoires manquants : {sorted(missing)}"

    obs_id = payload.get("observation_id")
    if not isinstance(obs_id, str) or not obs_id:
        return "observation_id doit être une chaîne non vide."

    source = payload.get("source")
    if source not in ALLOWED_SOURCES:
        return f"source invalide : {source!r}. Valeurs autorisées : {sorted(ALLOWED_SOURCES)}"

    ts = payload.get("timestamp")
    if not isinstance(ts, str) or not _TS_RE.match(ts):
        return f"timestamp invalide (attendu ISO 8601) : {ts!r}"

    if not isinstance(payload.get("native_data"), dict):
        return "native_data doit être un objet JSON."

    normalized = payload.get("normalized")
    if normalized is not None and not isinstance(normalized, dict):
        return "normalized doit être un objet JSON ou null."

    return None


# ── Écriture atomique ─────────────────────────────────────────────────────────

_write_lock = threading.Lock()


def _write_observation(payload: dict[str, Any]) -> pathlib.Path:
    """Écrit l'observation dans le volume de façon atomique.

    Algorithme : écriture dans un .tmp, puis rename (atomique POSIX).
    Permissions : fichier 0o600.

    Retourne le chemin du fichier créé.
    """
    obs_id = payload["observation_id"]
    ts = payload["timestamp"]
    # Nom de fichier : tri chronologique garanti par le préfixe.
    safe_ts = re.sub(r"[^0-9T]", "", ts)[:19]  # ex. 20261213T120000
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "", obs_id)[:64]
    filename = f"{safe_ts}_{safe_id}.json"
    dest = DATA_DIR / filename

    content = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")

    with _write_lock:
        # Quota : vérifier avant d'écrire.
        current = _volume_bytes(DATA_DIR)
        if current + len(content) > QUOTA_BYTES:
            # Rotation : libérer de l'espace jusqu'à ~80 % du quota.
            target = int(QUOTA_BYTES * 0.8)
            deleted = _rotate_oldest(DATA_DIR, target)
            log.warning(
                "Quota dépassé (%.1f Mo / %.1f Mo). Rotation : %d fichier(s) supprimé(s).",
                current / 1024 / 1024,
                QUOTA_BYTES / 1024 / 1024,
                deleted,
            )

        # Écriture atomique.
        fd, tmp_path = tempfile.mkstemp(dir=DATA_DIR, suffix=".tmp")
        try:
            with os.fdopen(fd, "wb") as fobj:
                fobj.write(content)
            os.chmod(tmp_path, 0o600)
            os.replace(tmp_path, dest)
        except Exception:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
            raise

    # Permissions du répertoire (maintenues au démarrage, vérifiées ici).
    try:
        DATA_DIR.chmod(0o750)
    except OSError:
        pass

    return dest


# ── Handler HTTP ──────────────────────────────────────────────────────────────

_dedup = DedupIndex(DEDUP_INDEX_PATH)


class CollecteurHandler(http.server.BaseHTTPRequestHandler):
    """Handler HTTPS mTLS pour le collecteur d'observations (T-04-F)."""

    def log_message(self, fmt, *args):  # noqa: D102
        log.info(fmt, *args)

    def _send_json(self, code: int, body: dict[str, Any]) -> None:
        encoded = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def _client_cn(self) -> str | None:
        """Retourne le Common Name du certificat client, ou None si absent."""
        cert = self.connection.getpeercert()
        if not cert:
            return None
        for field in cert.get("subject", []):
            for k, v in field:
                if k == "commonName":
                    return v
        return None

    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/health":
            cn = self._client_cn()
            self._send_json(200, {
                "status": "healthy",
                "adapter": "collecteur",
                "mtls": True,
                "client_cn": cn,
                "data_dir": str(DATA_DIR),
                "quota_mb": MAX_VOLUME_MB,
                "used_mb": round(_volume_bytes(DATA_DIR) / 1024 / 1024, 2),
            })
        else:
            self._send_json(404, {"error": "Not Found"})

    def do_POST(self) -> None:  # noqa: N802
        if self.path != "/observations":
            self._send_json(404, {"error": "Not Found"})
            return

        # Vérification certificat client (mTLS — normalement déjà rejeté par ssl.CERT_REQUIRED,
        # mais on double-vérifie pour journaliser proprement).
        cn = self._client_cn()
        if cn is None:
            log.warning("POST /observations refusé : pas de certificat client.")
            self._send_json(403, {"error": "Client certificate required (mTLS)."})
            return

        # Lecture du corps (taille limitée).
        try:
            length = int(self.headers.get("Content-Length", 0))
        except ValueError:
            self._send_json(400, {"error": "Content-Length invalide."})
            return

        if length > MAX_BODY_BYTES:
            self._send_json(413, {"error": f"Corps trop volumineux (max {MAX_BODY_BYTES} octets)."})
            return

        raw = self.rfile.read(length)

        # Parsing JSON.
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            log.warning("Corps JSON invalide depuis %s : %s", cn, exc)
            self._send_json(400, {"error": f"JSON invalide : {exc}"})
            return

        # Validation schéma.
        err = _validate(payload)
        if err:
            log.warning("Validation échouée (source=%s, cn=%s) : %s", payload.get("source"), cn, err)
            self._send_json(422, {"error": err})
            return

        obs_id = payload["observation_id"]

        # Dédoublonnage.
        if _dedup.seen(obs_id):
            log.info("Doublon ignoré : observation_id=%s, cn=%s", obs_id, cn)
            self._send_json(409, {
                "error": "Doublon",
                "observation_id": obs_id,
                "note": "observation_id déjà présent, ignoré.",
            })
            return

        # Écriture atomique.
        received_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        try:
            dest = _write_observation(payload)
        except OSError as exc:
            log.error("Échec écriture observation %s : %s", obs_id, exc)
            self._send_json(500, {"error": "Erreur d'écriture interne."})
            return

        # Marquer comme vu (après écriture réussie).
        _dedup.mark(obs_id, received_at)

        log.info(
            "Observation acceptée : id=%s source=%s cn=%s fichier=%s",
            obs_id, payload.get("source"), cn, dest.name,
        )
        self._send_json(201, {
            "status": "accepted",
            "observation_id": obs_id,
            "file": dest.name,
        })


# ── Serveur HTTPS mTLS ────────────────────────────────────────────────────────

class ThreadedHTTPServer(http.server.ThreadingHTTPServer):
    """Serveur HTTP multi-thread avec mTLS."""


def _build_ssl_context() -> ssl.SSLContext:
    """Construit le contexte SSL mTLS (serveur)."""
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(TLS_CERT, TLS_KEY)
    ctx.load_verify_locations(CA_CERT)
    ctx.verify_mode = ssl.CERT_REQUIRED
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    return ctx


def main() -> None:
    # Initialisation du répertoire de données.
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    try:
        DATA_DIR.chmod(0o750)
    except OSError as exc:
        log.warning("chmod 0o750 sur %s échoué : %s", DATA_DIR, exc)

    # Vérification des certs TLS.
    for path, label in [(TLS_CERT, "cert serveur"), (TLS_KEY, "clé serveur"), (CA_CERT, "CA")]:
        if not pathlib.Path(path).exists():
            log.error("%s introuvable : %s. Collecteur ne démarrera pas.", label, path)
            raise SystemExit(1)

    ctx = _build_ssl_context()

    server = ThreadedHTTPServer(("0.0.0.0", PORT), CollecteurHandler)
    server.socket = ctx.wrap_socket(server.socket, server_side=True)

    log.info(
        "Collecteur démarré sur :%d (mTLS, quota %.0f Mo, data=%s).",
        PORT, MAX_VOLUME_MB, DATA_DIR,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        log.info("Collecteur arrêté.")


if __name__ == "__main__":
    main()
