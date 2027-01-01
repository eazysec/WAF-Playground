"""
tests/unit/test_metrics_engine.py — TDD F75 Reporting.

Couvre les 3 corrections de metrics_engine.py :
  1. verdict() avec waf_mode="not_applicable"
  2. compare_conditions() avec study_variables
  3. compare_verdicts() — nouvelle fonction
"""
from __future__ import annotations

import pytest

from core.services.metrics_engine import (
    Observation,
    RequestSample,
    WafEvent,
    compare_conditions,
    compare_verdicts,
    correlate_requests,
    verdict,
)

# ── Helpers ────────────────────────────────────────────────────────────────────

def _obs(**kwargs) -> Observation:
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


# ── 1. verdict() — waf_mode not_applicable ─────────────────────────────────────

class TestVerdictNotApplicable:
    """waf_mode="not_applicable" doit produire prevention_eligibility="not_applicable"."""

    def test_not_applicable_waf_mode_prev_reason(self):
        """Positif : waf_mode=not_applicable → prevention_eligibility=not_applicable."""
        obs = _obs(waf_mode="not_applicable", action="unknown")
        v = verdict(obs)
        assert v["prevention_eligibility"] == "not_applicable"
        assert v["verdict_prev"] is None

    def test_not_applicable_waf_mode_det_eligible(self):
        """Positif : waf_mode=not_applicable ne bloque pas la détection."""
        obs = _obs(waf_mode="not_applicable", detection_status="detected")
        v = verdict(obs)
        # Detection is not blocked by not_applicable waf_mode
        assert v["verdict_det"] == "TP"

    def test_detection_waf_mode_still_not_applicable(self):
        """Non-régression : waf_mode=detection → prevention_eligibility=not_applicable (inchangé)."""
        obs = _obs(waf_mode="detection", action="detected_only")
        v = verdict(obs)
        assert v["prevention_eligibility"] == "not_applicable"

    def test_prevention_waf_mode_eligible(self):
        """Négatif : waf_mode=prevention → prevention_eligibility=eligible (inchangé)."""
        obs = _obs(waf_mode="prevention", action="blocked")
        v = verdict(obs)
        assert v["prevention_eligibility"] == "eligible"
        assert v["verdict_prev"] == "TP"

    def test_unknown_waf_mode_prev_reason_unknown(self):
        """Négatif : waf_mode=unknown → prevention_eligibility=unknown (inchangé)."""
        obs = _obs(waf_mode="unknown", action="blocked")
        v = verdict(obs)
        assert v["prevention_eligibility"] == "unknown"
        assert v["verdict_prev"] is None


# ── 2. compare_conditions() — study_variables ──────────────────────────────────

class TestCompareConditionsStudyVariables:
    """study_variables sépare les différences volontaires des facteurs limitants."""

    _BASE_REF = dict(
        snapshot="snap-v1", corpus="hash-abc", vm_profile="standard",
        runtime="1.0", tls=None, load=None, instrumentation=None,
        cache=None, repetitions=None,
    )
    _BASE_CAN = dict(
        snapshot="snap-v1", corpus="hash-abc", vm_profile="standard",
        runtime="1.0", tls=None, load=None, instrumentation=None,
        cache=None, repetitions=None,
    )

    def test_no_study_vars_backward_compat(self):
        """Appel sans study_variables → comportement identique à l'existant."""
        # tls est une clé contextuelle (non required) : diff → comparable_with_reservations
        ref = {**self._BASE_REF, "tls": "enabled"}
        can = {**self._BASE_CAN, "tls": "disabled"}
        result = compare_conditions(ref, can)
        assert result["comparability"] == "comparable_with_reservations"
        assert "tls" in result["comparability_factors"]

    def test_study_var_separates_into_own_key(self):
        """Une diff dans study_variables → study_variable_differences, pas comparability_factors."""
        ref = {**self._BASE_REF, "runtime": "1.0"}
        can = {**self._BASE_CAN, "runtime": "2.0"}
        result = compare_conditions(ref, can, study_variables=("runtime",))
        assert "runtime" not in result["comparability_factors"]
        assert "runtime" in result["study_variable_differences"]

    def test_study_var_does_not_degrade_comparability(self):
        """Si la seule diff est une study variable, comparability reste 'comparable'."""
        # Base entièrement renseigné pour éviter les manquants — seul tls diffère
        full_ref = dict(snapshot="snap-v1", corpus="hash-abc", vm_profile="standard",
                        runtime="1.0", tls="enabled", load="low",
                        instrumentation="off", cache="off", repetitions=1)
        full_can = {**full_ref, "tls": "disabled"}
        result = compare_conditions(full_ref, full_can, study_variables=("tls",))
        assert result["comparability"] == "comparable"

    def test_mixed_study_and_non_study_diffs(self):
        """Study var séparée, mais non-study var dégrade comparability."""
        ref = {**self._BASE_REF, "runtime": "1.0", "tls": "enabled"}
        can = {**self._BASE_CAN, "runtime": "2.0", "tls": "disabled"}
        result = compare_conditions(ref, can, study_variables=("runtime",))
        assert "runtime" not in result["comparability_factors"]
        assert "runtime" in result["study_variable_differences"]
        assert "tls" in result["comparability_factors"]

    def test_no_study_var_key_in_result_without_study_variables(self):
        """Sans study_variables, study_variable_differences est présent mais vide."""
        ref = {**self._BASE_REF}
        can = {**self._BASE_CAN}
        result = compare_conditions(ref, can)
        assert result.get("study_variable_differences") == []

    def test_required_key_diff_as_study_var_still_not_comparable(self):
        """Une diff sur une clé required ne peut pas être réhabilitée via study_variables."""
        ref = {**self._BASE_REF, "corpus": "hash-abc"}
        can = {**self._BASE_CAN, "corpus": "hash-xyz"}
        result = compare_conditions(ref, can, study_variables=("corpus",))
        # corpus est une required key → not_comparable even if study var
        assert result["comparability"] == "not_comparable"
        assert "corpus" in result["study_variable_differences"]


