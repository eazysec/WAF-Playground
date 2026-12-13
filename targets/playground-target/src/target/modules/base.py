"""Contrat commun des modules opérationnels."""
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from target.config import TargetMode, get_mode


def _correlation_id(request: Request) -> str:
    return request.headers.get("x-correlation-id", "")


def module_router(prefix: str, name: str) -> APIRouter:
    return APIRouter(prefix=prefix, tags=[name])
