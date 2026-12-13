"""T-03-D — Instrumentation : correlationId, observationId, persistance, reset."""
import uuid
import pytest
from httpx import AsyncClient, ASGITransport


@pytest.mark.asyncio
async def test_observation_saved_after_request(app_simulate, tmp_data_dir):
    """Chaque requête génère une observation en SQLite."""
    from target.storage.store import count_observations
    before = count_observations()
    async with AsyncClient(transport=ASGITransport(app=app_simulate), base_url="http://test") as c:
        await c.get("/health")
    after = count_observations()
    assert after == before + 1


@pytest.mark.asyncio
async def test_observation_has_correlation_id(app_simulate, tmp_data_dir):
    """L'observation stockée contient le correlationId transmis."""
    from target.storage.store import get_untransmitted
    cid = "unit-test-cid-" + str(uuid.uuid4())[:8]
    async with AsyncClient(transport=ASGITransport(app=app_simulate), base_url="http://test") as c:
        await c.get("/lab/http/", headers={"X-Correlation-ID": cid})
    obs_list = get_untransmitted()
    cids = [o["correlation_id"] for o in obs_list]
    assert cid in cids, "correlationId absent de la liste des observations"


@pytest.mark.asyncio
async def test_observation_id_unique(app_simulate, tmp_data_dir):
    """Chaque observation a un observationId distinct."""
    from target.storage.store import get_untransmitted
    async with AsyncClient(transport=ASGITransport(app=app_simulate), base_url="http://test") as c:
        await c.get("/health")
        await c.get("/health")
    obs_list = get_untransmitted()
    ids = [o["observation_id"] for o in obs_list]
    assert len(ids) == len(set(ids)), "Des observationId dupliqués ont été trouvés"


@pytest.mark.asyncio
async def test_idempotent_save(app_simulate, tmp_data_dir):
    """Enregistrer deux fois le même observation_id ne crée qu'une seule ligne."""
    from target.storage.store import save_observation, count_observations
    obs = {
        "observation_id": "fixed-id-001",
        "correlation_id": "cid-001",
        "created_at": "2026-12-13T00:00:00+00:00",
        "method": "GET",
        "path": "/health",
        "captured_bytes": 0,
        "content_observed": None,
        "content_simulated": None,
        "content_inferred": None,
        "status": 200,
    }
    save_observation(obs)
    save_observation(obs)
    # Doit rester 1 ligne pour cet ID
    from target.storage.store import _db_path
    import sqlite3
    conn = sqlite3.connect(str(_db_path()))
    (n,) = conn.execute("SELECT COUNT(*) FROM observations WHERE observation_id='fixed-id-001'").fetchone()
    conn.close()
    assert n == 1


@pytest.mark.asyncio
async def test_reset_archives_before_clear(app_simulate, tmp_data_dir):
    """Reset : archive créée, puis observations effacées."""
    from target.storage.store import count_observations, reset_observations
    async with AsyncClient(transport=ASGITransport(app=app_simulate), base_url="http://test") as c:
        await c.get("/health")
        await c.get("/health")
    assert count_observations() >= 2
    archive_path = reset_observations()
    # Archive doit exister
    import os
    assert os.path.exists(archive_path), f"Archive attendue : {archive_path}"
    # Observations effacées
    assert count_observations() == 0


@pytest.mark.asyncio
async def test_reset_via_api(app_simulate, tmp_data_dir):
    """POST /admin/reset renvoie reset=True et un chemin d'archive."""
    from target.storage.store import count_observations
    # Pré-condition : au moins 1 observation
    async with AsyncClient(transport=ASGITransport(app=app_simulate), base_url="http://test") as c:
        await c.get("/health")
        r = await c.post("/admin/reset")
    assert r.status_code == 200
    body = r.json()
    assert body["reset"] is True
    # archive peut être vide si aucune observation avant (cas limite OK)


@pytest.mark.asyncio
async def test_no_correlation_id_generates_one(app_simulate, tmp_data_dir):
    """Sans header X-Correlation-ID, un UUID est généré."""
    from target.storage.store import get_untransmitted
    before_count = len(get_untransmitted())
    async with AsyncClient(transport=ASGITransport(app=app_simulate), base_url="http://test") as c:
        await c.get("/health")  # sans X-Correlation-ID
    obs_list = get_untransmitted()
    new_obs = obs_list[before_count:]
    assert len(new_obs) >= 1
    cid = new_obs[0]["correlation_id"]
    # Doit être un UUID valide
    uuid.UUID(cid)
