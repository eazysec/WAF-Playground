"""
tests/lot05/test_api_experiments.py — TDD T-05-C : API Expérience/Run + backend.

Périmètre :
- Campagnes : créer (status PENDING), annuler (CANCELLED, résultats partiels conservés)
- Expériences : créer, démarrer, GET état
- Jobs runner : auth Bearer, long-polling, réservation atomique, heartbeat, résultats idempotents
- Runs : adapter-ready → snapshot créé
- Résultats comparatifs expérience
"""
from __future__ import annotations

import asyncio
import uuid
import pytest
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


# ── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture
def db_engine(tmp_path):
    db_path = tmp_path / "test_lot05.db"
    db_url = f"sqlite:///{db_path}"
    engine = create_engine(db_url, connect_args={"check_same_thread": False})

    @sa_event.listens_for(engine, "connect")
    def set_pragma(conn, _):
        cursor = conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()

    cfg = _make_alembic_cfg(db_url)
    command.upgrade(cfg, "head")
    yield engine
    engine.dispose()


@pytest.fixture
def test_session(db_engine):
    SessionFactory = sessionmaker(bind=db_engine)
    session = SessionFactory()
    yield session
    session.close()


@pytest.fixture
def app_with_db(db_engine, monkeypatch):
    """Mini-app FastAPI câblée sur la DB de test, avec tous les routers LOT-05."""
    from sqlalchemy.orm import sessionmaker
    from fastapi import FastAPI
    from fastapi.middleware.cors import CORSMiddleware
    import backend.infrastructure.db.session as db_session_module
    from backend.api.middleware.audit import AuditMiddleware
    from backend.api.middleware.size_limit import ContentSizeLimitMiddleware
    from backend.api.routers import campaigns, experiments
    from backend.config.settings import settings

    TestSession = sessionmaker(bind=db_engine, autocommit=False, autoflush=False)

    # Patch le module session global pour que get_db() utilise TestSession
    monkeypatch.setattr(db_session_module, "engine", db_engine)
    monkeypatch.setattr(db_session_module, "SessionLocal", TestSession)

    # Initialise env_status = "healthy" pour que poll_jobs fonctionne (C7/I5).
    # Les tests qui vérifient le comportement 503 utilisent une fixture sans cet init.
    _seed = TestSession()
    from backend.infrastructure.repositories.checkpoint_repository import CheckpointRepository
    CheckpointRepository(_seed).set_env_status("healthy")
    _seed.commit()
    _seed.close()

    monkeypatch.setenv("WAF_IMAGE_DIGEST", "sha256:test-waf-001")
    monkeypatch.setenv("TARGET_IMAGE_DIGEST", "sha256:test-target-001")
    monkeypatch.setenv("SCENARIO_CORPUS_HASH", "corpus-test-hash-001")
    monkeypatch.setenv("WAF_ADAPTER_VERSION", "3.3.0")
    monkeypatch.setenv("WAF_CRS_VERSION", "4.9.0")
    monkeypatch.setenv("RUNTIME_PROFILE", "standard")

    # Token de test
    monkeypatch.setattr(settings, "runner_api_token", "test-secret-token")

    test_app = FastAPI()
    test_app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
    test_app.add_middleware(ContentSizeLimitMiddleware, max_bytes=1 * 1024 * 1024)
    test_app.add_middleware(AuditMiddleware, session_factory=TestSession)

    test_app.include_router(campaigns.router, prefix="/api")
    test_app.include_router(experiments.router, prefix="/api")

    yield test_app


@pytest.fixture
def valid_token():
    return "test-secret-token"


@pytest.fixture
def invalid_token():
    return "wrong-token"


# ── Helper : créer une campagne ───────────────────────────────────────────────

async def _create_campaign(client: AsyncClient, name: str = None) -> dict:
    name = name or f"camp-{uuid.uuid4().hex[:8]}"
    r = await client.post("/api/campaigns/v2", json={"name": name, "scenarioIds": ["WAF-BENIGN-001", "WAF-SQLI-001"]})
    assert r.status_code == 201, r.text
    return r.json()


# ── Tests Campagnes ───────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_create_campaign_status_pending(app_with_db):
    async with AsyncClient(transport=ASGITransport(app=app_with_db), base_url="http://test") as client:
        data = await _create_campaign(client, "Camp-LOT05-A")
    assert data["status"] == "PENDING"
    assert data["id"] is not None


