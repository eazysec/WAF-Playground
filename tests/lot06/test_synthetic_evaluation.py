import json

import pytest

from core.services.metrics_engine import Observation, evaluate_run, verdict
from core.services.report_generator import build_report, render_html, render_json


@pytest.mark.parametrize(("classification", "status", "action", "mode", "detection", "prevention"), [
    ("malicious", "detected", "allowed", "detection", "TP", None),
    ("malicious", "detected", "allowed", "prevention", "TP", "FN"),
    ("malicious", "unknown", "blocked", "prevention", None, "TP"),
    ("benign", "detected", "allowed", "prevention", "FP", "TN"),
    ("ambiguous", "detected", "blocked", "prevention", None, None),
    ("malicious", "unsupported", "unknown", "detection", None, None),
])
def test_verdicts(classification, status, action, mode, detection, prevention):
    row = verdict(Observation("fixture", classification, status, action, mode, "OBSERVED"))
    assert (row["verdict_det"], row["verdict_prev"]) == (detection, prevention)
    if mode == "detection":
        assert row["prevention_eligibility"] == "not_applicable"


def test_latency_buckets_and_simulation():
    data = evaluate_run([
        Observation("a", "malicious", "detected", "blocked", "prevention", "OBSERVED", 90),
        Observation("b", "benign", "not_detected", "allowed", "prevention", "OBSERVED", 200),
        Observation("c", "benign", "detected", "blocked", "prevention", "INFERRED", 800, True),
    ])
    assert data["metrics"]["detection"]["fpr"]["value"] == 0
    assert data["simulated_metrics"]["detection"]["fpr"]["value"] == 1
    assert data["metrics"]["performance"]["latency_p99_ms_blocked"]["value"] == 90
    assert data["metrics"]["performance"]["latency_p99_ms_passed"]["value"] == 200
    assert data["metrics"]["performance"]["latency_p99_ms_error"]["sample_size"] == 0


def test_simulated_provenance_does_not_inflate_measured_latency():
    result = evaluate_run([
        Observation("observed", "benign", "not_detected", "allowed", "prevention", "OBSERVED", 10),
        Observation("simulated", "benign", "unknown", "allowed", "prevention", "SIMULATED", 1000),
    ])
    assert result["metrics"]["performance"]["latency_p99_ms_passed"]["sample_size"] == 1
    assert result["simulated_metrics"]["performance"]["latency_p99_ms_passed"]["sample_size"] == 1
    assert result["verdicts"][1]["impact_simulated"] is False


def test_reports_escape_and_share_results():
    label = '<script>alert(1)</script>'
    evaluation = evaluate_run([Observation(label, "malicious", "unknown", "unknown", "unknown", "INFERRED")])
    report = build_report(label, evaluation, snapshot={"raw_data": "hidden"},
                          data_completeness="partial")
    text = render_html(report)
    parsed = json.loads(render_json(report))
    assert parsed["metrics"] == evaluation["metrics"]
    assert parsed["metrics"]["detection"]["recall"]["value"] is None
    assert parsed["run"]["snapshot"] == {}
    assert parsed["_simulated"] is True
    assert label not in text and "&lt;script&gt;" in text
    assert "Partielle" in text and "not_comparable" in text and 'data-simulated="true"' in text


def test_comparison_requires_matching_snapshot_and_outcome():
    from dataclasses import replace
    from core.services.metrics_engine import compare_conditions, relative_overhead

    conditions = dict(snapshot="s", corpus="c", vm_profile="minimal", runtime="r",
                      tls="t", load="idle", instrumentation="i", cache="cold", repetitions=5)
    assert compare_conditions(conditions, conditions)["comparability"] == "comparable"
    incompatible = compare_conditions(conditions, dict(conditions, snapshot="other"))
    assert incompatible == {"comparability": "not_comparable", "comparability_factors": ["snapshot"]}
    ref = Observation("fixture", "benign", "not_detected", "allowed", "prevention", "OBSERVED", 10,
                      response_status=200)
    assert relative_overhead(ref, replace(ref, latency_ms=15), comparability="comparable") == 0.5
    assert relative_overhead(ref, replace(ref, action="blocked"), comparability="comparable") is None
    assert relative_overhead(ref, replace(ref, response_status=500), comparability="comparable") is None
    assert relative_overhead(ref, replace(ref, response_status=None), comparability="comparable") is None


