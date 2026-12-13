"""Tests du middleware d'audit — middleware ASGI pur.

Couvre :
- Succès : 2 entrées (attempted + success), données commitées en DB.
- Exception métier (ConflictError) : 2 entrées (attempted + rejected), données NON persistées.
- Échec de l'écriture de l'outcome : rollback de la mutation, client reçoit 500,
  seule la trace "attempted" subsiste.
- GET n'écrit rien dans audit_logs.
"""

import pytest
from fastapi import FastAPI
from httpx import AsyncClient, ASGITransport
from sqlalchemy import create_engine, event as sa_event, text
from sqlalchemy.orm import sessionmaker
from alembic.config import Config
from alembic import command


def _make_cfg(db_url: str) -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", "src/backend/infrastructure/db/migrations")
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


@pytest.fixture
def audit_env(tmp_path, monkeypatch):
    """DB migrée + TestSession + mini-app avec AuditMiddleware configuré."""
    db_path = tmp_path / "audit_test.db"
    db_url = f"sqlite:///{db_path}"

    test_engine = create_engine(db_url, connect_args={"check_same_thread": False})

    @sa_event.listens_for(test_engine, "connect")
    def set_pragma(conn, _):
        cursor = conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()

    cfg = _make_cfg(db_url)
    command.upgrade(cfg, "head")

    TestSession = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

    # Patcher le module session pour que get_db() et _audit_session utilisent TestSession
    import backend.infrastructure.db.session as db_session_module
    monkeypatch.setattr(db_session_module, "engine", test_engine)
    monkeypatch.setattr(db_session_module, "SessionLocal", TestSession)

    # Mini-app avec le middleware AuditMiddleware configuré avec TestSession
    from fastapi import FastAPI
    from backend.api.middleware.audit import AuditMiddleware
    from backend.api.routers import campaigns

    mini_app = FastAPI()
    mini_app.include_router(campaigns.router, prefix="/api")
    mini_app.add_middleware(AuditMiddleware, session_factory=TestSession)

    yield mini_app, TestSession, db_path


def _count_audit(session_factory, **filters) -> int:
    db = session_factory()
    try:
        clauses = " AND ".join(f"{k}=:{k}" for k in filters)
        q = f"SELECT COUNT(*) FROM audit_logs" + (f" WHERE {clauses}" if filters else "")
        return db.execute(text(q), filters).fetchone()[0]
    finally:
        db.close()


# --- Test succès ---

async def test_success_creates_attempted_and_success_entries(audit_env):
    """POST réussi → 2 entrées : attempted + success. La campagne est en DB."""
    app, TestSession, _ = audit_env
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        resp = await c.post("/api/campaigns", json={"name": "Audit OK"})

    assert resp.status_code == 201, f"Attendu 201, reçu {resp.status_code}: {resp.text}"

    attempted = _count_audit(TestSession, outcome="attempted", http_method="POST")
    success = _count_audit(TestSession, outcome="success", http_method="POST")
    assert attempted >= 1, "Entrée 'attempted' absente"
    assert success >= 1, "Entrée 'success' absente"

    # La campagne est commitée en base
    db = TestSession()
    count = db.execute(text("SELECT COUNT(*) FROM campaigns WHERE name='Audit OK'")).fetchone()[0]
    db.close()
    assert count == 1, "Campagne non persistée après succès"


# --- Test exception métier (ConflictError) ---

async def test_conflict_creates_attempted_and_rejected(audit_env):
    """Doublon → 409. Entrées: attempted + rejected. La campagne n'est pas dupliquée."""
    app, TestSession, _ = audit_env
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        await c.post("/api/campaigns", json={"name": "Doublon"})
        resp = await c.post("/api/campaigns", json={"name": "Doublon"})

    assert resp.status_code == 409, f"Attendu 409, reçu {resp.status_code}: {resp.text}"

    attempted = _count_audit(TestSession, outcome="attempted")
    assert attempted >= 2, "Doit avoir au moins 2 entrées attempted"

    rejected = _count_audit(TestSession, outcome="rejected")
    assert rejected >= 1, "Entrée 'rejected' absente pour le doublon"

    # Une seule campagne "Doublon" en DB (pas de doublon persisté)
    db = TestSession()
    count = db.execute(text("SELECT COUNT(*) FROM campaigns WHERE name='Doublon'")).fetchone()[0]
    db.close()
    assert count == 1, "Doublon persisté en base malgré le conflit"


