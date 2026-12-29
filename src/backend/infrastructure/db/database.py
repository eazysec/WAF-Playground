# Alias de compatibilité — exposé pour permettre `from backend.infrastructure.db.database import SessionLocal`.
# Source canonique : backend.infrastructure.db.session
from backend.infrastructure.db.session import SessionLocal, engine, get_db, _audit_session

__all__ = ["SessionLocal", "engine", "get_db", "_audit_session"]
