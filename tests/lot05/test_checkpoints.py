"""
tests/lot05/test_checkpoints.py — TDD T-05-I : LabCheckpoint + LabResetService.

Périmètre :
- Création / suppression checkpoints
- Restauration avec pré-validation
- reset_lab (token de confirmation)
- reset applicatif idempotent
- verify_integrity PV-1 à PV-12
- Reset WAF : même adaptateur (reload_config) vs adaptateur différent (docker compose up)
- Fail-closed : healthcheck KO → needs-verification
- Résolution manuelle + re-run verify_integrity
"""
from __future__ import annotations

import json
import os
import uuid
import pytest
from unittest.mock import patch
from sqlalchemy import create_engine, event as sa_event
from sqlalchemy.orm import sessionmaker, Session
from alembic.config import Config
from alembic import command
from httpx import AsyncClient, ASGITransport


# ── Helpers Alembic ──────────────────────────────────────────────────────────

def _make_alembic_cfg(db_url: str) -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", "src/backend/infrastructure/db/migrations")
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


def _build_session(tmp_path) -> tuple:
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

def _make_app(engine, session_factory):
    """Crée une mini-app FastAPI câblée sur session_factory (DB de test).
    Patche db_session_module pour que get_db() utilise la DB de test.
    """
    from fastapi import FastAPI
    from fastapi.middleware.cors import CORSMiddleware
    import backend.infrastructure.db.session as db_session_module
    from backend.api.middleware.audit import AuditMiddleware
    from backend.api.middleware.size_limit import ContentSizeLimitMiddleware
    from backend.api.routers import checkpoints

    # Patch global pour que get_db() (Depends) utilise la DB de test
    db_session_module.engine = engine
    db_session_module.SessionLocal = session_factory

    test_app = FastAPI()
    test_app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
    test_app.add_middleware(ContentSizeLimitMiddleware, max_bytes=1 * 1024 * 1024)
    test_app.add_middleware(AuditMiddleware, session_factory=session_factory)
    test_app.include_router(checkpoints.router, prefix="/api")
    return test_app


def _make_checkpoint_payload(**kwargs) -> dict:
    defaults = {
        "name": f"cp-{uuid.uuid4().hex[:8]}",
        "role": "user",
        "target_mode": "observe",
        "target_config_snapshot": json.dumps({"adapter_type": "modsecurity-crs", "snapshot_hash": "hash-abc"}),
        "target_image_digest": "sha256:abc123",
        "scenario_corpus_hash": "corpus-hash-001",
        "wafImageDigest": "sha256:waf-test-001",
    }
    defaults.update(kwargs)
    return defaults


# ── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture()
def db_session(tmp_path):
    engine, SessionLocal = _build_session(tmp_path)
    db = SessionLocal()
    yield db
    db.close()
    engine.dispose()


@pytest.fixture()
def app_client(tmp_path):
    """Retourne (app, SessionLocal) pour construction du client dans les tests."""
    engine, SessionLocal = _build_session(tmp_path)
    app = _make_app(engine, SessionLocal)
    yield app, SessionLocal
    engine.dispose()


# ── Helpers repo direct ───────────────────────────────────────────────────────

def _create_checkpoint_direct(db: Session, **kwargs) -> str:
    from backend.infrastructure.repositories.checkpoint_repository import CheckpointRepository
    repo = CheckpointRepository(db)
    defaults = dict(
        name=f"cp-{uuid.uuid4().hex[:8]}",
        role="user",
        target_mode="observe",
        target_config_snapshot=json.dumps({"adapter_type": "modsecurity-crs", "snapshot_hash": "hash-abc"}),
        target_image_digest="sha256:abc123",
        scenario_corpus_hash="corpus-hash-001",
        waf_image_digest="sha256:abc123",
    )
    defaults.update(kwargs)
    cp = repo.create(**defaults)
    db.commit()
    return cp.id


def _create_factory_checkpoint(db: Session) -> str:
    from backend.infrastructure.repositories.checkpoint_repository import CheckpointRepository
    repo = CheckpointRepository(db)
    cp = repo.create(
        name="factory-default",
        role="factory",
        target_mode="observe",
        target_config_snapshot=json.dumps({"adapter_type": "modsecurity-crs", "snapshot_hash": "hash-factory"}),
        target_image_digest="sha256:factory",
        scenario_corpus_hash="corpus-factory",
        waf_image_digest="sha256:factory",
    )
    db.commit()
    return cp.id


# ── Tests création / suppression ─────────────────────────────────────────────

@pytest.mark.asyncio
async def test_create_checkpoint_user_ok(app_client):
    app, _ = app_client
    payload = _make_checkpoint_payload()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post("/api/checkpoints", json=payload)
    assert resp.status_code == 201
    data = resp.json()
    assert data["role"] == "user"
    assert data["protected"] is False


