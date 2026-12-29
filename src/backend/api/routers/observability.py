"""Read-only run evaluation from persisted, attributable summaries."""
import json
from collections import defaultdict
from dataclasses import replace
from sys import float_info
from itertools import combinations
from statistics import median
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.infrastructure.db.models import (
    CollectorCursor, Experiment, NormalizedEvent, Observation as HttpObservation, Run,
    ScenarioResult, TestExecution,
)
from backend.infrastructure.db.session import get_db
from core.services.metrics_engine import (
    Observation, RequestSample, WafEvent, compare_conditions,
    correlate_requests, evaluate_run, relative_overhead,
)

from core.services.report_generator import build_report, render_html, render_json

router = APIRouter(tags=["observability"])


def _require_run(db: Session, run_id: str) -> Run:
    run = db.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run introuvable")
    return run


def _observation(result: ScenarioResult) -> Observation:
    native = result.observation_provenance in {"waf-native", "collecteur"}
    decision = result.waf_decision_observed
    status, elapsed = _http_measurement(result.target_behavior_observed)
    # LOT-05 does not persist the verified WAF mode or a measured detection absence.
    # An inferred HTTP result therefore cannot become a native WAF decision.
    return Observation(
        scenario_id=result.scenario_id,
        classification=result.scenario_classification or "unknown",
        detection_status="detected" if native and decision == "detected" else "unknown",
        action=decision if native and decision in {"blocked", "allowed"} else "unknown",
        waf_mode="unknown",
        provenance="OBSERVED" if native else "UNKNOWN",
        response_status=status,
        latency_ms=elapsed,
    )


@router.get("/runs/{run_id}/verdicts")
def run_verdicts(run_id: str, offset: int = Query(0, ge=0),
                 limit: int = Query(50, ge=1, le=200), db: Session = Depends(get_db)):
    _require_run(db, run_id)
    evaluation = _evaluate_persisted_run(db, run_id, offset=offset, limit=limit)
    return {"items": evaluation["verdicts"], "offset": offset, "limit": limit}


def _evaluate_persisted_run(db: Session, run_id: str, *, offset=0, limit=None) -> dict:
    results = (select(ScenarioResult.id).where(ScenarioResult.run_id == run_id)
               .order_by(ScenarioResult.recorded_at, ScenarioResult.id).offset(offset).limit(limit))
    rows = db.execute(
        select(ScenarioResult, TestExecution.correlation_id)
        .outerjoin(TestExecution, (TestExecution.scenario_result_id == ScenarioResult.id)
                   & (TestExecution.run_id == run_id))
        .where(ScenarioResult.id.in_(results))
        .order_by(ScenarioResult.recorded_at, ScenarioResult.id)
    )
    completeness = _completeness(db, run_id)["data_completeness"]
    samples = []
    for row, correlation in rows:
        observation = replace(_observation(row), data_completeness=completeness)
        samples.append(RequestSample(observation, 0, "", "", observation.response_status, correlation))
    rows = db.execute(
        _events_for_run(run_id).where(
            TestExecution.scenario_result_id.in_(results), NormalizedEvent.masked_at.is_not(None),
            NormalizedEvent.provenance == "OBSERVED", NormalizedEvent.correlation_quality.in_(("exact", "direct")),
            NormalizedEvent.impact_simulated.is_(False),
        )
    )
    events = (WafEvent(event.id, event.event_type, correlation_id=correlation,
                       detection_status=event.detection_status or "unknown", action=event.action or "unknown",
                       waf_mode=event.waf_mode or "unknown")
              for event, correlation in rows)
    return evaluate_run(correlate_requests(samples, events, tolerance_ms=0))

@router.get("/runs/{run_id}/metrics")
def run_metrics(run_id: str, db: Session = Depends(get_db)):
    _require_run(db, run_id)
    evaluation = _evaluate_persisted_run(db, run_id)
    evaluation.pop("verdicts")
    evaluation["coverage"]["data_completeness"] = _completeness(db, run_id)["data_completeness"]
    return evaluation


