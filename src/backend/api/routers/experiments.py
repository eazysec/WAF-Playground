"""Router LOT-05 : Expériences, Runs, Jobs runner."""
import asyncio
import os
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from sqlalchemy.orm import Session
from backend.api.routers.campaigns import require_observability_capacity
from backend.api.storage_guard import require_run_storage
from backend.infrastructure.db.session import get_db
from backend.infrastructure.repositories.run_repository import RunRepository
from backend.infrastructure.repositories.experiment_repository import ExperimentRepository
from backend.infrastructure.repositories.campaign_repository import CampaignRepository
from backend.api.schemas.campaigns import CampaignResponse
from backend.api.schemas.experiments import (
    CampaignCreateV2,
    ExperimentCreate,
    ExperimentResponse,
    ExperimentDetailResponse,
    ExperimentResultsResponse,
    RunResponse,
    RunSnapshotResponse,
    ScenarioResultIn,
    ScenarioResultResponse,
    ScenarioResultsPage,
)
from backend.config.settings import settings
from core.domain.exceptions import NotFoundError, ConflictError
from typing import Optional

router = APIRouter(tags=["experiments"])


# ── Auth runner ─────────────────────────────────────────────────────────────

async def require_runner_token(
    authorization: Optional[str] = Header(None),
) -> None:
    token_expected = settings.runner_api_token
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Token manquant")
    if not token_expected:
        raise HTTPException(status_code=401, detail="Token invalide")
    token = authorization.removeprefix("Bearer ")
    if token != token_expected:
        raise HTTPException(status_code=401, detail="Token invalide")


def _not_found_response(entity: str, id: str, path: str):
    return JSONResponse(
        status_code=404,
        content={
            "type": "https://waf-playground.local/errors/not-found",
            "title": "Not Found",
            "status": 404,
            "detail": f"{entity} {id} does not exist",
            "instance": path,
        },
    )


# ── Campaigns (extensions LOT-05) ───────────────────────────────────────────

@router.post("/campaigns/v2", response_model=CampaignResponse, status_code=201,
             dependencies=[Depends(require_observability_capacity)])
async def create_campaign_v2(payload: CampaignCreateV2, db: Session = Depends(get_db)):
    """Crée une campagne avec status PENDING (LOT-05)."""
    repo = CampaignRepository(db)
    try:
        c = repo.create(name=payload.name, description=payload.description)
        # LOT-05 : status initial PENDING
        c = repo.update_status(c.id, "PENDING")
        db.commit()
        return CampaignResponse(**{
            "id": c.id,
            "name": c.name,
            "description": c.description,
            "status": c.status,
            "created_at": c.created_at,
            "updated_at": c.updated_at,
        })
    except ConflictError as e:
        return JSONResponse(
            status_code=409,
            media_type="application/problem+json",
            content={
                "type": "https://waf-playground.local/errors/conflict",
                "title": "Conflict",
                "status": 409,
                "detail": str(e),
            },
        )


@router.post("/campaigns/{campaign_id}/cancel", response_model=CampaignResponse)
async def cancel_campaign(campaign_id: str, db: Session = Depends(get_db)):
    """RUNNING → CANCELLED. Les résultats partiels sont conservés."""
    repo = CampaignRepository(db)
    try:
        c = repo.update_status(campaign_id, "CANCELLED")
        db.commit()
        return CampaignResponse(**{
            "id": c.id,
            "name": c.name,
            "description": c.description,
            "status": c.status,
            "created_at": c.created_at,
            "updated_at": c.updated_at,
        })
    except NotFoundError:
        return _not_found_response("Campaign", campaign_id, f"/api/campaigns/{campaign_id}/cancel")


