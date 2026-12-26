"""Router LOT-10 : HTTP Playground.

Endpoints :
    POST   /api/playground/shots               — crée un shot (ScenarioVersion + Run)
    GET    /api/playground/shots?limit=N       — historique shots visibles
    GET    /api/playground/shots/{run_id}      — résultat complet d'un shot
    DELETE /api/playground/shots/{run_id}      — soft delete (hidden=True)
    GET    /api/playground/storage             — métriques de stockage
"""
from __future__ import annotations

import json
import uuid
from typing import Optional, Any

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session
from sqlalchemy import func, select as sa_select, text as sa_text

from backend.infrastructure.db.session import get_db
from backend.infrastructure.db.models import (
    Campaign as CampaignModel,
    NormalizedEvent as NormalizedEventModel,
    Run as RunModel,
    ScenarioVersion as ScenarioVersionModel,
    ScenarioResult as ScenarioResultModel,
)
from backend.infrastructure.repositories.campaign_repository import CampaignRepository
from backend.infrastructure.repositories.run_repository import RunRepository
from backend.api.routers.campaigns import require_observability_capacity
from core.domain.exceptions import NotFoundError, ConflictError

router = APIRouter(tags=["playground"])

_PLAYGROUND_CAMPAIGN_NAME = "__playground__"
_MAX_BODY_BYTES = 65536  # 64 Ko


def _problem(status: int, detail: str, type_slug: str = "validation-error") -> JSONResponse:
    return JSONResponse(
        status_code=status,
        media_type="application/problem+json",
        content={
            "type": f"https://waf-playground.local/errors/{type_slug}",
            "title": "Error",
            "status": status,
            "detail": detail,
        },
    )


# ── Schémas ───────────────────────────────────────────────────────────────────

class ShotCreate(BaseModel):
    method: str = Field(..., pattern="^(GET|POST|PUT|DELETE|PATCH)$")
    path: str = Field(..., min_length=1, max_length=2048)
    headers: Optional[dict[str, str]] = None
    body: Optional[str] = None
    target_id: str = "default"

    @field_validator("path")
    @classmethod
    def path_must_be_relative(cls, v: str) -> str:
        if v.startswith(("http://", "https://", "//")):
            raise ValueError("Le chemin doit être relatif (pas une URL absolue)")
        return v


class ShotCreatedResponse(BaseModel):
    run_id: str


class ScenarioResultOut(BaseModel):
    id: str
    scenario_id: str
    execution_id: str
    waf_decision_observed: Optional[str]
    target_behavior_observed: Optional[Any]
    baseline_comparison: Optional[Any]
    observation_provenance: Optional[str]
    sequence_number: Optional[int]
    recorded_at: str


class WafEventOut(BaseModel):
    id: str
    event_type: str
    detection_status: Optional[str]
    action: Optional[str]
    provenance: Optional[str]
    rule_id_normalized: Optional[str]
    severity_normalized: Optional[str]
    waf_mode: Optional[str]
    normalized_at: str


class ShotDetailResponse(BaseModel):
    run_id: str
    status: str
    created_at: str
    completed_at: Optional[str]
    method: str
    path: str
    headers: Optional[dict]
    body: Optional[str]
    results: list[ScenarioResultOut]
    waf_events: list[WafEventOut]
    waf_verdict: Optional[str]  # Verdict natif (audit log WAF) : blocked/detected/unknown ; null si absent


class ShotListItem(BaseModel):
    run_id: str
    status: str
    created_at: str
    method: str
    path: str
    waf_decision: Optional[str]


class ShotListResponse(BaseModel):
    items: list[ShotListItem]
    total: int


class StorageResponse(BaseModel):
    shots_visible: int
    shots_hidden: int
    shots_total: int
    scenario_results_count: int
    scenario_versions_count: int


# ── Helpers ───────────────────────────────────────────────────────────────────

def _get_active_adapter_type(db: Session) -> str:
    """Retourne le type de l'adaptateur actif, ou 'modsecurity-crs' par défaut."""
    from backend.infrastructure.db.models import Adapter as AdapterModel
    adapter = (
        db.query(AdapterModel)
        .filter(AdapterModel.is_active == True)
        .first()
    )
    if adapter:
        return adapter.adapter_type
    return "modsecurity-crs"


