"""
tests/lot09/test_tdd_lot09_c.py — Tests TDD T-09-C (A-07-2 backend).

Périmètre :
- POST /api/learning/workshops/{id}/start : préconditions et restauration.
- Préconditions : statut READY, lot_minimum, Watchdog HEALTHY, 0 run actif,
  checkpoint factory/instructor disponible.
- D-36/D-38 : cohérence corpus hash vérifiée à l'exécution (via LabResetService).
- Réponse nominale : checkpoint restauré, consignes retournées.
- FR/EN : libellés d'erreur couverts par les codes HTTP.

Les tests comportementaux complets (UI + checkpoint réel) sont dans la qualification VM G55.
"""
from __future__ import annotations

import json
import os
import uuid
from pathlib import Path
from unittest.mock import patch

import pytest
from httpx import AsyncClient, ASGITransport
from sqlalchemy import create_engine, event as sa_event
from sqlalchemy.orm import sessionmaker
from alembic.config import Config
from alembic import command


# ── Helpers Alembic ──────────────────────────────────────────────────────────

def _make_alembic_cfg(db_url: str) -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", "src/backend/infrastructure/db/migrations")
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


def _build_session(tmp_path):
    db_file = tmp_path / f"test_{uuid.uuid4().hex}.db"
    db_url = f"sqlite:///{db_file}"
    cfg = _make_alembic_cfg(db_url)
    command.upgrade(cfg, "head")
    engine = create_engine(db_url, connect_args={"check_same_thread": False})

    @sa_event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    return engine, SessionLocal


# ── Helpers App ──────────────────────────────────────────────────────────────

def _make_app(engine, session_factory, workshops_root: Path, current_lot: int = 9):
    """Mini-app FastAPI câblée sur session_factory et workshops_root de test."""
    from fastapi import FastAPI
    from backend.api.routers import learning as learning_module
    from backend.infrastructure.db.session import get_db

    app = FastAPI()
    app.include_router(learning_module.router, prefix="/api")

    def _override_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_db
    return app


def _make_workshop_md(workshops_root: Path, *, workshop_id: str, status: str = "READY",
                      lot_minimum: str = "LOT-05", niveau: str = "3/5") -> Path:
    """Crée un fichier workshop minimal dans workshops_root."""
    workshops_root.mkdir(parents=True, exist_ok=True)
    path = workshops_root / f"{workshop_id}.md"
    path.write_text(
        f"---\n"
        f"id: {workshop_id}\n"
        f"version: \"1.0\"\n"
        f"status: {status}\n"
        f"lot_minimum: {lot_minimum}\n"
        f"niveau: {niveau}\n"
        f"duree: 30 min (estimé)\n"
        f"---\n\n"
        f"# {workshop_id} — Atelier de test\n\n"
        f"## Objectifs\n\nCeci est un atelier de test.\n\n"
        f"## Déroulement pratique\n\nÉtape 1 : vérifier l'état du lab.\n",
        encoding="utf-8",
    )
    return path


def _create_checkpoint(session_factory, **kwargs):
    """Crée un checkpoint dans la DB de test."""
    from backend.infrastructure.repositories.checkpoint_repository import CheckpointRepository
    db = session_factory()
    try:
        repo = CheckpointRepository(db)
        defaults = dict(
            name="CP test",
            description="checkpoint test",
            role="factory",
            target_mode="simulate",
            target_config_snapshot=json.dumps({"adapter_type": "modsecurity-crs", "snapshot_hash": "abc123"}),
            target_image_digest="sha256:aaaa",
            scenario_corpus_hash="corpus-hash-test",
            waf_image_digest="sha256:bbbb",
            configuration_snapshot_id=None,
        )
        defaults.update(kwargs)
        cp = repo.create(**defaults)
        db.commit()
        return cp.id
    finally:
        db.close()


# ── Fixture environnement ─────────────────────────────────────────────────────

_ENV_OK = {
    "WATCHDOG_STATUS": "HEALTHY",
    "LAB_RESET_DRY_RUN": "1",
    "WAF_CURRENT_LOT": "9",
    "SCENARIO_CORPUS_HASH": "corpus-hash-test",
    "WAF_IMAGE_DIGEST": "sha256:bbbb",
    "TARGET_IMAGE_DIGEST": "sha256:aaaa",
    "WAF_ADAPTER_TYPE": "modsecurity-crs",
    "WAF_SNAPSHOT_HASH": "abc123",
    "TARGET_MODE": "simulate",
    "PV_1_RESULT": "PASS",
    "PV_2_RESULT": "PASS",
    "PV_7_RESULT": "PASS",
    "PV_11_RESULT": "PASS",
    "PV_12_RESULT": "PASS",
}


# ── Tests ─────────────────────────────────────────────────────────────────────