@router.get("/campaigns/{campaign_id}/results", response_model=ScenarioResultsPage)
async def get_campaign_results(
    campaign_id: str,
    page: int = 1,
    page_size: int = 50,
    db: Session = Depends(get_db),
):
    """Résultats paginés d'une campagne (tous ses runs)."""
    from backend.infrastructure.db.models import Run as RunModel, ScenarioResult as ScenarioResultModel
    from sqlalchemy import func
    # Vérifie que la campagne existe
    campaign_repo = CampaignRepository(db)
    try:
        campaign_repo.get(campaign_id)
    except NotFoundError:
        return _not_found_response("Campaign", campaign_id, f"/api/campaigns/{campaign_id}/results")

    # Récupère tous les run_ids de la campagne
    run_ids = [r.id for r in db.query(RunModel.id).filter(RunModel.campaign_id == campaign_id).all()]
    if not run_ids:
        return ScenarioResultsPage(items=[], total=0, page=page, page_size=page_size)

    total = db.query(func.count(ScenarioResultModel.id)).filter(ScenarioResultModel.run_id.in_(run_ids)).scalar()
    offset = (page - 1) * page_size
    rows = (
        db.query(ScenarioResultModel)
        .filter(ScenarioResultModel.run_id.in_(run_ids))
        .offset(offset)
        .limit(page_size)
        .all()
    )
    items = [
        ScenarioResultResponse(
            id=r.id,
            run_id=r.run_id,
            scenario_id=r.scenario_id,
            execution_id=r.execution_id,
            scenario_classification=r.scenario_classification,
            waf_decision_observed=r.waf_decision_observed,
            target_behavior_observed=r.target_behavior_observed,
            observation_provenance=r.observation_provenance,
            baseline_comparison=r.baseline_comparison,
            sequence_number=r.sequence_number,
            recorded_at=r.recorded_at,
        )
        for r in rows
    ]
    return ScenarioResultsPage(items=items, total=total, page=page, page_size=page_size)


# ── Runs : adapter-ready ─────────────────────────────────────────────────────

@router.post(
    "/runs/{run_id}/adapter-ready",
    response_model=RunResponse,
    dependencies=[Depends(require_runner_token)],
)
async def run_adapter_ready(run_id: str, db: Session = Depends(get_db)):
    """PENDING → ADAPTER_READY, crée le RunSnapshot."""
    import os as _os
    from datetime import datetime, timezone
    from backend.infrastructure.repositories.checkpoint_repository import CheckpointRepository

    _MAX_ENV_AGE = int(_os.environ.get("MAX_ENV_STATUS_AGE_SECONDS", "300"))
    env_row = CheckpointRepository(db).get_env_status_row()
    if env_row is None or env_row.status != "healthy":
        _st = env_row.status if env_row else "absent"
        return JSONResponse(
            status_code=503,
            media_type="application/problem+json",
            content={
                "type": "https://waf-playground.local/errors/env-not-ready",
                "title": "Service Unavailable",
                "status": 503,
                "detail": f"Admission refusée : environnement en état '{_st}' (preuve fraîche watchdog/isolation requise)",
            },
        )
    # Vérification fraîcheur de la preuve
    _updated_at_str = env_row.updated_at or ""
    try:
        _updated_at = datetime.fromisoformat(_updated_at_str)
        if _updated_at.tzinfo is None:
            _updated_at = _updated_at.replace(tzinfo=timezone.utc)
        _age = (datetime.now(timezone.utc) - _updated_at).total_seconds()
        if _age > _MAX_ENV_AGE:
            return JSONResponse(
                status_code=503,
                media_type="application/problem+json",
                content={
                    "type": "https://waf-playground.local/errors/env-not-ready",
                    "title": "Service Unavailable",
                    "status": 503,
                    "detail": f"Preuve env_status expirée ({int(_age)}s > {_MAX_ENV_AGE}s). Relancer verify_integrity.",
                },
            )
    except (ValueError, TypeError):
        return JSONResponse(
            status_code=503,
            media_type="application/problem+json",
            content={
                "type": "https://waf-playground.local/errors/env-not-ready",
                "title": "Service Unavailable",
                "status": 503,
                "detail": "Preuve env_status invalide : horodatage illisible. Relancer verify_integrity.",
            },
        )

    run_repo = RunRepository(db)
    try:
        # Vérifie l'état avant la transition : refus sur état terminal.
        current = run_repo.get(run_id)
        if current.status != "PENDING":
            return JSONResponse(
                status_code=409,
                media_type="application/problem+json",
                content={
                    "type": "https://waf-playground.local/errors/conflict",
                    "title": "Conflict",
                    "status": 409,
                    "detail": (
                        f"Run {run_id} ne peut pas passer en ADAPTER_READY : "
                        f"état actuel '{current.status}', état requis 'PENDING'"
                    ),
                },
            )
        _missing = [k for k in (
            "WAF_IMAGE_DIGEST", "TARGET_IMAGE_DIGEST", "SCENARIO_CORPUS_HASH",
            "WAF_ADAPTER_VERSION", "WAF_CRS_VERSION", "RUNTIME_PROFILE",
        ) if not _os.environ.get(k)]
        if _missing:
            return JSONResponse(
                status_code=422,
                media_type="application/problem+json",
                content={
                    "type": "https://waf-playground.local/errors/missing-metadata",
                    "title": "Unprocessable Entity",
                    "status": 422,
                    "detail": f"Métadonnées de qualification manquantes : {', '.join(_missing)}",
                },
            )
        run, snapshot = run_repo.transition_to_adapter_ready(run_id)
        db.commit()
        return RunResponse(
            id=run.id,
            campaign_id=run.campaign_id,
            execution_path=run.execution_path,
            adapter_type=run.adapter_type,
            status=run.status,
            execution_id=run.execution_id,
            heartbeat_at=run.heartbeat_at,
            reserved_at=run.reserved_at,
            completed_at=run.completed_at,
            created_at=run.created_at,
            run_snapshot_id=run.run_snapshot_id,
            experiment_id=run.experiment_id,
            experiment_order=run.experiment_order,
        )
    except NotFoundError:
        return _not_found_response("Run", run_id, f"/api/runs/{run_id}/adapter-ready")


