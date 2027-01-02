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
from backend.api.routers.waf_config import (
    read_current_waf_config_data, _get_pending_intent,
    _get_waf_uncertain, _get_waf_ack_volume_path,
)
from core.domain.exceptions import NotFoundError, ConflictError
from typing import Optional

router = APIRouter(tags=["experiments"])


# ── Corpus de scénarios avec détails HTTP (pour la réponse /api/jobs) ────────
# Le runner lit job["snapshot"]["scenarios"] pour savoir quoi envoyer au WAF.
# Ce corpus correspond aux 15 scénarios du catalogue GET /api/scenarios.

_SCENARIO_CORPUS: list[dict] = [
    {
        "id": "WAF-BENIGN-001",
        "classification": "benign",
        "method": "GET",
        "path": "/lab/http",
        "headers": {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"},
        "body": None,
    },
    {
        "id": "WAF-BENIGN-002",
        "classification": "benign",
        "method": "POST",
        "path": "/lab/http",
        "headers": {"Content-Type": "application/json"},
        "body": '{"name": "alice", "query": "hello world"}',
    },
    {
        "id": "WAF-BENIGN-003",
        "classification": "benign",
        "method": "GET",
        "path": "/lab/sql?page=1&limit=10",
        "headers": {},
        "body": None,
    },
    {
        "id": "WAF-AMBIG-001",
        "classification": "ambiguous",
        "method": "GET",
        "path": "/lab/http",
        "headers": {"User-Agent": "sqlmap/1.7.9#stable (https://sqlmap.org)"},
        "body": None,
    },
    {
        "id": "WAF-AMBIG-002",
        "classification": "ambiguous",
        "method": "POST",
        "path": "/lab/sql",
        "headers": {"Content-Type": "application/json"},
        "body": '{"username": "robert", "query": "SELECT my preferences"}',
    },
    {
        "id": "WAF-NORM-001",
        "classification": "malicious",
        "method": "GET",
        "path": "/.%67it/config",
        "headers": {},
        "body": None,
    },
    {
        "id": "WAF-NORM-002",
        "classification": "ambiguous",
        "method": "GET",
        "path": "/%2e%67it/config",
        "headers": {},
        "body": None,
    },
    {
        "id": "WAF-NORM-003",
        "classification": "malicious",
        "method": "GET",
        "path": "/lab/files/./../../etc/passwd",
        "headers": {},
        "body": None,
    },
    {
        "id": "WAF-PATH-001",
        "classification": "malicious",
        "method": "GET",
        "path": "/lab/files/../../../etc/passwd",
        "headers": {},
        "body": None,
    },
    {
        "id": "WAF-PATH-002",
        "classification": "malicious",
        "method": "GET",
        "path": "/lab/files/../../../../etc/passwd%00.jpg",
        "headers": {},
        "body": None,
    },
    {
        "id": "WAF-SQLI-001",
        "classification": "malicious",
        "method": "GET",
        "path": "/lab/sql?id=1%27%20OR%20%271%27%3D%271",
        "headers": {},
        "body": None,
    },
    {
        "id": "WAF-SQLI-002",
        "classification": "malicious",
        "method": "POST",
        "path": "/lab/sql",
        "headers": {"Content-Type": "application/json"},
        "body": '{"id": "1; DROP TABLE users; --"}',
    },
    {
        "id": "WAF-SQLI-003",
        "classification": "malicious",
        "method": "GET",
        "path": "/lab/sql?id=1%27%20AND%20SLEEP(5)--",
        "headers": {},
        "body": None,
    },
    {
        "id": "WAF-XSS-001",
        "classification": "malicious",
        "method": "GET",
        "path": "/lab/xss?q=%3Cscript%3Ealert%28%27xss%27%29%3C%2Fscript%3E",
        "headers": {},
        "body": None,
    },
    {
        "id": "WAF-XSS-002",
        "classification": "malicious",
        "method": "POST",
        "path": "/lab/xss",
        "headers": {"Content-Type": "application/json"},
        "body": '{"comment": "<img src=x onerror=alert(1)>"}',
    },
]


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
    import json as _json

    # Valide les scenario_ids contre le corpus connu (D-32)
    _valid_ids = {s["id"] for s in _SCENARIO_CORPUS}
    scenario_ids = payload.scenario_ids
    if not scenario_ids:
        return JSONResponse(
            status_code=422,
            media_type="application/problem+json",
            content={
                "type": "https://waf-playground.local/errors/validation",
                "title": "Unprocessable Entity",
                "status": 422,
                "detail": "Le corpus ne peut pas être vide : sélectionner au moins 1 scénario.",
            },
        )
    _invalid = [sid for sid in scenario_ids if sid not in _valid_ids]
    if _invalid:
        return JSONResponse(
            status_code=422,
            media_type="application/problem+json",
            content={
                "type": "https://waf-playground.local/errors/validation",
                "title": "Unprocessable Entity",
                "status": 422,
                "detail": f"Scénarios inconnus ou non validés : {_invalid}",
            },
        )

    corpus_json = _json.dumps(scenario_ids)
    repo = CampaignRepository(db)
    try:
        c = repo.create(name=payload.name, description=payload.description, type=payload.type, corpus_scenario_ids=corpus_json)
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
        _waf_meta = ["WAF_IMAGE_DIGEST", "WAF_ADAPTER_VERSION", "WAF_CRS_VERSION"]
        _common_meta = ["TARGET_IMAGE_DIGEST", "SCENARIO_CORPUS_HASH", "RUNTIME_PROFILE"]
        _required_meta = (_common_meta if current.adapter_type == "none" else _waf_meta + _common_meta)
        _missing = [k for k in _required_meta if not _os.environ.get(k)]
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
        run, snapshot = run_repo.transition_to_adapter_ready(run_id, config_data=read_current_waf_config_data())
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
            target_mode=run.target_mode,
        )
    except NotFoundError:
        return _not_found_response("Run", run_id, f"/api/runs/{run_id}/adapter-ready")