def _get_or_create_playground_campaign(db: Session) -> CampaignModel:
    """Singleton __playground__ (type='playground')."""
    obj = db.query(CampaignModel).filter(CampaignModel.name == _PLAYGROUND_CAMPAIGN_NAME).first()
    if obj is not None:
        return obj
    from sqlalchemy.exc import IntegrityError
    obj = CampaignModel(name=_PLAYGROUND_CAMPAIGN_NAME, status="RUNNING", type="playground")
    db.add(obj)
    try:
        db.flush()
        db.refresh(obj)
    except IntegrityError:
        db.rollback()
        obj = db.query(CampaignModel).filter(CampaignModel.name == _PLAYGROUND_CAMPAIGN_NAME).first()
    return obj


def _scenario_version_id_from_run(db: Session, run_obj: RunModel) -> Optional[ScenarioVersionModel]:
    if not run_obj.corpus_hash:
        return None
    return db.get(ScenarioVersionModel, run_obj.corpus_hash)


def _parse_payload(sv: ScenarioVersionModel) -> dict:
    try:
        return json.loads(sv.payload_data)
    except (ValueError, TypeError):
        return {}


# ── Routes ────────────────────────────────────────────────────────────────────

@router.post(
    "/playground/shots",
    response_model=ShotCreatedResponse,
    status_code=201,
    dependencies=[Depends(require_observability_capacity)],
)
async def create_shot(payload: ShotCreate, request: Request, db: Session = Depends(get_db)):
    """Crée un shot Playground : 1 ScenarioVersion + 1 Run sur __playground__."""
    # Validation taille corps
    if payload.body is not None and len(payload.body.encode("utf-8")) > _MAX_BODY_BYTES:
        return _problem(413, "Corps trop volumineux (limite 64 Ko)", "payload-too-large")

    # Résolution de la target depuis le catalogue (F38)
    catalogue = request.app.state.target_catalogue
    target = catalogue.get(payload.target_id)
    if target is None or not target.enabled:
        return _problem(400, f"Target inconnue ou désactivée : {payload.target_id!r}", "unknown-target")

    # Snapshot immuable de la target (stocké dans payload_data pour traçabilité)
    target_snapshot = {
        "target_id": target.id,
        "target_name": target.name,
        "waf_vhost": target.waf_vhost,
        "baseline_url": target.baseline_url,
        "image": target.image,
        "version": target.version,
    }

    adapter_type = _get_active_adapter_type(db)
    campaign = _get_or_create_playground_campaign(db)

    # ScenarioVersion (category='playground')
    scenario_id = str(uuid.uuid4())
    payload_data = json.dumps({
        "method": payload.method,
        "path": payload.path,
        "headers": payload.headers or {},
        "body": payload.body,
        "target_snapshot": target_snapshot,
    })
    # content_hash = hash du payload_data pour respecter la contrainte modèle
    import hashlib
    content_hash = hashlib.sha256(payload_data.encode()).hexdigest()

    sv = ScenarioVersionModel(
        scenario_id=scenario_id,
        version="playground",
        content_hash=content_hash,
        category="playground",
        difficulty=None,
        objective="Playground shot — exploration libre",
        expected_behavior="Résultat dual-path WAF + baseline",
        payload_data=payload_data,
        owasp_ref=None,
    )
    db.add(sv)
    db.flush()
    db.refresh(sv)

    # Run sur __playground__, corpus_hash = scenario_version.id
    run_obj = RunModel(
        campaign_id=campaign.id,
        adapter_type=adapter_type,
        execution_path="A",
        corpus_hash=sv.id,  # pointeur vers ScenarioVersion
        status="PENDING",
    )
    db.add(run_obj)
    db.flush()
    db.refresh(run_obj)

    # Auto-transition PENDING → ADAPTER_READY pour que le runner pick it up
    import os as _os
    _missing = [k for k in (
        "WAF_IMAGE_DIGEST", "TARGET_IMAGE_DIGEST", "SCENARIO_CORPUS_HASH",
        "WAF_ADAPTER_VERSION", "WAF_CRS_VERSION", "RUNTIME_PROFILE",
    ) if not _os.environ.get(k)]
    if not _missing:
        from backend.infrastructure.repositories.run_repository import RunRepository as RR
        run_repo = RR(db)
        try:
            run_repo.transition_to_adapter_ready(run_obj.id)
        except Exception:
            pass  # reste PENDING, le runner le prendra quand même

    db.commit()
    return ShotCreatedResponse(run_id=run_obj.id)