@pytest.mark.asyncio
async def test_cancel_campaign_running_keeps_partial_results(app_with_db, valid_token):
    """Annuler une campagne RUNNING → CANCELLED, les ScenarioResult sont conservés."""
    async with AsyncClient(transport=ASGITransport(app=app_with_db), base_url="http://test") as client:
        camp = await _create_campaign(client, "Camp-cancel-test")
        camp_id = camp["id"]

        # Passe la campagne en RUNNING (via update_status direct dans le repo)
        from backend.infrastructure.db.session import get_db
        # On utilise le même client pour créer un run et le mettre RUNNING
        # Pour tester les résultats partiels, on crée un run, on le passe à adapter-ready,
        # on le claim, on poste un résultat, puis on annule
        r_exp = await client.post("/api/experiments", json={
            "name": f"exp-{uuid.uuid4().hex[:6]}",
            "campaignId": camp_id,
            "runs": [{"adapterType": "modsecurity-crs", "executionPath": "A"}],
        })
        assert r_exp.status_code == 201
        exp_id = r_exp.json()["id"]

        # Démarre l'expérience
        r_start = await client.post(f"/api/experiments/{exp_id}/start")
        assert r_start.status_code == 200

        # Récupère le run
        exp_detail = r_start.json()
        run_id = exp_detail["runs"][0]["id"]

        # Passe le run en ADAPTER_READY
        r_ar = await client.post(
            f"/api/runs/{run_id}/adapter-ready",
            headers={"Authorization": f"Bearer {valid_token}"},
        )
        assert r_ar.status_code == 200

        # Claim le run via GET /api/jobs (sans long-polling : run déjà ADAPTER_READY)
        r_job = await client.get(
            "/api/jobs",
            headers={"Authorization": f"Bearer {valid_token}"},
        )
        assert r_job.status_code == 200

        # Poste un résultat partiel
        exec_id = str(uuid.uuid4())
        r_res = await client.post(
            f"/api/jobs/{run_id}/results",
            json={
                "scenarioId": "WAF-NORM-001",
                "executionId": exec_id,
                "wafDecisionObserved": "blocked",
                "scenarioClassification": "malicious",
            },
            headers={"Authorization": f"Bearer {valid_token}"},
        )
        assert r_res.status_code == 200

        # Annule la campagne
        r_cancel = await client.post(f"/api/campaigns/{camp_id}/cancel")
        assert r_cancel.status_code == 200
        assert r_cancel.json()["status"] == "CANCELLED"

        # Vérifie que les résultats partiels sont conservés
        r_results = await client.get(f"/api/campaigns/{camp_id}/results")
        assert r_results.status_code == 200
        data = r_results.json()
        assert data["total"] >= 1
        assert any(item["executionId"] == exec_id for item in data["items"])


# ── Tests Expériences ─────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_create_experiment(app_with_db):
    async with AsyncClient(transport=ASGITransport(app=app_with_db), base_url="http://test") as client:
        camp = await _create_campaign(client)
        r = await client.post("/api/experiments", json={
            "name": "exp-create-test",
            "campaignId": camp["id"],
            "runs": [
                {"adapterType": "modsecurity-crs", "executionPath": "A"},
                {"adapterType": "no-waf", "executionPath": "C"},
            ],
        })
    assert r.status_code == 201
    data = r.json()
    assert data["id"] is not None
    assert data["status"] == "PENDING"


@pytest.mark.asyncio
async def test_start_experiment_first_run_pending(app_with_db):
    async with AsyncClient(transport=ASGITransport(app=app_with_db), base_url="http://test") as client:
        camp = await _create_campaign(client)
        r_exp = await client.post("/api/experiments", json={
            "name": "exp-start-test",
            "campaignId": camp["id"],
            "runs": [{"adapterType": "modsecurity-crs", "executionPath": "A"}],
        })
        assert r_exp.status_code == 201
        exp_id = r_exp.json()["id"]

        r_start = await client.post(f"/api/experiments/{exp_id}/start")
    assert r_start.status_code == 200
    detail = r_start.json()
    assert detail["status"] == "RUNNING"
    assert len(detail["runs"]) == 1
    assert detail["runs"][0]["status"] == "PENDING"


# ── Tests Auth Jobs ───────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_get_jobs_no_token_returns_401(app_with_db):
    async with AsyncClient(transport=ASGITransport(app=app_with_db), base_url="http://test") as client:
        r = await client.get("/api/jobs")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_get_jobs_invalid_token_returns_401(app_with_db, invalid_token):
    async with AsyncClient(transport=ASGITransport(app=app_with_db), base_url="http://test") as client:
        r = await client.get("/api/jobs", headers={"Authorization": f"Bearer {invalid_token}"})
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_get_jobs_valid_token_no_run_returns_204(app_with_db, valid_token):
    """Aucun run ADAPTER_READY → 204 après timeout."""
    async with AsyncClient(
        transport=ASGITransport(app=app_with_db),
        base_url="http://test",
        timeout=60.0,
    ) as client:
        r = await client.get("/api/jobs", headers={"Authorization": f"Bearer {valid_token}"})
    assert r.status_code == 204


# ── Tests Adapter-ready + Jobs flow ──────────────────────────────────────────