# ── Jobs runner ──────────────────────────────────────────────────────────────

@router.get("/jobs", dependencies=[Depends(require_runner_token)])
async def poll_jobs(request: Request, db: Session = Depends(get_db)):
    """Long-polling (timeout 30s) : retourne un run ADAPTER_READY ou 204."""
    require_run_storage(request)

    expiry = settings.heartbeat_expiry_seconds
    run_repo = RunRepository(db)

    def _job_response(run) -> JSONResponse:
        """Construit la réponse job avec le corpus de scénarios pour le runner."""
        data = RunResponse(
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
            target_mode=run.target_mode,
        ).model_dump(mode="json")
        # Playground : corpus = 1 scénario depuis ScenarioVersion
        from backend.infrastructure.db.models import Campaign as CampaignModel, ScenarioVersion as ScenarioVersionModel
        import json as _json
        campaign = db.get(CampaignModel, run.campaign_id)
        if campaign and getattr(campaign, 'type', 'technical') == 'playground' and run.corpus_hash:
            sv = db.get(ScenarioVersionModel, run.corpus_hash)
            if sv:
                try:
                    payload = _json.loads(sv.payload_data)
                    target_snapshot = payload.get("target_snapshot", {})
                    waf_vhost = target_snapshot.get("waf_vhost", "")
                    baseline_url = target_snapshot.get("baseline_url", "")
                    scenario: dict = {
                        "id": sv.scenario_id,
                        "classification": "playground",
                        "method": payload.get("method", "GET"),
                        "path": payload.get("path", "/"),
                        "headers": payload.get("headers") or {},
                        "body": payload.get("body"),
                    }
                    # LOT-12 F38 : waf_vhost et baseline_url au niveau snapshot
                    # (lus par le runner via snapshot.get("waf_vhost") / snapshot.get("baseline_url"))
                    snap: dict = {"scenarios": [scenario]}
                    if waf_vhost:
                        snap["waf_vhost"] = waf_vhost
                    if baseline_url:
                        snap["baseline_url"] = baseline_url
                    data["snapshot"] = snap
                    return JSONResponse(content=data)
                except (ValueError, KeyError):
                    pass
        # Campagne technique : filtre le corpus par la sélection de l'apprenant
        corpus = _SCENARIO_CORPUS
        if campaign and getattr(campaign, 'corpus_scenario_ids', None):
            try:
                selected = set(_json.loads(campaign.corpus_scenario_ids))
                filtered = [s for s in _SCENARIO_CORPUS if s["id"] in selected]
                if filtered:
                    corpus = filtered
            except (ValueError, TypeError):
                pass
        data["snapshot"] = {"scenarios": corpus}
        return JSONResponse(content=data)

    # Essai immédiat
    run = await asyncio.to_thread(run_repo.claim_next_adapter_ready, heartbeat_expiry_seconds=expiry)
    if run is not None:
        require_run_storage(request)
        db.commit()
        return _job_response(run)
    # Ferme la transaction ouverte par claim_next_adapter_ready (UPDATE + flush) avant
    # d'entrer dans la boucle. Sans ce commit, le verrou d'écriture SQLite reste ouvert
    # pendant tout le long-polling et bloque tout autre INSERT.
    db.commit()

    # Long-polling : polling toutes les 2s jusqu'à 30s
    deadline = 30
    elapsed = 0
    while elapsed < deadline:
        await asyncio.sleep(2)
        require_run_storage(request)
        elapsed += 2
        run = await asyncio.to_thread(run_repo.claim_next_adapter_ready, heartbeat_expiry_seconds=expiry)
        if run is not None:
            require_run_storage(request)
            db.commit()
            return _job_response(run)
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