@pytest.mark.asyncio
async def test_create_checkpoint_blocked_if_running(app_client):
    """Création bloquée si run en status RUNNING → 409."""
    app, SessionLocal = app_client
    # Crée un run en RUNNING directement en DB
    db = SessionLocal()
    from backend.infrastructure.db.models import Campaign, Run
    camp = Campaign(name=f"c-{uuid.uuid4().hex[:6]}", status="RUNNING")
    db.add(camp)
    db.flush()
    run = Run(
        campaign_id=camp.id,
        adapter_type="modsecurity-crs",
        status="RUNNING",
        execution_id=str(uuid.uuid4()),
    )
    db.add(run)
    db.commit()
    db.close()

    payload = _make_checkpoint_payload()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post("/api/checkpoints", json=payload)
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_delete_checkpoint_factory_forbidden(app_client):
    """Suppression checkpoint factory → 403."""
    app, SessionLocal = app_client
    db = SessionLocal()
    cp_id = _create_factory_checkpoint(db)
    db.close()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.delete(f"/api/checkpoints/{cp_id}")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_delete_checkpoint_instructor_forbidden(app_client):
    """Suppression checkpoint instructor → 403."""
    app, SessionLocal = app_client
    db = SessionLocal()
    from backend.infrastructure.repositories.checkpoint_repository import CheckpointRepository
    repo = CheckpointRepository(db)
    cp = repo.create(
        name="instructor-cp",
        role="instructor",
        target_mode="simulate",
        target_config_snapshot=json.dumps({"adapter_type": "coraza-crs"}),
        target_image_digest="sha256:inst",
        scenario_corpus_hash="corpus-inst",
    )
    db.commit()
    cp_id = cp.id
    db.close()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.delete(f"/api/checkpoints/{cp_id}")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_delete_checkpoint_user_ok(app_client):
    """Suppression checkpoint user → 200."""
    app, SessionLocal = app_client
    db = SessionLocal()
    cp_id = _create_checkpoint_direct(db)
    db.close()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.delete(f"/api/checkpoints/{cp_id}")
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_list_checkpoints_filter_by_role(app_client):
    """GET /api/checkpoints?role=factory → retourne uniquement les checkpoints factory."""
    app, SessionLocal = app_client
    db = SessionLocal()
    _create_factory_checkpoint(db)
    _create_checkpoint_direct(db)  # user
    db.close()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get("/api/checkpoints?role=factory")
    assert resp.status_code == 200
    data = resp.json()
    assert all(cp["role"] == "factory" for cp in data)
    assert len(data) == 1


# ── Tests restauration ───────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_restore_blocked_if_running(app_client, monkeypatch):
    """restore_checkpoint bloqué si run RUNNING → 409."""
    monkeypatch.setenv("SCENARIO_CORPUS_HASH", "corpus-hash-001")
    monkeypatch.setenv("TARGET_IMAGE_DIGEST", "sha256:abc123")
    monkeypatch.setenv("WAF_IMAGE_DIGEST", "sha256:abc123")
    app, SessionLocal = app_client
    db = SessionLocal()
    cp_id = _create_checkpoint_direct(db)
    # Crée run RUNNING
    from backend.infrastructure.db.models import Campaign, Run
    camp = Campaign(name=f"c-{uuid.uuid4().hex[:6]}", status="RUNNING")
    db.add(camp)
    db.flush()
    run = Run(
        campaign_id=camp.id,
        adapter_type="modsecurity-crs",
        status="RUNNING",
        execution_id=str(uuid.uuid4()),
    )
    db.add(run)
    db.commit()
    db.close()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post(f"/api/checkpoints/{cp_id}/restore")
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_restore_blocked_if_corpus_hash_mismatch(app_client):
    """Corpus hash incohérent → restauration bloquée."""
    app, SessionLocal = app_client
    db = SessionLocal()
    cp_id = _create_checkpoint_direct(db, scenario_corpus_hash="")  # hash vide = invalide
    db.close()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post(f"/api/checkpoints/{cp_id}/restore")
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_restore_blocked_if_target_image_digest_mismatch(app_client):
    """target_image_digest incohérent → restauration bloquée."""
    app, SessionLocal = app_client
    db = SessionLocal()
    cp_id = _create_checkpoint_direct(db, target_image_digest="")  # vide = invalide
    db.close()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post(f"/api/checkpoints/{cp_id}/restore")
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_restore_checkpoint_corrupt_json(app_client):
    """Checkpoint corrompu (target_config_snapshot invalid JSON) → rejet avant toute action."""
    app, SessionLocal = app_client
    db = SessionLocal()
    from backend.infrastructure.repositories.checkpoint_repository import CheckpointRepository
    repo = CheckpointRepository(db)
    cp = repo.create(
        name=f"corrupt-{uuid.uuid4().hex[:6]}",
        role="user",
        target_mode="observe",
        target_config_snapshot="NOT VALID JSON {{{",
        target_image_digest="sha256:abc",
        scenario_corpus_hash="corpus-001",
    )
    db.commit()
    cp_id = cp.id
    db.close()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post(f"/api/checkpoints/{cp_id}/restore")
    assert resp.status_code == 422
    assert "corrompu" in resp.json()["detail"].lower() or "json" in resp.json()["detail"].lower()


@pytest.mark.asyncio
async def test_restore_checkpoint_ok(app_client, monkeypatch):
    """Restauration OK sur environnement sain."""
    monkeypatch.setenv("LAB_RESET_DRY_RUN", "1")
    monkeypatch.setenv("SCENARIO_CORPUS_HASH", "corpus-hash-001")
    monkeypatch.setenv("TARGET_IMAGE_DIGEST", "sha256:abc123")
    monkeypatch.setenv("WAF_IMAGE_DIGEST", "sha256:abc123")
    monkeypatch.setenv("PV_1_RESULT", "PASS")
    monkeypatch.setenv("PV_2_RESULT", "PASS")
    monkeypatch.setenv("PV_7_RESULT", "PASS")
    monkeypatch.setenv("PV_9_RESULT", "PASS")
    monkeypatch.setenv("PV_11_RESULT", "PASS")
    monkeypatch.setenv("PV_12_RESULT", "PASS")
    app, SessionLocal = app_client
    db = SessionLocal()
    cp_id = _create_checkpoint_direct(db)
    db.close()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post(f"/api/checkpoints/{cp_id}/restore")
    assert resp.status_code == 200
    assert resp.json()["ok"] is True