@pytest.mark.asyncio
async def test_adapter_ready_creates_snapshot(app_with_db, valid_token):
    async with AsyncClient(transport=ASGITransport(app=app_with_db), base_url="http://test") as client:
        camp = await _create_campaign(client)
        r_exp = await client.post("/api/experiments", json={
            "name": "exp-ar-test",
            "campaignId": camp["id"],
            "runs": [{"adapterType": "coraza-crs", "executionPath": "B"}],
        })
        assert r_exp.status_code == 201
        run_id = r_exp.json()["id"]  # exp id, pas run_id

        # Récupère le run via GET experiment
        r_get = await client.get(f"/api/experiments/{r_exp.json()['id']}")
        assert r_get.status_code == 200
        run_id = r_get.json()["runs"][0]["id"]

        # Passe en adapter-ready
        r_ar = await client.post(
            f"/api/runs/{run_id}/adapter-ready",
            headers={"Authorization": f"Bearer {valid_token}"},
        )
    assert r_ar.status_code == 200
    data = r_ar.json()
    assert data["status"] == "ADAPTER_READY"
    assert data["runSnapshotId"] is not None


@pytest.mark.asyncio
async def test_get_jobs_with_adapter_ready_run_returns_200(app_with_db, valid_token):
    async with AsyncClient(transport=ASGITransport(app=app_with_db), base_url="http://test") as client:
        camp = await _create_campaign(client)
        r_exp = await client.post("/api/experiments", json={
            "name": "exp-job-poll-test",
            "campaignId": camp["id"],
            "runs": [{"adapterType": "modsecurity-crs", "executionPath": "A"}],
        })
        assert r_exp.status_code == 201
        r_get = await client.get(f"/api/experiments/{r_exp.json()['id']}")
        run_id = r_get.json()["runs"][0]["id"]

        # Passe en ADAPTER_READY
        r_ar = await client.post(
            f"/api/runs/{run_id}/adapter-ready",
            headers={"Authorization": f"Bearer {valid_token}"},
        )
        assert r_ar.status_code == 200

        # Poll immédiat
        r_job = await client.get(
            "/api/jobs",
            headers={"Authorization": f"Bearer {valid_token}"},
        )
    assert r_job.status_code == 200
    assert r_job.json()["id"] == run_id
    assert r_job.json()["status"] == "RUNNING"


@pytest.mark.asyncio
async def test_atomic_reservation_two_clients_one_wins(app_with_db, valid_token):
    """2 clients simultanés sur GET /api/jobs → 1 seul obtient le run."""
    async with AsyncClient(transport=ASGITransport(app=app_with_db), base_url="http://test") as client:
        camp = await _create_campaign(client)
        r_exp = await client.post("/api/experiments", json={
            "name": "exp-atomic-test",
            "campaignId": camp["id"],
            "runs": [{"adapterType": "modsecurity-crs", "executionPath": "A"}],
        })
        assert r_exp.status_code == 201
        r_get = await client.get(f"/api/experiments/{r_exp.json()['id']}")
        run_id = r_get.json()["runs"][0]["id"]

        # Passe en ADAPTER_READY
        r_ar = await client.post(
            f"/api/runs/{run_id}/adapter-ready",
            headers={"Authorization": f"Bearer {valid_token}"},
        )
        assert r_ar.status_code == 200

        headers = {"Authorization": f"Bearer {valid_token}"}

        # 2 requêtes concurrentes
        async def poll():
            async with AsyncClient(
                transport=ASGITransport(app=app_with_db),
                base_url="http://test",
                timeout=60.0,
            ) as c:
                return await c.get("/api/jobs", headers=headers)

        results = await asyncio.gather(poll(), poll())

    statuses = [r.status_code for r in results]
    # Exactement 1 réponse 200, l'autre 204 (ou 200 avec un run différent — ici 1 seul run)
    assert statuses.count(200) == 1
    assert statuses.count(204) == 1


# ── Tests Résultats Jobs ─────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_post_job_results_returns_200(app_with_db, valid_token):
    async with AsyncClient(transport=ASGITransport(app=app_with_db), base_url="http://test") as client:
        camp = await _create_campaign(client)
        r_exp = await client.post("/api/experiments", json={
            "name": "exp-results-test",
            "campaignId": camp["id"],
            "runs": [{"adapterType": "modsecurity-crs", "executionPath": "A"}],
        })
        assert r_exp.status_code == 201
        r_get = await client.get(f"/api/experiments/{r_exp.json()['id']}")
        run_id = r_get.json()["runs"][0]["id"]

        await client.post(
            f"/api/runs/{run_id}/adapter-ready",
            headers={"Authorization": f"Bearer {valid_token}"},
        )
        await client.get("/api/jobs", headers={"Authorization": f"Bearer {valid_token}"})

        exec_id = str(uuid.uuid4())
        r = await client.post(
            f"/api/jobs/{run_id}/results",
            json={
                "scenarioId": "WAF-NORM-001",
                "executionId": exec_id,
                "wafDecisionObserved": "blocked",
                "scenarioClassification": "malicious",
            },
            headers={"Authorization": f"Bearer {valid_token}"},
        )
    assert r.status_code == 200
    assert r.json()["scenarioId"] == "WAF-NORM-001"


