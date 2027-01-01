"""Read-only run evaluation from persisted, attributable summaries."""
import json
from collections import defaultdict
from itertools import combinations
from statistics import median
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.infrastructure.db.models import (
    Campaign, Experiment, NormalizedEvent, Observation as HttpObservation, Run,
    RunSnapshot, ScenarioResult, TestExecution,
)
from backend.infrastructure.db.session import get_db
from backend.services.run_evaluation import (
    _completeness, _conditions, _evaluate_persisted_run,
    _events_for_run, _http_observations_for_run, _observation,
)
from core.services.metrics_engine import compare_conditions, relative_overhead
from core.services.report_generator import (
    build_experiment_report, build_report,
    render_experiment_html, render_html, render_json,
)

router = APIRouter(tags=["observability"])

_TERMINAL_STATUSES = ("COMPLETED", "FAILED", "INTERRUPTED", "CANCELLED")


@router.get("/reports")
def list_reports(
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    adapter_type: str | None = Query(None),
    execution_path: str | None = Query(None),
    campaign_name: str | None = Query(None),
    db: Session = Depends(get_db),
):
    """Liste des runs terminaux ayant au moins 1 ScenarioResult.

    Filtres optionnels : adapter_type, execution_path, campaign_name (ILIKE).
    snapshotSummary : {paranoiaLevel, crsVersion, wafMode} chargé en 1 requête bulk.
    """
    stmt = (
        select(Run)
        .where(Run.status.in_(_TERMINAL_STATUSES))
        .where(select(ScenarioResult.id).where(ScenarioResult.run_id == Run.id).exists())
    )
    if adapter_type is not None:
        stmt = stmt.where(Run.adapter_type == adapter_type)
    if execution_path is not None:
        stmt = stmt.where(Run.execution_path == execution_path)
    if campaign_name is not None:
        stmt = stmt.join(Campaign, Campaign.id == Run.campaign_id).where(
            Campaign.name.ilike(f"%{campaign_name}%")
        )
    stmt = stmt.order_by(Run.completed_at.desc()).offset(offset).limit(limit)
    runs = db.scalars(stmt).all()

    # Bulk load snapshots (1 requête, pas N)
    snap_ids = [r.run_snapshot_id for r in runs if r.run_snapshot_id]
    snaps: dict[str, RunSnapshot] = {}
    if snap_ids:
        snaps = {
            s.id: s
            for s in db.scalars(select(RunSnapshot).where(RunSnapshot.id.in_(snap_ids))).all()
        }

    items = []
    for run in runs:
        campaign = db.get(Campaign, run.campaign_id)
        completeness = _completeness(db, run.id, adapter_type=run.adapter_type)["data_completeness"]
        snap = snaps.get(run.run_snapshot_id) if run.run_snapshot_id else None
        snapshot_summary = _snapshot_summary(snap) if snap else None
        items.append({
            "runId": run.id,
            "campaignId": run.campaign_id,
            "campaignName": campaign.name if campaign else None,
            "experimentId": run.experiment_id,
            "executionPath": run.execution_path,
            "adapterType": run.adapter_type,
            "targetMode": run.target_mode,
            "completedAt": run.completed_at,
            "dataCompleteness": completeness,
            "htmlUrl": f"/api/runs/{run.id}/reports/html",
            "jsonUrl": f"/api/runs/{run.id}/reports/json",
            "snapshotSummary": snapshot_summary,
        })
    return {"items": items, "offset": offset, "limit": limit}


def _snapshot_summary(snap: RunSnapshot) -> dict:
    """Extrait paranoiaLevel, crsVersion et wafMode depuis RunSnapshot.config_data."""
    config: dict = {}
    if snap.config_data:
        try:
            config = json.loads(snap.config_data)
        except (ValueError, TypeError):
            pass
    return {
        "paranoiaLevel": config.get("paranoia_level"),
        "crsVersion": config.get("crs_version"),
        "wafMode": config.get("rule_engine"),
        "auditEngine": config.get("audit_engine"),
    }