# ── Tests reset applicatif idempotent ────────────────────────────────────────

@pytest.mark.asyncio
async def test_reset_target_idempotent(app_client, monkeypatch):
    """2 appels successifs reset_target → même état → 200."""
    monkeypatch.setenv("LAB_RESET_DRY_RUN", "1")
    app, _ = app_client

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp1 = await client.post("/api/resets/target")
        resp2 = await client.post("/api/resets/target")
    assert resp1.status_code == 200
    assert resp2.status_code == 200
    assert resp1.json()["ok"] == resp2.json()["ok"]


# ── Tests reset_lab ──────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_reset_lab_missing_token(app_client, monkeypatch):
    """reset_lab refusé sans token de confirmation → 422."""
    monkeypatch.setenv("LAB_RESET_DRY_RUN", "1")
    monkeypatch.setenv("LAB_RESET_TOKEN", "confirm-reset")
    app, SessionLocal = app_client
    db = SessionLocal()
    cp_id = _create_factory_checkpoint(db)
    db.close()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post("/api/resets/lab", json={"confirmationToken": "mauvais-token", "checkpointId": cp_id})
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_reset_lab_correct_token(app_client, monkeypatch):
    """POST /api/resets/lab avec token correct → 200."""
    monkeypatch.setenv("LAB_RESET_DRY_RUN", "1")
    monkeypatch.setenv("LAB_RESET_TOKEN", "confirm-reset")
    monkeypatch.setenv("SCENARIO_CORPUS_HASH", "corpus-factory")
    monkeypatch.setenv("TARGET_IMAGE_DIGEST", "sha256:factory")
    monkeypatch.setenv("WAF_IMAGE_DIGEST", "sha256:factory")
    monkeypatch.setenv("PV_1_RESULT", "PASS")
    monkeypatch.setenv("PV_2_RESULT", "PASS")
    monkeypatch.setenv("PV_7_RESULT", "PASS")
    monkeypatch.setenv("PV_9_RESULT", "PASS")
    monkeypatch.setenv("PV_11_RESULT", "PASS")
    monkeypatch.setenv("PV_12_RESULT", "PASS")
    app, SessionLocal = app_client
    db = SessionLocal()
    cp_id = _create_factory_checkpoint(db)
    db.close()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post("/api/resets/lab", json={"confirmationToken": "confirm-reset", "checkpointId": cp_id})
    assert resp.status_code == 200
    assert resp.json()["ok"] is True


@pytest.mark.asyncio
async def test_reset_lab_wrong_token(app_client, monkeypatch):
    """POST /api/resets/lab avec token incorrect → 422."""
    monkeypatch.setenv("LAB_RESET_DRY_RUN", "1")
    monkeypatch.setenv("LAB_RESET_TOKEN", "confirm-reset")
    app, SessionLocal = app_client
    db = SessionLocal()
    cp_id = _create_factory_checkpoint(db)
    db.close()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post("/api/resets/lab", json={"confirmationToken": "wrong", "checkpointId": cp_id})
    assert resp.status_code == 422


# ── Tests verify_integrity PV-* ──────────────────────────────────────────────

def test_verify_integrity_pass_on_healthy_env(db_session, monkeypatch):
    """verify_integrity PASS sur environnement sain."""
    monkeypatch.setenv("LAB_RESET_DRY_RUN", "1")
    monkeypatch.setenv("WATCHDOG_STATUS", "HEALTHY")

    from backend.domain.lab_reset_service import LabResetService
    svc = LabResetService()

    cp_id = _create_checkpoint_direct(
        db_session,
        target_config_snapshot=json.dumps({"adapter_type": "modsecurity-crs", "snapshot_hash": "hash-abc"}),
        target_image_digest="sha256:abc",
        scenario_corpus_hash="corpus-001",
        target_mode="observe",
        waf_image_digest="sha256:abc",
    )
    monkeypatch.setenv("WAF_ADAPTER_TYPE", "modsecurity-crs")
    monkeypatch.setenv("WAF_SNAPSHOT_HASH", "hash-abc")
    monkeypatch.setenv("TARGET_MODE", "observe")
    monkeypatch.setenv("WAF_IMAGE_DIGEST", "sha256:abc")
    monkeypatch.setenv("SCENARIO_CORPUS_HASH", "corpus-001")
    monkeypatch.setenv("TARGET_IMAGE_DIGEST", "sha256:abc")
    monkeypatch.setenv("PV_1_RESULT", "PASS")
    monkeypatch.setenv("PV_2_RESULT", "PASS")
    monkeypatch.setenv("PV_7_RESULT", "PASS")
    monkeypatch.setenv("PV_9_RESULT", "PASS")
    monkeypatch.setenv("PV_11_RESULT", "PASS")
    monkeypatch.setenv("PV_12_RESULT", "PASS")

    result = svc.verify_integrity(cp_id, db_session)
    assert result["ok"] is True
    assert result["env_status"] == "healthy"
    assert len(result["checks"]) == 12


