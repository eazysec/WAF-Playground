"""Module Auth — démonstration de l'absence de rate-limiting applicatif.

Montre qu'une application peut authentifier correctement les utilisateurs
tout en restant vulnérable au brute-force si elle ne mémorise pas les
tentatives. Seul un mécanisme externe (WAF rate limiting) peut bloquer
les attaques par force brute répétées.
"""
from __future__ import annotations

import secrets

from fastapi import Request
from fastapi.responses import JSONResponse

from target.config import TargetMode, get_mode
from target.modules.base import _correlation_id, module_router

router = module_router("/lab/auth", "auth")

_VALID_USERS = {"admin": "password123"}  # Seul utilisateur valide en simulation
_FAKE_TOKEN = "simulated-token-abc123"   # Token fictif, pas de valeur cryptographique

_ROUTES = [
    {
        "path": "/lab/auth/login",
        "methods": ["POST"],
        "description": "Tentative d'authentification — username/password",
    },
]

_ATTEMPT_NOTE = (
    "L'application n'a pas de mémoire des tentatives précédentes : "
    "chaque requête est traitée indépendamment. "
    "Seul un mécanisme externe (WAF rate limiting) peut bloquer les tentatives répétées."
)


def _observe_response(cid: str) -> JSONResponse:
    return JSONResponse({
        "module": "auth",
        "mode": "observe",
        "observed": True,
        "correlation_id": cid,
    })


async def _extract_credentials(request: Request) -> tuple[str, str]:
    """Extrait username et password depuis JSON ou form."""
    try:
        body = await request.json()
        return body.get("username", ""), body.get("password", "")
    except Exception:
        pass
    try:
        form = await request.form()
        return form.get("username", ""), form.get("password", "")
    except Exception:
        return "", ""


# ── Index ──────────────────────────────────────────────────────────────────────

@router.get("/")
async def auth_index(request: Request) -> JSONResponse:
    cid = _correlation_id(request)
    mode = get_mode()
    if mode == TargetMode.OBSERVE:
        return _observe_response(cid)
    return JSONResponse({
        "module": "auth",
        "mode": mode.value,
        "routes": _ROUTES,
        "correlation_id": cid,
    })


# ── Login ──────────────────────────────────────────────────────────────────────

@router.post("/login")
async def auth_login(request: Request) -> JSONResponse:
    mode = get_mode()
    cid = _correlation_id(request)

    if mode == TargetMode.OBSERVE:
        return _observe_response(cid)

    username, password = await _extract_credentials(request)

    if mode == TargetMode.VULNERABLE:
        # Mode vulnérable : authentification toujours accordée, password ignoré
        return JSONResponse({
            "module": "auth",
            "mode": "vulnerable",
            "authenticated": True,
            "username": username,
            "attempt_note": _ATTEMPT_NOTE,
            "token": _FAKE_TOKEN,
            "correlation_id": cid,
        })

    # SIMULATE ou SECURE : vérification réelle des credentials
    authenticated = _VALID_USERS.get(username) == password

    body: dict = {
        "module": "auth",
        "mode": mode.value,
        "authenticated": authenticated,
        "username": username,
        "attempt_note": _ATTEMPT_NOTE,
        "correlation_id": cid,
    }
    if authenticated:
        body["token"] = _FAKE_TOKEN

    return JSONResponse(body)
