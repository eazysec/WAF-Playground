"""
tests/unit/test_reports_filters.py — TDD F86 Benchmark autonome.

Couvre GET /api/reports avec les nouveaux filtres et snapshotSummary.
  - adapter_type filter
  - execution_path filter
  - campaign_name filter (ILIKE)
  - combinaison de filtres
  - adapter_type inexistant → [] sans erreur
  - snapshotSummary présent si run_snapshot_id non null
  - snapshotSummary=null si run_snapshot_id null
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.api.routers import observability
from backend.infrastructure.db.models import Base, Campaign, Run, RunSnapshot, ScenarioResult
from backend.infrastructure.db.session import get_db


# ── Fixtures DB ───────────────────────────────────────────────────────────────

def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _uuid() -> str:
    return str(uuid.uuid4())


@pytest.fixture
def db_session(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'test_reports.db'}",
        connect_args={"check_same_thread": False},
    )
    # Pas de PRAGMA foreign_keys=ON ici : FK circulaire Run ↔ RunSnapshot
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()


@pytest.fixture
def client(db_session):
    app = FastAPI()
    app.include_router(observability.router, prefix="/api")

    def _get_db():
        yield db_session

    app.dependency_overrides[get_db] = _get_db
    return TestClient(app)


def _make_run(
    db_session,
    campaign_id: str,
    adapter_type: str = "modsecurity-crs",
    execution_path: str | None = "A",
    status: str = "COMPLETED",
) -> Run:
    """Crée et retourne un Run avec 1 ScenarioResult (requis pour apparaître dans /api/reports)."""
    run = Run(
        id=_uuid(),
        campaign_id=campaign_id,
        adapter_type=adapter_type,
        execution_path=execution_path,
        status=status,
        execution_id=_uuid(),
        completed_at=_now(),
        created_at=_now(),
    )
    db_session.add(run)
    db_session.flush()

    result = ScenarioResult(
        id=_uuid(),
        run_id=run.id,
        scenario_id="WAF-SQLI-001",
        execution_id=_uuid(),
        recorded_at=_now(),
    )
    db_session.add(result)
    db_session.commit()
    db_session.refresh(run)
    return run


def _make_campaign(db_session, name: str) -> Campaign:
    campaign = Campaign(id=_uuid(), name=name, created_at=_now())
    db_session.add(campaign)
    db_session.commit()
    db_session.refresh(campaign)
    return campaign


def _add_snapshot(
    db_session,
    run: Run,
    paranoia_level: int = 2,
    crs_version: str = "4.3.0",
    waf_mode: str = "blocking",
) -> RunSnapshot:
    """Crée un RunSnapshot et l'associe au Run."""
    snap = RunSnapshot(
        id=_uuid(),
        run_id=run.id,
        adapter_type=run.adapter_type,
        config_data=f'{{"paranoia_level": {paranoia_level}, "rule_engine": "{waf_mode}", "crs_version": "{crs_version}"}}',
        created_at=_now(),
    )
    db_session.add(snap)
    db_session.flush()
    run.run_snapshot_id = snap.id
    db_session.commit()
    db_session.refresh(run)
    return snap


# ── Tests filtres ─────────────────────────────────────────────────────────────

class TestAdapterTypeFilter:
    def test_filter_returns_only_matching_adapter(self, client, db_session):
        """adapter_type=modsecurity-crs retourne seulement les runs modsec."""
        c = _make_campaign(db_session, "Camp-Adapter")
        _make_run(db_session, c.id, adapter_type="modsecurity-crs")
        _make_run(db_session, c.id, adapter_type="coraza-crs")

        resp = client.get("/api/reports?adapter_type=modsecurity-crs")
        assert resp.status_code == 200, resp.text
        items = resp.json()["items"]
        assert all(i["adapterType"] == "modsecurity-crs" for i in items)
        assert len(items) == 1

    def test_unknown_adapter_returns_empty_without_500(self, client, db_session):
        """adapter_type inexistant → [] sans erreur 500."""
        c = _make_campaign(db_session, "Camp-Unknown")
        _make_run(db_session, c.id, adapter_type="modsecurity-crs")

        resp = client.get("/api/reports?adapter_type=inexistant-waf")
        assert resp.status_code == 200, resp.text
        assert resp.json()["items"] == []


