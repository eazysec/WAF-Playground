"""POST /api/observations — réception des observations transmises par playground-target.

Endpoint best-effort : accepte le payload de l'instrumentation ASGI de la cible,
retourne 201. Le corps est limité par ContentSizeLimitMiddleware (global).
La persistance structurée des observations est reportée à LOT-05/06 (observabilité).
"""
from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Optional

router = APIRouter(tags=["observations"])


class ObservationPayload(BaseModel):
    model_config = {"extra": "allow"}

    observation_id: str
    correlation_id: str
    created_at: str
    method: str
    path: str
    captured_bytes: int
    status: int
    content_type: Optional[str] = None
    content_observed: Optional[str] = None
    content_simulated: Optional[str] = None
    content_inferred: Optional[str] = None


@router.post("/observations", status_code=201)
async def receive_observation(payload: ObservationPayload):
    """Accepte une observation de playground-target (best-effort, LOT-03)."""
    return JSONResponse(
        status_code=201,
        content={"accepted": True, "observation_id": payload.observation_id},
    )