# ── Jobs runner ──────────────────────────────────────────────────────────────

@router.get("/jobs", dependencies=[Depends(require_runner_token)])
async def poll_jobs(request: Request, db: Session = Depends(get_db)):
    """Long-polling (timeout 30s) : retourne un run ADAPTER_READY ou 204.

    Bloqué si l'environnement n'est pas en état 'healthy' (C7 / I5).
    """
    require_run_storage(request)
    import os as _os
    from datetime import datetime, timezone as _tz
    from backend.infrastructure.repositories.checkpoint_repository import CheckpointRepository
    _MAX_ENV_AGE_JOBS = int(_os.environ.get("MAX_ENV_STATUS_AGE_SECONDS", "300"))
    # asyncio.to_thread : évite de bloquer le thread event loop sur les accès SQLite synchrones.
    _env_row = await asyncio.to_thread(CheckpointRepository(db).get_env_status_row)
    if _env_row is None or _env_row.status != "healthy":
        _st = _env_row.status if _env_row else "needs-verification"
        return JSONResponse(
            status_code=503,
            content={
                "type": "https://waf-playground.local/errors/env-not-ready",
                "title": "Environment Not Ready",
                "status": 503,
                "detail": f"Impossible de démarrer un run : environnement en état '{_st}'",
            },
        )
    try:
        _upd = datetime.fromisoformat(_env_row.updated_at or "")
        if _upd.tzinfo is None:
            _upd = _upd.replace(tzinfo=_tz.utc)
        if (datetime.now(_tz.utc) - _upd).total_seconds() > _MAX_ENV_AGE_JOBS:
            return JSONResponse(
                status_code=503,
                content={
                    "type": "https://waf-playground.local/errors/env-not-ready",
                    "title": "Environment Not Ready",
                    "status": 503,
                    "detail": "Preuve env_status expirée. Relancer verify_integrity avant de démarrer un run.",
                },
            )
    except (ValueError, TypeError):
        return JSONResponse(
            status_code=503,
            content={
                "type": "https://waf-playground.local/errors/env-not-ready",
                "title": "Environment Not Ready",
                "status": 503,
                "detail": "Preuve env_status invalide : horodatage illisible.",
            },
        )

    expiry = settings.heartbeat_expiry_seconds
    run_repo = RunRepository(db)

    # Essai immédiat
    run = await asyncio.to_thread(run_repo.claim_next_adapter_ready, heartbeat_expiry_seconds=expiry)
    if run is not None:
        require_run_storage(request)
        db.commit()
        return RunResponse(
            id=run.id,
            campaign_id=run.campaign_id,
            execution_path=run.execution_path,
            adapter_type=run.adapter_type,
            status=run.status,
            execution_id=run.execution_id,
            heartbeat_at=run.heartbeat_at,
            reserved_at=run.reserved_at,
            completed_at=run.completed_at,
            created_at=run.created_at,
            run_snapshot_id=run.run_snapshot_id,
            experiment_id=run.experiment_id,
            experiment_order=run.experiment_order,
        )
    # Ferme la transaction ouverte par claim_next_adapter_ready (UPDATE + flush) avant
    # d'entrer dans la boucle. Sans ce commit, le verrou d'écriture SQLite reste ouvert
    # pendant tout le long-polling et bloque tout autre INSERT.
    db.commit()

    # Long-polling : polling toutes les 2s jusqu'à 30s
    # env_status (statut + fraîcheur) est re-vérifié à chaque itération.
    deadline = 30
    elapsed = 0
    while elapsed < deadline:
        await asyncio.sleep(2)
        require_run_storage(request)
        elapsed += 2
        _loop_row = await asyncio.to_thread(CheckpointRepository(db).get_env_status_row)
        if _loop_row is None or _loop_row.status != "healthy":
            _st = _loop_row.status if _loop_row else "absent"
            return JSONResponse(
                status_code=503,
                content={
                    "type": "https://waf-playground.local/errors/env-not-ready",
                    "title": "Environment Not Ready",
                    "status": 503,
                    "detail": f"Impossible de démarrer un run : environnement en état '{_st}'",
                },
            )
        try:
            from datetime import datetime as _dt2, timezone as _tz2
            _lu = datetime.fromisoformat(_loop_row.updated_at or "")
            if _lu.tzinfo is None:
                _lu = _lu.replace(tzinfo=_tz2.utc)
            if (datetime.now(_tz2.utc) - _lu).total_seconds() > _MAX_ENV_AGE_JOBS:
                return JSONResponse(
                    status_code=503,
                    content={
                        "type": "https://waf-playground.local/errors/env-not-ready",
                        "title": "Environment Not Ready",
                        "status": 503,
                        "detail": "Preuve env_status expirée en cours de long-polling. Relancer verify_integrity.",
                    },
                )
        except (ValueError, TypeError):
            return JSONResponse(
                status_code=503,
                content={
                    "type": "https://waf-playground.local/errors/env-not-ready",
                    "title": "Environment Not Ready",
                    "status": 503,
                    "detail": "Preuve env_status invalide en cours de long-polling.",
                },
            )
        run = await asyncio.to_thread(run_repo.claim_next_adapter_ready, heartbeat_expiry_seconds=expiry)
        if run is not None:
            require_run_storage(request)
            db.commit()
            return RunResponse(
                id=run.id,
                campaign_id=run.campaign_id,
                execution_path=run.execution_path,
                adapter_type=run.adapter_type,
                status=run.status,
                execution_id=run.execution_id,
                heartbeat_at=run.heartbeat_at,
                reserved_at=run.reserved_at,
                completed_at=run.completed_at,
                created_at=run.created_at,
                run_snapshot_id=run.run_snapshot_id,
                experiment_id=run.experiment_id,
                experiment_order=run.experiment_order,
            )
        # Libère le verrou d'écriture avant le prochain sleep.
        db.commit()

    return Response(status_code=204)


