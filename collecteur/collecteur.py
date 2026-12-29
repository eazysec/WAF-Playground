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
    - Répertoire 0o750, enveloppes 0o640, index privé 0o600 (D-45)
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
from stat import S_IMODE, S_ISREG
import struct
import tempfile
import threading
import time
from collections.abc import Callable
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
SOURCE_CLIENTS = {"waf": "waf-client", "target": "target-client"}
ALLOWED_SOURCES = frozenset(SOURCE_CLIENTS)
_WAF_EVENT_ID = re.compile(r"[a-zA-Z0-9_-]{1,128}")
_WAF_EVENT_TYPES = {"rule_match", "request", "response", "observed", "decision", "request_blocked"}
_WAF_MODES = ("detection", "prevention")
_ENVELOPE_NAME = re.compile(r"[0-9T]{14,19}_[a-zA-Z0-9_-]{1,64}\.json")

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

def _sync_directory(path: pathlib.Path) -> None:
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


class DedupIndex:
    """Index persisté des identifiants acceptés ou réservés."""

    def __init__(self, path: pathlib.Path) -> None:
        self._path = path
        self._lock = threading.Lock()
        self._index = {}
        self.available = True
        self._load()

    def _load(self) -> None:
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or not all(
                isinstance(record, str) or (
                    isinstance(record, dict)
                    and isinstance(record.get("digest"), str)
                    and isinstance(record.get("filename"), str)
                )
                for record in data.values()
            ):
                raise ValueError("Format d’index inconnu")
            self._index = data
        except FileNotFoundError:
            pass
        except (ValueError, OSError, RecursionError):
            self.available = False
            log.error("Index dédoublonnage illisible, admissions suspendues.")

    def _save(self) -> None:
        descriptor, name = tempfile.mkstemp(prefix=f"{self._path.name}.", suffix=".tmp",
                                            dir=self._path.parent)
        tmp = pathlib.Path(name)
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
                json.dump(self._index, stream, ensure_ascii=False)
                stream.flush()
                os.fsync(stream.fileno())
            tmp.replace(self._path)
            _sync_directory(self._path.parent)
        finally:
            tmp.unlink(missing_ok=True)

    def seen(self, observation_id: str) -> bool:
        with self._lock:
            return observation_id in self._index

    def pending(self, observation_id: str) -> dict | None:
        with self._lock:
            record = self._index.get(observation_id)
            return record if isinstance(record, dict) else None

    def pending_files(self) -> frozenset[str]:
        with self._lock:
            return frozenset(record["filename"] for record in self._index.values()
                             if isinstance(record, dict))

    def reserve(self, observation_id: str, digest: str, filename: str) -> None:
        self._update(observation_id, {"digest": digest, "filename": filename})

    def mark(self, observation_id: str, received_at: str) -> None:
        self._update(observation_id, received_at)

    def _update(self, observation_id: str, record) -> None:
        with self._lock:
            previous = self._index.get(observation_id)
            self._index[observation_id] = record
            try:
                self._save()
            except OSError:
                if previous is None:
                    self._index.pop(observation_id)
                else:
                    self._index[observation_id] = previous
                raise


# ── Gestion du volume ─────────────────────────────────────────────────────────

def _volume_bytes(directory: pathlib.Path) -> int:
    """Taille des observations JSON, hors métadonnées cachées."""
    total = 0
    try:
        for f in directory.glob("[!.]*.json"):
            try:
                total += f.stat().st_size
            except OSError:
                pass
    except OSError:
        pass
    return total


