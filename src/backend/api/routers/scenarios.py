"""Router : catalogue de scénarios (GET /api/scenarios).

Source de vérité : registre déclaratif chargé depuis docs/scenarios/*.yaml au démarrage
(F104). Aucune liste statique ici.

Si le registre est indisponible (répertoire absent ou corpus invalide), retourne 503.
Routes indépendantes du corpus (health, reports, Rule Lab, HTTP Playground) non affectées.
"""
from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Optional

from backend.lib.scenario_registry import get_registry, CorpusUnavailableError

router = APIRouter(tags=["scenarios"])

# ── Schémas ───────────────────────────────────────────────────────────────────

class ScenarioItem(BaseModel):
    id: str
    name: str
    classification: str
    validated: bool
    description: Optional[str] = None
    capabilities_required: list[str] = []


class ScenarioListResponse(BaseModel):
    items: list[ScenarioItem]
    total: int


# ── Route ─────────────────────────────────────────────────────────────────────

@router.get("/scenarios", response_model=ScenarioListResponse)
async def list_scenarios() -> ScenarioListResponse:
    """Retourne le catalogue de scénarios chargé depuis les YAML."""
    try:
        reg = get_registry()
    except CorpusUnavailableError as e:
        return JSONResponse(status_code=503, content={"detail": f"Corpus indisponible : {e}"})
    items = [ScenarioItem(**s) for s in reg.all_scenarios()]
    return ScenarioListResponse(items=items, total=len(items))
