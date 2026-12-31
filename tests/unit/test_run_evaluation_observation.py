"""
tests/unit/test_run_evaluation_observation.py — TDD ANO-03.

Vérifie que _observation() produit perf_action="allowed" pour execution_path="C"
(baseline sans WAF), ce qui permet aux latences d'être classifiées dans le bucket
"passed" de _performance() et rend le calcul d'overhead A vs C fonctionnel.
"""
from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from backend.services.run_evaluation import _observation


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


# ── execution_path=C (baseline sans WAF) ──────────────────────────────────────

class TestObservationPathC:
    def test_perf_action_is_allowed_for_path_c(self):
        """Path C (baseline sans WAF) → perf_action='allowed' pour classer la latence."""
        result = _make_result(waf_decision_observed=None, observation_provenance=None)
        obs = _observation(result, execution_path="C")
        assert obs.perf_action == "allowed", (
            "execution_path=C doit produire perf_action='allowed' "
            "pour que les latences baseline soient classifiées dans le bucket 'passed'"
        )

    def test_detection_status_not_applicable_for_path_c(self):
        """Path C → detection_status='not_applicable' (pas de WAF)."""
        result = _make_result()
        obs = _observation(result, execution_path="C")
        assert obs.detection_status == "not_applicable"

    def test_action_unknown_for_path_c(self):
        """Path C → action='unknown' (pas de décision WAF)."""
        result = _make_result()
        obs = _observation(result, execution_path="C")
        assert obs.action == "unknown"

    def test_latency_recorded_for_path_c(self):
        """Path C avec latency_ms → la latence doit être lisible (non None)."""
        result = _make_result(
            target_behavior_observed='{"http_status": 200, "latency_ms": 15.3}',
        )
        obs = _observation(result, execution_path="C")
        assert obs.latency_ms == pytest.approx(15.3)
        assert obs.perf_action == "allowed"


# ── execution_path=B (passthrough WAF) — comportement inchangé ────────────────

class TestObservationPathB:
    def test_perf_action_empty_for_path_b(self):
        """Path B → perf_action='' (comportement actuel conservé)."""
        result = _make_result()
        obs = _observation(result, execution_path="B")
        assert obs.perf_action == ""

    def test_detection_status_not_applicable_for_path_b(self):
        """Path B → detection_status='not_applicable'."""
        result = _make_result()
        obs = _observation(result, execution_path="B")
        assert obs.detection_status == "not_applicable"


# ── execution_path=A (avec WAF) — comportement inchangé ───────────────────────

class TestObservationPathA:
    def test_perf_action_from_decision_for_path_a(self):
        """Path A avec decision='allowed' → perf_action='allowed'."""
        result = _make_result(waf_decision_observed="allowed", observation_provenance="waf-native")
        obs = _observation(result, execution_path="A")
        assert obs.perf_action == "allowed"

    def test_perf_action_blocked_for_path_a(self):
        """Path A avec decision='blocked' → perf_action='blocked'."""
        result = _make_result(waf_decision_observed="blocked", observation_provenance="waf-native")
        obs = _observation(result, execution_path="A")
        assert obs.perf_action == "blocked"

    def test_perf_action_empty_when_no_decision(self):
        """Path A sans décision WAF → perf_action=''."""
        result = _make_result(waf_decision_observed=None)
        obs = _observation(result, execution_path="A")
        assert obs.perf_action == ""


# ── Pas d'execution_path (shots Playground) — comportement inchangé ───────────

class TestObservationNoPath:
    def test_no_execution_path_uses_decision(self):
        """Sans execution_path, perf_action suit waf_decision_observed."""
        result = _make_result(waf_decision_observed="blocked")
        obs = _observation(result, execution_path=None)
        assert obs.perf_action == "blocked"
