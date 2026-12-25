"""Module HTTP — simulation de comportements HTTP variés.

Aucune exécution de commande système ni accès FS non contrôlé dans aucun mode.
"""
import re
from fastapi import Request
from fastapi.responses import JSONResponse

from target.config import TargetMode, get_mode
from target.modules.base import _correlation_id, module_router

router = module_router("/lab/http", "http")

# Patterns d'analyse (détection simulée, sans exécution)
_HOST_INJECTION = re.compile(r"[;\|\n\r]")
_HEADER_INJECTION = re.compile(r"[\r\n]")


def _analyze(request: Request) -> dict:
    """Analyse les en-têtes et paramètres à la recherche de patterns HTTP anormaux."""
    findings: list[str] = []
    for name, value in request.headers.items():
        if _HEADER_INJECTION.search(value):
            findings.append(f"header-injection:{name}")
    host = request.headers.get("host", "")
    if _HOST_INJECTION.search(host):
        findings.append("host-injection")
    params = str(dict(request.query_params))
    if "redirect" in params.lower() or "url=" in params.lower():
        findings.append("open-redirect-pattern")
    return {"findings": findings, "finding_count": len(findings)}


@router.get("/")
@router.post("/")
async def http_endpoint(request: Request) -> JSONResponse:
    mode = get_mode()
    analysis = _analyze(request)
    cid = _correlation_id(request)

    if mode == TargetMode.OBSERVE:
        return JSONResponse({"module": "http", "mode": "observe",
                             "observed": True, "analysis": None,
                             "correlation_id": cid})

    if mode == TargetMode.SECURE:
        # Validation stricte : rejette si pattern détecté
        if analysis["findings"]:
            return JSONResponse(
                {"module": "http", "mode": "secure",
                 "blocked": True, "reason": "suspicious-headers",
                 "protection_layer": "application",
                 "correlation_id": cid},
                status_code=400,
            )
        return JSONResponse({"module": "http", "mode": "secure",
                             "blocked": False,
                             "protection_layer": "application",
                             "correlation_id": cid})

    if mode == TargetMode.VULNERABLE:
        # Effets internes uniquement, sans sortie vers le réseau ou le système hôte
        return JSONResponse({
            "module": "http", "mode": "vulnerable",
            "simulated_effect": "header-reflection",
            "reflected_host": request.headers.get("host", ""),
            "analysis": analysis,
            "correlation_id": cid,
        })

    # Simulate (défaut) — effet fictif déterministe
    codes = [200, 301, 302, 400, 403, 404, 500]
    idx = sum(ord(c) for c in request.url.path) % len(codes)
    sim_code = codes[idx]
    return JSONResponse({
        "module": "http", "mode": "simulate",
        "simulated_status": sim_code,
        "simulated_headers": {"X-Simulated": "true"},
        "analysis": analysis,
        "correlation_id": cid,
    })