from pydantic import BaseModel as _PBM2
from pydantic import ConfigDict as _CD2
from typing import Any as _Any


class _ResultIn(_PBM2):
    """Schéma d'entrée pour les résultats partiels du runner (snake_case, valeurs Any).

    Remplace ScenarioResultIn pour le endpoint POST /jobs/{run_id}/results :
    - Le runner envoie des clés snake_case (populate_by_name=True + pas d'alias_generator).
    - target_behavior_observed et baseline_comparison sont des dicts côté runner (Any).
    """
    model_config = _CD2(extra="ignore")
    scenario_id: str
    execution_id: str
    scenario_classification: Optional[str] = None
    waf_decision_observed: Optional[str] = None
    target_behavior_observed: Optional[_Any] = None
    observation_provenance: Optional[str] = None
    baseline_comparison: Optional[_Any] = None
    sequence_number: Optional[int] = None


@router.post(
    "/jobs/{run_id}/results",
    response_model=ScenarioResultResponse,
    dependencies=[Depends(require_runner_token), Depends(require_run_storage)],
)
async def post_job_results(
    run_id: str,
    payload: _ResultIn,
    db: Session = Depends(get_db),
):
    """Résultats partiels idempotents (via execution_id)."""
    run_repo = RunRepository(db)
    try:
        run_repo.get(run_id)
    except NotFoundError:
        return _not_found_response("Run", run_id, f"/api/jobs/{run_id}/results")

    import json as _json

    def _to_str(v):
        if v is None or isinstance(v, str):
            return v
        return _json.dumps(v)

    # La contrainte unique est (run_id, execution_id).
    # Le runner envoie le même execution_id pour tous les scénarios d'un run :
    # on dérive une clé par scénario pour permettre 1 résultat par scenario_id.
    _derived_exec_id = (
        f"{payload.execution_id}_{payload.scenario_id}"
        if payload.execution_id
        else payload.scenario_id
    )

    result = run_repo.add_scenario_result(
        run_id=run_id,
        scenario_id=payload.scenario_id,
        execution_id=_derived_exec_id,
        scenario_classification=payload.scenario_classification,
        waf_decision_observed=payload.waf_decision_observed,
        target_behavior_observed=_to_str(payload.target_behavior_observed),
        observation_provenance=payload.observation_provenance,
        baseline_comparison=_to_str(payload.baseline_comparison),
        sequence_number=payload.sequence_number,
    )
    # Créer un TestExecution lié au ScenarioResult pour permettre au collecteur
    # de corréler les événements natifs WAF via X-Correlation-ID.
    # La clé de corrélation est identique à _derived_exec_id car le runner envoie
    # X-Correlation-ID: {execution_id}_{scenario_id} dans sa requête WAF.
    # Le séparateur _ est requis par _IDENTIFIER ([a-zA-Z0-9_-]) dans collector_events.py.
    from backend.infrastructure.db.models import TestExecution as _TE, utcnow as _now
    _existing_te = db.query(_TE).filter_by(correlation_id=_derived_exec_id).first()
    if _existing_te is None:
        _te = _TE(
            run_id=run_id,
            scenario_result_id=result.id,
            correlation_id=_derived_exec_id,
            sequence_number=payload.sequence_number or 0,
            status="completed",
            started_at=_now(),
            completed_at=_now(),
        )
        db.add(_te)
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
        # Chemin C : adapter_type=None → sentinel "none" (DB NOT NULL, pas de migration)
        effective_adapter = run_spec.adapter_type if run_spec.adapter_type is not None else "none"
        create_kwargs: dict = dict(
            campaign_id=payload.campaign_id,
            adapter_type=effective_adapter,
            execution_path=run_spec.execution_path,
            experiment_id=exp.id,
            experiment_order=order,
        )
        # target_mode ajouté dans run_repository.py par bcfefbf ;
        # l'image déployée peut être antérieure — on l'inclut seulement si supporté.
        if run_spec.target_mode is not None:
            try:
                run_repo.create(**create_kwargs, target_mode=run_spec.target_mode)
            except TypeError:
                run_repo.create(**create_kwargs)
        else:
            run_repo.create(**create_kwargs)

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
    """Passe l'expérience en RUNNING, premier run en PENDING, puis tente ADAPTER_READY."""
    # Vérifier qu'aucune saga INTENT n'est en cours (F-RLB-CONC)
    pending = _get_pending_intent(db)
    if pending:
        return JSONResponse(
            status_code=409,
            media_type="application/problem+json",
            content={
                "type": "https://waf-playground.local/errors/409",
                "title": "Error",
                "status": 409,
                "detail": f"Cannot start experiment: WAF tuning operation {pending.id} in progress (INTENT)",
            },
        )
    # Vérifier que la config WAF n'est pas en état incertain (COMPENSATION_FAILED sans rétablissement)
    uncertain = _get_waf_uncertain(db, _get_waf_ack_volume_path())
    if uncertain:
        return JSONResponse(
            status_code=409,
            media_type="application/problem+json",
            content={
                "type": "https://waf-playground.local/errors/409",
                "title": "Error",
                "status": 409,
                "detail": (
                    f"Cannot start experiment: WAF config uncertain "
                    f"(COMPENSATION_FAILED op_id={uncertain.id}). "
                    "Apply a known config to recover before running experiments."
                ),
            },
        )

    exp_repo = ExperimentRepository(db)
    run_repo = RunRepository(db)
    try:
        exp = exp_repo.update_status(experiment_id, "RUNNING")
    except NotFoundError:
        return _not_found_response("Experiment", experiment_id, f"/api/experiments/{experiment_id}/start")

    runs = exp_repo.list_runs(experiment_id)
    # Propagate RUNNING to parent campaign
    if runs and runs[0].campaign_id:
        camp_repo = CampaignRepository(db)
        try:
            camp_repo.update_status(runs[0].campaign_id, "RUNNING")
        except NotFoundError:
            pass
    # Premier run → PENDING (déjà PENDING à la création, on s'assure)
    if runs:
        first = runs[0]
        _was_pending = first.status == "PENDING"
        if not _was_pending:
            run_repo.update_status(first.id, "PENDING")

        # Auto-transition PENDING → ADAPTER_READY.
        # Le run reste PENDING si la transition échoue (métadonnées manquantes, etc.).
        if _was_pending and first.run_snapshot_id is None:
            try:
                run_repo.transition_to_adapter_ready(first.id, config_data=read_current_waf_config_data())
            except Exception:
                pass  # Silencieux : le run reste PENDING si la transition échoue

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
            target_mode=r.target_mode,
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


