from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from backend.infrastructure.db.session import get_db
from backend.infrastructure.repositories.campaign_repository import CampaignRepository
from backend.api.schemas.campaigns import CampaignCreate, CampaignResponse, CampaignListResponse
from backend.api.schemas.errors import ProblemDetail
from core.domain.exceptions import NotFoundError, ConflictError
from typing import Optional

router = APIRouter(tags=["campaigns"])

_CONFLICT_RESPONSE = {
    409: {
        "description": "Campaign name already exists",
        "content": {"application/problem+json": {"schema": ProblemDetail.model_json_schema()}},
    }
}


@router.get("/campaigns", response_model=CampaignListResponse)
async def list_campaigns(limit: int = 20, offset: int = 0, db: Session = Depends(get_db)):
    repo = CampaignRepository(db)
    items, total = repo.list(limit=limit, offset=offset)
    return CampaignListResponse(
        items=[CampaignResponse(**vars(c)) for c in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post("/campaigns", response_model=CampaignResponse, status_code=201, responses=_CONFLICT_RESPONSE)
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
