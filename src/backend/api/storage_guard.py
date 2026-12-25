"""Latch verified SQLite storage failures without requiring a database write."""

import logging
import re
import sqlite3

from fastapi import HTTPException, Request
from sqlalchemy.exc import DBAPIError

from backend.config.settings import settings

_log = logging.getLogger(__name__)
_CRITICAL_PATH = re.compile(r"/api/(?:jobs(?:/[^/]+/(?:heartbeat|results))?|runs/[^/]+/interrupt)")
_FATAL_CODES = {
    sqlite3.SQLITE_FULL, sqlite3.SQLITE_IOERR, sqlite3.SQLITE_READONLY,
    sqlite3.SQLITE_CORRUPT, sqlite3.SQLITE_NOTADB,
}


def record_storage_failure(scope, error: Exception) -> bool:
    if (settings.observability_collector_root is None or not isinstance(error, DBAPIError)
            or not _CRITICAL_PATH.fullmatch(scope.get("path", ""))):
        return False
    code = getattr(error.orig, "sqlite_errorcode", None)
    if not isinstance(code, int) or (code & 0xFF) not in _FATAL_CODES:
        return False
    app = scope.get("app")
    if app is None:
        return False
    app.state.run_storage_failed = True
    _log.error("Storage failed during a critical run operation (SQLite code %d)", code)
    return True


def storage_failed(request: Request) -> bool:
    return getattr(request.app.state, "run_storage_failed", False)


def require_run_storage(request: Request) -> None:
    if storage_failed(request):
        raise HTTPException(503, "Persistance des runs indisponible")