@pytest.mark.asyncio
async def test_post_job_results_idempotent(app_with_db, valid_token):
    """Même execution_id → 200, pas de doublon."""
    async with AsyncClient(transport=ASGITransport(app=app_with_db), base_url="http://test") as client:
        camp = await _create_campaign(client)
        r_exp = await client.post("/api/experiments", json={
            "name": "exp-idempotent-test",
            "campaignId": camp["id"],
            "runs": [{"adapterType": "modsecurity-crs", "executionPath": "A"}],
        })
        r_get = await client.get(f"/api/experiments/{r_exp.json()['id']}")
        run_id = r_get.json()["runs"][0]["id"]

        await client.post(
            f"/api/runs/{run_id}/adapter-ready",
            headers={"Authorization": f"Bearer {valid_token}"},
        )
        await client.get("/api/jobs", headers={"Authorization": f"Bearer {valid_token}"})

        exec_id = str(uuid.uuid4())
        payload = {
            "scenarioId": "WAF-NORM-002",
            "executionId": exec_id,
            "wafDecisionObserved": "allowed",
            "scenarioClassification": "benign",
        }
        headers = {"Authorization": f"Bearer {valid_token}"}

        r1 = await client.post(f"/api/jobs/{run_id}/results", json=payload, headers=headers)
        r2 = await client.post(f"/api/jobs/{run_id}/results", json=payload, headers=headers)

        # Vérifie pas de doublon en base
        r_results = await client.get(f"/api/campaigns/{camp['id']}/results")

    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r1.json()["id"] == r2.json()["id"]  # même enregistrement
    items = [i for i in r_results.json()["items"] if i["executionId"] == exec_id]
    assert len(items) == 1


# ── Tests Résultats Comparatifs ───────────────────────────────────────────────

@pytest.mark.asyncio
async def test_experiment_results_comparisons(app_with_db, valid_token):
    """GET /api/experiments/{id}/results → comparaison A↔C présente si runs existent."""
    async with AsyncClient(transport=ASGITransport(app=app_with_db), base_url="http://test") as client:
        camp = await _create_campaign(client)
        r_exp = await client.post("/api/experiments", json={
            "name": "exp-compare-test",
            "campaignId": camp["id"],
            "runs": [
                {"adapterType": "modsecurity-crs", "executionPath": "A"},
                {"adapterType": "no-waf", "executionPath": "C"},
            ],
        })
        assert r_exp.status_code == 201
        exp_id = r_exp.json()["id"]

        r_get = await client.get(f"/api/experiments/{exp_id}")
        runs = r_get.json()["runs"]
        run_a = next(r for r in runs if r["executionPath"] == "A")
        run_c = next(r for r in runs if r["executionPath"] == "C")

        headers = {"Authorization": f"Bearer {valid_token}"}

        # Prépare les 2 runs
        for run in [run_a, run_c]:
            await client.post(f"/api/runs/{run['id']}/adapter-ready", headers=headers)

        # Claim les 2 runs
        r_job1 = await client.get("/api/jobs", headers=headers)
        assert r_job1.status_code == 200
        r_job2 = await client.get("/api/jobs", headers=headers)
        assert r_job2.status_code == 200

        # Poste des résultats pour chaque run
        for run in [run_a, run_c]:
            await client.post(
                f"/api/jobs/{run['id']}/results",
                json={
                    "scenarioId": "WAF-NORM-001",
                    "executionId": str(uuid.uuid4()),
                    "wafDecisionObserved": "blocked",
                    "scenarioClassification": "malicious",
                },
                headers=headers,
            )

        r_results = await client.get(f"/api/experiments/{exp_id}/results")

    assert r_results.status_code == 200
    data = r_results.json()
    assert data["experimentId"] == exp_id
    # La comparaison A↔C doit être présente
    comparisons = data["comparisons"]
    assert any("A" in k and "C" in k for k in comparisons.keys())


# ── Tests env_status guard (C7/I5) ───────────────────────────────────────────

@pytest.mark.asyncio
async def test_get_jobs_returns_503_when_env_not_healthy(db_engine, monkeypatch):
    """GET /api/jobs → 503 si env_status != 'healthy' (C7/I5)."""
    from sqlalchemy.orm import sessionmaker
    from fastapi import FastAPI
    from fastapi.middleware.cors import CORSMiddleware
    import backend.infrastructure.db.session as db_session_module
    from backend.api.middleware.audit import AuditMiddleware
    from backend.api.middleware.size_limit import ContentSizeLimitMiddleware
    from backend.api.routers import campaigns, experiments
    from backend.config.settings import settings

    TestSession = sessionmaker(bind=db_engine, autocommit=False, autoflush=False)
    monkeypatch.setattr(db_session_module, "engine", db_engine)
    monkeypatch.setattr(db_session_module, "SessionLocal", TestSession)
    monkeypatch.setattr(settings, "runner_api_token", "test-secret-token")

    # Env_status laissé à "needs-verification" (aucune initialisation)
    app = FastAPI()
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
    app.add_middleware(ContentSizeLimitMiddleware, max_bytes=1 * 1024 * 1024)
    app.add_middleware(AuditMiddleware, session_factory=TestSession)
    app.include_router(campaigns.router, prefix="/api")
    app.include_router(experiments.router, prefix="/api")

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r = await client.get("/api/jobs", headers={"Authorization": "Bearer test-secret-token"})
    assert r.status_code == 503
    body = r.json()
    assert body["status"] == 503
    assert "needs-verification" in body["detail"]


