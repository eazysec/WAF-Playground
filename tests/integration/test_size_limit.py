"""Tests du middleware de limite de taille de corps — middleware ASGI pur."""

import pytest
from httpx import AsyncClient, ASGITransport
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from sqlalchemy import create_engine, event as sa_event
from sqlalchemy.orm import sessionmaker
from alembic.config import Config
from alembic import command
from backend.api.middleware.size_limit import ContentSizeLimitMiddleware


# --- Mini-app isolée (sans DB) pour tester le middleware seul ---

@pytest.fixture
def mini_app():
    """FastAPI minimale avec ContentSizeLimitMiddleware à 100 octets."""
    app = FastAPI()

    @app.post("/echo")
    async def echo(request_body: dict):
        return {"ok": True, "received": request_body}

    app.add_middleware(ContentSizeLimitMiddleware, max_bytes=100)
    return app


async def test_oversized_body_via_content_length(mini_app):
    """Content-Length > limite → 413."""
    async with AsyncClient(transport=ASGITransport(app=mini_app), base_url="http://test") as c:
        big_body = b"x" * 200
        resp = await c.post(
            "/echo",
            content=big_body,
            headers={"content-length": "200", "content-type": "application/json"},
        )
    assert resp.status_code == 413
    assert resp.json()["status"] == 413


async def test_body_within_limit_via_content_length(mini_app):
    """Content-Length dans la limite → 422 (corps invalide pour echo) et pas 413."""
    async with AsyncClient(transport=ASGITransport(app=mini_app), base_url="http://test") as c:
        resp = await c.post(
            "/echo",
            json={"name": "X"},
        )
    assert resp.status_code != 413


async def test_oversized_body_via_stream(mini_app):
    """Corps fragmenté (sans Content-Length) dépassant la limite → 413."""
    async def big_gen():
        yield b"x" * 110

    async with AsyncClient(transport=ASGITransport(app=mini_app), base_url="http://test") as c:
        resp = await c.post(
            "/echo",
            content=big_gen(),
            headers={"content-type": "application/octet-stream"},
        )
    assert resp.status_code == 413
    assert resp.json()["status"] == 413


# --- Test avec DB réelle (cas Codex : POST chunked → 201) ---

@pytest.fixture
def full_app(tmp_path, monkeypatch):
    """App complète avec DB migrée pour tester le cas chunked POST réel."""
    db_path = tmp_path / "size_full.db"
    db_url = f"sqlite:///{db_path}"
    monkeypatch.setenv("WAF_DATABASE_URL", db_url)

    test_engine = create_engine(db_url, connect_args={"check_same_thread": False})

    @sa_event.listens_for(test_engine, "connect")
    def set_pragma(conn, _):
        cursor = conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()

    cfg = Config()
    cfg.set_main_option("script_location", "src/backend/infrastructure/db/migrations")
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")

    TestSession = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

    import backend.infrastructure.db.session as db_session_module
    monkeypatch.setattr(db_session_module, "engine", test_engine)
    monkeypatch.setattr(db_session_module, "SessionLocal", TestSession)

    from backend.main import app
    yield app


async def test_chunked_json_within_limit_returns_201(full_app):
    """JSON fragmenté (sans Content-Length) sous la limite → 201 (cas Codex reproduit)."""
    payload = b'{"name": "chunked-campaign", "description": "sent without content-length"}'

    async def chunked_gen():
        # Envoyer en 2 morceaux pour simuler un envoi chunked
        mid = len(payload) // 2
        yield payload[:mid]
        yield payload[mid:]

    async with AsyncClient(transport=ASGITransport(app=full_app), base_url="http://test") as c:
        resp = await c.post(
            "/api/campaigns",
            content=chunked_gen(),
            headers={"content-type": "application/json"},
        )

    assert resp.status_code == 201, (
        f"JSON chunked sans Content-Length → {resp.status_code}, attendu 201. "
        f"Body: {resp.text[:300]}"
    )
    assert resp.json()["name"] == "chunked-campaign"


async def test_chunked_json_same_result_as_normal_post(full_app):
    """JSON chunked et JSON normal (Content-Length) produisent le même résultat."""
    async with AsyncClient(transport=ASGITransport(app=full_app), base_url="http://test") as c:
        # POST normal
        resp_normal = await c.post("/api/campaigns", json={"name": "normal-post"})
        assert resp_normal.status_code == 201

        # POST chunked
        payload = b'{"name": "chunked-post"}'

        async def gen():
            yield payload

        resp_chunked = await c.post(
            "/api/campaigns",
            content=gen(),
            headers={"content-type": "application/json"},
        )
        assert resp_chunked.status_code == 201
        assert resp_chunked.json()["name"] == "chunked-post"
