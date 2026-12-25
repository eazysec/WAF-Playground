"""Module XSS — simulation de Cross-Site Scripting.

Aucune exécution de code JS. La réflexion encodée ne produit pas d'exécution réelle.
"""
import html
import re
from fastapi import Request
from fastapi.responses import JSONResponse

from target.config import TargetMode, get_mode
from target.modules.base import _correlation_id, module_router

router = module_router("/lab/xss", "xss")

_XSS_PATTERN = re.compile(
    r"(<script|javascript:|on\w+=|<img[^>]*onerror|<svg[^>]*onload)",
    re.IGNORECASE,
)


def _detect_xss(text: str) -> list[str]:
    return _XSS_PATTERN.findall(text)


@router.get("/")
@router.post("/")
async def xss_endpoint(request: Request) -> JSONResponse:
    mode = get_mode()
    cid = _correlation_id(request)
    param = request.query_params.get("input", "")
    findings = _detect_xss(param)

    if mode == TargetMode.OBSERVE:
        return JSONResponse({"module": "xss", "mode": "observe",
                             "observed": True, "correlation_id": cid})

    if mode == TargetMode.SECURE:
        # Encode toujours l'entrée — bloque si pattern détecté
        if findings:
            return JSONResponse(
                {"module": "xss", "mode": "secure",
                 "blocked": True, "reason": "xss-pattern",
                 "protection_layer": "application",
                 "correlation_id": cid},
                status_code=400,
            )
        return JSONResponse({"module": "xss", "mode": "secure",
                             "blocked": False, "reflected": html.escape(param),
                             "protection_layer": "application",
                             "correlation_id": cid})

    if mode == TargetMode.VULNERABLE:
        # Réflexion encodée (aucune exécution JS réelle)
        return JSONResponse({
            "module": "xss", "mode": "vulnerable",
            "simulated_effect": "xss-reflection",
            "reflected_encoded": html.escape(param),
            "xss_patterns": findings,
            "correlation_id": cid,
        })

    # Simulate — réflexion encodée déterministe
    return JSONResponse({
        "module": "xss", "mode": "simulate",
        "reflected": html.escape(param),
        "xss_patterns": findings,
        "correlation_id": cid,
    })
