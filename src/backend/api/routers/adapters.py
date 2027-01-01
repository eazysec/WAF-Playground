import json
import os
import pathlib
import time
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from backend.infrastructure.db.session import get_db
from backend.infrastructure.db.models import Adapter as AdapterModel, Run as RunModel, WafTuningOperation
from backend.infrastructure.repositories.adapter_repository import AdapterRepository
from backend.api.schemas.adapters import (
    AdapterActivate,
    AdapterCreate,
    AdapterListResponse,
    AdapterResponse,
    AdapterSwitchFailedRequest,
    AdapterSwitchRequest,
    SwitchPendingResponse,
)
from core.domain.exceptions import NotFoundError, ConflictError

router = APIRouter(tags=["adapters"])

# ── Watchdog ──────────────────────────────────────────────────────────────────

_WATCHDOG_STATE_FILE = pathlib.Path(
    os.environ.get("WATCHDOG_STATE_FILE", "/run/waf-watchdog-state.json")
)
_STALE_THRESHOLD_S = 180


def _watchdog_status() -> str:
    """Retourne l'état watchdog : OK | DEGRADED | FAILED | STALE | UNKNOWN | NOT_CONFIGURED.

    Si le fichier est absent : watchdog non configuré (environnement local/dev) → NOT_CONFIGURED.
    Seuls FAILED, STALE, UNKNOWN (fichier présent mais invalide) bloquent la bascule.
    """
    try:
        raw = _WATCHDOG_STATE_FILE.read_text(encoding="utf-8")
        data = json.loads(raw)
    except FileNotFoundError:
        return "NOT_CONFIGURED"
    except (PermissionError, json.JSONDecodeError):
        return "UNKNOWN"
    heartbeat_at = data.get("heartbeat_at")
    if heartbeat_at:
        try:
            ts = time.mktime(time.strptime(heartbeat_at, "%Y-%m-%dT%H:%M:%SZ"))
            if time.time() - ts > _STALE_THRESHOLD_S:
                return "STALE"
        except (ValueError, OverflowError):
            pass
    return data.get("state", "UNKNOWN")


def _has_active_runs(db: Session) -> bool:
    """True si un run RUNNING ou ADAPTER_READY est en cours."""
    return (
        db.query(RunModel)
        .filter(RunModel.status.in_(["RUNNING", "ADAPTER_READY"]))
        .first()
    ) is not None


def _has_pending_intent(db: Session) -> bool:
    """True si une opération WafTuningOperation INTENT est en cours (F-RLB-CONC)."""
    return (
        db.query(WafTuningOperation)
        .filter(WafTuningOperation.status == "INTENT")
        .first()
    ) is not None


def _problem(status: int, detail: str, type_slug: str) -> JSONResponse:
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


# ── Routes collection ─────────────────────────────────────────────────────────

@router.get("/adapters", response_model=AdapterListResponse)
async def list_adapters(db: Session = Depends(get_db)):
    repo = AdapterRepository(db)
    items = repo.list()
    return AdapterListResponse(
        items=[AdapterResponse(**vars(a)) for a in items],
        total=len(items),
    )


@router.post("/adapters", response_model=AdapterResponse, status_code=201)
async def create_adapter(payload: AdapterCreate, db: Session = Depends(get_db)):
    repo = AdapterRepository(db)
    try:
        a = repo.create(
            name=payload.name,
            adapter_type=payload.adapter_type,
            contract_version=payload.contract_version,
            version=payload.version,
        )
        return AdapterResponse(**vars(a))
    except ConflictError as e:
        return JSONResponse(
            status_code=409,
            content={
                "type": "https://waf-playground.local/errors/conflict",
                "title": "Conflict",
                "status": 409,
                "detail": str(e),
            },
        )


# ── Routes action spécifiques (AVANT le wildcard {adapter_id}) ───────────────