# ── Tests interrupt (état non-RUNNING → 409) ─────────────────────────────────

@pytest.mark.asyncio
async def test_interrupt_pending_run_returns_409(app_with_db, valid_token):
    """Interrompre un run PENDING → 409 (seul RUNNING est interruptible)."""
    async with AsyncClient(transport=ASGITransport(app=app_with_db), base_url="http://test") as client:
        camp = await _create_campaign(client)
        r_exp = await client.post("/api/experiments", json={
            "name": "exp-interrupt-test",
            "campaignId": camp["id"],
            "runs": [{"adapterType": "modsecurity-crs", "executionPath": "A"}],
        })
        assert r_exp.status_code == 201
        r_get = await client.get(f"/api/experiments/{r_exp.json()['id']}")
        run_id = r_get.json()["runs"][0]["id"]

        # Le run est en PENDING (pas encore RUNNING) — interrupt doit retourner 409
        r_interrupt = await client.post(
            f"/api/runs/{run_id}/interrupt",
            json={"reason": "watchdog-failed"},
            headers={"Authorization": f"Bearer {valid_token}"},
        )
    assert r_interrupt.status_code == 409
    body = r_interrupt.json()
    assert body["status"] == 409
    assert "RUNNING" in body["detail"]


@pytest.mark.asyncio
async def test_adapter_ready_non_pending_returns_409(app_with_db, valid_token):
    """adapter-ready sur un run déjà en ADAPTER_READY → 409 (seul PENDING accepté)."""
    async with AsyncClient(transport=ASGITransport(app=app_with_db), base_url="http://test") as client:
        camp = await _create_campaign(client)
        r_exp = await client.post("/api/experiments", json={
            "name": "exp-ar-nonpending-test",
            "campaignId": camp["id"],
            "runs": [{"adapterType": "modsecurity-crs", "executionPath": "A"}],
        })
        assert r_exp.status_code == 201
        r_get = await client.get(f"/api/experiments/{r_exp.json()['id']}")
        run_id = r_get.json()["runs"][0]["id"]

        # Premier adapter-ready OK (PENDING → ADAPTER_READY)
        r_ar1 = await client.post(
            f"/api/runs/{run_id}/adapter-ready",
            headers={"Authorization": f"Bearer {valid_token}"},
        )
        assert r_ar1.status_code == 200

        # Deuxième adapter-ready → 409 (run n'est plus PENDING)
        r_ar2 = await client.post(
            f"/api/runs/{run_id}/adapter-ready",
            headers={"Authorization": f"Bearer {valid_token}"},
        )
    assert r_ar2.status_code == 409
    body = r_ar2.json()
    assert body["status"] == 409
    assert "PENDING" in body["detail"]


@pytest.mark.asyncio
async def test_adapter_ready_env_not_healthy_returns_503(db_engine, monkeypatch):
    """adapter-ready refusé (503) si env_status != healthy."""
    from sqlalchemy.orm import sessionmaker
    from fastapi import FastAPI
    import backend.infrastructure.db.session as db_session_module
    from backend.api.middleware.audit import AuditMiddleware
    from backend.api.middleware.size_limit import ContentSizeLimitMiddleware
    from backend.api.routers import campaigns, experiments
    from backend.config.settings import settings

    TestSession = sessionmaker(bind=db_engine, autocommit=False, autoflush=False)
    monkeypatch.setattr(db_session_module, "engine", db_engine)
    monkeypatch.setattr(db_session_module, "SessionLocal", TestSession)
    # Pas d'initialisation env_status → "needs-verification" par défaut (fail-secure)
    monkeypatch.setattr(settings, "runner_api_token", "test-secret-token")
    monkeypatch.setenv("WAF_IMAGE_DIGEST", "sha256:test-waf-001")
    monkeypatch.setenv("TARGET_IMAGE_DIGEST", "sha256:test-target-001")
    monkeypatch.setenv("SCENARIO_CORPUS_HASH", "corpus-test-hash-001")
    monkeypatch.setenv("WAF_ADAPTER_VERSION", "3.3.0")
    monkeypatch.setenv("WAF_CRS_VERSION", "4.9.0")
    monkeypatch.setenv("RUNTIME_PROFILE", "standard")

    test_app = FastAPI()
    from fastapi.middleware.cors import CORSMiddleware
    test_app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
    test_app.add_middleware(AuditMiddleware, session_factory=TestSession)
    test_app.add_middleware(ContentSizeLimitMiddleware, max_bytes=1 * 1024 * 1024)

    def override_get_db():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    from backend.infrastructure.db.session import get_db
    test_app.dependency_overrides[get_db] = override_get_db
    test_app.include_router(campaigns.router, prefix="/api")
    test_app.include_router(experiments.router, prefix="/api")

    async with AsyncClient(transport=ASGITransport(app=test_app), base_url="http://test") as client:
        camp = await _create_campaign(client)
        r_exp = await client.post("/api/experiments", json={
            "name": "exp-503-test",
            "campaignId": camp["id"],
            "runs": [{"adapterType": "modsecurity-crs", "executionPath": "A"}],
        })
        assert r_exp.status_code == 201
        r_get = await client.get(f"/api/experiments/{r_exp.json()['id']}")
        run_id = r_get.json()["runs"][0]["id"]

        r_ar = await client.post(
            f"/api/runs/{run_id}/adapter-ready",
            headers={"Authorization": "Bearer test-secret-token"},
        )
    assert r_ar.status_code == 503
    assert r_ar.json()["status"] == 503


