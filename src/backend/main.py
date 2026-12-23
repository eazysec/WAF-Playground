"""WAF Playground Backend — LOT-02"""
import asyncio
from contextlib import asynccontextmanager
import logging
import os
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DBAPIError
from backend.api.storage_guard import record_storage_failure
from fastapi.middleware.cors import CORSMiddleware
from backend.config.settings import settings
from backend.api.middleware.size_limit import ContentSizeLimitMiddleware
from backend.api.middleware.audit import AuditMiddleware
import backend.infrastructure.db.session as _session_module
from backend.infrastructure.db.session import engine
from backend.infrastructure.db.models import Base, EnvStatus, WafTuningOperation
from backend.infrastructure.collector_worker import collect_periodically
from backend.infrastructure.repositories.collector_recovery import interrupt_expired_runs
from backend.infrastructure.repositories.checkpoint_repository import CheckpointRepository
from backend.api.routers import health, campaigns, adapters, dashboard, stubs, observations, experiments, checkpoints
from backend.api.routers import observability, learning, waf_config, scenarios

APP_VERSION = settings.app_version

# Docs désactivées en production
docs_url = "/docs" if settings.env == "development" else None
redoc_url = "/redoc" if settings.env == "development" else None


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Une preuve validée avant un arrêt du backend ne peut pas autoriser
    # le runner à reprendre des réservations au démarrage suivant.
    if os.environ.get("WATCHDOG_VERIFY_ON_STARTUP") == "1":
        with _session_module.SessionLocal() as db, db.begin():
            CheckpointRepository(db).set_env_status("needs-verification")
    # LOT-08 — Réconciliation INTENT au démarrage
    # Si une opération de tuning WAF est restée en statut INTENT (arrêt brutal entre l'étape 5
    # et l'étape 10 de la saga), l'état WAF effectif est inconnu. On passe env_status en
    # tuning_uncertain pour bloquer toute nouvelle modification jusqu'à intervention manuelle.
    with _session_module.SessionLocal() as db, db.begin():
        pending = (
            db.query(WafTuningOperation)
            .filter(WafTuningOperation.status == "INTENT")
            .first()
        )
        if pending:
            env_row = db.get(EnvStatus, 1)
            if env_row is None:
                db.add(EnvStatus(id=1, status="tuning_uncertain"))
            else:
                env_row.status = "tuning_uncertain"
            logging.getLogger(__name__).warning(
                "Startup: WafTuningOperation %s INTENT non finalisée — env_status -> tuning_uncertain",
                pending.id,
            )
    root = settings.observability_collector_root
    if root is not None:
        try:
            with os.scandir(root) as entries:
                next(entries, None)
        except OSError as error:
            raise RuntimeError("Volume de collecte inaccessible") from error
    if root is None:
        yield
        return
    interrupted = await asyncio.to_thread(
        interrupt_expired_runs, _session_module.SessionLocal,
        lease_seconds=settings.heartbeat_expiry_seconds,
    )
    if interrupted:
        logging.getLogger(__name__).warning("Collector startup interrupted %d expired runs", interrupted)
    stop = asyncio.Event()
    collector = asyncio.create_task(collect_periodically(
        _session_module.SessionLocal, root, settings.observability_poll_seconds, stop,
        reconcile_seconds=settings.observability_reconcile_seconds,
    ))
    def report_collector_exit(task):
        if not stop.is_set() and not task.cancelled():
            error = task.exception()
            logging.getLogger(__name__).error(
                "Collector stopped unexpectedly (%s)", type(error).__name__,
            )

    collector.add_done_callback(report_collector_exit)
    try:
        yield
    finally:
        stop.set()
        await collector


app = FastAPI(
    title="WAF Playground API",
    version=APP_VERSION,
    docs_url=docs_url,
    redoc_url=redoc_url,
    openapi_url="/api/openapi.json",
    lifespan=lifespan,
)

