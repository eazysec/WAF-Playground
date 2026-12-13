"""Routes contractuelles non encore implémentées.

Chaque route déclare 501 comme status code principal et ProblemDetail comme schéma
de réponse, de sorte que l'OpenAPI généré reflète la réalité du contrat.
"""

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from backend.api.schemas.errors import ProblemDetail

router = APIRouter(tags=["stubs"])

_NI_RESPONSES = {501: {"description": "Not Implemented", "model": ProblemDetail}}


def _not_implemented(feature: str, lot: str) -> JSONResponse:
    return JSONResponse(
        status_code=501,
        content={
            "type": "https://waf-playground.local/errors/not-implemented",
            "title": "Not Implemented",
            "status": 501,
            "detail": f"{feature} will be implemented in {lot}",
        },
    )


@router.get("/waf/status", status_code=501, response_model=ProblemDetail, responses=_NI_RESPONSES)
async def waf_status():
    return _not_implemented("WAF status", "LOT-04")


@router.get("/waf/profiles", status_code=501, response_model=ProblemDetail, responses=_NI_RESPONSES)
async def waf_profiles():
    return _not_implemented("WAF profiles", "LOT-04")


@router.post("/waf/profile", status_code=501, response_model=ProblemDetail, responses=_NI_RESPONSES)
async def waf_set_profile():
    return _not_implemented("WAF profile update", "LOT-04")


@router.get("/scenarios", status_code=501, response_model=ProblemDetail, responses=_NI_RESPONSES)
async def scenarios():
    return _not_implemented("Scenarios", "LOT-05")


@router.get("/events", status_code=501, response_model=ProblemDetail, responses=_NI_RESPONSES)
async def events():
    return _not_implemented("Events", "LOT-05/06")


@router.get("/rules", status_code=501, response_model=ProblemDetail, responses=_NI_RESPONSES)
async def rules():
    return _not_implemented("Rules", "LOT-04")


@router.post("/campaigns/{campaign_id}/run", status_code=501, response_model=ProblemDetail, responses=_NI_RESPONSES)
async def run_campaign(campaign_id: str):
    return _not_implemented("Campaign run", "LOT-05")


@router.get("/reports/{report_id}", status_code=501, response_model=ProblemDetail, responses=_NI_RESPONSES)
async def get_report(report_id: str):
    return _not_implemented("Reports", "LOT-07")


@router.post("/exclusions", status_code=501, response_model=ProblemDetail, responses=_NI_RESPONSES)
async def add_exclusion():
    return _not_implemented("Exclusions", "LOT-04")
