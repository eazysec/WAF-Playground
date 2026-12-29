"""
tests/lot09/test_tdd_lot09_c.py — Tests TDD T-09-C (A-07-2 backend).

Périmètre :
- _parse_frontmatter : listes YAML, liste vide, absence de frontmatter.
- _build_workshop : champs required_capabilities, requires_checkpoint, workspace.
- GET /api/learning/workshops : présence des nouveaux champs, absence de min_lot.
- GET /api/learning/workshops/{id} : content_md, 404, DRAFT accessible.
- POST /api/learning/workshops/{id}/start :
    - Préconditions status + capabilities.
    - Fast path (requires_checkpoint=false) : indépendant du watchdog et des runs.
    - Checkpoint path (requires_checkpoint=true) : watchdog, runs, disponibilité, D-38.
    - Préférence instructor > factory.
    - Protection path traversal.

32 tests au total.
"""
from __future__ import annotations

import json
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

def _make_app(engine, session_factory, workshops_root: Path):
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


# ── Helpers Workshops ─────────────────────────────────────────────────────────

def _make_workshop_md(
    workshops_root: Path,
    *,
    workshop_id: str,
    status: str = "READY",
    required_capabilities: str = "[]",
    requires_checkpoint: str = "false",
    workspace: str = "experimentation",
    niveau: str = "3/5",
    duree: str = "30 min",
) -> Path:
    """Crée un fichier workshop minimal dans workshops_root."""
    workshops_root.mkdir(parents=True, exist_ok=True)
    path = workshops_root / f"{workshop_id}.md"
    path.write_text(
        f"---\n"
        f"id: {workshop_id}\n"
        f"version: \"1.0\"\n"
        f"status: {status}\n"
        f"required_capabilities: {required_capabilities}\n"
        f"requires_checkpoint: {requires_checkpoint}\n"
        f"workspace: {workspace}\n"
        f"niveau: {niveau}\n"
        f"duree: {duree}\n"
        f"---\n\n"
        f"# {workshop_id} — Atelier de test\n\n"
        f"## Objectifs\n\nCeci est un atelier de test.\n\n"
        f"## Déroulement\n\nÉtape 1 : vérifier l'état du lab.\n",
        encoding="utf-8",
    )
    return path


# ── Helpers DB ────────────────────────────────────────────────────────────────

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


def _seed_capabilities(session_factory, adapter_type="modsecurity-crs", caps=None, active=True):
    """Crée un Adapter, WafInstance et Capability rows dans la DB de test."""
    from backend.infrastructure.db.models import Adapter, WafInstance, Capability
    if caps is None:
        caps = ["detection", "prevention", "logging"]
    db = session_factory()
    try:
        adapter = Adapter(
            id=str(uuid.uuid4()),
            name=f"adapter-{adapter_type}-{uuid.uuid4().hex[:6]}",
            adapter_type=adapter_type,
            contract_version="1.0",
            is_active=active,
        )
        db.add(adapter)
        db.flush()
        waf_inst = WafInstance(
            id=str(uuid.uuid4()),
            adapter_id=adapter.id,
            name=f"instance-{uuid.uuid4().hex[:6]}",
            status="active",
        )
        db.add(waf_inst)
        db.flush()
        for cap_entry in caps:
            if isinstance(cap_entry, tuple):
                cap_name, supported = cap_entry
            else:
                cap_name, supported = cap_entry, True
            cap = Capability(
                id=str(uuid.uuid4()),
                waf_instance_id=waf_inst.id,
                capability_name=cap_name,
                supported=supported,
            )
            db.add(cap)
        db.commit()
        return adapter.id
    finally:
        db.close()


# ── Fixture environnement ─────────────────────────────────────────────────────

