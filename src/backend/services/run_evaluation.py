"""Shared run evaluation logic — consumed by observability and waf_config routers.

Extracted from observability.py so that waf_config.py can call _evaluate_persisted_run
without creating a direct dependency between routers.
"""
import json
from dataclasses import replace
from sys import float_info

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.infrastructure.db.models import (
    CollectorCursor,
    NormalizedEvent,
    Observation as HttpObservation,
    Run,
    ScenarioResult,
    TestExecution,
)
from core.services.metrics_engine import (
    CorrelatedRun,
    Observation,
    RequestSample,
    WafEvent,
    correlate_requests,
    evaluate_run,
)


def _http_measurement(data: str | None) -> tuple[int | None, float | None]:
    try:
        target = json.loads(data or "{}")
    except (ValueError, TypeError):
        return None, None
    if not isinstance(target, dict):
        return None, None
    status = target.get("http_status")
    duration = target.get("latency_ms")
    if type(status) is not int or not 100 <= status <= 599:
        return None, None
    if type(duration) not in (int, float) or not 0 <= duration <= float_info.max:
        return status, duration
    return status, duration


def _observation(
    result: ScenarioResult,
    *,
    execution_path: str | None = None,
    run_waf_mode: str = "unknown",
) -> Observation:
    """Build an Observation from a ScenarioResult.

    execution_path: when "B" or "C", forces detection_status="not_applicable" (baseline/passthrough
    runs have no WAF — detection is structurally not applicable).
    run_waf_mode: initial waf_mode derived from config_data.rule_engine ("prevention",
    "detection", or "unknown"). Overridden by correlated events via _consolidate().
    """
    native = result.observation_provenance in {"waf-native", "collecteur"}
    decision = result.waf_decision_observed
    status, elapsed = _http_measurement(result.target_behavior_observed)
    if execution_path in ("B", "C"):
        detection_status = "not_applicable"
        action_val = "unknown"
        waf_mode_val = "not_applicable"
        # Path C (baseline sans WAF) : toutes les requêtes passent → latence classifiée
        # comme "allowed" pour permettre le calcul d'overhead A vs C.
        # Path B (passthrough) : latence non classifiée (sémantique distincte).
        perf_action_val = "allowed" if execution_path == "C" else ""
    else:
        detection_status = "detected" if native and decision == "detected" else "unknown"
        action_val = decision if native and decision in {"blocked", "allowed"} else "unknown"
        waf_mode_val = run_waf_mode
        # perf_action utilise la décision inférée par le runner (toujours disponible)
        # pour classer la latence, sans affecter les verdicts de sécurité.
        perf_action_val = decision if decision in {"blocked", "allowed"} else ""
    return Observation(
        scenario_id=result.scenario_id,
        classification=result.scenario_classification or "unknown",
        detection_status=detection_status,
        action=action_val,
        waf_mode=waf_mode_val,
        provenance="OBSERVED" if native else "UNKNOWN",
        response_status=status,
        latency_ms=elapsed,
        perf_action=perf_action_val,
    )


def _conditions(run: Run) -> dict:
    """Extract comparable run conditions from run snapshot."""
    snapshot = run.run_snapshot
    if snapshot is None or snapshot.run_id != run.id:
        return {}
    try:
        config = json.loads(snapshot.config_data or "{}")
    except (TypeError, ValueError):
        config = {}
    if not isinstance(config, dict):
        config = {}
    return {
        **{key: config.get(key) for key in ("snapshot", "vm_profile", "tls", "load",
                                            "instrumentation", "cache", "repetitions")},
        "corpus": snapshot.scenario_corpus_hash,
        "runtime": snapshot.runtime_profile,
    }


def _events_for_run(run_id: str):
    return (
        select(NormalizedEvent, TestExecution.correlation_id)
        .join(TestExecution, NormalizedEvent.test_execution_id == TestExecution.id)
        .where(TestExecution.run_id == run_id)
    )


def _http_observations_for_run(run_id: str):
    return (
        select(HttpObservation, TestExecution.correlation_id)
        .join(TestExecution, HttpObservation.test_execution_id == TestExecution.id)
        .where(TestExecution.run_id == run_id)
        .order_by(HttpObservation.observed_at, HttpObservation.id)
    )


