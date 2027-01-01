from fastapi import APIRouter
from backend.config.settings import settings
from backend.infrastructure.db.session import SessionLocal
from backend.infrastructure.db.models import (
    Capability as CapabilityModel,
    WafInstance as WafInstanceModel,
    Adapter as AdapterModel,
)
from backend.infrastructure.watchdog_state import read_watchdog_state

router = APIRouter(tags=["health"])


@router.get("/health")
async def health():
    response: dict = {"status": "ok", "version": settings.app_version}

    ws = read_watchdog_state()
    if ws is not None:
        response["watchdog"] = {
            "status": ws.state,
            "last_heartbeat": ws.heartbeat_at,
            "causes": ws.actions_taken,
        }
        # Isolation block : utilise l'état calculé par le watchdog, qui connaît
        # la criticité de chaque contrôle (GV-10 non-critique → DEGRADED, pas FAILED).
        if ws.controls:
            checks = [{"name": k, "result": v} for k, v in sorted(ws.controls.items())]
            response["isolation"] = {
                "status": ws.state,
                "last_check": ws.updated_at,
                "checks": checks,
            }

    # Capacités WAF disponibles (adaptateur actif)
    db = SessionLocal()
    try:
        rows = (
            db.query(CapabilityModel.capability_name, AdapterModel.adapter_type)
            .join(WafInstanceModel, CapabilityModel.waf_instance_id == WafInstanceModel.id)
            .join(AdapterModel, WafInstanceModel.adapter_id == AdapterModel.id)
            .filter(AdapterModel.is_active.is_(True), CapabilityModel.supported.is_(True))
            .all()
        )
        response["waf_capabilities"] = {
            "available": [r.capability_name for r in rows],
            "adapter_type": rows[0].adapter_type if rows else None,
        }
    except Exception:
        response["waf_capabilities"] = {"available": [], "adapter_type": None}
    finally:
        db.close()

    return response