def _completeness(db: Session, run_id: str) -> dict:
    cursors = db.scalars(select(CollectorCursor).where(CollectorCursor.run_id == run_id)).all()
    dropped = sum(cursor.dropped_count for cursor in cursors)
    frozen = db.scalar(select(Run.collector_frozen).where(Run.id == run_id))
    drop_reasons = {cursor.drop_reason for cursor in cursors
                    if cursor.drop_reason in {"queue_full", "rotation", "read_error",
                                              "size_exceeded", "unknown", "mixed", "collector_overflow"}}
    # A finalized cursor alone does not establish that the source kept all events.
    completeness = "incomplete" if frozen else ("partial" if dropped or drop_reasons else "unknown")
    if frozen and any(cursor.finalized and cursor.source_name == "audit" for cursor in cursors):
        waf_event = _events_for_run(run_id).limit(1).exists()
        target_event = _http_observations_for_run(run_id).where(
            HttpObservation.observer_type == "target_asgi",
        ).limit(1).exists()
        if db.scalar(select(waf_event | target_event)):
            completeness = "partial"
    return {"data_completeness": completeness,
            "dropped_count": dropped,
            "drop_reasons": sorted(drop_reasons)}


@router.get("/runs/{run_id}/completeness")
def run_completeness(run_id: str, db: Session = Depends(get_db)):
    _require_run(db, run_id)
    return _completeness(db, run_id)


@router.get("/runs/{run_id}/reports/{report_format}")
def run_report(run_id: str, report_format: Literal["html", "json"],
               db: Session = Depends(get_db)):
    run = _require_run(db, run_id)
    snapshot = run.run_snapshot
    snapshot_fields = ("adapter_type", "adapter_version", "crs_version", "waf_image_digest",
                       "target_image_digest", "scenario_corpus_hash", "runtime_profile")
    report = build_report(
        run_id,
        _evaluate_persisted_run(db, run_id),
        snapshot={key: getattr(snapshot, key) for key in snapshot_fields}
        if snapshot is not None and snapshot.run_id == run_id else None,
        data_completeness=_completeness(db, run_id)["data_completeness"],
        synthetic=False,
    )
    if report_format == "html":
        return Response(render_html(report), media_type="text/html")
    return Response(render_json(report), media_type="application/json")


def _events_for_run(run_id: str):
    return (select(NormalizedEvent, TestExecution.correlation_id)
            .join(TestExecution, NormalizedEvent.test_execution_id == TestExecution.id)
            .where(TestExecution.run_id == run_id))


def _event_summary(event: NormalizedEvent, correlation_id: str) -> dict:
    return {
        "id": event.id, "correlationId": correlation_id, "source": "waf",
        "componentId": event.adapter_id, "eventType": event.event_type,
        "detectionStatus": event.detection_status or "unknown",
        "action": event.action or "unknown", "provenance": event.provenance or "UNKNOWN",
        "correlationQuality": event.correlation_quality or "unknown",
        "impactSimulated": event.impact_simulated, "wafMode": event.waf_mode or "unknown",
        "ruleIdNormalized": event.rule_id_normalized, "maskedAt": event.masked_at,
        "timestamp": event.normalized_at,
        "observationId": None, "direction": "unknown", "processingStage": None,
        "rulesTriggered": [event.rule_id_normalized] if event.rule_id_normalized else [],
        "nativeScore": None,
        "observationLimits": ["observationId", "direction", "processingStage", "nativeScore"],
    }


@router.get("/runs/{run_id}/events")
def run_events(run_id: str, offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=200),
               detection_status: str | None = None, provenance: str | None = None,
               source: Literal["runner", "waf", "target"] = "waf",
               order: Literal["timestamp"] = "timestamp",
               db: Session = Depends(get_db)):
    _require_run(db, run_id)
    if source != "waf":
        rows = ()
        if detection_status in (None, "unknown") and provenance in (None, "OBSERVED"):
            observers = ("target_asgi",) if source == "target" else ("runner",)
            rows = db.execute(_http_observations_for_run(run_id)
                              .where(HttpObservation.observer_type.in_(observers))
                              .offset(offset).limit(limit))
        return {"items": [_http_event(row, correlation, source) for row, correlation in rows],
                "offset": offset, "limit": limit}
    statement = _events_for_run(run_id)
    if detection_status is not None:
        statement = statement.where(NormalizedEvent.detection_status == detection_status)
    if provenance is not None:
        statement = statement.where(NormalizedEvent.provenance == provenance)
    rows = db.execute(statement.order_by(NormalizedEvent.normalized_at, NormalizedEvent.id)
                      .offset(offset).limit(limit))
    return {"items": [_event_summary(event, correlation) for event, correlation in rows],
            "offset": offset, "limit": limit}