# ── 3. compare_verdicts() ──────────────────────────────────────────────────────

class TestCompareVerdicts:
    """compare_verdicts(verdicts_a, verdicts_b) → transitions + corrections."""

    def _v(self, scenario_id: str, det: str | None, prev: str | None) -> dict:
        return {
            "scenario_id": scenario_id,
            "verdict_det": det,
            "verdict_prev": prev,
            "detection_exclusion": None,
            "prevention_eligibility": "eligible" if prev else "not_applicable",
        }

    def test_empty_lists(self):
        """2 listes vides → résultat vide."""
        result = compare_verdicts([], [])
        assert result["transitions"] == []
        assert result["fp_corrected"] == []
        assert result["fp_introduced"] == []
        assert result["fn_corrected"] == []
        assert result["fn_introduced"] == []
        assert result["unmatched_a"] == []
        assert result["unmatched_b"] == []
        assert result["unknown_count"] == 0

    def test_fp_corrected(self):
        """FP → TN : détecté comme fp_corrected."""
        va = [self._v("WAF-SQLI-001", "FP", None)]
        vb = [self._v("WAF-SQLI-001", "TN", None)]
        result = compare_verdicts(va, vb)
        assert len(result["fp_corrected"]) == 1
        assert result["fp_corrected"][0]["scenario_id"] == "WAF-SQLI-001"
        assert result["fp_introduced"] == []

    def test_fp_introduced(self):
        """TN → FP : détecté comme fp_introduced."""
        va = [self._v("WAF-SQLI-001", "TN", None)]
        vb = [self._v("WAF-SQLI-001", "FP", None)]
        result = compare_verdicts(va, vb)
        assert len(result["fp_introduced"]) == 1
        assert result["fp_corrected"] == []

    def test_fn_corrected(self):
        """FN → TP : détecté comme fn_corrected."""
        va = [self._v("WAF-SQLI-001", "FN", None)]
        vb = [self._v("WAF-SQLI-001", "TP", None)]
        result = compare_verdicts(va, vb)
        assert len(result["fn_corrected"]) == 1

    def test_fn_introduced(self):
        """TP → FN : détecté comme fn_introduced."""
        va = [self._v("WAF-SQLI-001", "TP", None)]
        vb = [self._v("WAF-SQLI-001", "FN", None)]
        result = compare_verdicts(va, vb)
        assert len(result["fn_introduced"]) == 1

    def test_unmatched_in_a(self):
        """Scénario présent en A mais absent en B → unmatched_a."""
        va = [self._v("WAF-SQLI-001", "TP", None), self._v("WAF-XSS-001", "TN", None)]
        vb = [self._v("WAF-SQLI-001", "TP", None)]
        result = compare_verdicts(va, vb)
        assert len(result["unmatched_a"]) == 1
        assert result["unmatched_a"][0]["scenario_id"] == "WAF-XSS-001"

    def test_unmatched_in_b(self):
        """Scénario absent en A mais présent en B → unmatched_b."""
        va = [self._v("WAF-SQLI-001", "TP", None)]
        vb = [self._v("WAF-SQLI-001", "TP", None), self._v("WAF-XSS-001", "TN", None)]
        result = compare_verdicts(va, vb)
        assert len(result["unmatched_b"]) == 1

    def test_unknown_count(self):
        """Verdicts null dans les 2 runs → unknown_count incrémenté."""
        va = [self._v("WAF-SQLI-001", None, None)]
        vb = [self._v("WAF-SQLI-001", None, None)]
        result = compare_verdicts(va, vb)
        assert result["unknown_count"] == 1

    def test_transitions_structure(self):
        """Chaque transition contient les champs attendus."""
        va = [self._v("WAF-SQLI-001", "TP", "TP")]
        vb = [self._v("WAF-SQLI-001", "TP", "FP")]
        result = compare_verdicts(va, vb)
        assert len(result["transitions"]) == 1
        t = result["transitions"][0]
        assert t["scenario_id"] == "WAF-SQLI-001"
        assert "verdict_det_a" in t
        assert "verdict_det_b" in t
        assert "verdict_prev_a" in t
        assert "verdict_prev_b" in t

    def test_unchanged_verdict_not_in_fp_corrected(self):
        """Verdicts stables → aucune correction."""
        va = [self._v("WAF-SQLI-001", "TP", "TP")]
        vb = [self._v("WAF-SQLI-001", "TP", "TP")]
        result = compare_verdicts(va, vb)
        assert result["fp_corrected"] == []
        assert result["fp_introduced"] == []
        assert result["fn_corrected"] == []
        assert result["fn_introduced"] == []


