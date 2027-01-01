"""Read collector envelopes from its local volume and minimize native telemetry."""

from datetime import datetime, timezone
from errno import ELOOP
import json
import os
from pathlib import Path
import re
from stat import S_ISREG

from waf_sdk.errors import InvalidEventError, RotationDetectedError
from waf_sdk.types import Event

_FILENAME = re.compile(r"[0-9T]{14,19}_[a-zA-Z0-9_-]{1,64}\.json")
_IDENTIFIER = re.compile(r"[a-zA-Z0-9_-]{1,128}")
_EVENT_TYPES = {"rule_match", "request", "response", "observed", "decision", "request_blocked"}
_WAF_MODES = ("detection", "prevention")
MAX_EVENT_SIZE = 512 * 1024


def read_events(directory: Path, cursor: str | None, max_event_size: int):
    files = []
    for path in directory.iterdir():
        if not _FILENAME.fullmatch(path.name) or path.is_symlink() or not path.is_file():
            continue
        try:
            stat = path.stat()
        except FileNotFoundError:
            continue
        files.append(((stat.st_ctime_ns, path.name, stat.st_ino), path))
    files.sort()
    if cursor is not None:
        try:
            change_time, name, inode = json.loads(cursor)
        except (ValueError, TypeError):
            raise RotationDetectedError("Curseur collecteur invalide") from None
        anchor = (change_time, name, inode)
        positions = [position for position, _ in files]
        if anchor not in positions:
            raise RotationDetectedError("Position du collecteur disparue")
        files = files[positions.index(anchor) + 1:]

    for position, path in files:
        try:
            descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            with os.fdopen(descriptor, "rb") as stream:
                stat = os.fstat(stream.fileno())
                if not S_ISREG(stat.st_mode) or (stat.st_ctime_ns, path.name, stat.st_ino) != position:
                    raise RotationDetectedError("Fichier du collecteur remplacé")
                body = stream.read(max_event_size + 1)
        except FileNotFoundError:
            raise RotationDetectedError("Fichier du collecteur disparu") from None
        except OSError as error:
            if error.errno == ELOOP:
                raise RotationDetectedError("Fichier du collecteur remplacé") from None
            raise
        position = json.dumps(position)
        if len(body) > max_event_size:
            yield {"cursor": position, "drop_reason": "size_exceeded"}
            continue
        try:
            payload = json.loads(body)
        except (ValueError, RecursionError):
            payload = None
        yield {"cursor": position, "event": payload}


def normalize_envelope(envelope: dict, source: str, score_key: str) -> Event:
    if not isinstance(envelope, dict) or envelope.get("source") != "waf":
        raise InvalidEventError("Enveloppe WAF invalide")
    event_id = envelope.get("event_id")
    event_type = envelope.get("event_type")
    if not isinstance(event_id, str) or not _IDENTIFIER.fullmatch(event_id):
        raise InvalidEventError("Identifiant d’événement invalide")
    if not isinstance(event_type, str) or event_type not in _EVENT_TYPES:
        raise InvalidEventError("Type d’événement invalide")
    native = envelope.get("native_data")
    if not isinstance(native, dict):
        raise InvalidEventError("Données natives invalides")

    # Preserve only known numeric signals. Free text can contain secrets under any key.
    safe_native = {
        key: value if type(value) is int and 0 <= value <= 999999999 else "[REDACTED]"
        for key in (score_key, "rule") if (value := native.get(key)) is not None
    }
    if native.keys() - safe_native.keys():
        safe_native["omitted"] = "[REDACTED]"
    rule = safe_native.get("rule")
    if type(rule) is not int:
        if "rule" in native:
            rule = "invalid"
        else:
            rule = "not_applicable" if event_type in ("request", "response") else "absent"
    correlation = _optional_identifier(envelope.get("correlation_id"))
    observation = envelope.get("observation_id")
    mode = envelope.get("waf_mode")
    try:
        observed_at = datetime.fromisoformat(envelope["timestamp"])
        timestamp = (observed_at.astimezone(timezone.utc).isoformat()
                     if observed_at.utcoffset() is not None else "invalid")
    except KeyError:
        timestamp = "absent"
    except (ValueError, TypeError, OverflowError):
        timestamp = "invalid"
    _env_det = envelope.get("detection_status") if event_type in ("decision", "request") else None
    _env_act = envelope.get("action") if event_type == "decision" else None
    detection_status = (
        "detected" if event_type == "rule_match"
        else _env_det if _env_det in ("detected", "not_detected")
        else "unknown"
    )
    action = _env_act if _env_act in ("allowed", "blocked", "detected_only") else None
    return Event(
        event_id=event_id,
        correlation_id=correlation,
        observation_id=_optional_identifier(observation),
        source=source,
        event_type=event_type,
        native_data=safe_native,
        normalized={
            "detection_status": detection_status,
            "rule": rule,
            "waf_mode": mode if correlation and mode in _WAF_MODES else "unknown",
            "masked_at": datetime.now(timezone.utc).isoformat(),
            "impact_simulated": False,
            "action": action,
        },
        timestamp=timestamp,
    )


def _optional_identifier(value) -> str:
    return value if isinstance(value, str) and _IDENTIFIER.fullmatch(value) else ""
