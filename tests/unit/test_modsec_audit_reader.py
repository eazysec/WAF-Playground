"""
tests/unit/test_modsec_audit_reader.py — TDD Fix A.

Couvre la correction de modsec_audit_reader.py :
  event_type = "decision" if blocked else ("rule_match" if messages else "request")

et la chaîne complète jusqu'à normalize_envelope() (detection_status).
"""
from __future__ import annotations

import pytest

from waf_sdk.modsec_audit_reader import _modsec_json_to_envelope
from waf_sdk.collector_events import normalize_envelope


# ── Helpers ────────────────────────────────────────────────────────────────────

def _tx(
    *,
    http_code: int = 200,
    messages: list | None = None,
    unique_id: str = "EVT001",
    time_stamp: str = "Thu Jan  2 10:00:00 2027",
    correlation_id: str = "corr-001",
) -> dict:
    tx_data: dict = {
        "unique_id": unique_id,
        "time_stamp": time_stamp,
        "request": {"headers": {"x-correlation-id": correlation_id}},
        "response": {"http_code": http_code},
    }
    if messages is not None:
        tx_data["messages"] = messages
    return {"transaction": tx_data}


def _rule_message(rule_id: int = 942100) -> dict:
    return {"details": {"ruleId": str(rule_id), "message": "SQL Injection"}}


def _envelope(*, http_code: int = 200, messages: list | None = None) -> dict:
    data = _tx(http_code=http_code, messages=messages)
    return _modsec_json_to_envelope(data)


def _score_key() -> str:
    return "score"


# ── 1. event_type depuis modsec_json_to_envelope ────────────────────────────

class TestEventTypeDerivation:
    """Fix A : event_type correct selon blocked + messages."""

    def test_non_blocked_with_messages_produces_rule_match(self):
        """Non bloqué + messages non vide → event_type="rule_match" (Fix A)."""
        env = _envelope(http_code=200, messages=[_rule_message()])
        assert env is not None
        assert env["event_type"] == "rule_match"

    def test_non_blocked_empty_messages_produces_request(self):
        """Non bloqué + messages vide [] → event_type="request"."""
        env = _envelope(http_code=200, messages=[])
        assert env is not None
        assert env["event_type"] == "request"

    def test_non_blocked_absent_messages_produces_request(self):
        """Non bloqué + messages absent → event_type="request" (absence ≠ inspection)."""
        env = _envelope(http_code=200, messages=None)
        assert env is not None
        assert env["event_type"] == "request"

    def test_blocked_403_produces_decision(self):
        """Bloqué HTTP 403 → event_type="decision"."""
        env = _envelope(http_code=403, messages=[_rule_message()])
        assert env is not None
        assert env["event_type"] == "decision"

    def test_blocked_406_produces_decision(self):
        """Bloqué HTTP 406 → event_type="decision"."""
        env = _envelope(http_code=406)
        assert env is not None
        assert env["event_type"] == "decision"

    def test_waf_mode_unknown_for_non_blocked(self):
        """Non bloqué → waf_mode="unknown" conservé (AoE : on ne peut pas inférer le mode)."""
        env = _envelope(http_code=200, messages=[_rule_message()])
        assert env is not None
        assert env["waf_mode"] == "unknown"

    def test_waf_mode_prevention_for_blocked(self):
        """Bloqué → waf_mode="prevention"."""
        env = _envelope(http_code=403)
        assert env is not None
        assert env["waf_mode"] == "prevention"


# ── 2. Causalité : avant fix A, le bug est reproductible ────────────────────

class TestCausality:
    """Test négatif : illustre le bug avant la correction.

    Ce test documente l'état ATTENDU après fix. Il servira de preuve causale
    dans la qualification VM.
    """

    def test_non_blocked_with_messages_detection_status_detected(self):
        """Non bloqué + règles matchées → detection_status="detected" après Fix A.

        Avant Fix A : event_type="request" → normalize_envelope donne detection_status="unknown"
        Après Fix A : event_type="rule_match" → normalize_envelope donne detection_status="detected"
        """
        env = _envelope(http_code=200, messages=[_rule_message()])
        assert env is not None, "L'enveloppe doit être produite"
        # normalize_envelope attend source="waf" — l'enveloppe en a un (modsec_audit_reader.py:103)
        event = normalize_envelope(env, source="audit", score_key=_score_key())
        assert event.normalized["detection_status"] == "detected", (
            "Fix A : event_type=rule_match → detection_status=detected attendu"
        )

    def test_non_blocked_empty_messages_detection_status_not_detected(self):
        """Non bloqué + messages=[] (clé présente, liste vide) → detection_status="not_detected".

        Fix C : clé messages présente ET vide = WAF inspecté sans match = not_detected.
        Établi par qualification VM §5.1 : avec SecAuditEngine=On, ModSec logue toutes les
        transactions et la clé messages est toujours présente. messages=[] = preuve suffisante.
        """
        env = _envelope(http_code=200, messages=[])
        assert env is not None
        assert env.get("detection_status") == "not_detected", (
            "Fix C : messages=[] → envelope doit poser detection_status=not_detected"
        )
        event = normalize_envelope(env, source="audit", score_key=_score_key())
        assert event.normalized["detection_status"] == "not_detected", (
            "Fix C : normalize_envelope doit transmettre not_detected depuis l'enveloppe request"
        )

    def test_non_blocked_absent_messages_detection_status_unknown(self):
        """Non bloqué + messages absent (clé absente) → detection_status="unknown".

        Fix C : absence de la clé messages = absence de preuve = unknown conservé.
        Distinction avec messages=[] : clé absente ≠ clé présente vide.
        """
        env = _envelope(http_code=200, messages=None)
        assert env is not None
        assert env.get("detection_status") is None, (
            "Fix C : messages absent → pas de detection_status dans l'enveloppe"
        )
        event = normalize_envelope(env, source="audit", score_key=_score_key())
        assert event.normalized["detection_status"] == "unknown"


# ── 3. Comportement bloqué inchangé ─────────────────────────────────────────

class TestBlockedBehaviorUnchanged:
    """Non-régression : le comportement pour les requêtes bloquées ne change pas."""

    def test_blocked_detection_status_detected(self):
        """Bloqué → detection_status="detected" (inchangé)."""
        env = _envelope(http_code=403)
        assert env is not None
        # Pour les décisions bloquées, detection_status est posé directement dans l'enveloppe
        assert env.get("detection_status") == "detected"
        assert env.get("action") == "blocked"

    def test_blocked_normalize_detection_status_detected(self):
        """Bloqué → normalize_envelope → detection_status="detected"."""
        env = _envelope(http_code=403)
        assert env is not None
        event = normalize_envelope(env, source="audit", score_key=_score_key())
        assert event.normalized["detection_status"] == "detected"