@router.get("/playground/shots", response_model=ShotListResponse)
async def list_shots(limit: int = 20, db: Session = Depends(get_db)):
    """Historique des shots visibles (hidden=False), tri created_at DESC."""
    campaign = db.query(CampaignModel).filter(CampaignModel.name == _PLAYGROUND_CAMPAIGN_NAME).first()
    if campaign is None:
        return ShotListResponse(items=[], total=0)

    total = (
        db.query(func.count(RunModel.id))
        .filter(RunModel.campaign_id == campaign.id, RunModel.hidden == False)
        .scalar()
    )
    runs = (
        db.query(RunModel)
        .filter(RunModel.campaign_id == campaign.id, RunModel.hidden == False)
        .order_by(RunModel.created_at.desc())
        .limit(limit)
        .all()
    )

    items = []
    for r in runs:
        sv = _scenario_version_id_from_run(db, r)
        p = _parse_payload(sv) if sv else {}
        # Premier résultat WAF disponible
        first_result = (
            db.query(ScenarioResultModel)
            .filter(ScenarioResultModel.run_id == r.id)
            .first()
        )
        items.append(ShotListItem(
            run_id=r.id,
            status=r.status,
            created_at=r.created_at,
            method=p.get("method", "?"),
            path=p.get("path", "?"),
            waf_decision=first_result.waf_decision_observed if first_result else None,
        ))

    return ShotListResponse(items=items, total=total)


@router.get("/playground/shots/{run_id}", response_model=ShotDetailResponse)
async def get_shot(run_id: str, db: Session = Depends(get_db)):
    """Résultat complet d'un shot. 404 si hidden ou pas un shot playground."""
    run_obj = db.get(RunModel, run_id)
    if run_obj is None:
        return _problem(404, f"Shot {run_id} introuvable", "not-found")

    # Vérifier que c'est bien un shot playground
    campaign = db.get(CampaignModel, run_obj.campaign_id)
    if campaign is None or getattr(campaign, 'type', 'technical') != 'playground':
        return _problem(404, f"Shot {run_id} introuvable", "not-found")

    if run_obj.hidden:
        return _problem(404, f"Shot {run_id} introuvable", "not-found")

    sv = _scenario_version_id_from_run(db, run_obj)
    p = _parse_payload(sv) if sv else {}

    results_rows = (
        db.query(ScenarioResultModel)
        .filter(ScenarioResultModel.run_id == run_id)
        .all()
    )

    results = []
    for r in results_rows:
        # target_behavior_observed et baseline_comparison peuvent être des JSON strings
        def _parse_json_field(v):
            if v is None:
                return None
            if isinstance(v, str):
                try:
                    return json.loads(v)
                except (ValueError, TypeError):
                    return v
            return v

        results.append(ScenarioResultOut(
            id=r.id,
            scenario_id=r.scenario_id,
            execution_id=r.execution_id,
            waf_decision_observed=r.waf_decision_observed,
            target_behavior_observed=_parse_json_field(r.target_behavior_observed),
            baseline_comparison=_parse_json_field(r.baseline_comparison),
            observation_provenance=r.observation_provenance,
            sequence_number=r.sequence_number,
            recorded_at=r.recorded_at,
        ))

    # Événements WAF natifs (audit log collecteur) — dénormalisés par run_id depuis LOT-06.
    native_events = list(db.scalars(
        sa_select(NormalizedEventModel)
        .where(NormalizedEventModel.run_id == run_id)
        .order_by(NormalizedEventModel.normalized_at, NormalizedEventModel.id)
    ))

    # Calcul du verdict natif : même logique que _enriched_observation() dans observability.py.
    # Un HTTP 403 runner-inféré ne constitue pas une preuve de blocage WAF.
    # Seule une entrée dans l'audit log natif constitue une preuve certifiée.
    waf_verdict: Optional[str] = None
    if native_events:
        has_blocked = any(e.event_type == "request_blocked" for e in native_events)
        any_detection = any(
            e.detection_status == "detected" or e.event_type == "request_blocked"
            for e in native_events
        )
        if has_blocked:
            waf_verdict = "blocked"
        elif any_detection:
            waf_verdict = "detected"
        else:
            waf_verdict = "unknown"

    waf_events_out = [
        WafEventOut(
            id=e.id,
            event_type=e.event_type,
            detection_status=e.detection_status,
            action=e.action,
            provenance=e.provenance,
            rule_id_normalized=e.rule_id_normalized,
            severity_normalized=e.severity_normalized,
            waf_mode=e.waf_mode,
            normalized_at=e.normalized_at,
        )
        for e in native_events
    ]

    return ShotDetailResponse(
        run_id=run_id,
        status=run_obj.status,
        created_at=run_obj.created_at,
        completed_at=run_obj.completed_at,
        method=p.get("method", "?"),
        path=p.get("path", "?"),
        headers=p.get("headers"),
        body=p.get("body"),
        results=results,
        waf_events=waf_events_out,
        waf_verdict=waf_verdict,
    )