@pytest.mark.asyncio
async def test_adapter_ready_missing_metadata_returns_422(app_with_db, valid_token, monkeypatch):
    """adapter-ready refusé (422) si métadonnées de qualification manquantes."""
    # Supprimer les env vars requises
    for k in ("WAF_IMAGE_DIGEST", "TARGET_IMAGE_DIGEST", "SCENARIO_CORPUS_HASH",
              "WAF_ADAPTER_VERSION", "WAF_CRS_VERSION", "RUNTIME_PROFILE"):
        monkeypatch.delenv(k, raising=False)

    async with AsyncClient(transport=ASGITransport(app=app_with_db), base_url="http://test") as client:
        camp = await _create_campaign(client)
        r_exp = await client.post("/api/experiments", json={
            "name": "exp-422-test",
            "campaignId": camp["id"],
            "runs": [{"adapterType": "modsecurity-crs", "executionPath": "A"}],
        })
        assert r_exp.status_code == 201
        r_get = await client.get(f"/api/experiments/{r_exp.json()['id']}")
        run_id = r_get.json()["runs"][0]["id"]

        r_ar = await client.post(
            f"/api/runs/{run_id}/adapter-ready",
            headers={"Authorization": f"Bearer {valid_token}"},
        )
    assert r_ar.status_code == 422
    assert r_ar.json()["status"] == 422


@pytest.mark.asyncio
async def test_adapter_ready_stale_env_status_returns_503(app_with_db, valid_token, monkeypatch):
    """adapter-ready refusé (503) si env_status trop ancien."""
    # Forcer une age maximum de 0 secondes (toujours expiré)
    monkeypatch.setenv("MAX_ENV_STATUS_AGE_SECONDS", "0")
    # attendre 1 ms pour que l'âge > 0
    import time; time.sleep(0.001)
    async with AsyncClient(transport=ASGITransport(app=app_with_db), base_url="http://test") as client:
        camp = await _create_campaign(client)
        r_exp = await client.post("/api/experiments", json={
            "name": "exp-stale-test",
            "campaignId": camp["id"],
            "runs": [{"adapterType": "modsecurity-crs", "executionPath": "A"}],
        })
        assert r_exp.status_code == 201
        r_get = await client.get(f"/api/experiments/{r_exp.json()['id']}")
        run_id = r_get.json()["runs"][0]["id"]
        r_ar = await client.post(
            f"/api/runs/{run_id}/adapter-ready",
            headers={"Authorization": f"Bearer {valid_token}"},
        )
    assert r_ar.status_code == 503
    assert "expirée" in r_ar.json()["detail"]


@pytest.mark.asyncio
async def test_adapter_ready_malformed_timestamp_returns_503(app_with_db, valid_token):
    """updated_at mal formé → 503 (preuve invalide)."""
    import backend.infrastructure.db.session as db_session_module
    from backend.infrastructure.db.models import EnvStatus

    # Corrompre le timestamp updated_at
    _sess = db_session_module.SessionLocal()
    row = _sess.get(EnvStatus, 1)
    if row:
        row.updated_at = "NOT-A-DATE"
        _sess.commit()
    _sess.close()

    async with AsyncClient(transport=ASGITransport(app=app_with_db), base_url="http://test") as client:
        camp = await _create_campaign(client)
        r_exp = await client.post("/api/experiments", json={
            "name": "exp-ts-malformed",
            "campaignId": camp["id"],
            "runs": [{"adapterType": "modsecurity-crs", "executionPath": "A"}],
        })
        assert r_exp.status_code == 201
        r_get = await client.get(f"/api/experiments/{r_exp.json()['id']}")
        run_id = r_get.json()["runs"][0]["id"]
        r = await client.post(
            f"/api/runs/{run_id}/adapter-ready",
            headers={"Authorization": f"Bearer {valid_token}"},
        )
    assert r.status_code == 503


