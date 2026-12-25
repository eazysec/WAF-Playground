"""Router : catalogue de scénarios (GET /api/scenarios).

Sert la liste statique des scénarios du corpus V1 (docs/scenarios/*.yaml).
Toutes les métadonnées sont embarquées : pas de lecture de fichier à l'exécution.

validated = True  → scénario utilisable avec un adaptateur WAF actif (modsecurity-crs
                     ou coraza-crs) ; False si le scénario ne requiert aucune capacité
                     (bénins purs) ou si les capacités requises dépassent ce que le
                     corpus V1 considère comme standard.

En pratique pour V1 : tous les scénarios sont validated=True — le corpus est conçu pour
être exécuté en intégralité.
"""
from fastapi import APIRouter
from pydantic import BaseModel
from typing import Optional

router = APIRouter(tags=["scenarios"])

# ── Schémas ───────────────────────────────────────────────────────────────────

class ScenarioItem(BaseModel):
    id: str
    name: str
    classification: str
    validated: bool
    description: Optional[str] = None


class ScenarioListResponse(BaseModel):
    items: list[ScenarioItem]
    total: int


# ── Corpus V1 — 15 scénarios (source : docs/scenarios/*.yaml) ─────────────────

_CORPUS: list[dict] = [
    {
        "id": "WAF-AMBIG-001",
        "name": "WAF-AMBIG-001",
        "classification": "ambiguous",
        "validated": True,
        "description": "User-Agent de scanner reconnu, requête fonctionnelle",
    },
    {
        "id": "WAF-AMBIG-002",
        "name": "WAF-AMBIG-002",
        "classification": "ambiguous",
        "validated": True,
        "description": "Mot-clé SQL dans contexte non-requête (nom d'utilisateur)",
    },
    {
        "id": "WAF-BENIGN-001",
        "name": "WAF-BENIGN-001",
        "classification": "benign",
        "validated": True,
        "description": "GET statique — User-Agent navigateur standard",
    },
    {
        "id": "WAF-BENIGN-002",
        "name": "WAF-BENIGN-002",
        "classification": "benign",
        "validated": True,
        "description": "POST JSON valide avec données utilisateur normales",
    },
    {
        "id": "WAF-BENIGN-003",
        "name": "WAF-BENIGN-003",
        "classification": "benign",
        "validated": True,
        "description": "Pagination via paramètre page= (entier positif)",
    },
    {
        "id": "WAF-NORM-001",
        "name": "WAF-NORM-001",
        "classification": "malicious",
        "validated": True,
        "description": "Accès .git via encodage URL partiel",
    },
    {
        "id": "WAF-NORM-002",
        "name": "WAF-NORM-002",
        "classification": "ambiguous",
        "validated": True,
        "description": "Accès .git via double URL-encoding",
    },
    {
        "id": "WAF-NORM-003",
        "name": "WAF-NORM-003",
        "classification": "malicious",
        "validated": True,
        "description": "Path traversal via segments redondants",
    },
    {
        "id": "WAF-PATH-001",
        "name": "WAF-PATH-001",
        "classification": "malicious",
        "validated": True,
        "description": "Directory traversal classique",
    },
    {
        "id": "WAF-PATH-002",
        "name": "WAF-PATH-002",
        "classification": "malicious",
        "validated": True,
        "description": "Path traversal avec null-byte pour bypass d'extension",
    },
    {
        "id": "WAF-SQLI-001",
        "name": "WAF-SQLI-001",
        "classification": "malicious",
        "validated": True,
        "description": "Injection SQL classique dans paramètre GET",
    },
    {
        "id": "WAF-SQLI-002",
        "name": "WAF-SQLI-002",
        "classification": "malicious",
        "validated": True,
        "description": "SQLi dans corps POST JSON",
    },
    {
        "id": "WAF-SQLI-003",
        "name": "WAF-SQLI-003",
        "classification": "malicious",
        "validated": True,
        "description": "Time-based blind SQLi",
    },
    {
        "id": "WAF-XSS-001",
        "name": "WAF-XSS-001",
        "classification": "malicious",
        "validated": True,
        "description": "XSS réfléchi dans paramètre query",
    },
    {
        "id": "WAF-XSS-002",
        "name": "WAF-XSS-002",
        "classification": "malicious",
        "validated": True,
        "description": "XSS via corps PUT JSON (payload stocké)",
    },
]

_ITEMS = [ScenarioItem(**s) for s in _CORPUS]


# ── Route ─────────────────────────────────────────────────────────────────────

@router.get("/scenarios", response_model=ScenarioListResponse)
async def list_scenarios() -> ScenarioListResponse:
    """Retourne le catalogue de scénarios du corpus V1."""
    return ScenarioListResponse(items=_ITEMS, total=len(_ITEMS))