def test_verify_integrity_pv4_adapter_mismatch(db_session, monkeypatch):
    """PV-4 : adaptateur actif != snapshot → FAIL."""
    monkeypatch.setenv("LAB_RESET_DRY_RUN", "1")
    monkeypatch.setenv("WATCHDOG_STATUS", "HEALTHY")

    from backend.domain.lab_reset_service import LabResetService
    svc = LabResetService()

    cp_id = _create_checkpoint_direct(
        db_session,
        target_config_snapshot=json.dumps({"adapter_type": "modsecurity-crs", "snapshot_hash": "hash-abc"}),
    )
    monkeypatch.setenv("WAF_ADAPTER_TYPE", "coraza-crs")  # différent du snapshot

    result = svc.verify_integrity(cp_id, db_session)
    pv4 = next(c for c in result["checks"] if c["id"] == "PV-4")
    assert pv4["result"] == "FAIL"
    assert result["ok"] is False
    assert result["env_status"] == "needs-verification"


def test_verify_integrity_pv5_snapshot_hash_mismatch(db_session, monkeypatch):
    """PV-5 : config WAF hash incohérent → FAIL."""
    monkeypatch.setenv("LAB_RESET_DRY_RUN", "1")
    monkeypatch.setenv("WATCHDOG_STATUS", "HEALTHY")

    from backend.domain.lab_reset_service import LabResetService
    svc = LabResetService()

    cp_id = _create_checkpoint_direct(
        db_session,
        target_config_snapshot=json.dumps({"adapter_type": "modsecurity-crs", "snapshot_hash": "hash-expected"}),
    )
    monkeypatch.setenv("WAF_ADAPTER_TYPE", "modsecurity-crs")
    monkeypatch.setenv("WAF_SNAPSHOT_HASH", "hash-different")

    result = svc.verify_integrity(cp_id, db_session)
    pv5 = next(c for c in result["checks"] if c["id"] == "PV-5")
    assert pv5["result"] == "FAIL"
    assert result["ok"] is False


def test_verify_integrity_pv6_target_mode_mismatch(db_session, monkeypatch):
    """PV-6 : mode cible actif != target_mode du checkpoint → FAIL."""
    monkeypatch.setenv("LAB_RESET_DRY_RUN", "1")
    monkeypatch.setenv("WATCHDOG_STATUS", "HEALTHY")

    from backend.domain.lab_reset_service import LabResetService
    svc = LabResetService()

    cp_id = _create_checkpoint_direct(
        db_session,
        target_mode="secure",
        target_config_snapshot=json.dumps({"adapter_type": "modsecurity-crs", "snapshot_hash": "hash-abc"}),
    )
    monkeypatch.setenv("TARGET_MODE", "observe")  # différent de secure

    result = svc.verify_integrity(cp_id, db_session)
    pv6 = next(c for c in result["checks"] if c["id"] == "PV-6")
    assert pv6["result"] == "FAIL"
    assert result["ok"] is False


def test_verify_integrity_pv10_corpus_hash_mismatch(db_session, monkeypatch):
    """PV-10 : hash corpus incohérent → FAIL."""
    monkeypatch.setenv("LAB_RESET_DRY_RUN", "1")
    monkeypatch.setenv("WATCHDOG_STATUS", "HEALTHY")

    from backend.domain.lab_reset_service import LabResetService
    svc = LabResetService()

    cp_id = _create_checkpoint_direct(
        db_session,
        scenario_corpus_hash="corpus-expected",
        target_config_snapshot=json.dumps({"adapter_type": "modsecurity-crs", "snapshot_hash": "hash-abc"}),
    )
    monkeypatch.setenv("SCENARIO_CORPUS_HASH", "corpus-different")

    result = svc.verify_integrity(cp_id, db_session)
    pv10 = next(c for c in result["checks"] if c["id"] == "PV-10")
    assert pv10["result"] == "FAIL"
    assert result["ok"] is False


def test_verify_integrity_resolution_liberates(db_session, monkeypatch):
    """Résolution manuelle + re-run verify_integrity → libère si PASS."""
    monkeypatch.setenv("LAB_RESET_DRY_RUN", "1")
    monkeypatch.setenv("WATCHDOG_STATUS", "HEALTHY")

    from backend.domain.lab_reset_service import LabResetService
    from backend.infrastructure.repositories.checkpoint_repository import CheckpointRepository
    svc = LabResetService()

    cp_id = _create_checkpoint_direct(
        db_session,
        target_config_snapshot=json.dumps({"adapter_type": "modsecurity-crs", "snapshot_hash": "hash-abc"}),
        target_image_digest="sha256:abc",
        scenario_corpus_hash="corpus-001",
        target_mode="observe",
        waf_image_digest="sha256:abc",
    )

    # Premier run avec adaptateur incohérent → needs-verification
    monkeypatch.setenv("WAF_ADAPTER_TYPE", "coraza-crs")
    result1 = svc.verify_integrity(cp_id, db_session)
    assert result1["ok"] is False

    repo = CheckpointRepository(db_session)
    assert repo.get_env_status() == "needs-verification"

    # "Résolution" : on corrige l'env
    monkeypatch.setenv("WAF_ADAPTER_TYPE", "modsecurity-crs")
    monkeypatch.setenv("WAF_SNAPSHOT_HASH", "hash-abc")
    monkeypatch.setenv("TARGET_MODE", "observe")
    monkeypatch.setenv("WAF_IMAGE_DIGEST", "sha256:abc")
    monkeypatch.setenv("TARGET_IMAGE_DIGEST", "sha256:abc")
    monkeypatch.setenv("SCENARIO_CORPUS_HASH", "corpus-001")
    monkeypatch.setenv("PV_1_RESULT", "PASS")
    monkeypatch.setenv("PV_2_RESULT", "PASS")
    monkeypatch.setenv("PV_7_RESULT", "PASS")
    monkeypatch.setenv("PV_9_RESULT", "PASS")
    monkeypatch.setenv("PV_11_RESULT", "PASS")
    monkeypatch.setenv("PV_12_RESULT", "PASS")

    result2 = svc.verify_integrity(cp_id, db_session)
    assert result2["ok"] is True
    assert repo.get_env_status() == "healthy"