_ENV_OK = {
    "WATCHDOG_STATUS": "HEALTHY",
    "LAB_RESET_DRY_RUN": "1",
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


# ── Tests _parse_frontmatter ──────────────────────────────────────────────────

def test_parse_frontmatter_yaml_list():
    """Liste YAML inline parsée en list[str]."""
    from backend.api.routers.learning import _parse_frontmatter
    text = "---\nid: W-07\nrequired_capabilities: [detection, logging]\n---\n"
    fm, end = _parse_frontmatter(text)
    assert fm["required_capabilities"] == ["detection", "logging"]
    assert end > 0


def test_parse_frontmatter_empty_list():
    """Liste YAML vide parsée en list vide."""
    from backend.api.routers.learning import _parse_frontmatter
    text = "---\nid: W-01\nrequired_capabilities: []\n---\n"
    fm, _ = _parse_frontmatter(text)
    assert fm["required_capabilities"] == []


def test_parse_frontmatter_no_frontmatter():
    """Texte sans frontmatter → dict vide, end=0."""
    from backend.api.routers.learning import _parse_frontmatter
    text = "# Titre sans frontmatter\n"
    fm, end = _parse_frontmatter(text)
    assert fm == {}
    assert end == 0


# ── Tests _build_workshop ─────────────────────────────────────────────────────

def test_build_workshop_defaults(tmp_path):
    """Sans requires_checkpoint/workspace → False/'experimentation'."""
    from backend.api.routers.learning import _build_workshop
    p = tmp_path / "W-01.md"
    p.write_text(
        "---\nid: W-01\nstatus: READY\nniveau: 1/5\nduree: 20 min\nrequired_capabilities: []\n---\n# W-01 — Intro\n",
        encoding="utf-8",
    )
    w = _build_workshop(p)
    assert w is not None
    assert w["requires_checkpoint"] is False
    assert w["workspace"] == "experimentation"


def test_build_workshop_required_capabilities(tmp_path):
    """required_capabilities correctement extrait."""
    from backend.api.routers.learning import _build_workshop
    p = tmp_path / "W-07.md"
    p.write_text(
        "---\nid: W-07\nstatus: READY\nniveau: 2/5\nduree: 30 min\n"
        "required_capabilities: [detection, logging]\nrequires_checkpoint: true\n---\n# W-07 — WAF\n",
        encoding="utf-8",
    )
    w = _build_workshop(p)
    assert w is not None
    assert w["required_capabilities"] == ["detection", "logging"]


def test_build_workshop_requires_checkpoint(tmp_path):
    """requires_checkpoint: true → True."""
    from backend.api.routers.learning import _build_workshop
    p = tmp_path / "W-08.md"
    p.write_text(
        "---\nid: W-08\nstatus: READY\nniveau: 3/5\nduree: 45 min\n"
        "required_capabilities: [prevention]\nrequires_checkpoint: true\n---\n# W-08 — Prévention\n",
        encoding="utf-8",
    )
    w = _build_workshop(p)
    assert w is not None
    assert w["requires_checkpoint"] is True


def test_build_workshop_workspace_administration(tmp_path):
    """workspace: administration correctement extrait."""
    from backend.api.routers.learning import _build_workshop
    p = tmp_path / "W-12.md"
    p.write_text(
        "---\nid: W-12\nstatus: DRAFT\nniveau: 1/5\nduree: 60 min\n"
        "required_capabilities: []\nrequires_checkpoint: false\nworkspace: administration\n---\n# W-12 — Admin\n",
        encoding="utf-8",
    )
    w = _build_workshop(p)
    assert w is not None
    assert w["workspace"] == "administration"


# ── Tests GET /learning/workshops ────────────────────────────────────────────

@pytest.mark.anyio
async def test_list_workshops_includes_new_fields(tmp_path):
    """La liste retourne required_capabilities, requires_checkpoint, workspace."""
    workshops_root = tmp_path / "workshops"
    _make_workshop_md(workshops_root, workshop_id="W-01", status="READY",
                      required_capabilities="[detection]", requires_checkpoint="false")

    engine, session_factory = _build_session(tmp_path)
    app = _make_app(engine, session_factory, workshops_root)

    with patch("backend.config.settings.settings.learning_root", tmp_path):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.get("/api/learning/workshops")

    assert resp.status_code == 200
    items = resp.json()["items"]
    assert len(items) == 1
    w = items[0]
    assert "required_capabilities" in w
    assert "requires_checkpoint" in w
    assert "workspace" in w
    assert "min_lot" not in w


@pytest.mark.anyio
async def test_list_workshops_no_min_lot(tmp_path):
    """min_lot absent de toutes les réponses."""
    workshops_root = tmp_path / "workshops"
    _make_workshop_md(workshops_root, workshop_id="W-01")
    _make_workshop_md(workshops_root, workshop_id="W-02", status="DRAFT")

    engine, session_factory = _build_session(tmp_path)
    app = _make_app(engine, session_factory, workshops_root)

    with patch("backend.config.settings.settings.learning_root", tmp_path):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.get("/api/learning/workshops")

    assert resp.status_code == 200
    for w in resp.json()["items"]:
        assert "min_lot" not in w


# ── Tests GET /learning/workshops/{id} ───────────────────────────────────────

@pytest.mark.anyio
async def test_get_workshop_content(tmp_path):
    """GET /workshops/W-01 retourne content_md."""
    workshops_root = tmp_path / "workshops"
    _make_workshop_md(workshops_root, workshop_id="W-01", status="READY")

    engine, session_factory = _build_session(tmp_path)
    app = _make_app(engine, session_factory, workshops_root)

    with patch("backend.config.settings.settings.learning_root", tmp_path):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.get("/api/learning/workshops/W-01")

    assert resp.status_code == 200
    body = resp.json()
    assert "content_md" in body
    assert "Atelier de test" in body["content_md"]
    assert body["id"] == "W-01"


@pytest.mark.anyio
async def test_get_workshop_not_found(tmp_path):
    """Atelier inexistant → 404."""
    workshops_root = tmp_path / "workshops"
    workshops_root.mkdir()

    engine, session_factory = _build_session(tmp_path)
    app = _make_app(engine, session_factory, workshops_root)

    with patch("backend.config.settings.settings.learning_root", tmp_path):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.get("/api/learning/workshops/W-99")

    assert resp.status_code == 404


@pytest.mark.anyio
async def test_get_workshop_draft_accessible(tmp_path):
    """Consultation d'un atelier DRAFT toujours accessible."""
    workshops_root = tmp_path / "workshops"
    _make_workshop_md(workshops_root, workshop_id="W-02", status="DRAFT")

    engine, session_factory = _build_session(tmp_path)
    app = _make_app(engine, session_factory, workshops_root)

    with patch("backend.config.settings.settings.learning_root", tmp_path):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.get("/api/learning/workshops/W-02")

    assert resp.status_code == 200
    assert "content_md" in resp.json()


@pytest.mark.anyio
async def test_get_workshop_path_traversal(tmp_path):
    """Path traversal via workshop_id → 404 (glob ne trouve pas l'id)."""
    workshops_root = tmp_path / "workshops"
    workshops_root.mkdir()

    engine, session_factory = _build_session(tmp_path)
    app = _make_app(engine, session_factory, workshops_root)

    with patch("backend.config.settings.settings.learning_root", tmp_path):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.get("/api/learning/workshops/../../etc%2Fpasswd")

    assert resp.status_code == 404


# ── Tests POST /start — basic ─────────────────────────────────────────────────

@pytest.mark.anyio
async def test_start_workshop_not_found(tmp_path, monkeypatch):
    """Atelier introuvable → 404."""
    for k, v in _ENV_OK.items():
        monkeypatch.setenv(k, v)

    workshops_root = tmp_path / "workshops"
    workshops_root.mkdir()

    engine, session_factory = _build_session(tmp_path)
    app = _make_app(engine, session_factory, workshops_root)

    with patch("backend.config.settings.settings.learning_root", tmp_path):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/learning/workshops/W-INEXISTANT/start")

    assert resp.status_code == 404


@pytest.mark.anyio
async def test_start_workshop_planned(tmp_path, monkeypatch):
    """Atelier PLANNED → 422."""
    for k, v in _ENV_OK.items():
        monkeypatch.setenv(k, v)

    workshops_root = tmp_path / "workshops"
    _make_workshop_md(workshops_root, workshop_id="W-10", status="PLANNED")

    engine, session_factory = _build_session(tmp_path)
    app = _make_app(engine, session_factory, workshops_root)

    with patch("backend.config.settings.settings.learning_root", tmp_path):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/learning/workshops/W-10/start")

    assert resp.status_code == 422
    assert "READY" in resp.json()["detail"]


# ── Tests POST /start — fast path (requires_checkpoint=false) ─────────────────

@pytest.mark.anyio
async def test_start_workshop_nominal_no_checkpoint(tmp_path, monkeypatch):
    """Cas nominal sans checkpoint : retour immédiat { ok, checkpoint_restored: false }."""
    for k, v in _ENV_OK.items():
        monkeypatch.setenv(k, v)

    workshops_root = tmp_path / "workshops"
    _make_workshop_md(workshops_root, workshop_id="W-01", status="READY",
                      required_capabilities="[]", requires_checkpoint="false")

    engine, session_factory = _build_session(tmp_path)
    app = _make_app(engine, session_factory, workshops_root)

    with patch("backend.config.settings.settings.learning_root", tmp_path):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/learning/workshops/W-01/start")

    assert resp.status_code == 200
    body = resp.json()
    assert body["ok"] is True
    assert body["checkpoint_restored"] is False


@pytest.mark.anyio
async def test_start_workshop_no_checkpoint_response_shape(tmp_path, monkeypatch):
    """Fast path : pas de checkpoint_id ni restore dans la réponse."""
    for k, v in _ENV_OK.items():
        monkeypatch.setenv(k, v)

    workshops_root = tmp_path / "workshops"
    _make_workshop_md(workshops_root, workshop_id="W-01", status="READY", requires_checkpoint="false")

    engine, session_factory = _build_session(tmp_path)
    app = _make_app(engine, session_factory, workshops_root)

    with patch("backend.config.settings.settings.learning_root", tmp_path):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/learning/workshops/W-01/start")

    assert resp.status_code == 200
    body = resp.json()
    assert "checkpoint_id" not in body
    assert "restore" not in body


@pytest.mark.anyio
async def test_start_workshop_watchdog_failed_no_checkpoint(tmp_path, monkeypatch):
    """Watchdog FAILED + requires_checkpoint=false → 200 (watchdog non bloquant)."""
    env = {**_ENV_OK, "WATCHDOG_STATUS": "FAILED"}
    for k, v in env.items():
        monkeypatch.setenv(k, v)

    workshops_root = tmp_path / "workshops"
    _make_workshop_md(workshops_root, workshop_id="W-01", status="READY", requires_checkpoint="false")

    engine, session_factory = _build_session(tmp_path)
    app = _make_app(engine, session_factory, workshops_root)

    with patch("backend.config.settings.settings.learning_root", tmp_path):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/learning/workshops/W-01/start")

    assert resp.status_code == 200
    assert resp.json()["checkpoint_restored"] is False


@pytest.mark.anyio
async def test_start_workshop_run_active_no_checkpoint(tmp_path, monkeypatch):
    """Run actif + requires_checkpoint=false → 200 (run non bloquant)."""
    for k, v in _ENV_OK.items():
        monkeypatch.setenv(k, v)

    workshops_root = tmp_path / "workshops"
    _make_workshop_md(workshops_root, workshop_id="W-01", status="READY", requires_checkpoint="false")

    engine, session_factory = _build_session(tmp_path)
    # Créer un run RUNNING
    db = session_factory()
    try:
        from backend.infrastructure.db.models import Run, Campaign
        camp = Campaign(id=str(uuid.uuid4()), name="camp-test", status="active")
        db.add(camp)
        db.flush()
        run = Run(id=str(uuid.uuid4()), campaign_id=camp.id, status="RUNNING",
                  adapter_type="modsecurity-crs")
        db.add(run)
        db.commit()
    finally:
        db.close()

    app = _make_app(engine, session_factory, workshops_root)

    with patch("backend.config.settings.settings.learning_root", tmp_path):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/learning/workshops/W-01/start")

    assert resp.status_code == 200
    assert resp.json()["checkpoint_restored"] is False


@pytest.mark.anyio
async def test_start_workshop_caps_ok_no_checkpoint(tmp_path, monkeypatch):
    """Caps requises disponibles + requires_checkpoint=false → 200."""
    for k, v in _ENV_OK.items():
        monkeypatch.setenv(k, v)

    workshops_root = tmp_path / "workshops"
    _make_workshop_md(workshops_root, workshop_id="W-01", status="READY",
                      required_capabilities="[detection]", requires_checkpoint="false")

    engine, session_factory = _build_session(tmp_path)
    _seed_capabilities(session_factory, caps=["detection", "prevention", "logging"])
    app = _make_app(engine, session_factory, workshops_root)

    with patch("backend.config.settings.settings.learning_root", tmp_path):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/learning/workshops/W-01/start")

    assert resp.status_code == 200
    assert resp.json()["checkpoint_restored"] is False


# ── Tests POST /start — checkpoint path (requires_checkpoint=true) ────────────

@pytest.mark.anyio
async def test_start_workshop_nominal_with_checkpoint(tmp_path, monkeypatch):
    """Cas nominal avec checkpoint : { ok: true, checkpoint_restored: true, checkpoint_id }."""
    for k, v in _ENV_OK.items():
        monkeypatch.setenv(k, v)

    workshops_root = tmp_path / "workshops"
    _make_workshop_md(workshops_root, workshop_id="W-07", status="READY", requires_checkpoint="true")

    engine, session_factory = _build_session(tmp_path)
    _create_checkpoint(session_factory, role="factory",
                       scenario_corpus_hash="corpus-hash-test",
                       waf_image_digest="sha256:bbbb",
                       target_image_digest="sha256:aaaa")

    app = _make_app(engine, session_factory, workshops_root)

    with patch("backend.config.settings.settings.learning_root", tmp_path):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/learning/workshops/W-07/start")

    assert resp.status_code == 200
    body = resp.json()
    assert body["ok"] is True
    assert body["checkpoint_restored"] is True
    assert "checkpoint_id" in body


@pytest.mark.anyio
async def test_start_workshop_with_checkpoint_response_shape(tmp_path, monkeypatch):
    """Checkpoint path : pas de restore ni instructions_md dans la réponse."""
    for k, v in _ENV_OK.items():
        monkeypatch.setenv(k, v)

    workshops_root = tmp_path / "workshops"
    _make_workshop_md(workshops_root, workshop_id="W-07", status="READY", requires_checkpoint="true")

    engine, session_factory = _build_session(tmp_path)
    _create_checkpoint(session_factory, role="factory",
                       scenario_corpus_hash="corpus-hash-test",
                       waf_image_digest="sha256:bbbb",
                       target_image_digest="sha256:aaaa")

    app = _make_app(engine, session_factory, workshops_root)

    with patch("backend.config.settings.settings.learning_root", tmp_path):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/learning/workshops/W-07/start")

    assert resp.status_code == 200
    body = resp.json()
    assert "instructions_md" not in body


@pytest.mark.anyio
async def test_start_workshop_watchdog_failed_with_checkpoint(tmp_path, monkeypatch):
    """Watchdog FAILED + requires_checkpoint=true → 503."""
    env = {**_ENV_OK, "WATCHDOG_STATUS": "FAILED"}
    for k, v in env.items():
        monkeypatch.setenv(k, v)

    workshops_root = tmp_path / "workshops"
    _make_workshop_md(workshops_root, workshop_id="W-07", status="READY", requires_checkpoint="true")

    engine, session_factory = _build_session(tmp_path)
    app = _make_app(engine, session_factory, workshops_root)

    with patch("backend.config.settings.settings.learning_root", tmp_path):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/learning/workshops/W-07/start")

    assert resp.status_code == 503
    assert "FAILED" in resp.json()["detail"]


@pytest.mark.anyio
async def test_start_workshop_run_active_with_checkpoint(tmp_path, monkeypatch):
    """Run actif (RUNNING) + requires_checkpoint=true → 409."""
    for k, v in _ENV_OK.items():
        monkeypatch.setenv(k, v)

    workshops_root = tmp_path / "workshops"
    _make_workshop_md(workshops_root, workshop_id="W-07", status="READY", requires_checkpoint="true")

    engine, session_factory = _build_session(tmp_path)
    db = session_factory()
    try:
        from backend.infrastructure.db.models import Run, Campaign
        camp = Campaign(id=str(uuid.uuid4()), name="camp-test", status="active")
        db.add(camp)
        db.flush()
        run = Run(id=str(uuid.uuid4()), campaign_id=camp.id, status="RUNNING",
                  adapter_type="modsecurity-crs")
        db.add(run)
        db.commit()
    finally:
        db.close()

    app = _make_app(engine, session_factory, workshops_root)

    with patch("backend.config.settings.settings.learning_root", tmp_path):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/learning/workshops/W-07/start")

    assert resp.status_code == 409


@pytest.mark.anyio
async def test_start_workshop_no_checkpoint_available(tmp_path, monkeypatch):
    """Aucun checkpoint factory/instructor + requires_checkpoint=true → 422."""
    for k, v in _ENV_OK.items():
        monkeypatch.setenv(k, v)

    workshops_root = tmp_path / "workshops"
    _make_workshop_md(workshops_root, workshop_id="W-07", status="READY", requires_checkpoint="true")

    engine, session_factory = _build_session(tmp_path)
    app = _make_app(engine, session_factory, workshops_root)

    with patch("backend.config.settings.settings.learning_root", tmp_path):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/learning/workshops/W-07/start")

    assert resp.status_code == 422
    assert "checkpoint" in resp.json()["detail"].lower()


@pytest.mark.anyio
async def test_start_workshop_prefers_instructor_over_factory(tmp_path, monkeypatch):
    """Checkpoint instructor préféré sur factory."""
    for k, v in _ENV_OK.items():
        monkeypatch.setenv(k, v)

    workshops_root = tmp_path / "workshops"
    _make_workshop_md(workshops_root, workshop_id="W-07", status="READY", requires_checkpoint="true")

    engine, session_factory = _build_session(tmp_path)
    _create_checkpoint(session_factory, role="factory", name="CP factory",
                       scenario_corpus_hash="corpus-hash-test",
                       waf_image_digest="sha256:bbbb",
                       target_image_digest="sha256:aaaa")
    instructor_id = _create_checkpoint(session_factory, role="instructor", name="CP instructor",
                                       scenario_corpus_hash="corpus-hash-test",
                                       waf_image_digest="sha256:bbbb",
                                       target_image_digest="sha256:aaaa")

    app = _make_app(engine, session_factory, workshops_root)

    with patch("backend.config.settings.settings.learning_root", tmp_path):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/learning/workshops/W-07/start")

    assert resp.status_code == 200
    assert resp.json()["checkpoint_id"] == instructor_id


@pytest.mark.anyio
async def test_start_workshop_corpus_hash_mismatch(tmp_path, monkeypatch):
    """Divergence hash corpus (D-38) + requires_checkpoint=true → 422."""
    env = {**_ENV_OK, "SCENARIO_CORPUS_HASH": "hash-different"}
    for k, v in env.items():
        monkeypatch.setenv(k, v)

    workshops_root = tmp_path / "workshops"
    _make_workshop_md(workshops_root, workshop_id="W-07", status="READY", requires_checkpoint="true")

    engine, session_factory = _build_session(tmp_path)
    _create_checkpoint(session_factory, role="factory",
                       scenario_corpus_hash="corpus-hash-test",
                       waf_image_digest="sha256:bbbb",
                       target_image_digest="sha256:aaaa")

    app = _make_app(engine, session_factory, workshops_root)

    with patch("backend.config.settings.settings.learning_root", tmp_path):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/learning/workshops/W-07/start")

    assert resp.status_code == 422
    detail = resp.json()["detail"].lower()
    assert "d-38" in detail or "corpus" in detail


@pytest.mark.anyio
async def test_start_workshop_path_traversal_blocked(tmp_path, monkeypatch):
    """Path traversal via workshop_id → 404 (glob ne trouve pas l'id)."""
    for k, v in _ENV_OK.items():
        monkeypatch.setenv(k, v)

    workshops_root = tmp_path / "workshops"
    workshops_root.mkdir()

    engine, session_factory = _build_session(tmp_path)
    app = _make_app(engine, session_factory, workshops_root)

    with patch("backend.config.settings.settings.learning_root", tmp_path):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/learning/workshops/../../etc%2Fpasswd/start")

    assert resp.status_code in (404, 422)


# ── Tests POST /start — capabilities ─────────────────────────────────────────

@pytest.mark.anyio
async def test_start_workshop_missing_capability(tmp_path, monkeypatch):
    """Capacité requise absente → 422 avec message explicite."""
    for k, v in _ENV_OK.items():
        monkeypatch.setenv(k, v)

    workshops_root = tmp_path / "workshops"
    _make_workshop_md(workshops_root, workshop_id="W-07", status="READY",
                      required_capabilities="[detection, nonexistent_cap]",
                      requires_checkpoint="false")

    engine, session_factory = _build_session(tmp_path)
    _seed_capabilities(session_factory, caps=["detection"])
    app = _make_app(engine, session_factory, workshops_root)

    with patch("backend.config.settings.settings.learning_root", tmp_path):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/learning/workshops/W-07/start")

    assert resp.status_code == 422
    detail = resp.json()["detail"]
    assert "nonexistent_cap" in detail


@pytest.mark.anyio
async def test_start_workshop_capability_available_with_checkpoint(tmp_path, monkeypatch):
    """Capacités requises disponibles + requires_checkpoint=true → 200."""
    for k, v in _ENV_OK.items():
        monkeypatch.setenv(k, v)

    workshops_root = tmp_path / "workshops"
    _make_workshop_md(workshops_root, workshop_id="W-07", status="READY",
                      required_capabilities="[detection, logging]",
                      requires_checkpoint="true")

    engine, session_factory = _build_session(tmp_path)
    _seed_capabilities(session_factory, caps=["detection", "prevention", "logging"])
    _create_checkpoint(session_factory, role="factory",
                       scenario_corpus_hash="corpus-hash-test",
                       waf_image_digest="sha256:bbbb",
                       target_image_digest="sha256:aaaa")

    app = _make_app(engine, session_factory, workshops_root)

    with patch("backend.config.settings.settings.learning_root", tmp_path):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/learning/workshops/W-07/start")

    assert resp.status_code == 200
    assert resp.json()["checkpoint_restored"] is True


@pytest.mark.anyio
async def test_start_workshop_capability_unsupported(tmp_path, monkeypatch):
    """Capacité présente en DB mais supported=False → 422."""
    for k, v in _ENV_OK.items():
        monkeypatch.setenv(k, v)

    workshops_root = tmp_path / "workshops"
    _make_workshop_md(workshops_root, workshop_id="W-07", status="READY",
                      required_capabilities="[prevention]",
                      requires_checkpoint="false")

    engine, session_factory = _build_session(tmp_path)
    # prevention en DB mais supported=False
    _seed_capabilities(session_factory, caps=[("prevention", False)])
    app = _make_app(engine, session_factory, workshops_root)

    with patch("backend.config.settings.settings.learning_root", tmp_path):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/learning/workshops/W-07/start")

    assert resp.status_code == 422
    assert "prevention" in resp.json()["detail"]


@pytest.mark.anyio
async def test_start_workshop_capability_inactive_adapter(tmp_path, monkeypatch):
    """Adaptateur inactif → capacités non reconnues → 422."""
    for k, v in _ENV_OK.items():
        monkeypatch.setenv(k, v)

    workshops_root = tmp_path / "workshops"
    _make_workshop_md(workshops_root, workshop_id="W-07", status="READY",
                      required_capabilities="[detection]",
                      requires_checkpoint="false")

    engine, session_factory = _build_session(tmp_path)
    # Adaptateur inactif
    _seed_capabilities(session_factory, caps=["detection"], active=False)
    app = _make_app(engine, session_factory, workshops_root)

    with patch("backend.config.settings.settings.learning_root", tmp_path):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/learning/workshops/W-07/start")

    assert resp.status_code == 422
    assert "detection" in resp.json()["detail"]


@pytest.mark.anyio
async def test_start_workshop_no_db_caps_empty_required(tmp_path, monkeypatch):
    """required_capabilities vide + aucune cap en DB → 200 (pas de vérification DB)."""
    for k, v in _ENV_OK.items():
        monkeypatch.setenv(k, v)

    workshops_root = tmp_path / "workshops"
    _make_workshop_md(workshops_root, workshop_id="W-01", status="READY",
                      required_capabilities="[]",
                      requires_checkpoint="false")

    engine, session_factory = _build_session(tmp_path)
    # Pas de seed capabilities
    app = _make_app(engine, session_factory, workshops_root)

    with patch("backend.config.settings.settings.learning_root", tmp_path):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/learning/workshops/W-01/start")

    assert resp.status_code == 200
    assert resp.json()["checkpoint_restored"] is False