# Middlewares (le dernier ajouté est le premier exécuté)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["*"],
)
app.add_middleware(ContentSizeLimitMiddleware, max_bytes=settings.max_body_bytes)
app.add_middleware(AuditMiddleware, session_factory=lambda: _session_module.SessionLocal())

# Routers
app.include_router(health.router, prefix="/api")
app.include_router(dashboard.router, prefix="/api")
app.include_router(campaigns.router, prefix="/api")
app.include_router(adapters.router, prefix="/api")
app.include_router(stubs.router, prefix="/api")
app.include_router(observations.router, prefix="/api")
app.include_router(experiments.router, prefix="/api")
app.include_router(checkpoints.router, prefix="/api")
app.include_router(observability.router, prefix="/api")
app.include_router(learning.router, prefix="/api")
app.include_router(scenarios.router, prefix="/api")
app.include_router(waf_config.router, prefix="/api")

# Frontend static (graceful — skip si dist/ absent)
dist_path = os.path.join(os.path.dirname(__file__), "..", "frontend", "dist")
if os.path.isdir(dist_path):
    from fastapi.staticfiles import StaticFiles
    app.mount("/", StaticFiles(directory=dist_path, html=True), name="static")


# Erreurs RFC 9457

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """422 Validation Error → ProblemDetail RFC 9457.

    Les champs et leurs messages sont inclus dans 'detail' pour permettre la correction,
    sans renvoyer les valeurs brutes soumises.
    """
    field_issues = []
    for err in exc.errors():
        loc = " → ".join(str(p) for p in err.get("loc", []) if p != "body")
        msg = err.get("msg", "invalid value")
        field_issues.append(f"{loc}: {msg}" if loc else msg)
    detail = "; ".join(field_issues) if field_issues else "Validation error"
    return JSONResponse(
        status_code=422,
        media_type="application/problem+json",
        content={
            "type": "https://waf-playground.local/errors/validation-error",
            "title": "Unprocessable Entity",
            "status": 422,
            "detail": detail,
        },
    )


@app.exception_handler(DBAPIError)
async def sqlite_error_handler(request: Request, error: DBAPIError):
    # Mutations must still propagate to AuditMiddleware for rollback and audit.
    if request.method == "GET" and record_storage_failure(request.scope, error):
        return JSONResponse(status_code=503, content={"detail": "Persistance des runs indisponible"})
    raise error


@app.exception_handler(404)
async def not_found_handler(request: Request, exc):
    return JSONResponse(
        status_code=404,
        media_type="application/problem+json",
        content={
            "type": "https://waf-playground.local/errors/not-found",
            "title": "Not Found",
            "status": 404,
            "detail": f"Resource not found: {request.url.path}",
            "instance": str(request.url.path),
        },
    )


@app.exception_handler(405)
async def method_not_allowed_handler(request: Request, exc):
    return JSONResponse(
        status_code=405,
        media_type="application/problem+json",
        content={
            "type": "https://waf-playground.local/errors/method-not-allowed",
            "title": "Method Not Allowed",
            "status": 405,
        },
    )


def _openapi_patch_422(schema: dict) -> dict:
    """Remplace les références 422 FastAPI par le schéma ProblemDetail dans tout l'OpenAPI."""
    problem_ref = {"$ref": "#/components/schemas/ProblemDetail"}
    for path_item in schema.get("paths", {}).values():
        for operation in path_item.values():
            if not isinstance(operation, dict):
                continue
            responses = operation.get("responses", {})
            if "422" in responses:
                responses["422"] = {
                    "description": "Validation Error",
                    "content": {
                        "application/problem+json": {"schema": problem_ref}
                    },
                }
    return schema


_openapi_cache: dict | None = None


def custom_openapi():
    global _openapi_cache
    if _openapi_cache is not None:
        return _openapi_cache
    from fastapi.openapi.utils import get_openapi
    schema = get_openapi(
        title=app.title,
        version=app.version,
        routes=app.routes,
    )
    _openapi_patch_422(schema)
    _openapi_cache = schema
    return schema


app.openapi = custom_openapi