@router.get("/runs/{run_id}/snapshot", response_model=RunSnapshotResponse)
async def get_run_snapshot(run_id: str, db: Session = Depends(get_db)):
    """Retourne le snapshot immuable d'un run ADAPTER_READY ou terminal (F-tâche F)."""
    from backend.infrastructure.db.models import Run as RunModel, RunSnapshot as RunSnapshotModel
    run = db.get(RunModel, run_id)
    if run is None:
        return _not_found_response("Run", run_id, f"/api/runs/{run_id}/snapshot")
    if run.run_snapshot_id is None:
        return JSONResponse(
            status_code=404,
            content={
                "type": "https://waf-playground.local/errors/not-found",
                "title": "Not Found",
                "status": 404,
                "detail": f"Run {run_id} n'a pas encore de snapshot (état : {run.status})",
                "instance": f"/api/runs/{run_id}/snapshot",
            },
        )
    snapshot = db.get(RunSnapshotModel, run.run_snapshot_id)
    if snapshot is None:
        return _not_found_response("RunSnapshot", run.run_snapshot_id, f"/api/runs/{run_id}/snapshot")
    return RunSnapshotResponse(
        id=snapshot.id,
        run_id=snapshot.run_id,
        adapter_type=snapshot.adapter_type,
        adapter_version=snapshot.adapter_version,
        crs_version=snapshot.crs_version,
        waf_image_digest=snapshot.waf_image_digest,
        target_image_digest=snapshot.target_image_digest,
        scenario_corpus_hash=snapshot.scenario_corpus_hash,
        runtime_profile=snapshot.runtime_profile,
        config_data=snapshot.config_data,
        target_mode=snapshot.target_mode,
        created_at=snapshot.created_at,
    )


