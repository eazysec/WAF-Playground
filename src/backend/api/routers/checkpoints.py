"""Router LOT-05 : LabCheckpoint + LabResetService."""
from __future__ import annotations

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from backend.infrastructure.db.session import get_db
from backend.infrastructure.repositories.checkpoint_repository import CheckpointRepository
from backend.domain.lab_reset_service import LabResetService, LabResetError
from backend.api.schemas.checkpoints import (
    CheckpointCreate,
    CheckpointResponse,
    ResetLabRequest,
    ResetWafRequest,
    ResetStatusResponse,
    RestoreResponse,
)

router = APIRouter(tags=["checkpoints"])

_svc = LabResetService()


def _problem(status: int, detail: str) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        media_type="application/problem+json",
        content={
            "type": f"https://waf-playground.local/errors/{status}",
            "title": "Error",
            "status": status,
            "detail": detail,
        },
    )


# ── Checkpoints ──────────────────────────────────────────────────────────────

@router.get("/checkpoints", response_model=list[CheckpointResponse])
async def list_checkpoints(
    role: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    repo = CheckpointRepository(db)
    items = repo.list(role=role)
    return [
        CheckpointResponse(
            id=cp.id,
            name=cp.name,
            description=cp.description,
            role=cp.role,
            protected=cp.protected,
            configuration_snapshot_id=cp.configuration_snapshot_id,
            target_mode=cp.target_mode,
            target_config_snapshot=cp.target_config_snapshot,
            target_image_digest=cp.target_image_digest,
            scenario_corpus_hash=cp.scenario_corpus_hash,
            waf_image_digest=cp.waf_image_digest,
            created_at=cp.created_at,
        )
        for cp in items
    ]


@router.get("/checkpoints/{checkpoint_id}", response_model=CheckpointResponse)
async def get_checkpoint(
    checkpoint_id: str,
    db: Session = Depends(get_db),
):
    repo = CheckpointRepository(db)
    cp = repo.get(checkpoint_id)
    if cp is None:
        return _problem(404, f"Checkpoint {checkpoint_id} introuvable")
    return CheckpointResponse(
        id=cp.id,
        name=cp.name,
        description=cp.description,
        role=cp.role,
        protected=cp.protected,
        configuration_snapshot_id=cp.configuration_snapshot_id,
        target_mode=cp.target_mode,
        target_config_snapshot=cp.target_config_snapshot,
        target_image_digest=cp.target_image_digest,
        scenario_corpus_hash=cp.scenario_corpus_hash,
        waf_image_digest=cp.waf_image_digest,
        created_at=cp.created_at,
    )


@router.post("/checkpoints", response_model=CheckpointResponse, status_code=201)
async def create_checkpoint(
    payload: CheckpointCreate,
    db: Session = Depends(get_db),
):
    repo = CheckpointRepository(db)
    if repo.has_running_runs():
        return _problem(409, "Création de checkpoint bloquée : un run est en cours (status RUNNING)")

    # Seul role=user est autorisé via l'API
    if payload.role not in ("user",):
        return _problem(403, "Seul le role 'user' est autorisé à la création via l'API")

    cp = repo.create(
        name=payload.name,
        description=payload.description,
        role=payload.role,
        target_mode=payload.target_mode,
        target_config_snapshot=payload.target_config_snapshot,
        target_image_digest=payload.target_image_digest,
        scenario_corpus_hash=payload.scenario_corpus_hash,
        waf_image_digest=payload.waf_image_digest,
        configuration_snapshot_id=payload.configuration_snapshot_id,
    )
    db.commit()
    return CheckpointResponse(
        id=cp.id,
        name=cp.name,
        description=cp.description,
        role=cp.role,
        protected=cp.protected,
        configuration_snapshot_id=cp.configuration_snapshot_id,
        target_mode=cp.target_mode,
        target_config_snapshot=cp.target_config_snapshot,
        target_image_digest=cp.target_image_digest,
        scenario_corpus_hash=cp.scenario_corpus_hash,
        waf_image_digest=cp.waf_image_digest,
        created_at=cp.created_at,
    )


@router.delete("/checkpoints/{checkpoint_id}", status_code=200)
async def delete_checkpoint(
    checkpoint_id: str,
    db: Session = Depends(get_db),
):
    repo = CheckpointRepository(db)
    cp = repo.get(checkpoint_id)
    if cp is None:
        return _problem(404, f"Checkpoint {checkpoint_id} introuvable")
    if cp.protected:
        return _problem(403, f"Checkpoint {checkpoint_id} protégé (role={cp.role}) : suppression interdite")
    repo.delete(checkpoint_id)
    db.commit()
    return {"ok": True, "deleted": checkpoint_id}


@router.post("/checkpoints/{checkpoint_id}/restore", response_model=RestoreResponse)
async def restore_checkpoint(
    checkpoint_id: str,
    db: Session = Depends(get_db),
):
    try:
        result = _svc.restore_checkpoint(checkpoint_id, db)
        db.commit()
        return result
    except LabResetError as e:
        msg = str(e)
        if "RUNNING" in msg:
            return _problem(409, msg)
        return _problem(422, msg)


# ── Resets ───────────────────────────────────────────────────────────────────

@router.get("/resets/status", response_model=ResetStatusResponse)
async def get_resets_status(db: Session = Depends(get_db)):
    """État courant du lab : nombre de runs actifs et statut global."""
    from backend.infrastructure.db.models import Run as RunModel
    _ACTIVE = {"PENDING", "ADAPTER_READY", "RUNNING"}
    active_runs = (
        db.query(RunModel)
        .filter(RunModel.status.in_(_ACTIVE))
        .count()
    )
    status = "idle" if active_runs == 0 else "healthy"
    return ResetStatusResponse(status=status, active_runs=active_runs)


@router.post("/resets/target")
async def reset_target(db: Session = Depends(get_db)):
    result = _svc.reset_target(db)
    db.commit()
    return result


@router.post("/resets/waf")
async def reset_waf(
    payload: ResetWafRequest = ResetWafRequest(),
    db: Session = Depends(get_db),
):
    repo = CheckpointRepository(db)
    checkpoint_id = payload.checkpoint_id
    if checkpoint_id is None:
        # Cherche le checkpoint factory-default
        cp = repo.get_by_name("factory-default")
        if cp is None:
            return _problem(404, "Checkpoint factory-default introuvable")
        checkpoint_id = cp.id
    try:
        result = _svc.reset_waf(checkpoint_id, db)
        db.commit()
        return result
    except LabResetError as e:
        return _problem(422, str(e))


@router.post("/resets/lab")
async def reset_lab(
    payload: ResetLabRequest,
    db: Session = Depends(get_db),
):
    repo = CheckpointRepository(db)
    checkpoint_id = payload.checkpoint_id
    if checkpoint_id is None:
        cp = repo.get_by_name("factory-default")
        if cp is None:
            return _problem(404, "Checkpoint factory-default introuvable")
        checkpoint_id = cp.id
    try:
        result = _svc.reset_lab(checkpoint_id, payload.confirmation_token, db)
        db.commit()
        return result
    except LabResetError as e:
        msg = str(e)
        if "Token" in msg:
            return _problem(422, msg)
        return _problem(422, msg)


# Mapping noms complets WAF → noms courts CLI
_WAF_ID_TO_CLI = {
    "modsecurity-nginx-crs": "modsecurity-crs",
    "coraza-nginx-crs": "coraza-crs",
}


@router.get("/waf/health")
async def waf_health(db: Session = Depends(get_db)):
    """Sonde de santé du WAF via proxy backend (D-37).

    GET {WAF_URL}/health → extrait l'identité auto-reportée par le WAF.
    Retourne 503 si le WAF ne répond pas ou n'indique pas son adaptateur.
    """
    import os, httpx
    waf_url = os.environ.get("WAF_URL", "https://waf:443")
    tls_ca = os.environ.get("TLS_CA", "")
    try:
        verify = tls_ca if tls_ca else True
        with httpx.Client(verify=verify, timeout=5.0, trust_env=False) as client:
            resp = client.get(f"{waf_url}/health")
            if resp.status_code == 200:
                try:
                    waf_body = resp.json()
                except Exception:
                    waf_body = {}
                waf_reported = waf_body.get("adapter", "")
                # Normaliser le nom complet vers le nom court CLI
                adapter_type = _WAF_ID_TO_CLI.get(waf_reported, waf_reported)
                if not adapter_type:
                    return JSONResponse(
                        status_code=503,
                        content={"ok": False, "waf_url": waf_url, "status": "unhealthy",
                                 "error": "WAF n'indique pas son identité dans /health"},
                    )
                return {"ok": True, "waf_url": waf_url, "status": "healthy",
                        "adapter_type": adapter_type, "waf_adapter": waf_reported}
            return JSONResponse(
                status_code=503,
                content={"ok": False, "waf_url": waf_url, "status": "unhealthy", "http": resp.status_code},
            )
    except Exception as exc:
        return JSONResponse(
            status_code=503,
            content={"ok": False, "waf_url": waf_url, "status": "unreachable", "error": str(exc)},
        )
