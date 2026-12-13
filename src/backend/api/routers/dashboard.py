from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func
from backend.infrastructure.db.session import get_db
from backend.infrastructure.db.models import Campaign, Adapter, WafInstance
from backend.api.schemas.dashboard import DashboardResponse
from backend.config.settings import settings

router = APIRouter(tags=["dashboard"])


@router.get("/dashboard", response_model=DashboardResponse)
async def dashboard(db: Session = Depends(get_db)):
    total_campaigns = db.query(func.count(Campaign.id)).scalar() or 0
    total_adapters = db.query(func.count(Adapter.id)).scalar() or 0
    total_waf = db.query(func.count(WafInstance.id)).scalar() or 0
    return DashboardResponse(
        total_campaigns=total_campaigns,
        total_adapters=total_adapters,
        total_waf_instances=total_waf,
        app_version=settings.app_version,
        schema_version="0001",
    )
