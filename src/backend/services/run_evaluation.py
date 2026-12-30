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


def _observation(result: ScenarioResult, *, execution_path: str | None = None) -> Observation:
    """Build an Observation from a ScenarioResult.

    execution_path: when "B" or "C", forces detection_status="not_applicable" (baseline/passthrough
    runs have no WAF — detection is structurally not applicable).
    """
    native = result.observation_provenance in {"waf-native", "collecteur"}
    decision = result.waf_decision_observed
    status, elapsed = _http_measurement(result.target_behavior_observed)
    if execution_path in ("B", "C"):
        detection_status = "not_applicable"
        action_val = "unknown"
    else:
        detection_status = "detected" if native and decision == "detected" else "unknown"
        action_val = decision if native and decision in {"blocked", "allowed"} else "unknown"
    return Observation(
        scenario_id=result.scenario_id,
        classification=result.scenario_classification or "unknown",
        detection_status=detection_status,
        action=action_val,
        waf_mode="unknown",
        provenance="OBSERVED" if native else "UNKNOWN",
        response_status=status,
        latency_ms=elapsed,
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


def _completeness(db: Session, run_id: str) -> dict:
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
    # A finalized cursor alone does not establish that the source kept all events.
    completeness = "incomplete" if frozen else ("partial" if dropped or drop_reasons else "unknown")
    if frozen and any(cursor.finalized and cursor.source_name == "audit" for cursor in cursors):
        waf_event = _events_for_run(run_id).limit(1).exists()
        target_event = _http_observations_for_run(run_id).where(
            HttpObservation.observer_type == "target_asgi",
        ).limit(1).exists()
        if db.scalar(select(waf_event | target_event)):
            completeness = "partial"
    return {
        "data_completeness": completeness,
        "dropped_count": dropped,
        "drop_reasons": sorted(drop_reasons),
    }


def _evaluate_persisted_run(
    db: Session, run_id: str, *, offset: int = 0, limit=None,
    execution_path: str | None = None,
) -> dict:
    """Evaluate a persisted run from its ScenarioResults and NormalizedEvents.

    execution_path: forwarded to _observation to set not_applicable for B/C paths.
    """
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
    completeness = _completeness(db, run_id)["data_completeness"]
    samples = []
    for row, correlation in rows:
        observation = replace(
            _observation(row, execution_path=execution_path),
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
    return evaluate_run(correlate_requests(samples, events, tolerance_ms=0))