@router.post("/jobs/{run_id}/heartbeat",
             dependencies=[Depends(require_runner_token), Depends(require_run_storage)])
async def job_heartbeat(run_id: str, db: Session = Depends(get_db)):
    """Réinitialise heartbeat_at."""
    run_repo = RunRepository(db)
    try:
        run_repo.update_heartbeat(run_id)
        db.commit()
        return {"ok": True}
    except NotFoundError:
        return _not_found_response("Run", run_id, f"/api/jobs/{run_id}/heartbeat")


@router.post(
    "/jobs/{run_id}/results",
    response_model=ScenarioResultResponse,
    dependencies=[Depends(require_runner_token), Depends(require_run_storage)],
)
async def post_job_results(
    run_id: str,
    payload: ScenarioResultIn,
    db: Session = Depends(get_db),
):
    """Résultats partiels idempotents (via execution_id)."""
    run_repo = RunRepository(db)
    try:
        run_repo.get(run_id)
    except NotFoundError:
        return _not_found_response("Run", run_id, f"/api/jobs/{run_id}/results")

    result = run_repo.add_scenario_result(
        run_id=run_id,
        scenario_id=payload.scenario_id,
        execution_id=payload.execution_id,
        scenario_classification=payload.scenario_classification,
        waf_decision_observed=payload.waf_decision_observed,
        target_behavior_observed=payload.target_behavior_observed,
        observation_provenance=payload.observation_provenance,
        baseline_comparison=payload.baseline_comparison,
        sequence_number=payload.sequence_number,
    )
    db.commit()
    return ScenarioResultResponse(
        id=result.id,
        run_id=result.run_id,
        scenario_id=result.scenario_id,
        execution_id=result.execution_id,
        scenario_classification=result.scenario_classification,
        waf_decision_observed=result.waf_decision_observed,
        target_behavior_observed=result.target_behavior_observed,
        observation_provenance=result.observation_provenance,
        baseline_comparison=result.baseline_comparison,
        sequence_number=result.sequence_number,
        recorded_at=result.recorded_at,
    )