def _completeness(db: Session, run_id: str, *, adapter_type: str | None = None) -> dict:
    cursors = db.scalars(select(CollectorCursor).where(CollectorCursor.run_id == run_id)).all()
    dropped = sum(cursor.dropped_count for cursor in cursors)
    frozen = db.scalar(select(Run.collector_frozen).where(Run.id == run_id))
    drop_reasons = {
        cursor.drop_reason for cursor in cursors
        if cursor.drop_reason in {
            "queue_full", "rotation", "read_error",
            "size_exceeded", "unknown", "mixed", "collector_overflow",
        }
    }
    # Priority 1: effective loss regardless of frozen state.
    if dropped > 0 or drop_reasons:
        return {"data_completeness": "partial", "dropped_count": dropped,
                "drop_reasons": sorted(drop_reasons)}
    # Priority 2: run still in progress (not frozen).
    if not frozen:
        return {"data_completeness": "unknown", "dropped_count": 0, "drop_reasons": []}
    # Priority 3: frozen — derive WAF applicability.
    # Primary signal: adapter_type. Fallback: presence of an audit cursor.
    if adapter_type is not None:
        waf_applicable = adapter_type not in ("no-waf",)
    else:
        waf_applicable = any(c.source_name == "audit" for c in cursors)
    target_event = _http_observations_for_run(run_id).where(
        HttpObservation.observer_type == "target_asgi",
    ).limit(1).exists()
    if waf_applicable:
        # WAF applicable: need a finalized audit cursor plus at least one event.
        if any(cursor.finalized and cursor.source_name == "audit" for cursor in cursors):
            waf_event = _events_for_run(run_id).limit(1).exists()
            if db.scalar(select(waf_event | target_event)):
                # Collection complete, no loss detected. Exhaustiveness not guaranteed
                # on file-based sources (rotation between reads may drop silently).
                return {"data_completeness": "unknown", "dropped_count": 0, "drop_reasons": []}
        return {"data_completeness": "incomplete", "dropped_count": 0, "drop_reasons": []}
    else:
        # WAF not applicable (no-waf or no audit source): HTTP observations suffice.
        if db.scalar(select(target_event)):
            return {"data_completeness": "unknown", "dropped_count": 0, "drop_reasons": []}
        return {"data_completeness": "incomplete", "dropped_count": 0, "drop_reasons": []}


_RULE_ENGINE_TO_WAF_MODE = {"blocking": "prevention", "inspection": "detection"}


def _evaluate_persisted_run(
    db: Session, run_id: str, *, offset: int = 0, limit=None,
    execution_path: str | None = None,
) -> dict:
    """Evaluate a persisted run from its ScenarioResults and NormalizedEvents.

    execution_path: forwarded to _observation to set not_applicable for B/C paths.
    """
    # Fix B: read rule_engine from config_data to initialise waf_mode.
    run_obj = db.scalar(select(Run).where(Run.id == run_id))
    snapshot = run_obj.run_snapshot if run_obj else None
    try:
        config = json.loads(snapshot.config_data or "{}") if snapshot else {}
    except (TypeError, ValueError):
        config = {}
    if not isinstance(config, dict):
        config = {}
    run_waf_mode = _RULE_ENGINE_TO_WAF_MODE.get(config.get("rule_engine", ""), "unknown")

    results = (
        select(ScenarioResult.id)
        .where(ScenarioResult.run_id == run_id)
        .order_by(ScenarioResult.recorded_at, ScenarioResult.id)
        .offset(offset)
        .limit(limit)
    )
    rows = db.execute(
        select(ScenarioResult, TestExecution.correlation_id)
        .outerjoin(
            TestExecution,
            (TestExecution.scenario_result_id == ScenarioResult.id)
            & (TestExecution.run_id == run_id),
        )
        .where(ScenarioResult.id.in_(results))
        .order_by(ScenarioResult.recorded_at, ScenarioResult.id)
    )
    run_adapter_type = run_obj.adapter_type if run_obj else None
    completeness = _completeness(db, run_id, adapter_type=run_adapter_type)["data_completeness"]
    samples = []
    for row, correlation in rows:
        observation = replace(
            _observation(row, execution_path=execution_path, run_waf_mode=run_waf_mode),
            data_completeness=completeness,
        )
        samples.append(RequestSample(observation, 0, "", "", observation.response_status, correlation))
    rows = db.execute(
        _events_for_run(run_id).where(
            TestExecution.scenario_result_id.in_(results),
            NormalizedEvent.masked_at.is_not(None),
            NormalizedEvent.provenance == "OBSERVED",
            NormalizedEvent.correlation_quality.in_(("exact", "direct")),
            NormalizedEvent.impact_simulated.is_(False),
        )
    )
    events = (
        WafEvent(
            event.id, event.event_type,
            correlation_id=correlation,
            detection_status=event.detection_status or "unknown",
            action=event.action or "unknown",
            waf_mode=event.waf_mode or "unknown",
        )
        for event, correlation in rows
    )
    correlated = correlate_requests(samples, events, tolerance_ms=0)

    # Fix D1: exclude observations where a directly-correlated event's waf_mode
    # contradicts the declared run config. A verdict built on contradictory evidence
    # is unreliable — exclude it from matrices rather than silently distorting them.
    if run_waf_mode not in ("unknown", "not_applicable"):
        patched = []
        for obs in correlated.observations:
            if (obs.correlation_quality == "direct"
                    and obs.waf_mode not in ("unknown", "not_applicable")
                    and obs.waf_mode != run_waf_mode):
                obs = replace(obs,
                              detection_status="waf_mode_config_conflict",
                              waf_mode="unknown")
            patched.append(obs)
        correlated = CorrelatedRun(tuple(patched), correlated.unattributed)

    return evaluate_run(correlated)