def _rotate_oldest(directory: pathlib.Path, target_bytes: int,
                   reserved: frozenset[str] = frozenset()) -> int:
    """Supprime les fichiers .json les plus anciens jusqu'à atteindre target_bytes.

    Retourne le nombre de fichiers supprimés.
    """
    files = sorted(
        (path for path in directory.glob("[!.]*.json") if path.name not in reserved),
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
    if not isinstance(source, str) or source not in ALLOWED_SOURCES:
        return f"source invalide : {source!r}. Valeurs autorisées : {sorted(ALLOWED_SOURCES)}"

    if "waf_mode" in payload:
        correlation = payload.get("correlation_id")
        if (source != "waf" or payload["waf_mode"] not in _WAF_MODES
                or not isinstance(correlation, str) or not _WAF_EVENT_ID.fullmatch(correlation)):
            return "Le mode WAF requiert une observation WAF avec une corrélation valide."

    if source == "waf":
        event_id = payload["event_id"]
        if not isinstance(event_id, str) or not _WAF_EVENT_ID.fullmatch(event_id):
            return "event_id WAF invalide."
        event_type = payload["event_type"]
        if not isinstance(event_type, str) or event_type not in _WAF_EVENT_TYPES:
            return "event_type WAF inconnu."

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


def _write_observation(payload: dict[str, Any], *,
                       reserve: Callable[[], None] | None = None) -> pathlib.Path:
    """Écrit l'observation dans le volume de façon atomique.

    Algorithme : écriture dans un .tmp, puis rename (atomique POSIX).
    Permissions : enveloppe 0o640.

    Retourne le chemin du fichier créé.
    """
    dest = DATA_DIR / _observation_filename(payload)

    content = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")

    with _write_lock:
        # Quota : vérifier avant d'écrire.
        current = _volume_bytes(DATA_DIR)
        if current + len(content) > QUOTA_BYTES:
            # Rotation : libérer de l'espace jusqu'à ~80 % du quota.
            target = int(QUOTA_BYTES * 0.8)
            deleted = _rotate_oldest(DATA_DIR, target, _dedup.pending_files())
            log.warning(
                "Quota dépassé (%.1f Mo / %.1f Mo). Rotation : %d fichier(s) supprimé(s).",
                current / 1024 / 1024,
                QUOTA_BYTES / 1024 / 1024,
                deleted,
            )
            if _volume_bytes(DATA_DIR) + len(content) > QUOTA_BYTES:
                raise OSError("Quota collecteur insuffisant après rotation.")

        if reserve is not None:
            reserve()

        # Écriture atomique.
        fd, tmp_path = tempfile.mkstemp(dir=DATA_DIR, suffix=".tmp")
        try:
            with os.fdopen(fd, "wb") as fobj:
                fobj.write(content)
                fobj.flush()
                os.fchmod(fobj.fileno(), 0o640)
                os.fsync(fobj.fileno())
            os.replace(tmp_path, dest)
            _sync_directory(DATA_DIR)
        except Exception:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
            raise

    return dest


def _observation_filename(payload: dict) -> str:
    safe_ts = re.sub(r"[^0-9T]", "", payload["timestamp"])[:19]
    return f"{safe_ts}_{_observation_key(payload['observation_id'])}.json"


def _observation_key(identifier: str) -> str:
    return hashlib.sha256(identifier.encode("utf-8")).hexdigest()


def _receive_observation(payload: dict[str, Any]) -> tuple[int, dict]:
    """Serialize acceptance, replay checks and rotation for HTTP writers."""
    identifier = payload["observation_id"]
    with _ingest_lock:
        if not _dedup.available:
            return 503, {"error": "Index d’observations indisponible."}
        was_seen = _dedup.seen(identifier)
        pending = _dedup.pending(identifier)
        digest = _observation_key(_canonical_observation(payload))
        if pending and pending["digest"] != digest:
            return 409, {"error": "Identifiant déjà réservé pour une autre observation.",
                         "observation_id": identifier}
        candidates = list(DATA_DIR.glob(f"*_{_observation_key(identifier)}.json"))
        if was_seen and not candidates:
            # Files from previous versions used a sanitized identifier in the filename.
            legacy_id = re.sub(r"[^a-zA-Z0-9_-]", "", identifier)[:64]
            candidates = list(DATA_DIR.glob(f"*_{legacy_id}.json"))
        for candidate in candidates:
            if not candidate.is_file() or candidate.is_symlink():
                continue
            try:
                with candidate.open("rb") as stream:
                    existing = json.loads(stream.read(MAX_BODY_BYTES + 1))
            except (OSError, ValueError, RecursionError):
                continue
            if (isinstance(existing, dict) and existing.get("observation_id") == identifier
                    and _canonical_observation(existing) == _canonical_observation(payload)):
                if pending or not was_seen:
                    _dedup.mark(identifier, time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
                return 200, {"status": "replayed", "observation_id": identifier}
        if (was_seen and pending is None) or candidates:
            return 409, {"error": "Identifiant déjà utilisé ou observation indisponible.",
                         "observation_id": identifier}
        def reserve():
            _dedup.reserve(identifier, digest, _observation_filename(payload))

        destination = _write_observation(payload, reserve=reserve if pending is None else None)
        _dedup.mark(identifier, time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
        return 201, {"status": "accepted", "observation_id": identifier,
                     "file": destination.name}


def _canonical_observation(payload: dict) -> str:
    return json.dumps(payload, sort_keys=True, ensure_ascii=True, separators=(",", ":"))


# ── Handler HTTP ──────────────────────────────────────────────────────────────

_dedup = DedupIndex(DEDUP_INDEX_PATH)
_ingest_lock = threading.Lock()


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

        if length <= 0:
            self._send_json(400, {"error": "Content-Length invalide."})
            return
        if length > MAX_BODY_BYTES:
            self._send_json(413, {"error": f"Corps trop volumineux (max {MAX_BODY_BYTES} octets)."})
            return

        raw = self.rfile.read(length)

        # Parsing JSON.
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (ValueError, RecursionError):
            log.warning("Corps JSON invalide depuis %s", cn)
            self._send_json(400, {"error": "JSON invalide."})
            return

        # Validation schéma.
        err = _validate(payload)
        if err:
            log.warning("Validation d’une observation échouée (cn=%s)", cn)
            self._send_json(422, {"error": err})
            return

        if SOURCE_CLIENTS[payload["source"]] != cn:
            self._send_json(403, {"error": "Source non autorisée pour ce certificat client."})
            return

        try:
            status, response = _receive_observation(payload)
        except OSError as exc:
            log.error("Échec écriture observation (%s)", type(exc).__name__)
            self._send_json(500, {"error": "Erreur d'écriture interne."})
            return
        if status == 201 and "waf_mode" in payload:
            log.info("Observation WAF admise waf_mode=%s event_id=%s correlation_id=%s",
                     payload["waf_mode"], payload["event_id"], payload["correlation_id"])
        self._send_json(status, response)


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


def _prepare_volume() -> None:
    """Apply D-45 to known collector data before opening the ingestion port."""
    DATA_DIR.mkdir(parents=True, mode=0o700, exist_ok=True)
    identity = (os.geteuid(), os.getegid())
    directory = DATA_DIR.lstat()
    if DATA_DIR.is_symlink() or (directory.st_uid, directory.st_gid) != identity:
        raise PermissionError("Propriétaire ou groupe du volume collecteur inattendu")
    private = {DEDUP_INDEX_PATH.name, DEDUP_INDEX_PATH.with_suffix(".tmp").name}
    for path in DATA_DIR.iterdir():
        if path.name in private:
            mode = 0o600
        elif _ENVELOPE_NAME.fullmatch(path.name):
            mode = 0o640
        else:
            if S_IMODE(path.lstat().st_mode) & 0o077:
                raise PermissionError("Entrée non gérée et accessible dans le volume collecteur")
            continue
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        try:
            info = os.fstat(descriptor)
            if (not S_ISREG(info.st_mode) or info.st_nlink != 1
                    or (info.st_uid, info.st_gid) != identity):
                raise PermissionError("Entrée du volume collecteur non conforme")
            if S_IMODE(info.st_mode) != mode:
                os.fchmod(descriptor, mode)
                os.fsync(descriptor)
        finally:
            os.close(descriptor)
    DATA_DIR.chmod(0o750)


def main() -> None:
    try:
        _prepare_volume()
    except OSError as exc:
        log.error("Préparation du volume collecteur impossible (%s)", type(exc).__name__)
        raise SystemExit(1) from exc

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
