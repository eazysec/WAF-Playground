from fastapi import APIRouter
from backend.config.settings import settings

router = APIRouter(tags=["health"])


@router.get("/health")
async def health():
    return {"status": "ok", "version": settings.app_version}