# ── Experiments ──────────────────────────────────────────────────────────────

@router.post("/experiments", response_model=ExperimentResponse, status_code=201)
async def create_experiment(payload: ExperimentCreate, db: Session = Depends(get_db)):
    """Crée une expérience avec sa liste ordonnée de runs."""
    exp_repo = ExperimentRepository(db)
    run_repo = RunRepository(db)

    exp = exp_repo.create(name=payload.name, description=payload.description)

    for order, run_spec in enumerate(payload.runs):
        run_repo.create(
            campaign_id=payload.campaign_id,
            adapter_type=run_spec.adapter_type,
            execution_path=run_spec.execution_path,
            experiment_id=exp.id,
            experiment_order=order,
        )

    db.commit()
    # Re-fetch pour avoir l'état post-commit
    exp = exp_repo.get(exp.id)
    return ExperimentResponse(
        id=exp.id,
        name=exp.name,
        description=exp.description,
        status=exp.status,
        created_at=exp.created_at,
        updated_at=exp.updated_at,
    )


@router.post("/experiments/{experiment_id}/start", response_model=ExperimentDetailResponse,
             dependencies=[Depends(require_observability_capacity)])
async def start_experiment(experiment_id: str, db: Session = Depends(get_db)):
    """Passe l'expérience en RUNNING, premier run en PENDING."""
    exp_repo = ExperimentRepository(db)
    run_repo = RunRepository(db)
    try:
        exp = exp_repo.update_status(experiment_id, "RUNNING")
    except NotFoundError:
        return _not_found_response("Experiment", experiment_id, f"/api/experiments/{experiment_id}/start")

    runs = exp_repo.list_runs(experiment_id)
    # Premier run → PENDING (déjà PENDING à la création, on s'assure)
    if runs:
        first = runs[0]
        if first.status == "PENDING":
            pass  # déjà correct
        else:
            run_repo.update_status(first.id, "PENDING")

    db.commit()
    exp = exp_repo.get(experiment_id)
    runs = exp_repo.list_runs(experiment_id)

    run_responses = [
        RunResponse(
            id=r.id,
            campaign_id=r.campaign_id,
            execution_path=r.execution_path,
            adapter_type=r.adapter_type,
            status=r.status,
            execution_id=r.execution_id,
            heartbeat_at=r.heartbeat_at,
            reserved_at=r.reserved_at,
            completed_at=r.completed_at,
            created_at=r.created_at,
            run_snapshot_id=r.run_snapshot_id,
            experiment_id=r.experiment_id,
            experiment_order=r.experiment_order,
        )
        for r in runs
    ]
    return ExperimentDetailResponse(
        id=exp.id,
        name=exp.name,
        description=exp.description,
        status=exp.status,
        created_at=exp.created_at,
        updated_at=exp.updated_at,
        runs=run_responses,
    )