@router.get("/runs/{run_id}/events/{event_id}")
def run_event(run_id: str, event_id: str, db: Session = Depends(get_db)):
    _require_run(db, run_id)
    row = db.execute(_events_for_run(run_id).where(NormalizedEvent.id == event_id)).one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Événement introuvable")
    return _event_summary(*row)


def _http_observations_for_run(run_id: str):
    return (select(HttpObservation, TestExecution.correlation_id)
            .join(TestExecution, HttpObservation.test_execution_id == TestExecution.id)
            .where(TestExecution.run_id == run_id)
            .order_by(HttpObservation.observed_at, HttpObservation.id))


def _http_event(observation, correlation, source):
    return {
        "id": observation.id, "correlationId": correlation, "observationId": observation.id,
        "source": source, "componentId": None, "eventType": "response",
        "direction": "response", "processingStage": None, "detectionStatus": "unknown",
        "action": "unknown", "rulesTriggered": [], "ruleIdNormalized": None, "nativeScore": None,
        "provenance": "OBSERVED", "correlationQuality": "exact",
        "impactSimulated": None, "wafMode": "unknown", "maskedAt": None,
        "timestamp": observation.observed_at, "httpStatus": observation.http_status,
        "observationLimits": ["componentId", "processingStage", "wafDecision", "impactSimulated"],
    }


@router.get("/runs/{run_id}/observations")
def run_observations(run_id: str, offset: int = Query(0, ge=0),
                     limit: int = Query(50, ge=1, le=200), db: Session = Depends(get_db)):
    _require_run(db, run_id)
    rows = db.execute(_http_observations_for_run(run_id).offset(offset).limit(limit))
    return {"items": [
        {"observationId": observation.id, "correlationId": correlation,
         "observerType": observation.observer_type, "httpStatus": observation.http_status,
         "timestamp": observation.observed_at}
        for observation, correlation in rows
    ], "offset": offset, "limit": limit}


def _conditions(run: Run) -> dict:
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
        "corpus": snapshot.scenario_corpus_hash, "runtime": snapshot.runtime_profile,
    }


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
        return status, None
    return status, duration


def _scenario_measurements(db: Session, run_id: str) -> dict:
    grouped = defaultdict(list)
    for result in db.scalars(select(ScenarioResult).where(ScenarioResult.run_id == run_id)):
        observation = _observation(result)
        if observation.response_status is not None and observation.latency_ms is not None:
            grouped[result.scenario_id].append(observation)
    return grouped


def _paired_overhead(baseline, candidate, comparability: str) -> dict:
    values = []
    for scenario_id in sorted(baseline.keys() & candidate.keys()):
        references, observed = baseline[scenario_id], candidate[scenario_id]
        if len(references) != 1 or len(observed) != 1:
            continue
        value = relative_overhead(references[0], observed[0], comparability=comparability)
        if value is not None:
            values.append(value)
    return {"value": median(values) if values else None, "sample_size": len(values),
            "method": "median_paired_relative_overhead",
            "na_reason": None if values else "no_comparable_pairs"}


@router.get("/experiments/{experiment_id}/metrics")
def experiment_comparability(experiment_id: str, db: Session = Depends(get_db)):
    if db.get(Experiment, experiment_id) is None:
        raise HTTPException(status_code=404, detail="Expérience introuvable")
    runs = db.scalars(select(Run).where(Run.experiment_id == experiment_id)
                      .order_by(Run.execution_path, Run.id)).all()
    pairs = []
    measurements = {}
    for first, second in combinations(runs, 2):
        paths = (first.execution_path, second.execution_path)
        if paths not in {("A", "B"), ("A", "C"), ("B", "C")}:
            continue
        comparison = compare_conditions(_conditions(first), _conditions(second))
        pair = {"paths": paths, "run_ids": [first.id, second.id], **comparison}
        if second.execution_path == "C":
            if comparison["comparability"] != "not_comparable":
                for run in (first, second):
                    if run.id not in measurements:
                        measurements[run.id] = _scenario_measurements(db, run.id)
            pair["relative_overhead"] = _paired_overhead(
                measurements.get(second.id, {}), measurements.get(first.id, {}),
                comparison["comparability"],
            )
        pairs.append(pair)
    return {"experiment_id": experiment_id, "comparisons": pairs}