# --- Test échec d'écriture de l'outcome ---

async def test_outcome_write_failure_rollbacks_mutation(audit_env):
    """Si l'écriture de l'outcome échoue, la mutation est rollbackée et le client reçoit 500."""
    _, TestSession, _ = audit_env

    # Compter les campagnes avant
    db = TestSession()
    before = db.execute(text("SELECT COUNT(*) FROM campaigns")).fetchone()[0]
    db.close()

    # Factory qui fail sur le commit de la 2ème session (session mutation+outcome).
    # La 1ère session est celle de la trace "attempted" (commit normal).
    class FailingOutcomeFactory:
        def __init__(self):
            self._calls = 0

        def __call__(self):
            self._calls += 1
            session = TestSession()
            if self._calls == 2:
                def fail_commit():
                    raise Exception("simulated audit outcome write failure")
                session.commit = fail_commit
            return session

    # Mini-app dédiée à ce test avec la factory mockée injectée directement
    from fastapi import FastAPI
    from backend.api.middleware.audit import AuditMiddleware
    from backend.api.routers import campaigns

    fail_app = FastAPI()
    fail_app.include_router(campaigns.router, prefix="/api")
    fail_app.add_middleware(AuditMiddleware, session_factory=FailingOutcomeFactory())

    async with AsyncClient(transport=ASGITransport(app=fail_app), base_url="http://test") as c:
        resp = await c.post("/api/campaigns", json={"name": "Should Rollback"})

    # Le client doit recevoir 500 (le commit a échoué)
    assert resp.status_code == 500, f"Attendu 500, reçu {resp.status_code}"

    # La campagne NE doit PAS être en base (rollback)
    db = TestSession()
    after = db.execute(text("SELECT COUNT(*) FROM campaigns")).fetchone()[0]
    db.close()
    assert after == before, "Mutation non rollbackée malgré l'échec de l'outcome"

    # La trace "attempted" doit exister (session séparée commitée avant l'échec)
    attempted = _count_audit(TestSession, outcome="attempted")
    assert attempted >= 1, "Trace attempted absente"

    # La trace "error" doit exister (session séparée écrite après rollback, journal disponible)
    error_count = _count_audit(TestSession, outcome="error")
    assert error_count >= 1, "Trace 'error' absente après rollback — journal devrait être disponible"


# --- GET n'écrit rien ---

async def test_get_does_not_create_audit_entry(audit_env):
    """Un GET ne crée pas d'entrée dans audit_logs."""
    app, TestSession, _ = audit_env

    # Ajouter un endpoint GET à la mini-app
    from fastapi import FastAPI
    from backend.api.middleware.audit import AuditMiddleware
    from backend.api.routers import health

    db = TestSession()
    before = db.execute(text("SELECT COUNT(*) FROM audit_logs")).fetchone()[0]
    db.close()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        # GET sur une route inexistante → 404, mais toujours un GET
        await c.get("/api/campaigns")

    db = TestSession()
    after = db.execute(text("SELECT COUNT(*) FROM audit_logs")).fetchone()[0]
    db.close()
    assert after == before, f"GET a créé {after - before} entrée(s) dans audit_logs"


# --- Outcomes valides ---

async def test_audit_outcome_values_are_valid(audit_env):
    """Les outcomes en DB font partie des valeurs autorisées."""
    app, TestSession, _ = audit_env
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        await c.post("/api/campaigns", json={"name": "Outcome Check"})

    db = TestSession()
    outcomes = db.execute(text("SELECT DISTINCT outcome FROM audit_logs")).fetchall()
    db.close()

    valid = {"attempted", "success", "rejected", "error"}
    for row in outcomes:
        assert row[0] in valid, f"Outcome invalide : {row[0]}"
