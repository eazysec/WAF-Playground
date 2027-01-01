"""Module Encoding — démonstration du double-encodage et de la normalisation de chemins.

Montre comment un WAF peut être contourné via des encodages imbriqués ou des
chemins non normalisés. L'application décode une 2e fois pour simuler ce qu'un
backend naïf ferait, et normalise le chemin pour détecter les path traversals
dissimulés.
"""
from __future__ import annotations

import posixpath
import re
import urllib.parse

from fastapi import Request
from fastapi.responses import JSONResponse

from target.config import TargetMode, get_mode
from target.modules.base import _correlation_id, module_router

router = module_router("/lab/encoding", "encoding")

# Patterns dangereux appliqués APRÈS décodage
_PATTERNS = [
    (re.compile(r'\.\.(\/|\\|$)'), "path-traversal"),
    (re.compile(r'\.git(/|$)', re.IGNORECASE), "git-access"),
    (re.compile(r'/etc/(passwd|shadow|hosts)\b', re.IGNORECASE), "sensitive-file"),
    (re.compile(r'\b(UNION|SELECT|DROP|INSERT|UPDATE|DELETE)\b', re.IGNORECASE), "sql-keyword"),
    (re.compile(r'<script', re.IGNORECASE), "xss-script"),
    (re.compile(r'javascript:', re.IGNORECASE), "xss-protocol"),
]


def _detect_patterns(value: str) -> list[str]:
    found = []
    for pattern, name in _PATTERNS:
        if pattern.search(value) and name not in found:
            found.append(name)
    return found


def _analyze(raw: str) -> dict:
    step2 = urllib.parse.unquote(raw)
    # Normalisation de chemin si la valeur ressemble à un chemin
    if "/" in step2 or ".." in step2:
        step3 = posixpath.normpath("/" + step2.lstrip("/"))
    else:
        step3 = step2

    # Patterns sur step2 + patterns supplémentaires sur step3
    patterns_step2 = _detect_patterns(step2)
    patterns_step3 = _detect_patterns(step3)
    seen: set[str] = set(patterns_step2)
    extra = [p for p in patterns_step3 if p not in seen]
    patterns_deduped = patterns_step2 + extra

    return {
        "input_received": raw,
        "after_extra_decode": step2,
        "after_normalization": step3,
        "single_decode_changed": raw != step2,
        "normalization_changed": step2 != step3,
        "patterns_detected": patterns_deduped,
    }


async def _extract_input(request: Request) -> str:
    """Extrait l'input : query param GET ou champ JSON POST."""
    if request.method == "GET":
        return request.query_params.get("input", "")
    try:
        body = await request.json()
        return body.get("input", "")
    except Exception:
        return ""


def _observe_response(cid: str) -> JSONResponse:
    return JSONResponse({
        "module": "encoding",
        "mode": "observe",
        "observed": True,
        "correlation_id": cid,
    })


# ── Route unique GET/POST ──────────────────────────────────────────────────────

@router.get("/")
@router.post("/")
async def encoding_endpoint(request: Request) -> JSONResponse:
    mode = get_mode()
    cid = _correlation_id(request)

    if mode == TargetMode.OBSERVE:
        return _observe_response(cid)

    raw = await _extract_input(request)
    analysis = _analyze(raw)

    if mode == TargetMode.SIMULATE:
        return JSONResponse({
            "module": "encoding",
            "mode": "simulate",
            "context": "encoding-analysis",
            **analysis,
            "accepted": True,
            "correlation_id": cid,
        })

    if mode == TargetMode.SECURE:
        patterns = analysis["patterns_detected"]
        accepted = len(patterns) == 0
        status = 200 if accepted else 400
        return JSONResponse(
            status_code=status,
            content={
                "module": "encoding",
                "mode": "secure",
                "context": "encoding-analysis",
                **analysis,
                "accepted": accepted,
                "correlation_id": cid,
            },
        )

    # VULNERABLE
    return JSONResponse({
        "module": "encoding",
        "mode": "vulnerable",
        "context": "encoding-analysis",
        **analysis,
        "accepted": True,
        "application_note": (
            "L'application traite la valeur sans vérification."
        ),
        "correlation_id": cid,
    })
