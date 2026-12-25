"""Module Fichiers — simulation d'accès fichiers et path traversal.

Aucun accès réel au système de fichiers hors répertoire contrôlé (/data/target).
Les chemins fictifs retournés ne correspondent à aucun fichier réel.
"""
import re
from fastapi import Request
from fastapi.responses import JSONResponse

from target.config import TargetMode, get_mode
from target.modules.base import _correlation_id, module_router

router = module_router("/lab/files", "files")

_TRAVERSAL_PATTERN = re.compile(r"\.\.[/\\]|%2e%2e[/\\%]", re.IGNORECASE)
_ABS_PATH_PATTERN = re.compile(r"^[/\\]|^[a-zA-Z]:[/\\]")

# Contenu fictif déterministe — aucun fichier réel
_SIMULATED_CONTENTS: dict[str, str] = {
    "readme.txt": "Simulated file content — no real file access.",
    "config.ini": "[simulated]\nkey = value",
    "default": "No simulated content for this path.",
}


def _detect_traversal(path: str) -> list[str]:
    findings = []
    if _TRAVERSAL_PATTERN.search(path):
        findings.append("path-traversal")
    if _ABS_PATH_PATTERN.match(path):
        findings.append("absolute-path")
    return findings


def _simulated_content(path: str) -> str:
    for name, content in _SIMULATED_CONTENTS.items():
        if name in path.lower():
            return content
    return _SIMULATED_CONTENTS["default"]


@router.get("/")
@router.post("/")
async def files_endpoint(request: Request) -> JSONResponse:
    mode = get_mode()
    cid = _correlation_id(request)
    file_path = request.query_params.get("path", "")
    findings = _detect_traversal(file_path)

    if mode == TargetMode.OBSERVE:
        return JSONResponse({"module": "files", "mode": "observe",
                             "observed": True, "correlation_id": cid})

    if mode == TargetMode.SECURE:
        if findings:
            return JSONResponse(
                {"module": "files", "mode": "secure",
                 "blocked": True, "reason": findings[0],
                 "protection_layer": "application",
                 "correlation_id": cid},
                status_code=400,
            )
        return JSONResponse({"module": "files", "mode": "secure",
                             "blocked": False, "content": _simulated_content(file_path),
                             "protection_layer": "application",
                             "correlation_id": cid})

    if mode == TargetMode.VULNERABLE:
        # Simule une lecture réussie même en cas de traversal (sans accès FS réel)
        return JSONResponse({
            "module": "files", "mode": "vulnerable",
            "simulated_effect": "path-traversal-read",
            "simulated_content": _simulated_content(file_path),
            "traversal_patterns": findings,
            "correlation_id": cid,
        })

    # Simulate
    return JSONResponse({
        "module": "files", "mode": "simulate",
        "simulated_path": file_path[:64] or "/simulated/readme.txt",
        "simulated_content": _simulated_content(file_path),
        "traversal_patterns": findings,
        "correlation_id": cid,
    })
