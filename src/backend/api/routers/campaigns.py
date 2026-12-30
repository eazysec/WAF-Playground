from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session
from backend.infrastructure.db.session import get_db
from backend.infrastructure.repositories.storage_pressure import observability_pressure
from backend.infrastructure.repositories.campaign_repository import CampaignRepository
from backend.infrastructure.repositories.run_repository import RunRepository
from backend.api.schemas.campaigns import CampaignCreate, CampaignResponse, CampaignListResponse
from backend.api.schemas.experiments import RunResponse
from backend.api.schemas.errors import ProblemDetail
from core.domain.exceptions import NotFoundError, ConflictError
from typing import Optional


class _RunListResponse(BaseModel):
    items: list[RunResponse]
    total: int
    limit: int
    offset: int

router = APIRouter(tags=["campaigns"])

_CONFLICT_RESPONSE = {
    409: {
        "description": "Campaign name already exists",
        "content": {"application/problem+json": {"schema": ProblemDetail.model_json_schema()}},
    }
}


@router.get("/campaigns", response_model=CampaignListResponse)
async def list_campaigns(limit: int = 20, offset: int = 0, status: Optional[str] = None, db: Session = Depends(get_db)):
    repo = CampaignRepository(db)
    items, total = repo.list(limit=limit, offset=offset, status=status)
    return CampaignListResponse(
        items=[CampaignResponse(**vars(c)) for c in items],
        total=total,
        limit=limit,
        offset=offset,
    )


def require_observability_capacity(db: Session = Depends(get_db)):
    pressure = observability_pressure(db)
    if pressure and pressure["state"] in {"critical", "unknown"}:
        raise HTTPException(507, "Capacité SQLite insuffisante ou indéterminée")


@router.post("/campaigns", response_model=CampaignResponse, status_code=201, responses=_CONFLICT_RESPONSE,
             dependencies=[Depends(require_observability_capacity)])
async def create_campaign(payload: CampaignCreate, db: Session = Depends(get_db)):
    repo = CampaignRepository(db)
    try:
        c = repo.create(name=payload.name, description=payload.description)
        return CampaignResponse(**vars(c))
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


@router.get("/campaigns/{campaign_id}", response_model=CampaignResponse)
async def get_campaign(campaign_id: str, db: Session = Depends(get_db)):
    repo = CampaignRepository(db)
    try:
        c = repo.get(campaign_id)
        return CampaignResponse(**vars(c))
    except NotFoundError:
        return JSONResponse(
            status_code=404,
            content={
                "type": "https://waf-playground.local/errors/not-found",
                "title": "Not Found",
                "status": 404,
                "detail": f"Campaign {campaign_id} does not exist",
                "instance": f"/api/campaigns/{campaign_id}",
            },
        )


@router.get("/campaigns/{campaign_id}/runs", response_model=_RunListResponse)
async def list_campaign_runs(
    campaign_id: str,
    limit: int = 100,
    offset: int = 0,
    db: Session = Depends(get_db),
):
    """Liste les runs d'une campagne (toutes expériences confondues)."""
    repo = RunRepository(db)
    runs, total = repo.list_by_campaign(campaign_id, limit=limit, offset=offset)
    return _RunListResponse(
        items=[RunResponse(**vars(r)) for r in runs],
        total=total,
        limit=limit,
        offset=offset,
    )