@pytest.mark.anyio
async def test_start_workshop_nominal(tmp_path, monkeypatch):
    """Cas nominal : atelier READY, checkpoint factory, préconditions OK."""
    for k, v in _ENV_OK.items():
        monkeypatch.setenv(k, v)

    workshops_root = tmp_path / "workshops"
    _make_workshop_md(workshops_root, workshop_id="W-07", status="READY", lot_minimum="LOT-05")

    engine, session_factory = _build_session(tmp_path)
    _create_checkpoint(session_factory, role="factory",
                       scenario_corpus_hash="corpus-hash-test",
                       waf_image_digest="sha256:bbbb",
                       target_image_digest="sha256:aaaa")

    with patch("backend.config.settings.settings.learning_root", tmp_path), \
         patch("backend.config.settings.settings.current_lot", 9):
        app = _make_app(engine, session_factory, workshops_root)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/learning/workshops/W-07/start")

    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["ok"] is True
    assert body["workshop_id"] == "W-07"
    assert "checkpoint_id" in body
    assert "instructions_md" in body
    assert "Atelier de test" in body["instructions_md"]


@pytest.mark.anyio
async def test_start_workshop_not_found(tmp_path, monkeypatch):
    """Atelier introuvable → 404."""
    for k, v in _ENV_OK.items():
        monkeypatch.setenv(k, v)

    workshops_root = tmp_path / "workshops"
    workshops_root.mkdir()

    engine, session_factory = _build_session(tmp_path)

    with patch("backend.config.settings.settings.learning_root", tmp_path), \
         patch("backend.config.settings.settings.current_lot", 9):
        app = _make_app(engine, session_factory, workshops_root)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/learning/workshops/W-INEXISTANT/start")

    assert resp.status_code == 404


@pytest.mark.anyio
async def test_start_workshop_planned(tmp_path, monkeypatch):
    """Atelier PLANNED → 422."""
    for k, v in _ENV_OK.items():
        monkeypatch.setenv(k, v)

    workshops_root = tmp_path / "workshops"
    _make_workshop_md(workshops_root, workshop_id="W-10", status="PLANNED", lot_minimum="LOT-09")

    engine, session_factory = _build_session(tmp_path)

    with patch("backend.config.settings.settings.learning_root", tmp_path), \
         patch("backend.config.settings.settings.current_lot", 9):
        app = _make_app(engine, session_factory, workshops_root)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/learning/workshops/W-10/start")

    assert resp.status_code == 422
    assert "READY" in resp.json()["detail"]


@pytest.mark.anyio
async def test_start_workshop_lot_minimum_not_reached(tmp_path, monkeypatch):
    """lot_minimum non atteint → 422."""
    for k, v in _ENV_OK.items():
        monkeypatch.setenv(k, v)

    workshops_root = tmp_path / "workshops"
    _make_workshop_md(workshops_root, workshop_id="W-10", status="READY", lot_minimum="LOT-09")

    engine, session_factory = _build_session(tmp_path)

    # current_lot = 7, min_lot = 9 → bloqué
    with patch("backend.config.settings.settings.learning_root", tmp_path), \
         patch("backend.config.settings.settings.current_lot", 7):
        app = _make_app(engine, session_factory, workshops_root)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/learning/workshops/W-10/start")

    assert resp.status_code == 422
    assert "LOT-09" in resp.json()["detail"]


@pytest.mark.anyio
async def test_start_workshop_watchdog_failed(tmp_path, monkeypatch):
    """Watchdog FAILED → 503."""
    env = {**_ENV_OK, "WATCHDOG_STATUS": "FAILED"}
    for k, v in env.items():
        monkeypatch.setenv(k, v)

    workshops_root = tmp_path / "workshops"
    _make_workshop_md(workshops_root, workshop_id="W-07", status="READY", lot_minimum="LOT-05")

    engine, session_factory = _build_session(tmp_path)

    with patch("backend.config.settings.settings.learning_root", tmp_path), \
         patch("backend.config.settings.settings.current_lot", 9):
        app = _make_app(engine, session_factory, workshops_root)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/learning/workshops/W-07/start")

    assert resp.status_code == 503
    assert "FAILED" in resp.json()["detail"]


@pytest.mark.anyio
async def test_start_workshop_run_active(tmp_path, monkeypatch):
    """Run actif (RUNNING) → 409."""
    for k, v in _ENV_OK.items():
        monkeypatch.setenv(k, v)

    workshops_root = tmp_path / "workshops"
    _make_workshop_md(workshops_root, workshop_id="W-07", status="READY", lot_minimum="LOT-05")

    engine, session_factory = _build_session(tmp_path)
    # Créer un run RUNNING dans la DB
    db = session_factory()
    try:
        from backend.infrastructure.db.models import Run, Campaign
        import uuid as _uuid
        camp = Campaign(
            id=str(_uuid.uuid4()), name="camp-test", status="active",
        )
        db.add(camp)
        db.flush()
        run = Run(
            id=str(_uuid.uuid4()), campaign_id=camp.id, status="RUNNING",
            adapter_type="modsecurity-crs",
        )
        db.add(run)
        db.commit()
    finally:
        db.close()

    with patch("backend.config.settings.settings.learning_root", tmp_path), \
         patch("backend.config.settings.settings.current_lot", 9):
        app = _make_app(engine, session_factory, workshops_root)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/learning/workshops/W-07/start")

    assert resp.status_code == 409