class TestExecutionPathFilter:
    def test_filter_returns_only_matching_path(self, client, db_session):
        """execution_path=A retourne seulement les runs path A."""
        c = _make_campaign(db_session, "Camp-Path")
        _make_run(db_session, c.id, execution_path="A")
        _make_run(db_session, c.id, execution_path="B")
        _make_run(db_session, c.id, execution_path="C")

        resp = client.get("/api/reports?execution_path=A")
        assert resp.status_code == 200, resp.text
        items = resp.json()["items"]
        assert all(i["executionPath"] == "A" for i in items)
        assert len(items) == 1


class TestCampaignNameFilter:
    def test_ilike_filter_returns_matching_campaigns(self, client, db_session):
        """campaign_name=foo retourne les campagnes contenant 'foo' (insensible à la casse)."""
        c1 = _make_campaign(db_session, "Foo Attack Test")
        c2 = _make_campaign(db_session, "Bar Other Test")
        _make_run(db_session, c1.id)
        _make_run(db_session, c2.id)

        resp = client.get("/api/reports?campaign_name=foo")
        assert resp.status_code == 200, resp.text
        items = resp.json()["items"]
        assert len(items) == 1
        assert items[0]["campaignName"] == "Foo Attack Test"

    def test_ilike_case_insensitive(self, client, db_session):
        """campaign_name=FOO retourne la même campagne qu'avec 'foo' (ILIKE)."""
        c = _make_campaign(db_session, "foo bar campaign")
        _make_run(db_session, c.id)

        resp = client.get("/api/reports?campaign_name=FOO")
        assert resp.status_code == 200, resp.text
        items = resp.json()["items"]
        assert len(items) == 1


class TestCombinedFilters:
    def test_adapter_and_path_combined(self, client, db_session):
        """adapter_type + execution_path fonctionnent ensemble."""
        c = _make_campaign(db_session, "Camp-Combined")
        _make_run(db_session, c.id, adapter_type="modsecurity-crs", execution_path="A")
        _make_run(db_session, c.id, adapter_type="modsecurity-crs", execution_path="B")
        _make_run(db_session, c.id, adapter_type="coraza-crs", execution_path="A")

        resp = client.get("/api/reports?adapter_type=modsecurity-crs&execution_path=A")
        assert resp.status_code == 200, resp.text
        items = resp.json()["items"]
        assert len(items) == 1
        assert items[0]["adapterType"] == "modsecurity-crs"
        assert items[0]["executionPath"] == "A"


# ── Tests snapshotSummary ─────────────────────────────────────────────────────

class TestSnapshotSummary:
    def test_snapshot_summary_present_when_run_has_snapshot(self, client, db_session):
        """snapshotSummary présent si run_snapshot_id non null."""
        c = _make_campaign(db_session, "Camp-Snap")
        run = _make_run(db_session, c.id)
        _add_snapshot(db_session, run, paranoia_level=2, crs_version="4.3.0", waf_mode="blocking")

        resp = client.get("/api/reports")
        assert resp.status_code == 200, resp.text
        item = next(i for i in resp.json()["items"] if i["runId"] == run.id)
        snap = item["snapshotSummary"]
        assert snap is not None
        assert snap["paranoiaLevel"] == 2
        assert snap["crsVersion"] == "4.3.0"
        assert snap["wafMode"] == "blocking"

    def test_snapshot_summary_null_when_no_snapshot(self, client, db_session):
        """snapshotSummary=null si run_snapshot_id null."""
        c = _make_campaign(db_session, "Camp-NoSnap")
        run = _make_run(db_session, c.id)
        # Pas de snapshot

        resp = client.get("/api/reports")
        assert resp.status_code == 200, resp.text
        item = next(i for i in resp.json()["items"] if i["runId"] == run.id)
        assert item["snapshotSummary"] is None

    def test_snapshot_summary_partial_config_data(self, client, db_session):
        """snapshotSummary gère un config_data partiel (champs absents → None)."""
        c = _make_campaign(db_session, "Camp-PartialSnap")
        run = _make_run(db_session, c.id)
        # config_data sans paranoia_level ni crs_version
        snap = RunSnapshot(
            id=_uuid(),
            run_id=run.id,
            adapter_type=run.adapter_type,
            config_data='{"rule_engine": "detection"}',
            created_at=_now(),
        )
        db_session.add(snap)
        db_session.flush()
        run.run_snapshot_id = snap.id
        db_session.commit()

        resp = client.get("/api/reports")
        assert resp.status_code == 200, resp.text
        item = next(i for i in resp.json()["items"] if i["runId"] == run.id)
        s = item["snapshotSummary"]
        assert s is not None
        assert s["paranoiaLevel"] is None
        assert s["crsVersion"] is None
        assert s["wafMode"] == "detection"
