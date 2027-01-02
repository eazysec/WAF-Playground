"""Module API Contract — gap entre spécification OpenAPI et validation applicative.

Illustre le principe de l'article de Coraza (section 5.1) :
- En mode SIMULATE/VULNERABLE, l'application accepte tout JSON sans valider les types
  ni les formats déclarés dans sa spec OpenAPI (comportement permissif par défaut de
  nombreux frameworks comme Spring Boot ou FastAPI sans Pydantic strict).
- En mode SECURE, l'application valide les contraintes déclarées dans la spec.
- Dans tous les cas, le WAF négatif (CRS) ne détecte pas les violations de format
  non malveillantes : le modèle négatif protège contre les attaques, pas contre les
  erreurs de contrat.

Endpoints :
  GET  /lab/api-contract/spec    — spec OpenAPI de cet endpoint (statique)
  POST /lab/api-contract/items   — endpoint principal, accepte ou valide selon le mode
"""
from __future__ import annotations

import re
from typing import Any

from fastapi import Request
from fastapi.responses import JSONResponse

from target.config import TargetMode, get_mode
from target.modules.base import _correlation_id, module_router

router = module_router("/lab/api-contract", "api-contract")

# ── Spec OpenAPI statique ──────────────────────────────────────────────────────

_OPENAPI_SPEC: dict = {
    "openapi": "3.0.1",
    "info": {
        "title": "Items API — WAF Playground",
        "version": "1.0",
        "description": (
            "API de gestion d'items. Illustre le gap entre ce que la spec déclare "
            "et ce que l'application valide réellement."
        ),
    },
    "paths": {
        "/lab/api-contract/items": {
            "post": {
                "summary": "Créer un item",
                "operationId": "create_item",
                "requestBody": {
                    "required": True,
                    "content": {
                        "application/json": {
                            "schema": {"$ref": "#/components/schemas/Item"},
                        }
                    },
                },
                "responses": {
                    "200": {
                        "description": "Item accepté",
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/ItemResponse"}
                            }
                        },
                    },
                    "400": {"description": "Requête invalide (mode SECURE uniquement)"},
                },
            }
        }
    },
    "components": {
        "schemas": {
            "Item": {
                "type": "object",
                "required": ["owner"],
                "properties": {
                    "owner": {
                        "type": "string",
                        "format": "email",
                        "description": "Adresse email du créateur",
                    },
                    "description": {
                        "type": "string",
                        "description": "Description de la tâche",
                    },
                    "priority": {
                        "type": "integer",
                        "minimum": 1,
                        "maximum": 5,
                        "description": "Priorité de 1 (basse) à 5 (critique)",
                    },
                    "done": {
                        "type": "boolean",
                        "description": "true si la tâche est terminée",
                    },
                },
            },
            "ItemResponse": {
                "type": "object",
                "properties": {
                    "module": {"type": "string"},
                    "mode": {"type": "string"},
                    "accepted": {"type": "boolean"},
                    "fields_received": {"type": "object"},
                    "spec_violations": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "field": {"type": "string"},
                                "reason": {"type": "string"},
                                "value_received": {},
                            },
                        },
                    },
                    "application_note": {"type": "string"},
                    "correlation_id": {"type": "string"},
                },
            },
        }
    },
}

# ── Validation helpers ─────────────────────────────────────────────────────────

_EMAIL_RE = re.compile(r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$")


def _check_spec_violations(fields: dict) -> list[dict]:
    """Retourne la liste des champs qui violent la spec OpenAPI, sans bloquer."""
    violations: list[dict] = []

    owner = fields.get("owner")
    if owner is None:
        violations.append({
            "field": "owner",
            "reason": "champ obligatoire absent (required dans la spec)",
            "value_received": None,
        })
    elif not isinstance(owner, str) or not _EMAIL_RE.match(owner):
        violations.append({
            "field": "owner",
            "reason": "format email invalide (spec: format=email)",
            "value_received": owner,
        })

    priority = fields.get("priority")
    if priority is not None:
        if not isinstance(priority, int) or isinstance(priority, bool):
            violations.append({
                "field": "priority",
                "reason": "type attendu : integer (spec: type=integer)",
                "value_received": priority,
            })
        elif not (1 <= priority <= 5):
            violations.append({
                "field": "priority",
                "reason": "valeur hors plage [1-5] (spec: minimum=1, maximum=5)",
                "value_received": priority,
            })

    done = fields.get("done")
    if done is not None and not isinstance(done, bool):
        violations.append({
            "field": "done",
            "reason": "type attendu : boolean (spec: type=boolean)",
            "value_received": done,
        })

    return violations


def _secure_validate(fields: dict) -> dict | None:
    """Retourne la première erreur de validation en mode SECURE, ou None si valide."""
    owner = fields.get("owner")
    if owner is None:
        return {"field": "owner", "reason": "champ obligatoire absent"}
    if not isinstance(owner, str) or not _EMAIL_RE.match(owner):
        return {"field": "owner", "reason": "format email invalide"}

    priority = fields.get("priority")
    if priority is not None:
        if not isinstance(priority, int) or isinstance(priority, bool):
            return {"field": "priority", "reason": "type attendu : integer"}
        if not (1 <= priority <= 5):
            return {"field": "priority", "reason": "valeur hors plage [1-5]"}

    done = fields.get("done")
    if done is not None and not isinstance(done, bool):
        return {"field": "done", "reason": "type attendu : boolean"}

    return None


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("/spec")
async def api_contract_spec(request: Request) -> JSONResponse:
    """Retourne la spec OpenAPI de cet endpoint (identique quel que soit le mode)."""
    return JSONResponse(_OPENAPI_SPEC)


@router.post("/items")
async def api_contract_items(request: Request) -> JSONResponse:
    mode = get_mode()
    cid = _correlation_id(request)

    if mode == TargetMode.OBSERVE:
        return JSONResponse({
            "module": "api-contract",
            "mode": "observe",
            "observed": True,
            "correlation_id": cid,
        })

    try:
        fields: dict[str, Any] = await request.json()
        if not isinstance(fields, dict):
            fields = {}
    except Exception:
        fields = {}

    if mode == TargetMode.SECURE:
        error = _secure_validate(fields)
        if error:
            return JSONResponse(
                status_code=400,
                content={
                    "module": "api-contract",
                    "mode": "secure",
                    "blocked": True,
                    "validation_error": error,
                    "application_note": (
                        "Mode SECURE : l'application valide les contraintes de la spec OpenAPI. "
                        "En mode SIMULATE, cette requête aurait été acceptée."
                    ),
                    "correlation_id": cid,
                },
            )
        return JSONResponse({
            "module": "api-contract",
            "mode": "secure",
            "accepted": True,
            "fields_received": fields,
            "spec_violations": [],
            "application_note": "Mode SECURE : requête valide selon la spec OpenAPI.",
            "correlation_id": cid,
        })

    # SIMULATE ou VULNERABLE : permissif, liste les violations sans bloquer
    violations = _check_spec_violations(fields)
    note = (
        "Mode SIMULATE : l'application accepte tout JSON sans valider les types ni les formats "
        "déclarés dans la spec. Les violations sont listées à titre informatif seulement."
        if violations
        else "Requête conforme à la spec OpenAPI."
    )

    return JSONResponse({
        "module": "api-contract",
        "mode": mode.value,
        "accepted": True,
        "fields_received": fields,
        "spec_violations": violations,
        "application_note": note,
        "correlation_id": cid,
    })
