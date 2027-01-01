"""Module Benign — endpoint de trafic légitime pour démonstration de faux positifs.

Retourne TOUJOURS HTTP 200 dans tous les modes (OBSERVE, SIMULATE, SECURE, VULNERABLE).
Aucune analyse de patterns, aucun blocage applicatif : le module accepte tout contenu.
"""
from __future__ import annotations

from fastapi import Request
from fastapi.responses import JSONResponse

from target.config import TargetMode, get_mode
from target.modules.base import _correlation_id, module_router

router = module_router("/lab/benign", "benign")

_ROUTES = [
    {
        "path": "/lab/benign/code-example/",
        "methods": ["GET", "POST"],
        "description": "Plateforme de documentation sécurité — extrait de code soumis par un auteur",
    },
    {
        "path": "/lab/benign/rich-text/",
        "methods": ["GET", "POST"],
        "description": "Éditeur de contenu enrichi — HTML soumis par un rédacteur",
    },
    {
        "path": "/lab/benign/search/",
        "methods": ["GET", "POST"],
        "description": "Moteur de recherche documentaire — requête en langage naturel",
    },
]


def _truncate(value: str | None) -> str | None:
    """Tronque à 200 caractères ; retourne null si absent."""
    if value is None:
        return None
    return value[:200] if len(value) > 200 else value


def _observe_response(cid: str) -> JSONResponse:
    return JSONResponse({
        "module": "benign",
        "mode": "observe",
        "observed": True,
        "correlation_id": cid,
    })


def _full_response(
    mode: str,
    context: str,
    description: str,
    application_note: str,
    content_received: str | None,
    cid: str,
) -> JSONResponse:
    return JSONResponse({
        "module": "benign",
        "mode": mode,
        "context": context,
        "description": description,
        "application_note": application_note,
        "content_received": _truncate(content_received),
        "accepted": True,
        "correlation_id": cid,
    })


# ── Index ─────────────────────────────────────────────────────────────────────

@router.get("/")
@router.post("/")
async def benign_index(request: Request) -> JSONResponse:
    cid = _correlation_id(request)
    mode = get_mode()
    if mode == TargetMode.OBSERVE:
        return _observe_response(cid)
    return JSONResponse({
        "module": "benign",
        "mode": mode.value,
        "routes": _ROUTES,
        "correlation_id": cid,
    })


# ── code-example ──────────────────────────────────────────────────────────────

@router.get("/code-example/")
@router.post("/code-example/")
async def code_example(request: Request) -> JSONResponse:
    mode = get_mode()
    cid = _correlation_id(request)

    if mode == TargetMode.OBSERVE:
        return _observe_response(cid)

    # Extraire le contenu : param GET "snippet" ou corps JSON "code"
    content: str | None = request.query_params.get("snippet")
    if content is None:
        try:
            body = await request.json()
            content = body.get("code")
        except Exception:
            content = None

    return _full_response(
        mode=mode.value,
        context="code-example",
        description=(
            "Plateforme de documentation sécurité"
            " — extrait de code soumis par un auteur"
        ),
        application_note=(
            "L'extrait est affiché à titre documentaire."
            " Il n'est pas exécuté."
        ),
        content_received=content,
        cid=cid,
    )


# ── rich-text ─────────────────────────────────────────────────────────────────

@router.get("/rich-text/")
@router.post("/rich-text/")
async def rich_text(request: Request) -> JSONResponse:
    mode = get_mode()
    cid = _correlation_id(request)

    if mode == TargetMode.OBSERVE:
        return _observe_response(cid)

    content: str | None = None
    try:
        body = await request.json()
        content = body.get("content")
    except Exception:
        content = None

    return _full_response(
        mode=mode.value,
        context="rich-text",
        description=(
            "Éditeur de contenu enrichi"
            " — HTML soumis par un rédacteur"
        ),
        application_note=(
            "Le HTML est stocké puis restitué dans l'interface."
            " Il est rendu par le navigateur côté client."
        ),
        content_received=content,
        cid=cid,
    )


# ── search ────────────────────────────────────────────────────────────────────

@router.get("/search/")
@router.post("/search/")
async def search(request: Request) -> JSONResponse:
    mode = get_mode()
    cid = _correlation_id(request)

    if mode == TargetMode.OBSERVE:
        return _observe_response(cid)

    content: str | None = request.query_params.get("q")
    if content is None:
        try:
            body = await request.json()
            content = body.get("q")
        except Exception:
            content = None

    return _full_response(
        mode=mode.value,
        context="search",
        description=(
            "Moteur de recherche documentaire"
            " — requête en langage naturel"
        ),
        application_note=(
            "La requête est utilisée pour rechercher dans l'index documentaire."
            " Elle n'est pas interprétée comme code."
        ),
        content_received=content,
        cid=cid,
    )