# ── Tests reset WAF mécanisme ────────────────────────────────────────────────

def test_reset_waf_same_adapter_uses_reload_config(db_session, monkeypatch):
    """Reset WAF même adaptateur → reload_config() sans recréation Docker."""
    monkeypatch.setenv("LAB_RESET_DRY_RUN", "1")
    monkeypatch.setenv("WAF_ADAPTER_TYPE", "modsecurity-crs")
    monkeypatch.setenv("WAF_IMAGE_DIGEST", "sha256:abc")

    from backend.domain.lab_reset_service import LabResetService
    svc = LabResetService()

    cp_id = _create_checkpoint_direct(
        db_session,
        target_config_snapshot=json.dumps({"adapter_type": "modsecurity-crs"}),
        target_image_digest="sha256:abc",
        waf_image_digest="sha256:abc",
    )
    result = svc.reset_waf(cp_id, db_session)
    assert result["action"] == "reload_config"


def test_reset_waf_different_adapter_uses_docker_compose(db_session, monkeypatch):
    """Reset WAF adaptateur différent → docker compose up (recréation, pas restart)."""
    monkeypatch.setenv("LAB_RESET_DRY_RUN", "1")
    monkeypatch.setenv("WAF_ADAPTER_TYPE", "coraza-crs")  # différent du checkpoint
    monkeypatch.setenv("WAF_IMAGE_DIGEST", "sha256:abc")

    from backend.domain.lab_reset_service import LabResetService
    svc = LabResetService()

    cp_id = _create_checkpoint_direct(
        db_session,
        target_config_snapshot=json.dumps({"adapter_type": "modsecurity-crs"}),
        target_image_digest="sha256:abc",
        waf_image_digest="sha256:abc",
    )
    result = svc.reset_waf(cp_id, db_session)
    assert result["action"] == "docker_compose_up"


def test_reset_waf_image_digest_mismatch_blocked(db_session, monkeypatch):
    """Image Docker WAF différente du checkpoint → restauration bloquée."""
    monkeypatch.setenv("LAB_RESET_DRY_RUN", "1")
    monkeypatch.setenv("WAF_IMAGE_DIGEST", "sha256:different-image")

    from backend.domain.lab_reset_service import LabResetService, LabResetError
    svc = LabResetService()

    cp_id = _create_checkpoint_direct(
        db_session,
        target_config_snapshot=json.dumps({"adapter_type": "modsecurity-crs"}),
        target_image_digest="sha256:abc",
        waf_image_digest="sha256:abc",
    )
    with pytest.raises(LabResetError, match="bloquée"):
        svc.reset_waf(cp_id, db_session)


# ── Test fail-closed ─────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_fail_closed_healthcheck_ko_post_restore(app_client, monkeypatch):
    """Fail-closed : healthcheck WAF KO post-restore → environnement needs-verification."""
    monkeypatch.setenv("LAB_RESET_DRY_RUN", "1")
    monkeypatch.setenv("WATCHDOG_STATUS", "UNHEALTHY")

    app, SessionLocal = app_client
    db = SessionLocal()
    cp_id = _create_checkpoint_direct(
        db,
        target_config_snapshot=json.dumps({"adapter_type": "modsecurity-crs", "snapshot_hash": "h"}),
        target_image_digest="sha256:abc",
        scenario_corpus_hash="c-001",
    )
    db.close()

    # La restauration en soi ne teste pas le watchdog (c'est en pré-validation),
    # donc on vérifie l'intégrité manuellement
    db2 = SessionLocal()
    from backend.domain.lab_reset_service import LabResetService
    from backend.infrastructure.repositories.checkpoint_repository import CheckpointRepository
    svc = LabResetService()
    result = svc.verify_integrity(cp_id, db2)
    pv3 = next(c for c in result["checks"] if c["id"] == "PV-3")
    assert pv3["result"] == "FAIL"
    repo = CheckpointRepository(db2)
    assert repo.get_env_status() == "needs-verification"
    db2.close()


# ── Tests GET /api/resets/status ─────────────────────────────────────────────

@pytest.mark.asyncio
async def test_get_reset_status_default_needs_verification(app_client):
    """Sans ligne EnvStatus en DB, l'état par défaut est 'needs-verification' (fail-secure)."""
    app, _ = app_client
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get("/api/resets/status")
    assert resp.status_code == 200
    assert resp.json()["status"] == "needs-verification"


# ── Tests endpoint external-pv ───────────────────────────────────────────────