@pytest.mark.asyncio
async def test_get_jobs_stale_env_status_returns_503(app_with_db, valid_token, monkeypatch):
    """env_status expiré → GET /api/jobs retourne 503."""
    import backend.infrastructure.db.session as db_session_module
    from backend.infrastructure.db.models import EnvStatus

    # Corrompre le timestamp updated_at pour simuler une preuve expirée
    _sess = db_session_module.SessionLocal()
    row = _sess.get(EnvStatus, 1)
    if row:
        row.updated_at = "2000-01-01T00:00:00+00:00"
        _sess.commit()
    _sess.close()

    monkeypatch.setenv("MAX_ENV_STATUS_AGE_SECONDS", "1")

    async with AsyncClient(
        transport=ASGITransport(app=app_with_db),
        base_url="http://test",
        timeout=5.0,
    ) as client:
        r = await client.get("/api/jobs", headers={"Authorization": f"Bearer {valid_token}"})
    assert r.status_code == 503


@pytest.mark.asyncio
async def test_stale_env_status_accepted_after_re_verification(app_with_db, valid_token, monkeypatch):
    """Preuve expirée → 503 ; set_env_status réussie → preuve fraîche → run réservé (200).

    Couvre le cycle complet du bug updated_at :
    healthy→healthy sans rafraîchissement forçait une preuve perpétuellement expirée.
    """
    import backend.infrastructure.db.session as db_session_module
    from backend.infrastructure.db.models import EnvStatus
    from backend.infrastructure.repositories.checkpoint_repository import CheckpointRepository

    headers = {"Authorization": f"Bearer {valid_token}"}

    async with AsyncClient(
        transport=ASGITransport(app=app_with_db),
        base_url="http://test",
        timeout=5.0,
    ) as client:
        # Prépare un run ADAPTER_READY pour que GET /api/jobs retourne 200 dès que la preuve est fraîche
        camp = await _create_campaign(client)
        r_exp = await client.post("/api/experiments", json={
            "name": "exp-stale-reverify-test",
            "campaignId": camp["id"],
            "runs": [{"adapterType": "modsecurity-crs", "executionPath": "A"}],
        })
        assert r_exp.status_code == 201
        r_get = await client.get(f"/api/experiments/{r_exp.json()['id']}")
        run_id = r_get.json()["runs"][0]["id"]

        # Expire la preuve AVANT adapter-ready (adapter-ready lit aussi updated_at)
        _sess = db_session_module.SessionLocal()
        row = _sess.get(EnvStatus, 1)
        if row:
            row.updated_at = "2000-01-01T00:00:00+00:00"
            _sess.commit()
        _sess.close()

        # adapter-ready doit retourner 503 : preuve expirée
        r_ar = await client.post(f"/api/runs/{run_id}/adapter-ready", headers=headers)
        assert r_ar.status_code == 503, f"Attendu 503 (preuve expirée), obtenu {r_ar.status_code}"

        # Re-vérification réussie : healthy → healthy avec updated_at rafraîchi
        _sess2 = db_session_module.SessionLocal()
        CheckpointRepository(_sess2).set_env_status("healthy")
        _sess2.commit()
        _sess2.close()

        # adapter-ready doit maintenant réussir : preuve fraîche
        r_ar2 = await client.post(f"/api/runs/{run_id}/adapter-ready", headers=headers)
        assert r_ar2.status_code == 200, (
            f"Attendu 200 après re-vérification, obtenu {r_ar2.status_code}. "
            "set_env_status healthy→healthy doit rafraîchir updated_at."
        )
        assert r_ar2.json()["status"] == "ADAPTER_READY"


# ── Test long-polling event loop ──────────────────────────────────────────────