@router.delete("/playground/shots/{run_id}", status_code=200)
async def delete_shot(run_id: str, db: Session = Depends(get_db)):
    """Soft delete : hidden=True. 409 si PENDING/RUNNING. 404 si déjà masqué."""
    run_obj = db.get(RunModel, run_id)
    if run_obj is None:
        return _problem(404, f"Shot {run_id} introuvable", "not-found")

    campaign = db.get(CampaignModel, run_obj.campaign_id)
    if campaign is None or getattr(campaign, 'type', 'technical') != 'playground':
        return _problem(404, f"Shot {run_id} introuvable", "not-found")

    if run_obj.hidden:
        return _problem(404, f"Shot {run_id} déjà masqué", "not-found")

    if run_obj.status in {"PENDING", "ADAPTER_READY", "RUNNING"}:
        return _problem(409, f"Shot {run_id} en cours ({run_obj.status}), suppression impossible", "conflict")

    run_obj.hidden = True
    db.commit()
    return {"ok": True, "run_id": run_id}


@router.get("/playground/targets")
async def list_targets(request: Request):
    """Retourne les targets activées du catalogue. Champs publics : id, name uniquement."""
    catalogue = request.app.state.target_catalogue
    return [{"id": t.id, "name": t.name} for t in catalogue.list_enabled()]


@router.get("/playground/storage", response_model=StorageResponse)
async def get_storage(db: Session = Depends(get_db)):
    """Métriques de stockage du Playground."""
    campaign = db.query(CampaignModel).filter(CampaignModel.name == _PLAYGROUND_CAMPAIGN_NAME).first()
    if campaign is None:
        return StorageResponse(
            shots_visible=0, shots_hidden=0, shots_total=0,
            scenario_results_count=0, scenario_versions_count=0,
        )

    shots_visible = (
        db.query(func.count(RunModel.id))
        .filter(RunModel.campaign_id == campaign.id, RunModel.hidden == False)
        .scalar()
    ) or 0

    shots_hidden = (
        db.query(func.count(RunModel.id))
        .filter(RunModel.campaign_id == campaign.id, RunModel.hidden == True)
        .scalar()
    ) or 0

    # ScenarioResults pour tous les runs du playground
    run_ids_subq = (
        db.query(RunModel.id)
        .filter(RunModel.campaign_id == campaign.id)
        .subquery()
    )
    sr_count = (
        db.query(func.count(ScenarioResultModel.id))
        .filter(ScenarioResultModel.run_id.in_(run_ids_subq))
        .scalar()
    ) or 0

    # ScenarioVersions (category='playground')
    sv_count = (
        db.query(func.count(ScenarioVersionModel.id))
        .filter(ScenarioVersionModel.category == "playground")
        .scalar()
    ) or 0

    return StorageResponse(
        shots_visible=shots_visible,
        shots_hidden=shots_hidden,
        shots_total=shots_visible + shots_hidden,
        scenario_results_count=sr_count,
        scenario_versions_count=sv_count,
    )
