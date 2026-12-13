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
    EnvStatusResponse,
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
            created_at=cp.created_at,
        )
        for cp in items
    ]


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


@router.post("/checkpoints/{checkpoint_id}/restore")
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


@router.get("/resets/status", response_model=EnvStatusResponse)
async def get_reset_status(db: Session = Depends(get_db)):
    repo = CheckpointRepository(db)
    return EnvStatusResponse(status=repo.get_env_status())