@pytest.mark.anyio
async def test_start_workshop_no_checkpoint(tmp_path, monkeypatch):
    """Aucun checkpoint factory/instructor → 422."""
    for k, v in _ENV_OK.items():
        monkeypatch.setenv(k, v)

    workshops_root = tmp_path / "workshops"
    _make_workshop_md(workshops_root, workshop_id="W-07", status="READY", lot_minimum="LOT-05")

    engine, session_factory = _build_session(tmp_path)
    # Pas de checkpoint créé

    with patch("backend.config.settings.settings.learning_root", tmp_path), \
         patch("backend.config.settings.settings.current_lot", 9):
        app = _make_app(engine, session_factory, workshops_root)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/learning/workshops/W-07/start")

    assert resp.status_code == 422
    assert "checkpoint" in resp.json()["detail"].lower()


@pytest.mark.anyio
async def test_start_workshop_corpus_hash_mismatch(tmp_path, monkeypatch):
    """Divergence hash corpus (D-38) → 422 avec message explicite."""
    env = {**_ENV_OK, "SCENARIO_CORPUS_HASH": "hash-different-de-checkpoint"}
    for k, v in env.items():
        monkeypatch.setenv(k, v)

    workshops_root = tmp_path / "workshops"
    _make_workshop_md(workshops_root, workshop_id="W-07", status="READY", lot_minimum="LOT-05")

    engine, session_factory = _build_session(tmp_path)
    # checkpoint avec corpus-hash-test, env a hash-different-de-checkpoint
    _create_checkpoint(session_factory, role="factory",
                       scenario_corpus_hash="corpus-hash-test",
                       waf_image_digest="sha256:bbbb",
                       target_image_digest="sha256:aaaa")

    with patch("backend.config.settings.settings.learning_root", tmp_path), \
         patch("backend.config.settings.settings.current_lot", 9):
        app = _make_app(engine, session_factory, workshops_root)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/learning/workshops/W-07/start")

    assert resp.status_code == 422
    assert "D-38" in resp.json()["detail"] or "corpus" in resp.json()["detail"].lower()


@pytest.mark.anyio
async def test_start_workshop_path_traversal_blocked(tmp_path, monkeypatch):
    """Path traversal via workshop_id → ne peut pas accéder à des fichiers hors workshops/."""
    for k, v in _ENV_OK.items():
        monkeypatch.setenv(k, v)

    workshops_root = tmp_path / "workshops"
    workshops_root.mkdir()

    engine, session_factory = _build_session(tmp_path)

    with patch("backend.config.settings.settings.learning_root", tmp_path), \
         patch("backend.config.settings.settings.current_lot", 9):
        app = _make_app(engine, session_factory, workshops_root)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            # L'id ne peut pas être un chemin : _find_workshop fait glob("*.md"), pas un chemin direct
            resp = await client.post("/api/learning/workshops/../../etc%2Fpasswd/start")

    # 404 : id non trouvé parce qu'il ne correspond à aucun fichier
    assert resp.status_code in (404, 422)


@pytest.mark.anyio
async def test_start_workshop_prefers_instructor_over_factory(tmp_path, monkeypatch):
    """Checkpoint instructor préféré sur factory."""
    for k, v in _ENV_OK.items():
        monkeypatch.setenv(k, v)

    workshops_root = tmp_path / "workshops"
    _make_workshop_md(workshops_root, workshop_id="W-07", status="READY", lot_minimum="LOT-05")

    engine, session_factory = _build_session(tmp_path)
    _create_checkpoint(session_factory, role="factory", name="CP factory",
                       scenario_corpus_hash="corpus-hash-test",
                       waf_image_digest="sha256:bbbb",
                       target_image_digest="sha256:aaaa")
    instructor_id = _create_checkpoint(session_factory, role="instructor", name="CP instructor",
                                       scenario_corpus_hash="corpus-hash-test",
                                       waf_image_digest="sha256:bbbb",
                                       target_image_digest="sha256:aaaa")

    with patch("backend.config.settings.settings.learning_root", tmp_path), \
         patch("backend.config.settings.settings.current_lot", 9):
        app = _make_app(engine, session_factory, workshops_root)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/learning/workshops/W-07/start")

    assert resp.status_code == 200
    assert resp.json()["checkpoint_id"] == instructor_id
