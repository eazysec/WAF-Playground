"""Receive and persist minimal target observations against known executions."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.config.settings import settings
from backend.infrastructure.db.models import TestExecution
from backend.infrastructure.db.session import _audit_session, get_db
from backend.infrastructure.repositories.target_observations import (
    ObservationConflict, TargetObservation, save_target_observation,
)

router = APIRouter(tags=["observations"])


@router.post("/observations", status_code=201)
def receive_observation(payload: TargetObservation, db: Session = Depends(get_db)):
    if not settings.persist_target_observations:
        return {"accepted": True, "observation_id": payload.observation_id}

    execution_id = db.scalar(select(TestExecution.id).where(
        TestExecution.correlation_id == payload.correlation_id,
    ))
    if execution_id is None:
        raise HTTPException(409, "Observation sans exécution corrélée")

    try:
        save_target_observation(db, execution_id, payload)
    except ObservationConflict:
        raise HTTPException(409, "Identifiant d’observation déjà utilisé") from None
    if _audit_session.get() is not db:
        db.commit()
    return {"accepted": True, "observation_id": payload.observation_id}
