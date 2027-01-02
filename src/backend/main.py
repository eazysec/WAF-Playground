"""WAF Playground Backend — LOT-02"""
import asyncio
from contextlib import asynccontextmanager
import json
import logging
import os
import pathlib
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
from backend.infrastructure.db.models import Base
from backend.infrastructure.collector_worker import collect_periodically
from backend.infrastructure.repositories.collector_recovery import interrupt_expired_runs
from backend.api.routers import health, campaigns, adapters, dashboard, stubs, observations, experiments, checkpoints
from backend.api.routers import observability, learning, waf_config, scenarios, playground
from backend.infrastructure.target_catalogue import TargetCatalogue

APP_VERSION = settings.app_version

# Docs désactivées en production
docs_url = "/docs" if settings.env == "development" else None
redoc_url = "/redoc" if settings.env == "development" else None


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # GV-10 : permissions 600 sur les fichiers SQLite au démarrage.
    # start-backend.sh est bypassé par le command: override de docker-compose.lot-05.yml,
    # donc le chmod est appliqué ici, dans le lifespan FastAPI.
    #
    # Note : session.py pose un umask 0o077 autour de create_engine pour que les nouveaux
    # fichiers SQLite naissent avec 0600 dès leur création. Ce chmod reste utile pour :
    # - les déploiements existants dont les fichiers .db ont été créés avant ce fix
    # - les fichiers créés par des migrations Alembic exécutées hors du cycle create_engine
    import glob as _glob
    for _db in _glob.glob("/app/**/*.db", recursive=True) + _glob.glob("/data/**/*.db", recursive=True):
        try:
            os.chmod(_db, 0o600)
        except OSError:
            pass

    # Registre déclaratif du corpus de scénarios (F104) — chargé une fois au démarrage.
    # En cas d'erreur, le serveur démarre quand même (erreur loggée) ;
    # les routes corpus-dépendantes retournent 503.
    from backend.lib.scenario_registry import _init_registry
    _init_registry()

    # Catalogue des targets — chargé une seule fois au démarrage (immuable pendant l'exécution)
    _app.state.target_catalogue = TargetCatalogue()
    root = settings.observability_collector_root
    if root is not None:
        try:
            with os.scandir(root) as entries:
                next(entries, None)
        except OSError as error:
            raise RuntimeError("Volume de collecte inaccessible") from error
    # F68: Réconciliation des INTENT au démarrage (avant tout autre service)
    ack_vol = settings.waf_ack_volume_path
    if ack_vol is not None:
        from backend.api.routers.waf_config import reconcile_pending_intents
        session = _session_module.SessionLocal()
        try:
            count = await asyncio.to_thread(
                reconcile_pending_intents, session, ack_volume_path=ack_vol
            )
            session.commit()
            if count:
                logging.getLogger(__name__).info(
                    "Startup: %d INTENT(s) réconcilié(s)", count
                )
        except Exception as exc:
            session.rollback()
            logging.getLogger(__name__).warning("Startup reconciliation failed: %s", exc)
        finally:
            session.close()

    # Réconciliation isActive depuis engine-state.json (F-RLB isActive).
    # Le watcher WAF écrit ce fichier au démarrage du conteneur WAF.
    # Si présent : synchronise is_active en DB avec le moteur réellement actif.
    # Si absent ou illisible : laisse la DB inchangée (incertitude → statu quo).
    if ack_vol is not None:
        _engine_state = pathlib.Path(ack_vol) / "engine-state.json"
        if _engine_state.exists():
            try:
                _state = json.loads(_engine_state.read_text(encoding="utf-8"))
                _reported = _state.get("adapter_type", "")
                # Normalise les valeurs watcher (ex. "modsecurity-nginx-crs") vers
                # les clés DB (ex. "modsecurity-crs") — le watcher inclut "-nginx-" qui
                # n'est pas présent dans les adapterType enregistrés en base.
                _ENGINE_TO_DB = {
                    "modsecurity-nginx-crs": "modsecurity-crs",
                    "coraza-nginx-crs": "coraza-crs",
                }
                _reported = _ENGINE_TO_DB.get(_reported, _reported)
                if _reported:
                    _sess = _session_module.SessionLocal()
                    try:
                        from backend.infrastructure.repositories.adapter_repository import AdapterRepository
                        AdapterRepository(_sess).activate_by_type(_reported)
                        _sess.commit()
                        logging.getLogger(__name__).info(
                            "Startup: isActive réconcilié depuis engine-state.json → %s", _reported
                        )
                    except Exception as _exc:
                        _sess.rollback()
                        logging.getLogger(__name__).warning(
                            "Startup: réconciliation isActive échouée: %s", _exc
                        )
                    finally:
                        _sess.close()
            except (ValueError, OSError) as _exc:
                logging.getLogger(__name__).warning(
                    "Startup: engine-state.json illisible: %s", _exc
                )

    if root is None and settings.audit_log_path is None:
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
        playground_reconcile_seconds=settings.playground_reconcile_seconds,
        audit_log_path=settings.audit_log_path,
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
app.include_router(playground.router, prefix="/api")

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