@pytest.mark.asyncio
async def test_external_pv_records_pass(app_client):
    """POST /api/env/external-pv avec token valide et restoration_id → enregistre PV-11 PASS."""
    app, _ = app_client
    with patch.dict(os.environ, {"EXTERNAL_CHECK_TOKEN": "ext-test-token"}):
        from backend.infrastructure import external_pv_store
        external_pv_store.clear()
        # restoration_id obligatoire : initialiser une restauration active avant l'envoi.
        external_pv_store.begin_restore("rid-test-001", "cp-test-001")
        # mark_resets_done() requis : les PVs ne sont acceptées qu'après la phase de reset.
        external_pv_store.mark_resets_done()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            r = await client.post(
                "/api/env/external-pv",
                json={"pv_id": "PV-11", "result": "PASS", "detail": "isolated",
                      "restoration_id": "rid-test-001"},
                headers={"X-External-Check-Token": "ext-test-token"},
            )
        assert r.status_code == 200
        result = external_pv_store.get_pv("PV-11")
        assert result["result"] == "PASS"
        external_pv_store.clear()


@pytest.mark.asyncio
async def test_external_pv_rejects_missing_restoration_id(app_client):
    """POST /api/env/external-pv sans restoration_id → 422."""
    app, _ = app_client
    with patch.dict(os.environ, {"EXTERNAL_CHECK_TOKEN": "ext-test-token"}):
        from backend.infrastructure import external_pv_store
        external_pv_store.clear()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            r = await client.post(
                "/api/env/external-pv",
                json={"pv_id": "PV-11", "result": "PASS", "detail": "isolated"},
                headers={"X-External-Check-Token": "ext-test-token"},
            )
        assert r.status_code == 422
        external_pv_store.clear()


@pytest.mark.asyncio
async def test_external_pv_rejects_no_active_restoration(app_client):
    """POST /api/env/external-pv avec restoration_id mais aucune restauration active → 409."""
    app, _ = app_client
    with patch.dict(os.environ, {"EXTERNAL_CHECK_TOKEN": "ext-test-token"}):
        from backend.infrastructure import external_pv_store
        external_pv_store.clear()  # _current_restoration_id=""
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            r = await client.post(
                "/api/env/external-pv",
                json={"pv_id": "PV-11", "result": "PASS", "detail": "isolated",
                      "restoration_id": "rid-stale-001"},
                headers={"X-External-Check-Token": "ext-test-token"},
            )
        assert r.status_code == 409
        assert "aucune restauration active" in r.json().get("error", "")
        external_pv_store.clear()


@pytest.mark.asyncio
async def test_external_pv_rejects_resets_not_done(app_client):
    """POST /api/env/external-pv avec restoration_id valide mais resets non terminés → 409."""
    app, _ = app_client
    with patch.dict(os.environ, {"EXTERNAL_CHECK_TOKEN": "ext-test-token"}):
        from backend.infrastructure import external_pv_store
        external_pv_store.clear()
        external_pv_store.begin_restore("rid-test-002", "cp-test-002")
        # mark_resets_done() NON appelé : resets encore en cours
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            r = await client.post(
                "/api/env/external-pv",
                json={"pv_id": "PV-11", "result": "PASS", "detail": "isolated",
                      "restoration_id": "rid-test-002"},
                headers={"X-External-Check-Token": "ext-test-token"},
            )
        assert r.status_code == 409
        assert "resets non terminés" in r.json().get("error", "")
        external_pv_store.clear()


@pytest.mark.asyncio
async def test_external_pv_rejects_invalid_token(app_client):
    """POST /api/env/external-pv avec mauvais token → 401."""
    app, _ = app_client
    with patch.dict(os.environ, {"EXTERNAL_CHECK_TOKEN": "ext-test-token"}):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            r = await client.post(
                "/api/env/external-pv",
                json={"pv_id": "PV-11", "result": "PASS", "detail": "isolated"},
                headers={"X-External-Check-Token": "wrong-token"},
            )
        assert r.status_code == 401


@pytest.mark.asyncio
async def test_current_restoration_exposes_resets_done(app_client):
    """GET /resets/current-restoration retourne resets_done=False avant mark_resets_done(), True après."""
    app, _ = app_client
    from backend.infrastructure import external_pv_store
    external_pv_store.clear()
    external_pv_store.begin_restore("rid-rd-001", "cp-rd-001")
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r1 = await client.get("/api/resets/current-restoration")
        assert r1.status_code == 200
        assert r1.json()["restoration_id"] == "rid-rd-001"
        assert r1.json()["resets_done"] is False
        external_pv_store.mark_resets_done()
        r2 = await client.get("/api/resets/current-restoration")
        assert r2.json()["resets_done"] is True
    external_pv_store.clear()


def test_external_pv_store_entry_has_timestamp():
    """set_pv() enregistre un horodatage (ts > 0) pour chaque entrée."""
    from backend.infrastructure import external_pv_store
    external_pv_store.clear()
    external_pv_store.set_pv("PV-12", "PASS", "port check ok")
    entry = external_pv_store.get_pv("PV-12")
    assert entry["result"] == "PASS"
    assert "ts" in entry
    assert entry["ts"] > 0
    # Entrée absente → ts = 0.0
    missing = external_pv_store.get_pv("PV-7")
    assert missing["ts"] == 0.0
    external_pv_store.clear()


