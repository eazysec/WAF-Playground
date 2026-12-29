import json
import os
import pathlib
import time

from fastapi import APIRouter
from backend.config.settings import settings
from backend.infrastructure.db.session import SessionLocal
from backend.infrastructure.db.models import (
    Capability as CapabilityModel,
    WafInstance as WafInstanceModel,
    Adapter as AdapterModel,
)

router = APIRouter(tags=["health"])

# Chemin du fichier d'état watchdog, configurable via variable d'environnement.
# Monté en lecture seule depuis /var/run/waf-watchdog-guest/state.json (hôte VM).
_WATCHDOG_STATE_FILE = pathlib.Path(
    os.environ.get("WATCHDOG_STATE_FILE", "/run/waf-watchdog-state.json")
)
_STALE_THRESHOLD_S = 180  # état considéré périmé si plus vieux que 3 minutes


def _read_watchdog_state() -> dict | None:
    """Lit le fichier d'état watchdog si disponible et non périmé.

    Retourne None si le fichier est absent, illisible ou périmé.
    """
    try:
        raw = _WATCHDOG_STATE_FILE.read_text(encoding="utf-8")
        data = json.loads(raw)
    except (FileNotFoundError, PermissionError, json.JSONDecodeError):
        return None

    # Vérifie que l'état n'est pas périmé (heartbeat trop ancien).
    heartbeat_at = data.get("heartbeat_at")
    if heartbeat_at:
        try:
            ts = time.mktime(time.strptime(heartbeat_at, "%Y-%m-%dT%H:%M:%SZ"))
            age = time.time() - ts
            if age > _STALE_THRESHOLD_S:
                return {"status": "STALE", "last_heartbeat": heartbeat_at, "causes": ["Heartbeat périmé"]}
        except (ValueError, OverflowError):
            pass

    return data


@router.get("/health")
async def health():
    response: dict = {"status": "ok", "version": settings.app_version}

    state = _read_watchdog_state()
    if state is not None:
        wstate = state.get("state", "UNKNOWN")
        # Watchdog block
        response["watchdog"] = {
            "status": wstate,
            "last_heartbeat": state.get("heartbeat_at"),
            "causes": state.get("actions_taken") or [],
        }
        # Isolation block : déduit des contrôles GV (tous PASS = HEALTHY)
        controls = state.get("controls", {})
        if controls:
            all_pass = all(v == "PASS" for v in controls.values())
            any_fail = any(v == "FAIL" for v in controls.values())
            iso_status = "HEALTHY" if all_pass else ("FAILED" if any_fail else wstate)
            checks = [{"name": k, "result": v} for k, v in sorted(controls.items())]
            response["isolation"] = {
                "status": iso_status,
                "last_check": state.get("updated_at"),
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
