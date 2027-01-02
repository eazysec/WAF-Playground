"""Factory de l'application FastAPI playground-target."""
import os
import logging

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from target.config import assert_vulnerable_authorized, get_mode, DATA_DIR, BACKEND_URL, TRANSMISSION_MAX_RETRIES, TRANSMISSION_RETRY_DELAY
from target.modules.http_lab import router as http_router
from target.modules.sql_lab import router as sql_router
from target.modules.xss_lab import router as xss_router
from target.modules.files_lab import router as files_router
from target.modules.commands_lab import router as commands_router
from target.modules.benign_lab import router as benign_router
from target.modules.encoding_lab import router as encoding_router
from target.modules.auth_lab import router as auth_router
from target.modules.api_contract_lab import router as api_contract_router
from target.modules.nosql_lab import router as nosql_router
from target.stubs import router as stubs_router

logger = logging.getLogger(__name__)


def create_app(store=None, transmitter=None) -> FastAPI:
    """Construit l'application FastAPI.

    - Vérifie le mode Vulnerable à la construction (RuntimeError si non autorisé).
    - Instancie le store et le transmitter si non fournis (injection pour les tests).
    """
    # Vérifie l'autorisation mode Vulnerable avant de démarrer
    assert_vulnerable_authorized()

    if store is None:
        from target.storage.store import init_db, save_observation
        from target.storage import store as _store_module
        init_db()
        store = _store_module

    if transmitter is None:
        from target.transmission import ObservationTransmitter
        collector_url = os.environ.get("WAF_COLLECTOR_URL")
        if collector_url:
            transmitter = ObservationTransmitter.for_collector(
                collector_url, ca=os.environ["WAF_COLLECTOR_CA"],
                cert=os.environ["WAF_COLLECTOR_CERT"], key=os.environ["WAF_COLLECTOR_KEY"],
                max_retries=TRANSMISSION_MAX_RETRIES, retry_delay=TRANSMISSION_RETRY_DELAY,
            )
        else:
            transmitter = ObservationTransmitter(
                backend_url=BACKEND_URL,
                max_retries=TRANSMISSION_MAX_RETRIES,
                retry_delay=TRANSMISSION_RETRY_DELAY,
            )

    app = FastAPI(
        title="WAF Playground Target",
        version="0.3.0",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )

    # Middleware ASGI (ajouté en dernier = exécuté en premier)
    from target.middleware.instrumentation import InstrumentationMiddleware
    app.add_middleware(InstrumentationMiddleware, store=store, transmitter=transmitter)

    # Health
    @app.get("/health")
    async def health():
        mode = get_mode()
        return {"status": "ok", "mode": mode.value, "service": "playground-target"}

    # Reset déterministe
    @app.post("/admin/reset")
    async def reset_observations():
        from target.storage.store import reset_observations as do_reset
        archive_path = do_reset()
        return {"reset": True, "archive": archive_path}

    # Modules opérationnels
    app.include_router(http_router)
    app.include_router(sql_router)
    app.include_router(xss_router)
    app.include_router(files_router)
    app.include_router(commands_router)
    app.include_router(benign_router)
    app.include_router(encoding_router)
    app.include_router(auth_router)
    app.include_router(api_contract_router)
    app.include_router(nosql_router)

    # Stubs 501
    app.include_router(stubs_router)

    return app