def _require_run(db: Session, run_id: str) -> Run:
    run = db.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run introuvable")
    return run



@router.get("/runs/{run_id}/verdicts")
def run_verdicts(run_id: str, offset: int = Query(0, ge=0),
                 limit: int = Query(50, ge=1, le=200), db: Session = Depends(get_db)):
    run = _require_run(db, run_id)
    evaluation = _evaluate_persisted_run(db, run_id, offset=offset, limit=limit,
                                         execution_path=run.execution_path)
    return {"items": evaluation["verdicts"], "offset": offset, "limit": limit}



@router.get("/runs/{run_id}/metrics")
def run_metrics(run_id: str, db: Session = Depends(get_db)):
    run = _require_run(db, run_id)
    evaluation = _evaluate_persisted_run(db, run_id, execution_path=run.execution_path)
    evaluation.pop("verdicts")
    evaluation["coverage"]["data_completeness"] = _completeness(
        db, run_id, adapter_type=run.adapter_type)["data_completeness"]
    evaluation["adapter_type"] = run.adapter_type
    evaluation["execution_path"] = run.execution_path
    return evaluation



@router.get("/runs/{run_id}/latency-distribution")
def run_latency_distribution(
    run_id: str,
    bucket: str = "passed",
    db: Session = Depends(get_db),
):
    """Distribution percentiles P10→P99 pour un bucket (F89).

    P50 ici = P50 dans /metrics pour le même bucket (même appel _performance()).
    bucket : 'blocked' | 'passed' | 'error'
    """
    if bucket not in ("blocked", "passed", "error"):
        from fastapi.responses import JSONResponse
        return JSONResponse(status_code=422, content={"detail": f"bucket invalide : {bucket!r}"})
    run = _require_run(db, run_id)
    evaluation = _evaluate_persisted_run(db, run_id, execution_path=run.execution_path)
    perf = evaluation["metrics"]["performance"]
    percentiles = [10, 25, 50, 75, 90, 95, 99]
    distribution = []
    for p in percentiles:
        key = f"latency_p{p}_ms_{bucket}"
        entry = perf.get(key)
        if entry is not None:
            distribution.append({
                "percentile": p,
                "value": entry["value"],
                "sample_size": entry["sample_size"],
            })
    return {"run_id": run_id, "bucket": bucket, "distribution": distribution}


@router.get("/runs/{run_id}/completeness")
def run_completeness(run_id: str, db: Session = Depends(get_db)):
    run = _require_run(db, run_id)
    return _completeness(db, run_id, adapter_type=run.adapter_type)


@router.get("/runs/{run_id}/reports/{report_format}")
def run_report(run_id: str, report_format: Literal["html", "json"],
               db: Session = Depends(get_db)):
    run = _require_run(db, run_id)
    snapshot = run.run_snapshot
    snapshot_fields = ("adapter_type", "adapter_version", "crs_version", "waf_image_digest",
                       "target_image_digest", "scenario_corpus_hash", "runtime_profile")
    report = build_report(
        run_id,
        _evaluate_persisted_run(db, run_id, execution_path=run.execution_path),
        snapshot={key: getattr(snapshot, key) for key in snapshot_fields}
        if snapshot is not None and snapshot.run_id == run_id else None,
        data_completeness=_completeness(db, run_id, adapter_type=run.adapter_type)["data_completeness"],
        synthetic=False,
    )
    if report_format == "html":
        return Response(render_html(report), media_type="text/html")
    return Response(render_json(report), media_type="application/json")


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


def _scenario_measurements(db: Session, run_id: str,
                           execution_path: str | None = None) -> dict:
    grouped = defaultdict(list)
    for result in db.scalars(select(ScenarioResult).where(ScenarioResult.run_id == run_id)):
        observation = _observation(result, execution_path=execution_path)
        if observation.response_status is not None and observation.latency_ms is not None:
            grouped[result.scenario_id].append(observation)
    return grouped


