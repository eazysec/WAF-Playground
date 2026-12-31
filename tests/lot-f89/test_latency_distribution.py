"""Tests F89 — endpoint /latency-distribution.

Invariant critique : P50 de /latency-distribution?bucket=passed
= latency_p50_ms_passed.value de /metrics
(même appel _performance(), tolérance 0).

Les runs et ScenarioResults sont insérés directement en DB
(sans passer par l'API POST campagnes/runs) pour éviter les
contraintes de validation API non liées à ce qu'on teste.
"""
import json
import uuid
import datetime

import pytest
from httpx import AsyncClient, ASGITransport
from sqlalchemy import create_engine, event as sa_event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from backend.infrastructure.db.models import Base, Campaign, Run, ScenarioResult


def _make_in_memory_engine():
    engine = create_engine(
        "sqlite://",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )

    @sa_event.listens_for(engine, "connect")
    def set_pragma(conn, _):
        cursor = conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    return engine


@pytest.fixture(autouse=True)
def fresh_db(monkeypatch):
    """DB en mémoire pour chaque test, engine réinjecté dans le module de session."""
    import backend.infrastructure.db.session as db_mod

    engine = _make_in_memory_engine()
    TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    monkeypatch.setattr(db_mod, "engine", engine)
    monkeypatch.setattr(db_mod, "SessionLocal", TestSessionLocal)
    yield


@pytest.fixture
async def client():
    from backend.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


def _seed_run(latencies: list[float], classification: str = "benign",
              decision: str = "allowed", http_status: int = 200) -> str:
    """Insère campagne + run + ScenarioResults directement en DB. Retourne le run_id."""
    import backend.infrastructure.db.session as db_mod

    db: Session = db_mod.SessionLocal()
    try:
        campaign_id = str(uuid.uuid4())
        run_id = str(uuid.uuid4())
        db.add(Campaign(id=campaign_id, name="test-f89"))
        db.add(Run(
            id=run_id,
            campaign_id=campaign_id,
            adapter_type="modsecurity-crs",
            execution_path="A",
            status="COMPLETED",
            completed_at=datetime.datetime.utcnow().isoformat(),
            collector_frozen=True,
        ))
        for lat in latencies:
            # execution_id UNIQUE par (run_id, execution_id) → un UUID distinct par ligne
            db.add(ScenarioResult(
                id=str(uuid.uuid4()),
                run_id=run_id,
                scenario_id=str(uuid.uuid4()),
                execution_id=str(uuid.uuid4()),
                scenario_classification=classification,
                waf_decision_observed=decision,
                observation_provenance="waf-native",
                target_behavior_observed=json.dumps({"http_status": http_status, "latency_ms": lat}),
                recorded_at=datetime.datetime.utcnow().isoformat(),
            ))
        db.commit()
        return run_id
    finally:
        db.close()


async def test_latency_distribution_endpoint_returns_7_percentiles(client):
    """L'endpoint retourne exactement 7 percentiles (P10/P25/P50/P75/P90/P95/P99)."""
    latencies = [10.0, 20.0, 30.0, 40.0, 50.0, 60.0, 70.0, 80.0, 90.0, 100.0]
    run_id = _seed_run(latencies)

    r = await client.get(f"/api/runs/{run_id}/latency-distribution?bucket=passed")
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["run_id"] == run_id
    assert data["bucket"] == "passed"
    assert len(data["distribution"]) == 7
    percentiles = [d["percentile"] for d in data["distribution"]]
    assert percentiles == [10, 25, 50, 75, 90, 95, 99]


async def test_p50_distribution_equals_metrics_p50(client):
    """Invariant : P50 de /latency-distribution?bucket=passed == latency_p50_ms_passed.value de /metrics."""
    latencies = [10.0, 20.0, 30.0, 40.0, 50.0, 60.0, 70.0, 80.0, 90.0, 100.0]
    run_id = _seed_run(latencies)

    r_metrics = await client.get(f"/api/runs/{run_id}/metrics")
    assert r_metrics.status_code == 200, r_metrics.text
    p50_metrics = r_metrics.json()["metrics"]["performance"]["latency_p50_ms_passed"]["value"]

    r_dist = await client.get(f"/api/runs/{run_id}/latency-distribution?bucket=passed")
    assert r_dist.status_code == 200, r_dist.text
    dist_data = r_dist.json()["distribution"]
    p50_dist = next((d["value"] for d in dist_data if d["percentile"] == 50), None)

    assert p50_dist is not None, "P50 absent de la distribution"
    assert p50_metrics is not None, "P50 absent des métriques"
    # Tolérance 0 : même algorithme Python
    assert p50_dist == p50_metrics, f"P50 diverge : distribution={p50_dist}, metrics={p50_metrics}"


async def test_distribution_bucket_blocked(client):
    """Bucket blocked : P50 de la distribution = P50 blocked dans /metrics."""
    run_id = _seed_run(
        latencies=[5.0, 10.0, 15.0, 20.0, 25.0],
        classification="malicious",
        decision="blocked",
        http_status=403,
    )

    r_dist = await client.get(f"/api/runs/{run_id}/latency-distribution?bucket=blocked")
    assert r_dist.status_code == 200
    dist = r_dist.json()["distribution"]
    p50_dist = next((d["value"] for d in dist if d["percentile"] == 50), None)

    r_metrics = await client.get(f"/api/runs/{run_id}/metrics")
    assert r_metrics.status_code == 200
    p50_metrics = r_metrics.json()["metrics"]["performance"]["latency_p50_ms_blocked"]["value"]

    assert p50_dist == p50_metrics


async def test_distribution_invalid_bucket_returns_422(client):
    """Bucket invalide → 422."""
    run_id = _seed_run([10.0, 20.0])
    r = await client.get(f"/api/runs/{run_id}/latency-distribution?bucket=invalid_bucket")
    assert r.status_code == 422


async def test_distribution_run_not_found_returns_404(client):
    """Run inexistant → 404."""
    r = await client.get("/api/runs/nonexistent-run-id/latency-distribution")
    assert r.status_code == 404


async def test_metrics_includes_adapter_type(client):
    """GET /runs/{id}/metrics retourne adapter_type pour permettre au scatter F90 d'identifier le moteur WAF."""
    run_id = _seed_run([10.0, 20.0, 30.0])

    r = await client.get(f"/api/runs/{run_id}/metrics")
    assert r.status_code == 200, r.text
    data = r.json()
    assert "adapter_type" in data, "adapter_type absent de la réponse /metrics"
    assert data["adapter_type"] == "modsecurity-crs"