@router.post("/experiments/{experiment_id}/cancel", response_model=ExperimentResponse)
async def cancel_experiment(experiment_id: str, db: Session = Depends(get_db)):
    exp_repo = ExperimentRepository(db)
    try:
        exp = exp_repo.update_status(experiment_id, "CANCELLED")
        db.commit()
        return ExperimentResponse(
            id=exp.id,
            name=exp.name,
            description=exp.description,
            status=exp.status,
            created_at=exp.created_at,
            updated_at=exp.updated_at,
        )
    except NotFoundError:
        return _not_found_response("Experiment", experiment_id, f"/api/experiments/{experiment_id}/cancel")


@router.get("/experiments/{experiment_id}", response_model=ExperimentDetailResponse)
async def get_experiment(experiment_id: str, db: Session = Depends(get_db)):
    exp_repo = ExperimentRepository(db)
    try:
        exp = exp_repo.get(experiment_id)
    except NotFoundError:
        return _not_found_response("Experiment", experiment_id, f"/api/experiments/{experiment_id}")

    runs = exp_repo.list_runs(experiment_id)
    run_responses = [
        RunResponse(
            id=r.id,
            campaign_id=r.campaign_id,
            execution_path=r.execution_path,
            adapter_type=r.adapter_type,
            status=r.status,
            execution_id=r.execution_id,
            heartbeat_at=r.heartbeat_at,
            reserved_at=r.reserved_at,
            completed_at=r.completed_at,
            created_at=r.created_at,
            run_snapshot_id=r.run_snapshot_id,
            experiment_id=r.experiment_id,
            experiment_order=r.experiment_order,
        )
        for r in runs
    ]
    return ExperimentDetailResponse(
        id=exp.id,
        name=exp.name,
        description=exp.description,
        status=exp.status,
        created_at=exp.created_at,
        updated_at=exp.updated_at,
        runs=run_responses,
    )


@router.get("/experiments/{experiment_id}/results", response_model=ExperimentResultsResponse)
async def get_experiment_results(experiment_id: str, db: Session = Depends(get_db)):
    """Résultats comparatifs entre runs de l'expérience."""
    exp_repo = ExperimentRepository(db)
    run_repo = RunRepository(db)

    try:
        exp_repo.get(experiment_id)
    except NotFoundError:
        return _not_found_response("Experiment", experiment_id, f"/api/experiments/{experiment_id}/results")

    runs = exp_repo.list_runs(experiment_id)

    # Collecte les résultats par run
    results_by_path: dict[str, list] = {}
    for run in runs:
        path = run.execution_path or run.id
        items, _ = run_repo.list_scenario_results(run.id, page=1, page_size=1000)
        results_by_path[path] = [
            {
                "scenario_id": r.scenario_id,
                "waf_decision_observed": r.waf_decision_observed,
                "scenario_classification": r.scenario_classification,
            }
            for r in items
        ]

    # Comparaisons A↔C, B↔C, A↔B
    comparisons: dict = {}
    paths = list(results_by_path.keys())
    for i in range(len(paths)):
        for j in range(i + 1, len(paths)):
            key = f"{paths[i]}↔{paths[j]}"
            comparisons[key] = {
                "left": paths[i],
                "right": paths[j],
                "left_count": len(results_by_path[paths[i]]),
                "right_count": len(results_by_path[paths[j]]),
            }

    return ExperimentResultsResponse(
        experiment_id=experiment_id,
        comparisons=comparisons,
    )


# ── Watchdog : interruption run (Q-WD-C4, Q-WD-C8) ─────────────────────────

from pydantic import BaseModel as _PydanticBase  # noqa: E402


class _InterruptPayload(_PydanticBase):
    reason: str = "watchdog-failed"


class _CompletePayload(_PydanticBase):
    status: str = "COMPLETED"   # "COMPLETED" ou "FAILED"


