"""
tests/lot15/test_tdd_lot15_f76.py — Tests TDD F76 : sélection moteur WAF depuis le dashboard.

Périmètre :
- POST /api/adapters/switch-request : enregistre la demande, vérifie conditions
- GET  /api/adapters/switch-pending  : retourne la demande en attente (auto-orchestrate)
- POST /api/adapters/switch-engage   : REQUESTED → ENGAGING (auto-orchestrate)
- POST /api/adapters/switch-failed   : ENGAGING → FAILED + état inconnu (auto-orchestrate/CLI)
- POST /api/adapters/switch-cancel   : annule REQUESTED (expiration, restauration)
- POST /api/adapters/activate        : enrichi — efface ENGAGING après confirm CLI
- GET  /api/adapters                 : enrichi — expose switch_requested, switch_engaged par adaptateur
- Blocage shots Playground/Fuzzer pendant ENGAGING ou FAILED
"""
from __future__ import annotations

import pytest
from httpx import AsyncClient, ASGITransport
from alembic.config import Config
from alembic import command


# ── Fixtures DB / client ───────────────────────────────────────────────────────

def _make_cfg(db_url: str) -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", "src/backend/infrastructure/db/migrations")
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


@pytest.fixture(autouse=True)
def fresh_db(tmp_path, monkeypatch):
    db_path = tmp_path / "test.db"
    db_url = f"sqlite:///{db_path}"
    monkeypatch.setenv("WAF_DATABASE_URL", db_url)

    cfg = _make_cfg(db_url)
    command.upgrade(cfg, "head")

    from sqlalchemy import create_engine, event as sa_event
    from sqlalchemy.orm import sessionmaker
    import backend.infrastructure.db.session as db_session_module

    test_engine = create_engine(db_url, connect_args={"check_same_thread": False})

    @sa_event.listens_for(test_engine, "connect")
    def set_pragma(conn, _):
        cursor = conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()

    TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    monkeypatch.setattr(db_session_module, "engine", test_engine)
    monkeypatch.setattr(db_session_module, "SessionLocal", TestSessionLocal)
    yield


@pytest.fixture
async def client():
    from backend.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


# ── Helpers ────────────────────────────────────────────────────────────────────

ADAPTER_MODSEC = {
    "name": "ModSecurity CRS",
    "adapterType": "modsecurity-crs",
    "contractVersion": "1.0",
    "version": "3.3.4",
}
ADAPTER_CORAZA = {
    "name": "Coraza CRS",
    "adapterType": "coraza-crs",
    "contractVersion": "1.0",
    "version": "2.0.0",
}


async def _create_adapter(client, payload: dict) -> str:
    resp = await client.post("/api/adapters", json=payload)
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


async def _activate_adapter(client, adapter_type: str):
    resp = await client.post("/api/adapters/activate", json={"adapterType": adapter_type})
    assert resp.status_code == 204, resp.text


# ── T-F76-01 : switch-request nominal ─────────────────────────────────────────

