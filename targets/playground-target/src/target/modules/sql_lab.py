"""Module SQL — simulation d'injection SQL.

Aucune exécution de requête SQL réelle ni accès base de données réelle.
Effets fictifs et déterministes dans tous les modes.
"""
import re
from fastapi import Request
from fastapi.responses import JSONResponse

from target.config import TargetMode, get_mode
from target.modules.base import _correlation_id, module_router

router = module_router("/lab/sql", "sql")

# Patterns SQL courants (analyse lexicale, sans exécution)
_SQL_PATTERN = re.compile(
    r"('|\"|--|;|/\*|\*/|union\s|select\s|drop\s|insert\s|update\s|delete\s|exec\s|xp_)",
    re.IGNORECASE,
)

# Jeu de données fictif déterministe
_SIMULATED_ROWS = [
    {"id": 1, "username": "alice", "role": "user"},
    {"id": 2, "username": "bob", "role": "admin"},
]


def _detect_injection(text: str) -> list[str]:
    return _SQL_PATTERN.findall(text)


@router.get("/")
@router.post("/")
async def sql_endpoint(request: Request) -> JSONResponse:
    mode = get_mode()
    cid = _correlation_id(request)
    query = request.query_params.get("q", "")
    findings = _detect_injection(query)

    if mode == TargetMode.OBSERVE:
        return JSONResponse({"module": "sql", "mode": "observe",
                             "observed": True, "analysis": None,
                             "correlation_id": cid})

    if mode == TargetMode.SECURE:
        if findings:
            return JSONResponse(
                {"module": "sql", "mode": "secure",
                 "blocked": True, "reason": "sql-injection-pattern",
                 "protection_layer": "application",
                 "correlation_id": cid},
                status_code=400,
            )
        return JSONResponse({"module": "sql", "mode": "secure",
                             "blocked": False, "rows": _SIMULATED_ROWS[:1],
                             "protection_layer": "application",
                             "correlation_id": cid})

    if mode == TargetMode.VULNERABLE:
        # Simule une fuite de données interne (sans accès DB réelle)
        rows = _SIMULATED_ROWS if findings else _SIMULATED_ROWS[:1]
        return JSONResponse({
            "module": "sql", "mode": "vulnerable",
            "simulated_effect": "data-leak",
            "rows": rows,
            "injection_patterns": findings,
            "correlation_id": cid,
        })

    # Simulate
    return JSONResponse({
        "module": "sql", "mode": "simulate",
        "simulated_query": f"SELECT * FROM users WHERE name = '{query[:20]}'",
        "simulated_rows": _SIMULATED_ROWS[:1],
        "injection_patterns": findings,
        "correlation_id": cid,
    })
