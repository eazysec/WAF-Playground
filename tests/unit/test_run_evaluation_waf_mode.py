"""
tests/unit/test_run_evaluation_waf_mode.py — TDD Fix B + D1.

Couvre les corrections de run_evaluation.py :
  Fix B : waf_mode initialisé depuis config_data.rule_engine
  Fix D1 : exclusion des observations en conflit waf_mode événement vs config
"""
from __future__ import annotations

from dataclasses import replace
from unittest.mock import MagicMock

import pytest

from backend.services.run_evaluation import _observation
from core.services.metrics_engine import (
    Observation,
    verdict,
)


# ── Helpers ────────────────────────────────────────────────────────────────────

def _make_result(
    *,
    scenario_id: str = "WAF-SQLI-001",
    scenario_classification: str = "malicious",
    waf_decision_observed: str | None = None,
    target_behavior_observed: str | None = None,
    observation_provenance: str | None = None,
) -> MagicMock:
    r = MagicMock()
    r.scenario_id = scenario_id
    r.scenario_classification = scenario_classification
    r.waf_decision_observed = waf_decision_observed
    r.target_behavior_observed = target_behavior_observed
    r.observation_provenance = observation_provenance
    return r


def _obs_base(**kwargs) -> Observation:
    defaults = dict(
        scenario_id="WAF-SQLI-001",
        classification="malicious",
        detection_status="detected",
        action="blocked",
        waf_mode="prevention",
        provenance="OBSERVED",
    )
    defaults.update(kwargs)
    return Observation(**defaults)


# ── Fix B : waf_mode depuis config_data ────────────────────────────────────────

class TestObservationWafModeFromConfig:
    """_observation() doit accepter run_waf_mode et l'utiliser pour waf_mode initial."""

    def test_run_waf_mode_blocking_produces_prevention(self):
        """run_waf_mode="prevention" (rule_engine=blocking) → observation.waf_mode="prevention"."""
        result = _make_result(
            waf_decision_observed=None,
            observation_provenance=None,
        )
        obs = _observation(result, execution_path="A", run_waf_mode="prevention")
        assert obs.waf_mode == "prevention", (
            "Fix B : rule_engine=blocking → run_waf_mode=prevention doit être transmis"
        )

    def test_run_waf_mode_inspection_produces_detection(self):
        """run_waf_mode="detection" (rule_engine=inspection) → observation.waf_mode="detection"."""
        result = _make_result()
        obs = _observation(result, execution_path="A", run_waf_mode="detection")
        assert obs.waf_mode == "detection"

    def test_run_waf_mode_absent_produces_unknown(self):
        """Sans run_waf_mode → waf_mode="unknown" (non-régression)."""
        result = _make_result()
        obs = _observation(result, execution_path="A")
        assert obs.waf_mode == "unknown"

    def test_run_waf_mode_path_b_still_not_applicable(self):
        """Path B → waf_mode="not_applicable" quelle que soit run_waf_mode (priorité execution_path)."""
        result = _make_result()
        obs = _observation(result, execution_path="B", run_waf_mode="prevention")
        assert obs.waf_mode == "not_applicable"

    def test_run_waf_mode_path_c_still_not_applicable(self):
        """Path C → waf_mode="not_applicable" quelle que soit run_waf_mode."""
        result = _make_result()
        obs = _observation(result, execution_path="C", run_waf_mode="detection")
        assert obs.waf_mode == "not_applicable"

    def test_run_waf_mode_no_path_uses_value(self):
        """Sans execution_path, run_waf_mode est utilisé comme valeur initiale."""
        result = _make_result(
            waf_decision_observed="blocked",
            observation_provenance="waf-native",
        )
        obs = _observation(result, execution_path=None, run_waf_mode="prevention")
        assert obs.waf_mode == "prevention"


# ── Fix D1 : exclusion des verdicts en conflit waf_mode ───────────────────────

class TestWafModeConflictExclusion:
    """Quand waf_mode de l'événement contredit run_waf_mode et correlation_quality=direct,
    le verdict doit être exclu des matrices (detection_exclusion != None)."""

    def test_conflict_direct_quality_excluded_from_detection(self):
        """Conflit waf_mode direct → detection_exclusion non null → absent des matrices."""
        obs = _obs_base(
            detection_status="waf_mode_config_conflict",
            waf_mode="unknown",
            correlation_quality="direct",
        )
        v = verdict(obs)
        assert v["verdict_det"] is None
        assert v["detection_exclusion"] == "waf_mode_config_conflict"

    def test_conflict_direct_quality_excluded_from_prevention(self):
        """Conflit waf_mode direct → waf_mode=unknown → verdict_prev=None."""
        obs = _obs_base(
            detection_status="waf_mode_config_conflict",
            waf_mode="unknown",
            correlation_quality="direct",
        )
        v = verdict(obs)
        assert v["verdict_prev"] is None
        assert v["prevention_eligibility"] == "unknown"

    def test_no_conflict_eligible(self):
        """Pas de conflit waf_mode → verdicts calculés normalement."""
        obs = _obs_base(
            detection_status="detected",
            waf_mode="prevention",
            action="blocked",
            correlation_quality="direct",
        )
        v = verdict(obs)
        assert v["verdict_det"] == "TP"
        assert v["verdict_prev"] == "TP"


# ── action="unknown" ≠ autorisation ───────────────────────────────────────────

class TestActionUnknownDoesNotImplyAuthorization:
    """action="unknown" ne doit jamais produire un verdict de prévention."""

    def test_action_unknown_verdict_prev_null(self):
        """action="unknown" → verdict_prev=None même si waf_mode="prevention"."""
        obs = _obs_base(
            action="unknown",
            waf_mode="prevention",
        )
        v = verdict(obs)
        assert v["verdict_prev"] is None
        assert v["prevention_eligibility"] == "unknown"

    def test_action_unknown_does_not_affect_detection(self):
        """action="unknown" n'affecte pas le verdict de détection."""
        obs = _obs_base(
            action="unknown",
            detection_status="detected",
            waf_mode="prevention",
        )
        v = verdict(obs)
        assert v["verdict_det"] == "TP"

    def test_action_allowed_with_prevention_produces_fn(self):
        """action="allowed" + waf_mode="prevention" + malicious → FN prévention (attendu)."""
        obs = _obs_base(
            action="allowed",
            waf_mode="prevention",
            detection_status="detected",
        )
        v = verdict(obs)
        assert v["verdict_prev"] == "FN"

    def test_action_blocked_with_prevention_produces_tp(self):
        """action="blocked" + waf_mode="prevention" → TP prévention."""
        obs = _obs_base(
            action="blocked",
            waf_mode="prevention",
            detection_status="detected",
        )
        v = verdict(obs)
        assert v["verdict_prev"] == "TP"
