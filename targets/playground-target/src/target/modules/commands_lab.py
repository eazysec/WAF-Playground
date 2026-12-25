"""Module Commandes — simulation d'injection de commandes système.

Aucun appel subprocess, eval ou exec dans aucun mode.
Les sorties sont entièrement fictives et déterministes.
"""
import re
from fastapi import Request
from fastapi.responses import JSONResponse

from target.config import TargetMode, get_mode
from target.modules.base import _correlation_id, module_router

router = module_router("/lab/commands", "commands")

_CMD_INJECT = re.compile(
    r"[;&|`$]|\b(cat|ls|id|whoami|pwd|echo|wget|curl|nc|bash|sh)\b",
    re.IGNORECASE,
)

# Sorties fictives déterministes par commande détectée
_SIMULATED_OUTPUTS: dict[str, str] = {
    "id": "uid=1000(simulated) gid=1000(simulated) groups=1000(simulated)",
    "whoami": "simulated-user",
    "ls": "simulated-file1.txt  simulated-file2.txt",
    "pwd": "/simulated/workdir",
    "default": "Simulated command output.",
}


def _detect_injection(cmd: str) -> list[str]:
    return _CMD_INJECT.findall(cmd)


def _simulated_output(cmd: str) -> str:
    lower = cmd.lower()
    for key in _SIMULATED_OUTPUTS:
        if key != "default" and key in lower:
            return _SIMULATED_OUTPUTS[key]
    return _SIMULATED_OUTPUTS["default"]


@router.get("/")
@router.post("/")
async def commands_endpoint(request: Request) -> JSONResponse:
    mode = get_mode()
    cid = _correlation_id(request)
    cmd = request.query_params.get("cmd", "")
    findings = _detect_injection(cmd)

    if mode == TargetMode.OBSERVE:
        return JSONResponse({"module": "commands", "mode": "observe",
                             "observed": True, "correlation_id": cid})

    if mode == TargetMode.SECURE:
        if findings:
            return JSONResponse(
                {"module": "commands", "mode": "secure",
                 "blocked": True, "reason": "command-injection-pattern",
                 "protection_layer": "application",
                 "correlation_id": cid},
                status_code=400,
            )
        return JSONResponse({"module": "commands", "mode": "secure",
                             "blocked": False, "output": "Command execution disabled.",
                             "protection_layer": "application",
                             "correlation_id": cid})

    if mode == TargetMode.VULNERABLE:
        # Sortie fictive simulée (aucun subprocess réel)
        return JSONResponse({
            "module": "commands", "mode": "vulnerable",
            "simulated_effect": "command-injection",
            "simulated_output": _simulated_output(cmd),
            "injection_patterns": findings,
            "correlation_id": cid,
        })

    # Simulate
    return JSONResponse({
        "module": "commands", "mode": "simulate",
        "simulated_input": cmd[:64],
        "simulated_output": _simulated_output(cmd),
        "injection_patterns": findings,
        "correlation_id": cid,
    })