@router.post(
    "/runs/{run_id}/complete",
    response_model=RunResponse,
    dependencies=[Depends(require_runner_token)],
)
async def complete_run(
    run_id: str,
    payload: _CompletePayload,
    db: Session = Depends(get_db),
):
    """RUNNING → COMPLETED ou FAILED (runner uniquement, bearer token requis).

    - payload.status : "COMPLETED" (défaut) ou "FAILED".
    - Si le run est déjà dans un état terminal, retourne 409.
    - L'expérience parente passe en COMPLETED si tous ses runs sont terminaux.
    """
    if payload.status not in {"COMPLETED", "FAILED"}:
        raise HTTPException(status_code=422, detail="status doit être 'COMPLETED' ou 'FAILED'")

    run_repo = RunRepository(db)
    exp_repo = ExperimentRepository(db)

    try:
        run = run_repo.get(run_id)
    except NotFoundError:
        return _not_found_response("Run", run_id, f"/api/runs/{run_id}/complete")

    if run.status != "RUNNING":
        return JSONResponse(
            status_code=409,
            media_type="application/problem+json",
            content={
                "type": "https://waf-playground.local/errors/conflict",
                "title": "Conflict",
                "status": 409,
                "detail": (
                    f"Run {run_id} ne peut pas être complété : "
                    f"état actuel '{run.status}', état requis 'RUNNING'"
                ),
            },
        )

    updated = run_repo.complete_run(run_id, payload.status)
    db.flush()

    # Passe l'expérience parente en COMPLETED si elle est RUNNING.
    if updated.experiment_id:
        try:
            exp = exp_repo.get(updated.experiment_id)
            if exp.status == "RUNNING":
                exp_repo.update_status(updated.experiment_id, "COMPLETED")
        except NotFoundError:
            pass

    db.commit()

    return RunResponse(
        id=updated.id,
        campaign_id=updated.campaign_id,
        execution_path=updated.execution_path,
        adapter_type=updated.adapter_type,
        status=updated.status,
        execution_id=updated.execution_id,
        heartbeat_at=updated.heartbeat_at,
        reserved_at=updated.reserved_at,
        completed_at=updated.completed_at,
        created_at=updated.created_at,
        run_snapshot_id=updated.run_snapshot_id,
        experiment_id=updated.experiment_id,
        experiment_order=updated.experiment_order,
    )


@router.post(
    "/runs/{run_id}/interrupt",
    response_model=RunResponse,
    dependencies=[Depends(require_runner_token)],
)
async def interrupt_run(
    run_id: str,
    payload: _InterruptPayload,
    db: Session = Depends(get_db),
):
    """RUNNING → INTERRUPTED (watchdog only, bearer token requis).

    - Les ScenarioResult existants sont conservés (aucune suppression).
    - L'expérience parente passe en INTERRUPTED si elle est RUNNING.
    - Pas de retransition automatique INTERRUPTED → quoi que ce soit.
    - Si le run est déjà dans un état terminal, retourne 409.
    """
    run_repo = RunRepository(db)
    exp_repo = ExperimentRepository(db)

    try:
        run = run_repo.get(run_id)
    except NotFoundError:
        return _not_found_response("Run", run_id, f"/api/runs/{run_id}/interrupt")

    # Seule la transition RUNNING → INTERRUPTED est autorisée (C5).
    if run.status != "RUNNING":
        return JSONResponse(
            status_code=409,
            media_type="application/problem+json",
            content={
                "type": "https://waf-playground.local/errors/conflict",
                "title": "Conflict",
                "status": 409,
                "detail": (
                    f"Run {run_id} ne peut pas être interrompu : "
                    f"état actuel '{run.status}', état requis 'RUNNING'"
                ),
            },
        )

    updated = run_repo.update_status(run_id, "INTERRUPTED")
    db.flush()

    # Passe l'expérience parente en INTERRUPTED si elle est RUNNING.
    if updated.experiment_id:
        try:
            exp = exp_repo.get(updated.experiment_id)
            if exp.status == "RUNNING":
                exp_repo.update_status(updated.experiment_id, "INTERRUPTED")
        except NotFoundError:
            pass

    db.commit()

    return RunResponse(
        id=updated.id,
        campaign_id=updated.campaign_id,
        execution_path=updated.execution_path,
        adapter_type=updated.adapter_type,
        status=updated.status,
        execution_id=updated.execution_id,
        heartbeat_at=updated.heartbeat_at,
        reserved_at=updated.reserved_at,
        completed_at=updated.completed_at,
        created_at=updated.created_at,
        run_snapshot_id=updated.run_snapshot_id,
        experiment_id=updated.experiment_id,
        experiment_order=updated.experiment_order,
    )