def test_restore_checkpoint_clears_external_pv_store(db_session, monkeypatch):
    """restore_checkpoint() vide le store PV externe en début de restauration.

    Garantit qu'un signal PASS antérieur ne peut pas être réutilisé après
    un changement d'état : seules les preuves émises après la restauration comptent.
    """
    monkeypatch.setenv("LAB_RESET_DRY_RUN", "1")
    monkeypatch.setenv("WATCHDOG_STATUS", "HEALTHY")
    monkeypatch.setenv("WAF_ADAPTER_TYPE", "modsecurity-crs")
    monkeypatch.setenv("WAF_SNAPSHOT_HASH", "hash-restore-test")
    monkeypatch.setenv("TARGET_MODE", "observe")
    monkeypatch.setenv("WAF_IMAGE_DIGEST", "sha256:restore-waf")
    monkeypatch.setenv("TARGET_IMAGE_DIGEST", "sha256:restore-tgt")
    monkeypatch.setenv("SCENARIO_CORPUS_HASH", "corpus-restore")
    monkeypatch.setenv("PV_1_RESULT", "PASS")
    monkeypatch.setenv("PV_2_RESULT", "PASS")
    monkeypatch.setenv("PV_7_RESULT", "PASS")
    monkeypatch.setenv("PV_11_RESULT", "PASS")
    monkeypatch.setenv("PV_12_RESULT", "PASS")

    from backend.domain.lab_reset_service import LabResetService
    from backend.infrastructure import external_pv_store

    # Pré-peupler le store avec un résultat antérieur
    external_pv_store.set_pv("PV-11", "PASS", "signal antérieur à la restauration")
    assert external_pv_store.get_pv("PV-11")["result"] == "PASS"

    cp_id = _create_checkpoint_direct(
        db_session,
        target_config_snapshot=json.dumps({
            "adapter_type": "modsecurity-crs",
            "snapshot_hash": "hash-restore-test",
        }),
        target_image_digest="sha256:restore-tgt",
        scenario_corpus_hash="corpus-restore",
        target_mode="observe",
        waf_image_digest="sha256:restore-waf",
    )

    svc = LabResetService()
    # restore_checkpoint doit vider le store avant de procéder
    try:
        svc.restore_checkpoint(cp_id, db_session)
    except Exception:
        pass  # La restauration peut échouer en PV (dry-run) ; ce qui compte c'est le clear()

    # Le store doit avoir été vidé (le PASS antérieur ne doit plus être là)
    assert external_pv_store.get_pv("PV-11")["result"] == "FAIL"
    external_pv_store.clear()


def test_begin_restore_invalidates_previous_proofs():
    """begin_restore() invalide les preuves d'une restauration précédente.

    Une preuve enregistrée avant begin_restore() ne doit pas être retournée
    comme PASS si un restoration_id est fourni à get_pv().
    """
    from backend.infrastructure import external_pv_store
    external_pv_store.clear()

    # Restauration 1 : enregistrer une preuve
    external_pv_store.begin_restore("rid-1")
    external_pv_store.set_pv("PV-11", "PASS", "restauration 1")
    assert external_pv_store.get_pv("PV-11", restoration_id="rid-1")["result"] == "PASS"

    # Restauration 2 : begin_restore vide le store
    external_pv_store.begin_restore("rid-2")
    # La preuve rid-1 a été effacée
    assert external_pv_store.get_pv("PV-11", restoration_id="rid-2")["result"] == "FAIL"
    assert external_pv_store.get_pv("PV-11", restoration_id="rid-2")["detail"] == "external-check-not-received"

    # Nouvelle preuve pour rid-2
    external_pv_store.set_pv("PV-11", "PASS", "restauration 2")
    assert external_pv_store.get_pv("PV-11", restoration_id="rid-2")["result"] == "PASS"
    # Demander avec l'ancien rid → rejet
    assert external_pv_store.get_pv("PV-11", restoration_id="rid-1")["result"] == "FAIL"

    external_pv_store.clear()


def test_get_pv_restoration_id_mismatch_returns_fail():
    """get_pv(restoration_id=...) retourne FAIL si l'entrée appartient à une autre restauration."""
    from backend.infrastructure import external_pv_store
    external_pv_store.clear()

    external_pv_store.begin_restore("rid-A")
    external_pv_store.set_pv("PV-7", "PASS", "check ok")

    # Bon restoration_id → PASS
    assert external_pv_store.get_pv("PV-7", restoration_id="rid-A")["result"] == "PASS"
    # Mauvais restoration_id → FAIL avec motif explicite
    result = external_pv_store.get_pv("PV-7", restoration_id="rid-B")
    assert result["result"] == "FAIL"
    assert "autre restauration" in result["detail"]
    # Sans restoration_id → retourne l'entrée telle quelle (pas de filtrage)
    assert external_pv_store.get_pv("PV-7")["result"] == "PASS"

    external_pv_store.clear()


