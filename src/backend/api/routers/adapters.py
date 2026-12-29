from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from backend.infrastructure.db.session import get_db
from backend.infrastructure.repositories.adapter_repository import AdapterRepository
from backend.api.schemas.adapters import AdapterActivate, AdapterCreate, AdapterResponse, AdapterListResponse
from core.domain.exceptions import NotFoundError, ConflictError

router = APIRouter(tags=["adapters"])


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


@router.post("/adapters/activate", status_code=204)
async def activate_adapter(request: Request, payload: AdapterActivate, db: Session = Depends(get_db)):
    """Active l'adaptateur du type indiqué et désactive les autres."""
    repo = AdapterRepository(db)
    found = repo.activate_by_type(payload.adapter_type)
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
    # Invalider le cache des probes : le moteur WAF a changé.
    request.app.state.target_check_cache = {}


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