def test_direct_correlation_groups_rule_matches_without_double_counting():
    from core.services.metrics_engine import RequestSample, WafEvent, correlate_requests

    request = RequestSample(
        Observation("fixture", "malicious", "unknown", "unknown", "prevention", "UNKNOWN"),
        1000, "GET", "/sample", 403, correlation_id="sample-1",
    )
    rule = WafEvent("rule-1", "rule_match", correlation_id="sample-1", detection_status="detected")
    correlated = correlate_requests([request], [
        rule, rule,
        WafEvent("rule-2", "rule_match", correlation_id="sample-1", detection_status="detected"),
        WafEvent("decision-1", "decision", correlation_id="sample-1", action="blocked"),
    ], tolerance_ms=10)
    report = evaluate_run(correlated.observations)
    assert not correlated.unattributed
    assert report["metrics"]["detection"]["recall"]["denominator"] == 1
    assert report["metrics"]["prevention"]["recall"]["value"] == 1
    row, = report["verdicts"]
    assert (row["correlation_quality"], row["provenance"], row["event_count"]) == ("direct", "OBSERVED", 3)


def test_indirect_correlation_uses_unique_request_and_ignores_technical_signals():
    from core.services.metrics_engine import RequestSample, WafEvent, correlate_requests

    observation = Observation("fixture", "malicious", "unknown", "unknown", "prevention", "UNKNOWN")
    request = RequestSample(observation, 1000, "GET", "/sample", 403)
    event = WafEvent("log-1", "technical", timestamp_ms=1005, method="GET", path="/sample",
                     response_status=403, detection_status="detected", action="blocked")
    correlated = correlate_requests([request], [event], tolerance_ms=10)
    row, = evaluate_run(correlated.observations)["verdicts"]
    assert row["correlation_quality"] == "indirect"
    assert row["verdict_det"] is None and row["verdict_prev"] is None
    collision = RequestSample(observation, 1010, "GET", "/sample", 403)
    correlated = correlate_requests([request, collision], [event], tolerance_ms=10)
    unassigned, = correlated.unattributed
    assert (unassigned.event_id, unassigned.correlation_quality, unassigned.provenance) == (
        "log-1", "none", "OBSERVED",
    )
    assert all(row.event_count == 0 for row in correlated.observations)


def test_native_detection_does_not_upgrade_unverified_action():
    from core.services.metrics_engine import RequestSample, WafEvent, correlate_requests

    request = RequestSample(
        Observation("fixture", "malicious", "unknown", "blocked", "prevention", "UNKNOWN"),
        1000, "GET", "/sample", 403, correlation_id="sample-1",
    )
    correlated = correlate_requests([request], [
        WafEvent("rule-1", "rule_match", correlation_id="sample-1", detection_status="detected"),
    ], tolerance_ms=10)
    row, = evaluate_run(correlated)["verdicts"]
    assert row["verdict_det"] == "TP"
    assert row["verdict_prev"] is None
    assert row["prevention_eligibility"] == "unverified_provenance"


def test_mode_requires_a_consistent_direct_correlation():
    from core.services.metrics_engine import RequestSample, WafEvent, correlate_requests

    observation = Observation("fixture", "benign", "unknown", "unknown", "unknown", "UNKNOWN")
    request = RequestSample(observation, 1000, "GET", "/sample", 204, "sample-1")
    detection = WafEvent("detection", "observed", correlation_id="sample-1", waf_mode="detection")
    prevention = WafEvent("prevention", "observed", correlation_id="sample-1", waf_mode="prevention")
    time_match = WafEvent("time-match", "observed", timestamp_ms=1000, method="GET", path="/sample",
                          response_status=204, waf_mode="prevention")
    assert correlate_requests([request], [detection], tolerance_ms=10).observations[0].waf_mode == "detection"
    assert correlate_requests([request], [time_match], tolerance_ms=10).observations[0].waf_mode == "unknown"
    assert correlate_requests([request], [detection, prevention], tolerance_ms=10).observations[0].waf_mode == "unknown"