# ── 4. perf_action — latence séparée des verdicts ─────────────────────────────

class TestPerfAction:
    """perf_action permet de classer la latence sans affecter les verdicts de sécurité."""

    def test_perf_action_allowed_populates_passed(self):
        """perf_action='allowed' sur action='unknown' → compté dans le groupe passed."""
        from core.services.metrics_engine import _performance
        obs = _obs(action="unknown", waf_mode="unknown", perf_action="allowed", latency_ms=10.0)
        result = _performance([obs])
        assert result["latency_p50_ms_passed"]["value"] == 10.0
        assert result["latency_p50_ms_blocked"]["value"] is None

    def test_perf_action_blocked_populates_blocked(self):
        """perf_action='blocked' sur action='unknown' → compté dans le groupe blocked."""
        from core.services.metrics_engine import _performance
        obs = _obs(action="unknown", waf_mode="unknown", perf_action="blocked", latency_ms=8.0)
        result = _performance([obs])
        assert result["latency_p50_ms_blocked"]["value"] == 8.0
        assert result["latency_p50_ms_passed"]["value"] is None

    def test_perf_action_empty_falls_back_to_action(self):
        """perf_action='' (défaut) → fallback sur action='blocked'."""
        from core.services.metrics_engine import _performance
        obs = _obs(action="blocked", waf_mode="prevention", perf_action="", latency_ms=20.0)
        result = _performance([obs])
        assert result["latency_p50_ms_blocked"]["value"] == 20.0
        assert result["latency_p50_ms_passed"]["value"] is None

    def test_perf_action_does_not_affect_verdict_prev(self):
        """perf_action='allowed' ne rend pas un verdict de prévention éligible."""
        obs = _obs(action="unknown", waf_mode="prevention", perf_action="allowed")
        v = verdict(obs)
        # action='unknown' → prev ineligible
        assert v["verdict_prev"] is None
        assert v["prevention_eligibility"] == "unknown"

    def test_perf_action_does_not_affect_verdict_det(self):
        """perf_action n'affecte pas le verdict de détection."""
        obs = _obs(action="unknown", detection_status="unknown", waf_mode="unknown",
                   perf_action="blocked", provenance="UNKNOWN")
        v = verdict(obs)
        assert v["verdict_det"] is None

    def test_perf_action_default_is_empty_string(self):
        """Observation créée sans perf_action → champ vaut ''."""
        obs = _obs()
        assert obs.perf_action == ""


# ── Fix C : event_type="request" not_detected contribue à detection ───────────

class TestConsolidateRequestNotDetected:
    """Fix C : un événement request not_detected doit mettre à jour detection_status.

    Qualification VM §5.1 : avec SecAuditEngine=On, ModSec génère des entrées
    messages=[] pour les requêtes bénignes. Fix C pose event_type="request" +
    detection_status="not_detected" dans l'enveloppe. Cette valeur doit être
    transmise jusqu'au verdict TN via correlate_requests + _consolidate.
    """

    def _make_sample(self, corr: str, classification: str = "benign") -> RequestSample:
        obs = Observation(
            scenario_id="WAF-BENIGN-001",
            classification=classification,
            detection_status="unknown",
            action="unknown",
            waf_mode="prevention",
            provenance="UNKNOWN",
        )
        return RequestSample(obs, 0, "", "", 200, correlation_id=corr)

    def test_request_not_detected_produces_tn(self):
        """event_type=request + detection_status=not_detected → verdict_det=TN."""
        sample = self._make_sample("corr-01", classification="benign")
        event = WafEvent(
            "evt-01", "request",
            correlation_id="corr-01",
            detection_status="not_detected",
        )
        correlated = correlate_requests([sample], [event], tolerance_ms=0)
        obs = correlated.observations[0]
        assert obs.detection_status == "not_detected", (
            "Fix C : request not_detected doit mettre à jour detection_status"
        )
        v = verdict(obs)
        assert v["verdict_det"] == "TN", (
            "Fix C : benign + not_detected → TN"
        )

    def test_request_unknown_does_not_override(self):
        """event_type=request + detection_status=unknown → detection_status conservé."""
        sample = self._make_sample("corr-02")
        event = WafEvent(
            "evt-02", "request",
            correlation_id="corr-02",
            detection_status="unknown",
        )
        correlated = correlate_requests([sample], [event], tolerance_ms=0)
        obs = correlated.observations[0]
        assert obs.detection_status == "unknown", (
            "event_type=request detection_status=unknown ne doit pas changer la valeur"
        )