# ── Watchdog alert ────────────────────────────────────────────────────────────

_WATCHDOG_ALERT_TOKEN = os.environ.get("WATCHDOG_ALERT_TOKEN", "")


class _WatchdogAlertPayload(_PydanticBase):
    incident_id: str = ""   # UUID N1 — vide pour les appels hors-incident (compat. existante)
    reason: str = ""


@router.post("/watchdog/alert", status_code=200)
async def watchdog_alert(
    payload: _WatchdogAlertPayload = _WatchdogAlertPayload(),
    db: Session = Depends(get_db),
    request: Request = None,
):
    """Reçoit une alerte du watchdog hôte.

    Sans incident_id : force env_status=needs-verification (comportement existant).
    Avec incident_id  : idempotent via registre watchdog_incidents.
      - Premier appel  : interrompt les runs RUNNING, force needs-verification,
                         enregistre l'incident. Transaction unique (middleware).
      - Appels suivants avec le même incident_id : sans effet, retourne 200.

    Authentification : header X-Watchdog-Token = WATCHDOG_ALERT_TOKEN (si configuré).
    Sans token configuré, l'endpoint refuse toutes les requêtes (fail-secure).
    """
    if not _WATCHDOG_ALERT_TOKEN:
        return JSONResponse(status_code=503, content={"detail": "WATCHDOG_ALERT_TOKEN non configuré"})
    token = (request.headers.get("X-Watchdog-Token") or "")
    if token != _WATCHDOG_ALERT_TOKEN:
        return JSONResponse(status_code=401, content={"detail": "Token watchdog invalide"})

    from backend.infrastructure.repositories.checkpoint_repository import CheckpointRepository
    from backend.infrastructure.db.models import Run as RunModel, Experiment as ExpModel
    from backend.infrastructure.db.models import WatchdogIncident

    repo = CheckpointRepository(db)

    # ── Chemin sans incident_id : comportement existant ──────────────────────
    if not payload.incident_id:
        repo.set_env_status("needs-verification")
        # Pas de db.commit() : le middleware AuditMiddleware commit la transaction.
        return {"ok": True, "env_status": "needs-verification"}

    # ── Chemin avec incident_id : idempotence via registre ───────────────────
    existing = db.get(WatchdogIncident, payload.incident_id)
    if existing is not None:
        # Incident déjà traité — retourner sans aucune mutation.
        return {"ok": True, "env_status": repo.get_env_status()}

    # Premier traitement : interrompre les runs RUNNING.
    running_runs = (
        db.query(RunModel).filter(RunModel.status == "RUNNING").all()
    )
    interrupted_count = 0
    for run in running_runs:
        run.status = "INTERRUPTED"
        db.flush()
        # Interrompre l'expérience parente si elle est RUNNING.
        if run.experiment_id:
            exp = db.get(ExpModel, run.experiment_id)
            if exp is not None and exp.status == "RUNNING":
                exp.status = "INTERRUPTED"
                db.flush()
        interrupted_count += 1

    # Forcer needs-verification.
    repo.set_env_status("needs-verification")

    # Enregistrer l'incident (contrainte PRIMARY KEY garantit l'unicité).
    db.add(WatchdogIncident(
        incident_id=payload.incident_id,
        reason=payload.reason or "",
        runs_interrupted=interrupted_count,
    ))
    db.flush()

    # Pas de db.commit() : le middleware AuditMiddleware commit la transaction.
    return {"ok": True, "env_status": "needs-verification"}