@router.post("/adapters/activate", status_code=204)
async def activate_adapter(request: Request, payload: AdapterActivate, db: Session = Depends(get_db)):
    """Active l'adaptateur du type indiqué et désactive les autres.

    Enrichi F76 : si un switch ENGAGING est en cours pour ce type, confirme
    la bascule et efface l'état ENGAGING. Si un switch ENGAGING est en cours
    pour un autre type → 409.

    F-RLB isActive : vérifie l'identité effective du moteur via engine-state.json
    (écrit par le watcher WAF au démarrage) avant de confirmer l'activation.
    Vérification indépendante de l'appelant — lecture seule sur volume waf-ack.
    """
    repo = AdapterRepository(db)

    # Vérification indépendante de l'identité effective du moteur (F-RLB isActive).
    # engine-state.json est écrit par le watcher WAF au démarrage du conteneur,
    # depuis le volume waf-ack-rw monté en lecture seule par le backend.
    # Si le volume n'est pas configuré (env sans lot-14) : vérification ignorée.
    ack_vol_env = os.environ.get("WAF_ACK_VOLUME_PATH", "")
    if not ack_vol_env:
        try:
            from backend.config.settings import settings as _s
            _sv = _s.waf_ack_volume_path
            ack_vol_env = str(_sv) if _sv else ""
        except Exception:
            pass
    if ack_vol_env:
        engine_state_path = pathlib.Path(ack_vol_env) / "engine-state.json"
        if not engine_state_path.exists():
            return _problem(
                503,
                "engine_state_unavailable: moteur actif non confirmé — "
                "watcher WAF non démarré ou volume waf-ack non synchronisé",
                "engine-not-confirmed",
            )
        try:
            state = json.loads(engine_state_path.read_text(encoding="utf-8"))
        except (ValueError, OSError) as exc:
            return _problem(
                503,
                f"engine_state_unreadable: {exc}",
                "engine-not-confirmed",
            )
        reported = state.get("adapter_type", "")
        _ALIASES: dict[str, str] = {
            "modsecurity": "modsecurity-nginx-crs",
            "modsecurity-crs": "modsecurity-nginx-crs",
            "coraza": "coraza-nginx-crs",
            "coraza-crs": "coraza-nginx-crs",
        }
        norm_req = _ALIASES.get(payload.adapter_type, payload.adapter_type)
        norm_rep = _ALIASES.get(reported, reported)
        if not norm_rep:
            return _problem(
                503,
                "engine_state_invalid: champ adapter_type absent dans engine-state.json",
                "engine-not-confirmed",
            )
        if norm_req != norm_rep:
            return _problem(
                409,
                f"engine_identity_mismatch: demandé={payload.adapter_type!r} "
                f"moteur_confirmé={reported!r}",
                "engine-identity-mismatch",
            )

    # Détecter si un switch est en cours
    rows = db.query(AdapterModel).all()
    engaging_type = next((r.adapter_type for r in rows if r.switch_engaged), None)

    if engaging_type is not None and engaging_type != payload.adapter_type:
        return _problem(
            409,
            f"Confirmation inattendue : switch en cours pour '{engaging_type}', reçu '{payload.adapter_type}'",
            "switch-unexpected-type",
        )

    found = repo.activate_and_clear_switch(payload.adapter_type)

    if not found:
        return JSONResponse(
            status_code=404,
            content={
                "type": "https://waf-playground.local/errors/not-found",
                "title": "Not Found",
                "status": 404,
                "detail": f"No adapter of type '{payload.adapter_type}' registered",
            },
        )
    db.commit()
    request.app.state.target_check_cache = {}


