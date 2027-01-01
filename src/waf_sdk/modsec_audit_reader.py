"""Lecteur du journal d'audit ModSecurity (format JSON, SecAuditLogFormat JSON).

ModSecurity écrit ses entrées d'audit sur une seule ligne JSON par transaction,
entremêlées avec les lignes access_log et error_log de nginx dans stdout.
Quand SecAuditLog pointe vers un fichier (via modsec-override-audit.conf),
seules les lignes JSON ModSecurity y sont écrites.

Format attendu (une transaction par ligne) :
    {"transaction": {"unique_id": "...", "time_stamp": "...",
                     "request": {"headers": {"x-correlation-id": "..."}, ...},
                     "response": {"http_code": 403, ...},
                     "messages": [{"details": {"ruleId": "942100", ...}}, ...]}}

Curseur : offset octet dans le fichier (entier en string). Permet de reprendre
la lecture là où elle s'est arrêtée sans relire tout le fichier.

Le lecteur yield des enveloppes compatibles avec normalize_envelope() :
    {"cursor": "<offset>", "event": <envelope>}
    {"cursor": "<offset>", "drop_reason": "size_exceeded"|"read_error"}
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

_CORR_HEADER = "x-correlation-id"
_IDENTIFIER = re.compile(r"[a-zA-Z0-9_-]{1,128}")
_SANITIZE = re.compile(r"[^a-zA-Z0-9_-]")
_MODSEC_TS_FMTS = ("%a %b %d %H:%M:%S %Y", "%a %b  %d %H:%M:%S %Y")


def _parse_timestamp(ts: str) -> str:
    for fmt in _MODSEC_TS_FMTS:
        try:
            dt = datetime.strptime(ts, fmt).replace(tzinfo=timezone.utc)
            return dt.isoformat()
        except (ValueError, TypeError):
            continue
    return "invalid"


def _sanitize_id(raw: str) -> str:
    """Remplace les caractères non-identifiant par '_', tronque à 128."""
    return _SANITIZE.sub("_", str(raw))[:128]


def _modsec_json_to_envelope(data: object) -> dict | None:
    """Convertit un dict transaction ModSecurity en enveloppe collecteur."""
    if not isinstance(data, dict):
        return None
    tx = data.get("transaction")
    if not isinstance(tx, dict):
        return None

    unique_id = tx.get("unique_id", "")
    event_id = _sanitize_id(str(unique_id))
    if not event_id or not _IDENTIFIER.fullmatch(event_id):
        return None

    request = tx.get("request") or {}
    headers = request.get("headers") if isinstance(request, dict) else {}
    correlation_id = ""
    if isinstance(headers, dict):
        for k, v in headers.items():
            if isinstance(k, str) and k.lower() == _CORR_HEADER and isinstance(v, str):
                correlation_id = v[:128]
                break

    response = tx.get("response") or {}
    http_code = response.get("http_code", 0) if isinstance(response, dict) else 0
    blocked = http_code in (403, 406)

    messages_raw = tx.get("messages")
    messages = messages_raw if isinstance(messages_raw, list) else []
    event_type = "decision" if blocked else ("rule_match" if messages else "request")
    waf_mode = "prevention" if blocked else "unknown"
    rule_id: int | None = None
    if isinstance(messages, list):
        for msg in messages:
            if not isinstance(msg, dict):
                continue
            details = msg.get("details") or {}
            if not isinstance(details, dict):
                continue
            rid = details.get("ruleId")
            try:
                rid_int = int(str(rid))
                if 1 <= rid_int <= 999999:
                    rule_id = rid_int
                    break
            except (ValueError, TypeError):
                pass

    native_data: dict = {}
    if rule_id is not None:
        native_data["rule"] = rule_id

    timestamp = _parse_timestamp(str(tx.get("time_stamp", "")))

    envelope: dict = {
        "source": "waf",
        "event_id": event_id,
        "event_type": event_type,
        "correlation_id": correlation_id,
        "native_data": native_data,
        "timestamp": timestamp,
        "waf_mode": waf_mode,
    }
    if blocked:
        envelope["detection_status"] = "detected"
        envelope["action"] = "blocked"
    elif isinstance(messages_raw, list) and not messages_raw:
        # Fix C: messages key présent et vide = WAF inspecté sans match = not_detected.
        # messages_raw absent (None) → unknown conservé (absence de preuve ≠ preuve d'absence).
        envelope["detection_status"] = "not_detected"
    return envelope


def read_modsec_audit_log(path: Path, cursor: str | None, max_event_size: int):
    """Lit le journal JSON ModSecurity depuis un offset curseur.

    Yield des records compatibles poll_collector :
        {"cursor": str, "event": dict}  — enveloppe valide
        {"cursor": str, "drop_reason": str}  — ligne invalide ou trop grande

    Les lignes non-JSON (access_log, error_log) sont silencieusement ignorées
    sans avancer le curseur — elles ne doivent pas apparaître dans ce fichier
    si SecAuditLog pointe vers un fichier dédié (non /dev/stdout).
    """
    try:
        offset = int(cursor) if cursor else 0
    except (ValueError, TypeError):
        offset = 0

    try:
        f = open(path, "rb")
    except OSError:
        return

    with f:
        f.seek(max(0, offset))
        while True:
            line_start = f.tell()
            line = f.readline()
            if not line:
                break
            stripped = line.strip()
            if not stripped:
                continue
            new_pos = str(f.tell())

            if not stripped.startswith(b'{"transaction"'):
                # Ligne non-ModSecurity (access_log, error_log) — ignorer silencieusement.
                continue

            if len(stripped) > max_event_size:
                yield {"cursor": new_pos, "drop_reason": "size_exceeded"}
                continue

            try:
                data = json.loads(stripped)
            except (ValueError, RecursionError):
                yield {"cursor": new_pos, "drop_reason": "read_error"}
                continue

            envelope = _modsec_json_to_envelope(data)
            if envelope is None:
                yield {"cursor": new_pos, "drop_reason": "read_error"}
                continue

            yield {"cursor": new_pos, "event": envelope}
