import pytest
import pathlib
import re
import ast
from httpx import AsyncClient, ASGITransport


# --- Vérifications statiques ---

def test_no_dangerous_subprocess_in_backend():
    """Aucun os.system/subprocess exposé aux données utilisateur."""
    patterns = [
        r"os\.system\s*\(",
        r"subprocess\.call\s*\(",
        r"subprocess\.run\s*\(",
        r"\beval\s*\(",
    ]
    dirs = [pathlib.Path("src/backend"), pathlib.Path("src/core")]
    for d in dirs:
        for f in d.rglob("*.py"):
            content = f.read_text()
            for p in patterns:
                for line in content.splitlines():
                    line_stripped = line.strip()
                    if line_stripped.startswith("#"):
                        continue
                    if re.search(p, line_stripped):
                        assert False, f"Pattern dangereux '{p}' trouvé dans {f}: {line_stripped}"


def test_no_waf_import_in_core():
    """Aucun import concret de moteur WAF dans core/."""
    core_path = pathlib.Path("src/core")
    for f in core_path.rglob("*.py"):
        content = f.read_text()
        try:
            tree = ast.parse(content)
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                module = getattr(node, "module", "") or ""
                for alias in getattr(node, "names", []):
                    full = f"{module}.{alias.name}" if module else alias.name
                    for waf in ["modsecurity", "coraza", "mod_security"]:
                        assert waf not in full.lower(), (
                            f"Import WAF concret dans {f}: {full}"
                        )


def test_no_waf_import_in_backend():
    backend_path = pathlib.Path("src/backend")
    for f in backend_path.rglob("*.py"):
        content = f.read_text()
        try:
            tree = ast.parse(content)
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                module = getattr(node, "module", "") or ""
                for alias in getattr(node, "names", []):
                    full = f"{module}.{alias.name}" if module else alias.name
                    assert not any(
                        waf in full.lower() for waf in ["modsecurity", "coraza"]
                    ), f"Import WAF dans {f}: {full}"


# --- Tests comportementaux ---

async def test_no_stacktrace_in_404(tmp_path, monkeypatch):
    """Une erreur 404 ne doit pas exposer de traceback Python."""
    db_path = tmp_path / "sec_test.db"
    db_url = f"sqlite:///{db_path}"
    monkeypatch.setenv("WAF_DATABASE_URL", db_url)

    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from alembic.config import Config
    from alembic import command

    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    cfg = Config()
    cfg.set_main_option("script_location", "src/backend/infrastructure/db/migrations")
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")

    TestSession = sessionmaker(bind=engine)
    import backend.infrastructure.db.session as db_session_module
    monkeypatch.setattr(db_session_module, "engine", engine)
    monkeypatch.setattr(db_session_module, "SessionLocal", TestSession)

    from backend.main import app

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        resp = await c.get("/api/this-definitely-does-not-exist")
        body = resp.text
        assert "Traceback" not in body
        assert 'File "/' not in body
        assert resp.status_code == 404


async def test_cors_no_wildcard(tmp_path, monkeypatch):
    """Un header Origin externe ne doit pas obtenir Access-Control-Allow-Origin: *"""
    db_path = tmp_path / "cors_test.db"
    db_url = f"sqlite:///{db_path}"
    monkeypatch.setenv("WAF_DATABASE_URL", db_url)

    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from alembic.config import Config
    from alembic import command

    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    cfg = Config()
    cfg.set_main_option("script_location", "src/backend/infrastructure/db/migrations")
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")

    TestSession = sessionmaker(bind=engine)
    import backend.infrastructure.db.session as db_session_module
    monkeypatch.setattr(db_session_module, "engine", engine)
    monkeypatch.setattr(db_session_module, "SessionLocal", TestSession)

    from backend.main import app

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        resp = await c.get(
            "/api/health", headers={"Origin": "https://evil.example.com"}
        )
        acao = resp.headers.get("access-control-allow-origin", "")
        assert acao != "*", "CORS wildcard détecté"


async def test_sql_integrity_after_injection_attempt(tmp_path, monkeypatch):
    """POST avec nom contenant du SQL → table campaigns intacte."""
    db_path = tmp_path / "inj_test.db"
    db_url = f"sqlite:///{db_path}"
    monkeypatch.setenv("WAF_DATABASE_URL", db_url)

    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from alembic.config import Config
    from alembic import command

    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    cfg = Config()
    cfg.set_main_option("script_location", "src/backend/infrastructure/db/migrations")
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")

    TestSession = sessionmaker(bind=engine)
    import backend.infrastructure.db.session as db_session_module
    monkeypatch.setattr(db_session_module, "engine", engine)
    monkeypatch.setattr(db_session_module, "SessionLocal", TestSession)

    from backend.main import app
    import sqlite3 as _sqlite3

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        payload = {"name": "'; DROP TABLE campaigns; --"}
        resp = await c.post("/api/campaigns", json=payload)
        # Soit 201 (nom accepté), soit 422 (validation rejetée)
        assert resp.status_code in (201, 422)
        # Vérifier que la table campaigns existe toujours
        conn = _sqlite3.connect(str(db_path))
        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='campaigns'"
        ).fetchall()
        conn.close()
        assert len(rows) == 1, "Table campaigns détruite par injection !"