async def test_switch_request_201(client):
    """Demande de bascule enregistrée (201) sur adaptateur non-actif."""
    await _create_adapter(client, ADAPTER_MODSEC)
    await _create_adapter(client, ADAPTER_CORAZA)
    await _activate_adapter(client, "modsecurity-crs")

    resp = await client.post(
        "/api/adapters/switch-request",
        json={"adapterType": "coraza-crs"},
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["adapterType"] == "coraza-crs"
    assert data["switchRequested"] is True
    assert data["switchRequestedAt"] is not None


async def test_switch_request_204_same_adapter(client):
    """No-op si l'adaptateur est déjà actif (204)."""
    await _create_adapter(client, ADAPTER_MODSEC)
    await _create_adapter(client, ADAPTER_CORAZA)
    await _activate_adapter(client, "modsecurity-crs")

    resp = await client.post(
        "/api/adapters/switch-request",
        json={"adapterType": "modsecurity-crs"},
    )
    assert resp.status_code == 204, resp.text


async def test_switch_request_404_unknown_adapter(client):
    """404 si le type d'adaptateur n'est pas enregistré."""
    resp = await client.post(
        "/api/adapters/switch-request",
        json={"adapterType": "coraza-crs"},
    )
    assert resp.status_code == 404, resp.text


async def test_switch_request_409_already_requested(client):
    """409 si une bascule REQUESTED est déjà en attente."""
    await _create_adapter(client, ADAPTER_MODSEC)
    await _create_adapter(client, ADAPTER_CORAZA)
    await _activate_adapter(client, "modsecurity-crs")

    await client.post("/api/adapters/switch-request", json={"adapterType": "coraza-crs"})
    resp = await client.post(
        "/api/adapters/switch-request",
        json={"adapterType": "coraza-crs"},
    )
    assert resp.status_code == 409, resp.text
    assert resp.json()["detail"].find("switch_in_progress") >= 0 or "switch_in_progress" in resp.text


# ── T-F76-02 : switch-pending (auto-orchestrate) ───────────────────────────────

async def test_switch_pending_none(client):
    """Retourne pending=false quand aucune demande en attente."""
    await _create_adapter(client, ADAPTER_MODSEC)
    resp = await client.get("/api/adapters/switch-pending")
    assert resp.status_code == 200, resp.text
    assert resp.json()["pending"] is False


async def test_switch_pending_returns_request(client):
    """Retourne pending=true avec adapter_type quand REQUESTED."""
    await _create_adapter(client, ADAPTER_MODSEC)
    await _create_adapter(client, ADAPTER_CORAZA)
    await _activate_adapter(client, "modsecurity-crs")
    await client.post("/api/adapters/switch-request", json={"adapterType": "coraza-crs"})

    resp = await client.get("/api/adapters/switch-pending")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["pending"] is True
    assert data["adapterType"] == "coraza-crs"
    assert data["requestedAt"] is not None


# ── T-F76-03 : switch-engage ───────────────────────────────────────────────────

async def test_switch_engage_transitions_to_engaging(client):
    """REQUESTED → ENGAGING : switch_engaged=True, switch_requested=False."""
    await _create_adapter(client, ADAPTER_MODSEC)
    await _create_adapter(client, ADAPTER_CORAZA)
    await _activate_adapter(client, "modsecurity-crs")
    await client.post("/api/adapters/switch-request", json={"adapterType": "coraza-crs"})

    resp = await client.post(
        "/api/adapters/switch-engage",
        json={"adapterType": "coraza-crs"},
    )
    assert resp.status_code == 200, resp.text

    # Vérifier l'état dans GET /api/adapters
    list_resp = await client.get("/api/adapters")
    items = list_resp.json()["items"]
    coraza = next(a for a in items if a["adapterType"] == "coraza-crs")
    assert coraza["switchEngaged"] is True
    assert coraza["switchRequested"] is False


async def test_switch_engage_404_not_requested(client):
    """404 si aucune demande REQUESTED pour cet adapter_type."""
    await _create_adapter(client, ADAPTER_MODSEC)
    await _create_adapter(client, ADAPTER_CORAZA)
    resp = await client.post(
        "/api/adapters/switch-engage",
        json={"adapterType": "coraza-crs"},
    )
    assert resp.status_code == 404, resp.text


# ── T-F76-04 : switch-failed ──────────────────────────────────────────────────

async def test_switch_failed_clears_engaging_and_marks_failed(client):
    """switch-failed efface ENGAGING, marque switch_failed=True, aucun adapter is_active."""
    await _create_adapter(client, ADAPTER_MODSEC)
    await _create_adapter(client, ADAPTER_CORAZA)
    await _activate_adapter(client, "modsecurity-crs")
    await client.post("/api/adapters/switch-request", json={"adapterType": "coraza-crs"})
    await client.post("/api/adapters/switch-engage", json={"adapterType": "coraza-crs"})

    resp = await client.post(
        "/api/adapters/switch-failed",
        json={"adapterType": "coraza-crs", "error": "docker compose failed"},
    )
    assert resp.status_code == 200, resp.text

    list_resp = await client.get("/api/adapters")
    items = list_resp.json()["items"]
    for a in items:
        assert a["isActive"] is False, f"{a['adapterType']} still active after switch-failed"
    coraza = next(a for a in items if a["adapterType"] == "coraza-crs")
    assert coraza["switchEngaged"] is False
    assert coraza["switchFailed"] is True


# ── T-F76-05 : activate enrichi ──────────────────────────────────────────────

async def test_activate_clears_switch_engaged(client):
    """POST /api/adapters/activate efface switch_engaged après confirmation CLI."""
    await _create_adapter(client, ADAPTER_MODSEC)
    await _create_adapter(client, ADAPTER_CORAZA)
    await _activate_adapter(client, "modsecurity-crs")
    await client.post("/api/adapters/switch-request", json={"adapterType": "coraza-crs"})
    await client.post("/api/adapters/switch-engage", json={"adapterType": "coraza-crs"})

    # La CLI confirme la bascule
    resp = await client.post("/api/adapters/activate", json={"adapterType": "coraza-crs"})
    assert resp.status_code == 204, resp.text

    list_resp = await client.get("/api/adapters")
    items = list_resp.json()["items"]
    coraza = next(a for a in items if a["adapterType"] == "coraza-crs")
    assert coraza["isActive"] is True
    assert coraza["switchEngaged"] is False
    assert coraza["switchRequested"] is False


async def test_activate_409_unexpected_type_during_engaging(client):
    """409 si le type confirmé ne correspond pas au switch en cours."""
    await _create_adapter(client, ADAPTER_MODSEC)
    await _create_adapter(client, ADAPTER_CORAZA)
    await _activate_adapter(client, "modsecurity-crs")
    await client.post("/api/adapters/switch-request", json={"adapterType": "coraza-crs"})
    await client.post("/api/adapters/switch-engage", json={"adapterType": "coraza-crs"})

    # La CLI confirme modsecurity alors qu'on attendait coraza
    resp = await client.post("/api/adapters/activate", json={"adapterType": "modsecurity-crs"})
    assert resp.status_code == 409, resp.text


# ── T-F76-06 : switch-cancel ─────────────────────────────────────────────────

async def test_switch_cancel_clears_requested(client):
    """switch-cancel efface REQUESTED → idle."""
    await _create_adapter(client, ADAPTER_MODSEC)
    await _create_adapter(client, ADAPTER_CORAZA)
    await _activate_adapter(client, "modsecurity-crs")
    await client.post("/api/adapters/switch-request", json={"adapterType": "coraza-crs"})

    resp = await client.post(
        "/api/adapters/switch-cancel",
        json={"adapterType": "coraza-crs"},
    )
    assert resp.status_code == 200, resp.text

    pending_resp = await client.get("/api/adapters/switch-pending")
    assert pending_resp.json()["pending"] is False


# ── T-F76-07 : blocage shots pendant ENGAGING/FAILED ─────────────────────────

async def test_playground_shot_blocked_during_engaging(client):
    """Nouveau shot Playground bloqué quand switch_engaged=True."""
    await _create_adapter(client, ADAPTER_MODSEC)
    await _create_adapter(client, ADAPTER_CORAZA)
    await _activate_adapter(client, "modsecurity-crs")
    await client.post("/api/adapters/switch-request", json={"adapterType": "coraza-crs"})
    await client.post("/api/adapters/switch-engage", json={"adapterType": "coraza-crs"})

    shot_payload = {
        "method": "GET",
        "path": "/",
        "targetId": "juice-shop",
    }
    resp = await client.post("/api/playground/shots", json=shot_payload)
    assert resp.status_code == 409, resp.text


async def test_playground_shot_allowed_during_requested(client):
    """Nouveau shot Playground autorisé quand switch_requested=True (moteur stable)."""
    await _create_adapter(client, ADAPTER_MODSEC)
    await _create_adapter(client, ADAPTER_CORAZA)
    await _activate_adapter(client, "modsecurity-crs")
    await client.post("/api/adapters/switch-request", json={"adapterType": "coraza-crs"})

    # Shot attempted — doit passer la validation switch (peut échouer pour d'autres raisons)
    shot_payload = {
        "method": "GET",
        "path": "/",
        "targetId": "juice-shop",
    }
    resp = await client.post("/api/playground/shots", json=shot_payload)
    # Pas 409 switch_in_progress
    assert resp.status_code != 409 or "switch-engaging" not in resp.text


async def test_playground_shot_blocked_during_failed(client):
    """Nouveau shot Playground bloqué quand switch_failed=True (état inconnu)."""
    await _create_adapter(client, ADAPTER_MODSEC)
    await _create_adapter(client, ADAPTER_CORAZA)
    await _activate_adapter(client, "modsecurity-crs")
    await client.post("/api/adapters/switch-request", json={"adapterType": "coraza-crs"})
    await client.post("/api/adapters/switch-engage", json={"adapterType": "coraza-crs"})
    await client.post(
        "/api/adapters/switch-failed",
        json={"adapterType": "coraza-crs", "error": "docker error"},
    )

    shot_payload = {
        "method": "GET",
        "path": "/",
        "targetId": "juice-shop",
    }
    resp = await client.post("/api/playground/shots", json=shot_payload)
    assert resp.status_code == 409, resp.text


# ── T-F76-08 : enrichissement GET /api/adapters ──────────────────────────────

async def test_list_adapters_exposes_switch_fields(client):
    """GET /api/adapters expose switch_requested, switch_engaged, switch_failed."""
    await _create_adapter(client, ADAPTER_MODSEC)
    await _create_adapter(client, ADAPTER_CORAZA)
    await _activate_adapter(client, "modsecurity-crs")

    resp = await client.get("/api/adapters")
    assert resp.status_code == 200
    items = resp.json()["items"]
    for a in items:
        assert "switchRequested" in a, f"switchRequested absent pour {a['adapterType']}"
        assert "switchEngaged" in a, f"switchEngaged absent pour {a['adapterType']}"
        assert "switchFailed" in a, f"switchFailed absent pour {a['adapterType']}"


# ── T-F76-09 : non-régression activate sans switch en cours ──────────────────

async def test_activate_without_switch_still_works(client):
    """POST /api/adapters/activate fonctionne encore hors switch (rétrocompat CLI)."""
    await _create_adapter(client, ADAPTER_MODSEC)
    await _create_adapter(client, ADAPTER_CORAZA)

    resp = await client.post("/api/adapters/activate", json={"adapterType": "coraza-crs"})
    assert resp.status_code == 204, resp.text

    list_resp = await client.get("/api/adapters")
    items = list_resp.json()["items"]
    coraza = next(a for a in items if a["adapterType"] == "coraza-crs")
    assert coraza["isActive"] is True


# ── T-RLB-ISACTIVE : POST /activate — vérification engine-state.json ─────────

import json as _json
import tempfile as _tempfile
from pathlib import Path as _Path


def _write_engine_state(ack_dir: "_Path", adapter_type: str) -> "_Path":
    state = {"adapter_type": adapter_type, "started_at": "2027-01-01T00:00:00Z"}
    p = ack_dir / "engine-state.json"
    p.write_text(_json.dumps(state), encoding="utf-8")
    return p


async def test_activate_503_when_engine_state_absent(client, tmp_path, monkeypatch):
    """503 quand WAF_ACK_VOLUME_PATH configuré mais engine-state.json absent."""
    ack_dir = tmp_path / "ack"
    ack_dir.mkdir()
    monkeypatch.setenv("WAF_ACK_VOLUME_PATH", str(ack_dir))

    await _create_adapter(client, ADAPTER_MODSEC)
    resp = await client.post("/api/adapters/activate", json={"adapterType": "modsecurity-crs"})
    assert resp.status_code == 503, resp.text
    assert "engine_state_unavailable" in resp.text


async def test_activate_503_when_engine_state_corrupt(client, tmp_path, monkeypatch):
    """503 quand engine-state.json est invalide (JSON corrompu)."""
    ack_dir = tmp_path / "ack"
    ack_dir.mkdir()
    (ack_dir / "engine-state.json").write_text("{invalid", encoding="utf-8")
    monkeypatch.setenv("WAF_ACK_VOLUME_PATH", str(ack_dir))

    await _create_adapter(client, ADAPTER_MODSEC)
    resp = await client.post("/api/adapters/activate", json={"adapterType": "modsecurity-crs"})
    assert resp.status_code == 503, resp.text
    assert "engine_state_unreadable" in resp.text


async def test_activate_409_engine_identity_mismatch(client, tmp_path, monkeypatch):
    """409 quand engine-state.json déclare un moteur différent du type demandé."""
    ack_dir = tmp_path / "ack"
    ack_dir.mkdir()
    _write_engine_state(ack_dir, "coraza-nginx-crs")
    monkeypatch.setenv("WAF_ACK_VOLUME_PATH", str(ack_dir))

    await _create_adapter(client, ADAPTER_MODSEC)
    # Demande modsecurity-crs mais le moteur réel est coraza-nginx-crs
    resp = await client.post("/api/adapters/activate", json={"adapterType": "modsecurity-crs"})
    assert resp.status_code == 409, resp.text
    assert "engine_identity_mismatch" in resp.text


async def test_activate_204_engine_state_matches(client, tmp_path, monkeypatch):
    """204 quand engine-state.json confirme le moteur demandé."""
    ack_dir = tmp_path / "ack"
    ack_dir.mkdir()
    _write_engine_state(ack_dir, "modsecurity-nginx-crs")
    monkeypatch.setenv("WAF_ACK_VOLUME_PATH", str(ack_dir))

    await _create_adapter(client, ADAPTER_MODSEC)
    resp = await client.post("/api/adapters/activate", json={"adapterType": "modsecurity-crs"})
    assert resp.status_code == 204, resp.text


async def test_activate_204_engine_state_alias_modsecurity(client, tmp_path, monkeypatch):
    """204 : alias 'modsecurity' → 'modsecurity-nginx-crs' accepté dans engine-state.json."""
    ack_dir = tmp_path / "ack"
    ack_dir.mkdir()
    _write_engine_state(ack_dir, "modsecurity")  # alias sans suffixe
    monkeypatch.setenv("WAF_ACK_VOLUME_PATH", str(ack_dir))

    await _create_adapter(client, ADAPTER_MODSEC)
    resp = await client.post("/api/adapters/activate", json={"adapterType": "modsecurity-crs"})
    assert resp.status_code == 204, resp.text


async def test_activate_no_ack_volume_skips_verification(client, monkeypatch):
    """Sans WAF_ACK_VOLUME_PATH, la vérification engine-state.json est ignorée (rétrocompat)."""
    monkeypatch.delenv("WAF_ACK_VOLUME_PATH", raising=False)

    await _create_adapter(client, ADAPTER_CORAZA)
    resp = await client.post("/api/adapters/activate", json={"adapterType": "coraza-crs"})
    assert resp.status_code == 204, resp.text