@pytest.mark.asyncio
async def test_verify_checkpoint_endpoint(app_client, monkeypatch):
    """POST /api/checkpoints/{id}/verify appelle verify_integrity sans refaire les resets.

    La restauration complète (reset_target + reset_waf) ne doit pas être déclenchée.
    Seule verify_integrity est appelée.
    """
    monkeypatch.setenv("LAB_RESET_DRY_RUN", "1")
    monkeypatch.setenv("WATCHDOG_STATUS", "HEALTHY")
    monkeypatch.setenv("WAF_ADAPTER_TYPE", "modsecurity-crs")
    monkeypatch.setenv("WAF_SNAPSHOT_HASH", "hash-verify-test")
    monkeypatch.setenv("TARGET_MODE", "observe")
    monkeypatch.setenv("WAF_IMAGE_DIGEST", "sha256:verify-waf")
    monkeypatch.setenv("TARGET_IMAGE_DIGEST", "sha256:verify-tgt")
    monkeypatch.setenv("SCENARIO_CORPUS_HASH", "corpus-verify")
    monkeypatch.setenv("PV_1_RESULT", "PASS")
    monkeypatch.setenv("PV_2_RESULT", "PASS")
    monkeypatch.setenv("PV_7_RESULT", "PASS")
    monkeypatch.setenv("PV_11_RESULT", "PASS")
    monkeypatch.setenv("PV_12_RESULT", "PASS")

    app, sf = app_client
    with sf() as db:
        cp_id = _create_checkpoint_direct(
            db,
            target_config_snapshot=json.dumps({
                "adapter_type": "modsecurity-crs",
                "snapshot_hash": "hash-verify-test",
            }),
            target_image_digest="sha256:verify-tgt",
            scenario_corpus_hash="corpus-verify",
            target_mode="observe",
            waf_image_digest="sha256:verify-waf",
        )
        db.commit()

    reset_calls = []

    from backend.domain import lab_reset_service as lrs_module
    orig_reset_target = lrs_module.LabResetService.reset_target
    orig_reset_waf = lrs_module.LabResetService.reset_waf

    def spy_reset_target(self, session):
        reset_calls.append("reset_target")
        return orig_reset_target(self, session)

    def spy_reset_waf(self, cp_id, session):
        reset_calls.append("reset_waf")
        return orig_reset_waf(self, cp_id, session)

    with patch.object(lrs_module.LabResetService, "reset_target", spy_reset_target), \
         patch.object(lrs_module.LabResetService, "reset_waf", spy_reset_waf):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post(f"/api/checkpoints/{cp_id}/verify")

    # L'endpoint verify ne doit pas déclencher reset_target ni reset_waf
    assert "reset_target" not in reset_calls
    assert "reset_waf" not in reset_calls
    # La réponse doit exister (200 ou 422 selon l'état des PVs en dry-run)
    assert resp.status_code in (200, 422)


# ── Tests env_status updated_at ──────────────────────────────────────────────

def test_set_env_status_healthy_to_healthy_refreshes_timestamp(db_session):
    """set_env_status healthy → healthy doit toujours rafraîchir updated_at.

    Régression couverte : SQLAlchemy onupdate ne se déclenche pas quand la
    valeur de status ne change pas.  Le fix explicite row.updated_at = utcnow().
    """
    import time
    from backend.infrastructure.repositories.checkpoint_repository import CheckpointRepository

    repo = CheckpointRepository(db_session)

    # Premier appel : crée la ligne
    repo.set_env_status("healthy")
    db_session.commit()
    row = repo.get_env_status_row()
    assert row is not None
    ts1 = row.updated_at

    # Pause de 20ms pour que les timestamps ISO diffèrent
    time.sleep(0.02)

    # Deuxième appel healthy → healthy : updated_at doit changer
    repo.set_env_status("healthy")
    db_session.commit()
    db_session.expire(row)
    row2 = repo.get_env_status_row()
    ts2 = row2.updated_at

    assert ts2 > ts1, (
        f"updated_at non rafraîchi : avant={ts1} après={ts2}. "
        "set_env_status healthy→healthy doit forcer la mise à jour de l'horodatage."
    )


def test_expired_env_status_proof_refused_until_re_verified(db_session):
    """Preuve expirée → refusée ; set_env_status réussie → preuve fraîche acceptée.

    Vérifié au niveau repository + fraîcheur calculée directement,
    sans passer par l'endpoint HTTP (qui attendrait 30s).
    """
    import time
    from datetime import datetime, timezone, timedelta
    from backend.infrastructure.repositories.checkpoint_repository import CheckpointRepository

    repo = CheckpointRepository(db_session)
    max_age = 300  # valeur par défaut MAX_ENV_STATUS_AGE_SECONDS

    # Crée une preuve healthy expirée
    repo.set_env_status("healthy")
    db_session.commit()
    row = repo.get_env_status_row()
    old_ts = (datetime.now(timezone.utc) - timedelta(seconds=max_age + 60)).isoformat()
    row.updated_at = old_ts
    db_session.commit()
    db_session.expire(row)

    # Vérifie que la preuve est bien expirée
    row = repo.get_env_status_row()
    upd = datetime.fromisoformat(row.updated_at)
    if upd.tzinfo is None:
        upd = upd.replace(tzinfo=timezone.utc)
    assert (datetime.now(timezone.utc) - upd).total_seconds() > max_age, (
        "Précondition : preuve doit être expirée pour ce test"
    )

    # Pause de 20ms, puis re-vérification réussie
    time.sleep(0.02)
    repo.set_env_status("healthy")
    db_session.commit()
    db_session.expire(row)

    # La preuve est maintenant fraîche
    row_fresh = repo.get_env_status_row()
    upd_fresh = datetime.fromisoformat(row_fresh.updated_at)
    if upd_fresh.tzinfo is None:
        upd_fresh = upd_fresh.replace(tzinfo=timezone.utc)
    age_after = (datetime.now(timezone.utc) - upd_fresh).total_seconds()
    assert age_after < max_age, (
        f"updated_at non rafraîchi : âge après re-vérification = {age_after:.1f}s > {max_age}s. "
        "Une preuve expirée doit être réacceptée après set_env_status réussie."
    )