def test_incoherent_id_is_never_reassigned_by_time():
    from core.services.metrics_engine import RequestSample, WafEvent, correlate_requests

    request = RequestSample(
        Observation("fixture", "malicious", "unknown", "unknown", "prevention", "UNKNOWN"),
        1000, "GET", "/sample", 403, correlation_id="own-id",
    )
    event = WafEvent("decision", "decision", correlation_id="other-id", timestamp_ms=1000,
                     method="GET", path="/sample", response_status=403, action="blocked")
    result = evaluate_run(correlate_requests([request], [event], tolerance_ms=10))
    assert result["unattributed_events"] == {"no_matching_request": 1}
    assert result["verdicts"][0]["verdict_prev"] is None


def test_coverage_preserves_incomplete_rows_and_exclusions():
    observations = [
        Observation("known", "benign", "not_detected", "allowed", "prevention", "OBSERVED",
                    data_completeness="incomplete"),
        Observation("missing", "malicious", "unsupported", "error", "unknown", "UNKNOWN"),
        Observation("ambiguous", "ambiguous", "unknown", "unknown", "unknown", "UNKNOWN"),
    ]
    result = evaluate_run(observations)
    assert result["coverage"]["completeness"]["incomplete"] == 1
    assert result["coverage"]["by_matrix"]["detection"]["evaluated"] == 1
    assert result["unknowns"]["counts"] == {"ambiguous": 1, "error": 1}


def test_repository_report_exports_normalized_data_only_and_marks_restrictions():
    from core.services.metrics_engine import RequestSample, WafEvent, correlate_requests
    from core.services.report_generator import RunReportData, report_from_repository

    class FixtureRepository:
        def get_run_report(self, run_id):
            assert run_id == "fixture"
            data = evaluate_run(correlate_requests([
                RequestSample(
                    Observation("<fixture>", "benign", "not_detected", "unknown", "prevention",
                                "OBSERVED", 100, impact_simulated=True),
                    1000, "GET", "/sample", 200, correlation_id="sample-1",
                ),
            ], [
                WafEvent("matched", "decision", correlation_id="sample-1", action="allowed"),
                WafEvent("unmatched", "technical", correlation_id="other"),
            ], tolerance_ms=10))
            data["verdicts"][0]["raw_data"] = "sensitive marker"
            data["metrics"]["detection"]["accuracy"]["raw_data"] = "sensitive marker"
            return RunReportData(data, snapshot={"adapter_type": "https://example.test/"},
                                 data_completeness="incomplete", comparability="not_comparable")

    report = report_from_repository(FixtureRepository(), "fixture")
    as_json = render_json(report)
    as_html = render_html(report)
    assert "sensitive marker" not in as_json and "sensitive marker" not in as_html
    assert "raw_data" not in as_json
    parsed = json.loads(as_json)
    assert parsed["schema_version"] == "1.0" and parsed["data_completeness"] == "incomplete"
    assert parsed["unattributed_events"] == {"no_matching_request": 1}
    ratio = parsed["simulated_metrics"]["detection"]["accuracy"]
    distribution = parsed["simulated_metrics"]["performance"]["latency_p99_ms_passed"]
    assert (ratio["value"], ratio["numerator"], ratio["denominator"]) == (1, 1, 1)
    assert set(distribution).isdisjoint({"numerator", "denominator"})
    assert distribution["sample_size"] == 1 and distribution["low_sample"] is True
    assert 'data-simulated="true"' in as_html and "https://" not in as_html
    assert "Données insuffisantes sur ce run" in as_html and "Comparaison non fiable" in as_html
    assert "&lt;fixture&gt;" in as_html
