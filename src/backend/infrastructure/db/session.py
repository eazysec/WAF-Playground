import os
from contextvars import ContextVar
from typing import Optional
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, Session

DATABASE_URL = os.getenv("WAF_DATABASE_URL", "sqlite:///./waf_playground.db")

# Umask ciblé : les fichiers SQLite créés par SQLAlchemy (y compris le WAL et le SHM)
# doivent naître avec des permissions 0600 pour satisfaire GV-10.
# On le pose uniquement autour de create_engine pour ne pas affecter les autres
# créations de fichiers du processus (logs, uploads, tmp).
_old_umask = os.umask(0o077)
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False, "timeout": 10},
)
os.umask(_old_umask)


@event.listens_for(engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA busy_timeout=5000")
    cursor.close()


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Session partagée entre AuditMiddleware et les repositories dans le même contexte de requête.
# None = chemin hors middleware (tests unitaires, CLI). AuditMiddleware set/reset ce ContextVar.
_audit_session: ContextVar[Optional[Session]] = ContextVar("_audit_session", default=None)


async def get_db():
    """Dépendance FastAPI async pour obtenir une session SQLAlchemy.

    Si AuditMiddleware a injecté une session via _audit_session (ContextVar),
    cette session est retournée directement — le middleware gère son cycle de vie.
    Sinon une nouvelle session est créée et fermée après usage.

    La version async est requise pour que le ContextVar reste visible dans la
    coroutine asyncio ; une version sync serait exécutée dans un thread (via
    contextmanager_in_threadpool) et ne verrait pas le ContextVar setté par
    le middleware.
    """
    db = _audit_session.get()
    if db is not None:
        yield db
    else:
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()