@router.post("/adapters/switch-request", status_code=201)
async def switch_request(payload: AdapterSwitchRequest, db: Session = Depends(get_db)):
    """Enregistre une demande de bascule vers l'adaptateur cible (frontend).

    Conditions bloquantes :
    - Adaptateur non enregistré → 404
    - Même adaptateur déjà actif → 204 (no-op)
    - Switch REQUESTED ou ENGAGING déjà en cours → 409 switch_in_progress
    - Run RUNNING ou ADAPTER_READY actif → 409 run_active
    - Watchdog FAILED / STALE / UNKNOWN → 409 watchdog_unavailable
    - Watchdog DEGRADED → autorisé
    """
    repo = AdapterRepository(db)

    target = repo.get_by_type(payload.adapter_type)
    if target is None:
        return _problem(404, f"Adaptateur '{payload.adapter_type}' non enregistré", "not-found")

    if target.is_active:
        return JSONResponse(status_code=204, content=None)

    rows = db.query(AdapterModel).all()
    for row in rows:
        if row.switch_requested or row.switch_engaged:
            return _problem(409, "switch_in_progress", "switch-conflict")

    if _has_active_runs(db):
        return _problem(409, "run_active", "switch-blocked-by-run")

    if _has_pending_intent(db):
        return _problem(409, "waf_config_intent_in_progress", "switch-blocked-by-intent")

    wstate = _watchdog_status()
    # NOT_CONFIGURED = watchdog absent (env local/dev) → autorisé comme DEGRADED
    if wstate in ("FAILED", "STALE", "UNKNOWN"):
        return _problem(
            409,
            f"watchdog_unavailable (état watchdog : {wstate})",
            "watchdog-unavailable",
        )

    obj = repo.request_switch(payload.adapter_type)
    db.commit()
    db.refresh(obj)

    return JSONResponse(
        status_code=201,
        content={
            "id": obj.id,
            "adapterType": obj.adapter_type,
            "switchRequested": obj.switch_requested,
            "switchRequestedAt": obj.switch_requested_at,
        },
    )


@router.get("/adapters/switch-pending", response_model=SwitchPendingResponse)
async def switch_pending(db: Session = Depends(get_db)):
    """Retourne la demande de bascule REQUESTED en attente (auto-orchestrate)."""
    repo = AdapterRepository(db)
    obj = repo.get_switch_pending()
    if obj is None:
        return SwitchPendingResponse(pending=False)
    return SwitchPendingResponse(
        pending=True,
        adapter_type=obj.adapter_type,
        adapter_id=obj.id,
        requested_at=obj.switch_requested_at,
    )


@router.post("/adapters/switch-engage", status_code=200)
async def switch_engage(payload: AdapterSwitchRequest, db: Session = Depends(get_db)):
    """Passe REQUESTED → ENGAGING (auto-orchestrate). Double garde : vérifie l'absence de runs."""
    repo = AdapterRepository(db)

    if _has_active_runs(db):
        return _problem(409, "run_active", "switch-blocked-by-run")

    obj = repo.engage_switch(payload.adapter_type)
    if obj is None:
        return _problem(
            404,
            f"Aucune demande REQUESTED pour '{payload.adapter_type}'",
            "switch-not-requested",
        )
    db.commit()
    db.refresh(obj)
    return {"adapterType": obj.adapter_type, "switchEngaged": obj.switch_engaged}


@router.post("/adapters/switch-failed", status_code=200)
async def switch_failed(payload: AdapterSwitchFailedRequest, db: Session = Depends(get_db)):
    """Marque la bascule comme échouée. Efface ENGAGING, désactive tous les adapters."""
    repo = AdapterRepository(db)
    found = repo.fail_switch(payload.adapter_type)
    if not found:
        return _problem(404, f"Adaptateur '{payload.adapter_type}' non trouvé", "not-found")
    db.commit()
    return {"adapterType": payload.adapter_type, "switchFailed": True, "error": payload.error}


@router.post("/adapters/switch-cancel", status_code=200)
async def switch_cancel(payload: AdapterSwitchRequest, db: Session = Depends(get_db)):
    """Annule la demande REQUESTED (expiration / restauration checkpoint)."""
    repo = AdapterRepository(db)
    found = repo.cancel_switch(payload.adapter_type)
    if not found:
        return _problem(404, f"Adaptateur '{payload.adapter_type}' non trouvé", "not-found")
    db.commit()
    return {"adapterType": payload.adapter_type, "cancelled": True}


# ── Route wildcard (après les spécifiques) ───────────────────────────────────

@router.get("/adapters/{adapter_id}", response_model=AdapterResponse)
async def get_adapter(adapter_id: str, db: Session = Depends(get_db)):
    repo = AdapterRepository(db)
    try:
        a = repo.get(adapter_id)
        return AdapterResponse(**vars(a))
    except NotFoundError:
        return JSONResponse(
            status_code=404,
            content={
                "type": "https://waf-playground.local/errors/not-found",
                "title": "Not Found",
                "status": 404,
                "detail": f"Adapter {adapter_id} does not exist",
                "instance": f"/api/adapters/{adapter_id}",
            },
        )