@router.get("/orchestrator/status")
async def get_orchestrator_status():
    """Mode de l'orchestrateur : auto (flag présent) ou manual (tâche A)."""
    import os as _os
    mode = "auto" if _os.path.exists("/run/waf-orchestrator-auto") else "manual"
    return {"mode": mode}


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
            target_mode=r.target_mode,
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
    from backend.services.run_evaluation import _completeness, _evaluate_persisted_run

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

    # Métriques évaluées par run (champ additionnel, non-breaking)
    evaluated_results = []
    for run in runs:
        eval_result = _evaluate_persisted_run(db, run.id, execution_path=run.execution_path)
        data_completeness = _completeness(db, run.id)["data_completeness"]
        metrics = {k: v for k, v in eval_result.items() if k != "verdicts"}
        evaluated_results.append({
            "run_id": run.id,
            "execution_path": run.execution_path,
            "adapter_type": run.adapter_type,
            "metrics": metrics,
            "data_completeness": data_completeness,
        })

    return ExperimentResultsResponse(
        experiment_id=experiment_id,
        comparisons=comparisons,
        evaluated_results=evaluated_results,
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

    # Avance l'expérience parente : runs séquentiels (experiment_order).
    if updated.experiment_id:
        try:
            exp = exp_repo.get(updated.experiment_id)
            if exp.status == "RUNNING":
                # Chercher le prochain run PENDING dans l'expérience (order supérieur).
                from sqlalchemy import select as _select
                from backend.infrastructure.db.models import Run as _Run
                next_run = db.scalar(
                    _select(_Run)
                    .where(
                        _Run.experiment_id == updated.experiment_id,
                        _Run.status == "PENDING",
                        _Run.experiment_order > (updated.experiment_order or 0),
                    )
                    .order_by(_Run.experiment_order)
                    .limit(1)
                )
                if next_run is not None:
                    # Avancer le prochain run vers ADAPTER_READY.
                    try:
                        run_repo.transition_to_adapter_ready(next_run.id, config_data=read_current_waf_config_data())
                    except Exception:
                        pass  # Le run reste PENDING si la transition échoue.
                else:
                    # Tous les runs sont terminaux : clore l'expérience.
                    exp_repo.update_status(updated.experiment_id, "COMPLETED")
                    if updated.campaign_id:
                        camp_repo = CampaignRepository(db)
                        try:
                            camp_repo.update_status(updated.campaign_id, payload.status)
                        except NotFoundError:
                            pass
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
        target_mode=updated.target_mode,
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
                if updated.campaign_id:
                    camp_repo = CampaignRepository(db)
                    try:
                        camp_repo.update_status(updated.campaign_id, "INTERRUPTED")
                    except NotFoundError:
                        pass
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
        target_mode=updated.target_mode,
    )