@pytest.mark.asyncio
async def test_independent_request_responds_during_long_polling(app_with_db, valid_token, monkeypatch):
    """Une requête indépendante répond pendant GET /api/jobs — event loop non bloquée.

    Principe du test :
    - On injecte une pause synchrone de 300ms dans get_env_status_row pour simuler
      un accès SQLite lent (SQLite locked + busy_timeout sous charge).
    - Sans asyncio.to_thread : cette pause bloque le thread event loop. Le poll task
      s'exécute jusqu'à sa première suspension naturelle (après la 1ère itération
      complète), soit > 300ms. L'event loop ne reprend la coroutine principale qu'après.
    - Avec asyncio.to_thread : le poll task suspend immédiatement sur le premier await
      to_thread. L'event loop reprend la coroutine principale en < 10ms.

    Mesure : t0 est pris AVANT que le poll démarre. elapsed couvre le retour de
    asyncio.sleep(0) + GET /api/campaigns, ce qui révèle si l'event loop a été bloqué.
    asyncio.sleep est patché pour accélérer la boucle de long-polling (évite 30s).
    """
    import time
    import backend.api.routers.experiments as exp_module
    import backend.infrastructure.repositories.checkpoint_repository as repo_module

    # Accélère la boucle (deadline=30, sleep 2s → 15 itérations sans patch).
    # Capturer la référence originale AVANT le patch pour éviter la récursion.
    _real_sleep = exp_module.asyncio.sleep

    async def instant_sleep(_):
        await _real_sleep(0)

    monkeypatch.setattr(exp_module.asyncio, "sleep", instant_sleep)

    # Simule un accès DB lent : 300ms, proxy du SQLite busy_timeout sous charge.
    _original_get = repo_module.CheckpointRepository.get_env_status_row
    call_count = []

    def slow_get_env_status_row(self):
        call_count.append(1)
        time.sleep(0.3)
        return _original_get(self)

    monkeypatch.setattr(repo_module.CheckpointRepository, "get_env_status_row", slow_get_env_status_row)

    headers = {"Authorization": f"Bearer {valid_token}"}
    loop = asyncio.get_event_loop()

    async with AsyncClient(
        transport=ASGITransport(app=app_with_db),
        base_url="http://test",
        timeout=60.0,
    ) as client:
        # t0 mesuré AVANT que le poll démarre.
        # Sans fix : le poll bloque l'event loop dès le premier appel DB (300ms), et
        # l'event loop ne reprend la coroutine principale qu'après cette pause.
        # Avec fix : le poll suspend immédiatement sur await asyncio.to_thread et
        # l'event loop reprend la coroutine principale en < 10ms.
        t0 = loop.time()
        poll_task = asyncio.create_task(
            client.get("/api/jobs", headers=headers)
        )
        await asyncio.sleep(0)  # Yield → event loop exécute poll jusqu'à sa première suspension

        # GET /api/campaigns : requête indépendante, sans accès DB lent
        r_campaigns = await client.get("/api/campaigns")
        elapsed = loop.time() - t0

        assert r_campaigns.status_code == 200
        assert elapsed < 0.2, (
            f"Requête indépendante bloquée : elapsed={elapsed * 1000:.0f}ms "
            f"(seuil 200ms < pause DB injectée=300ms). "
            "Sans asyncio.to_thread dans poll_jobs, l'event loop est bloqué "
            "pendant slow_get_env_status_row."
        )

        poll_resp = await poll_task
        assert poll_resp.status_code == 204  # Aucun run disponible
        assert len(call_count) > 0  # Confirme que slow_get_env_status_row a été appelée


@pytest.mark.asyncio
async def test_independent_write_succeeds_during_long_polling_empty_queue(app_with_db, valid_token, monkeypatch):
    """Un POST /api/campaigns réussit pendant GET /api/jobs à file vide.

    Régression pour le verrou d'écriture SQLite : avant le correctif, claim_next_adapter_ready
    laissait une transaction d'écriture ouverte (UPDATE + flush sans commit). Cette transaction
    bloquait tout INSERT concurrent — le verrou SQLite non libéré retournait une erreur 500
    au lieu de 201.

    Mécanisme du test :
    - Le patch de asyncio.sleep signale poll_entered_loop AVANT de céder l'event loop.
    - poll_entered_loop ne peut être atteint qu'après le db.commit() initial (correctif).
    - Dès que poll_entered_loop est déclenché, la transaction est libérée : le POST doit
      retourner 201.
    """
    import backend.api.routers.experiments as exp_module

    _real_sleep = exp_module.asyncio.sleep
    poll_entered_loop = asyncio.Event()

    async def signaling_sleep(seconds):
        poll_entered_loop.set()   # Atteint seulement après le commit initial (correctif)
        await _real_sleep(0)      # Accélère la boucle pour éviter 30s d'attente

    monkeypatch.setattr(exp_module.asyncio, "sleep", signaling_sleep)

    headers = {"Authorization": f"Bearer {valid_token}"}

    async with AsyncClient(
        transport=ASGITransport(app=app_with_db),
        base_url="http://test",
        timeout=60.0,
    ) as client:
        poll_task = asyncio.create_task(client.get("/api/jobs", headers=headers))

        # Attendre que le poll entre dans sa boucle (après le db.commit() initial)
        await poll_entered_loop.wait()

        # Écriture indépendante : doit retourner 201 maintenant que le verrou est libéré.
        # Sans le correctif : verrou SQLite ouvert → OperationalError → 500.
        r_write = await client.post(
            "/api/campaigns",
            json={"name": "concurrent-write-test", "description": ""},
        )
        assert r_write.status_code == 201, (
            f"POST /api/campaigns bloqué pendant le long-polling : statut {r_write.status_code}. "
            "Sans db.commit() après claim None, le verrou SQLite bloque les INSERTs."
        )

        poll_resp = await poll_task
        assert poll_resp.status_code == 204