def _paired_overhead(baseline, candidate, comparability: str) -> dict:
    from math import isfinite
    values = []
    for scenario_id in sorted(baseline.keys() & candidate.keys()):
        references, observed = baseline[scenario_id], candidate[scenario_id]
        if len(references) != 1 or len(observed) != 1:
            continue
        ref, obs = references[0], observed[0]
        # Chemin rapide : relative_overhead vérifie l'égalité d'action, ce qui échoue
        # pour les paires A/C (baseline sans WAF → action="unknown"). On calcule
        # directement l'overhead latence quand l'une des observations est sans WAF.
        if ref.action == "unknown" or obs.action == "unknown":
            base, observed_lat = ref.latency_ms, obs.latency_ms
            # Restreint aux paires où la référence a été transmise (2xx/3xx) :
            # exclut les requêtes bloquées par la cible elle-même (ex. 403 Juice Shop sur SQLi),
            # qui produiraient un overhead négatif artificiel non imputable au WAF.
            if (base is not None and observed_lat is not None
                    and isfinite(base) and isfinite(observed_lat)
                    and base > 0 and observed_lat >= 0
                    and ref.response_status is not None
                    and 200 <= ref.response_status < 400
                    and obs.response_status == ref.response_status):
                overhead = observed_lat / base - 1
                if isfinite(overhead):
                    values.append(overhead)
        else:
            value = relative_overhead(ref, obs, comparability=comparability)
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
            # Pour les paires A/C (et B/C), l'overhead est calculé même quand la comparabilité
            # globale est "not_comparable" : par conception, les environnements A et C diffèrent
            # (WAF vs baseline directe). On charge toujours les mesures et on passe
            # "comparable_with_reservations" pour autoriser le calcul par paire.
            for run in (first, second):
                if run.id not in measurements:
                    measurements[run.id] = _scenario_measurements(
                        db, run.id, execution_path=run.execution_path)
            overhead_comparability = (
                comparison["comparability"]
                if comparison["comparability"] in ("comparable", "comparable_with_reservations")
                else "comparable_with_reservations"
            )
            pair["relative_overhead"] = _paired_overhead(
                measurements.get(second.id, {}), measurements.get(first.id, {}),
                overhead_comparability,
            )
        pairs.append(pair)
    return {"experiment_id": experiment_id, "comparisons": pairs}


_SNAPSHOT_FIELDS = ("adapter_type", "adapter_version", "crs_version", "waf_image_digest",
                    "target_image_digest", "scenario_corpus_hash", "runtime_profile")


@router.get("/experiments/{experiment_id}/reports/{report_format}")
def experiment_report(experiment_id: str, report_format: Literal["html", "json"],
                      db: Session = Depends(get_db)):
    if db.get(Experiment, experiment_id) is None:
        raise HTTPException(status_code=404, detail="Expérience introuvable")
    runs = db.scalars(select(Run).where(Run.experiment_id == experiment_id)
                      .order_by(Run.execution_path, Run.id)).all()
    runs_data = []
    for run in runs:
        evaluation = _evaluate_persisted_run(db, run.id, execution_path=run.execution_path)
        snapshot = run.run_snapshot
        snapshot_dict = ({key: getattr(snapshot, key) for key in _SNAPSHOT_FIELDS}
                         if snapshot is not None and snapshot.run_id == run.id else None)
        runs_data.append({
            "run_id": run.id,
            "execution_path": run.execution_path,
            "adapter_type": run.adapter_type,
            "evaluation": evaluation,
            "snapshot": snapshot_dict,
            "data_completeness": _completeness(db, run.id)["data_completeness"],
        })
    comparisons = []
    for i, run_a in enumerate(runs):
        for run_b in runs[i + 1:]:
            cmp = compare_conditions(_conditions(run_a), _conditions(run_b))
            comparisons.append({
                "run_id_a": run_a.id, "run_id_b": run_b.id,
                "execution_path_a": run_a.execution_path, "execution_path_b": run_b.execution_path,
                **cmp,
            })
    report = build_experiment_report(experiment_id, runs_data, comparisons=comparisons)
    if report_format == "html":
        return Response(render_experiment_html(report), media_type="text/html")
    return Response(render_json(report), media_type="application/json")
