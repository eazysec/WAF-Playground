"""
tests/unit/test_run_repository_snapshot.py — TDD ANO-01.

Vérifie que transition_to_adapter_ready() accepte config_data en paramètre
et le stocke dans le RunSnapshot, ce qui rend snapshotSummary non-null dans
/api/reports quand la config WAF effective est passée au moment du run.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.infrastructure.db.models import Base, Campaign, Run
from backend.infrastructure.repositories.run_repository import RunRepository


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _uuid() -> str:
    return str(uuid.uuid4())


@pytest.fixture
def db_session(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'test_snapshot.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()


def _make_pending_run(db_session) -> Run:
    campaign = Campaign(id=_uuid(), name="test-camp", created_at=_now())
    db_session.add(campaign)
    db_session.flush()
    run = Run(
        id=_uuid(),
        campaign_id=campaign.id,
        adapter_type="modsecurity-crs",
        execution_path="A",
        status="PENDING",
        execution_id=_uuid(),
        created_at=_now(),
    )
    db_session.add(run)
    db_session.commit()
    db_session.refresh(run)
    return run


# ── Tests du paramètre config_data ────────────────────────────────────────────

class TestTransitionToAdapterReadyConfigData:
    def test_config_data_stored_in_snapshot(self, db_session):
        """config_data passé en paramètre → stocké dans RunSnapshot.config_data."""
        run = _make_pending_run(db_session)
        repo = RunRepository(db_session)
        config = {"paranoia_level": 3, "rule_engine": "blocking", "crs_version": "4.9.0"}

        updated_run, snapshot = repo.transition_to_adapter_ready(
            run.id, config_data=json.dumps(config)
        )

        assert snapshot.config_data == json.dumps(config)
        config_parsed = json.loads(snapshot.config_data)
        assert config_parsed["paranoia_level"] == 3
        assert config_parsed["rule_engine"] == "blocking"
        assert config_parsed["crs_version"] == "4.9.0"

    def test_default_config_data_is_empty_json(self, db_session):
        """Sans config_data, le snapshot contient '{}' (comportement de fallback)."""
        run = _make_pending_run(db_session)
        repo = RunRepository(db_session)

        updated_run, snapshot = repo.transition_to_adapter_ready(run.id)

        assert snapshot.config_data == "{}"

    def test_snapshot_summary_non_null_when_config_data_provided(self, db_session):
        """Avec config_data rempli, _snapshot_summary() retourne des valeurs non-null."""
        from backend.api.routers.observability import _snapshot_summary
        from backend.infrastructure.repositories.run_repository import _snapshot_from_model
        from backend.infrastructure.db.models import RunSnapshot as RunSnapshotModel
        from sqlalchemy import select

        run = _make_pending_run(db_session)
        repo = RunRepository(db_session)
        config = {"paranoia_level": 1, "rule_engine": "On", "crs_version": "4.9.0"}

        _, snap_entity = repo.transition_to_adapter_ready(
            run.id, config_data=json.dumps(config)
        )
        # Charger le modèle SQLAlchemy pour _snapshot_summary
        snap_model = db_session.get(RunSnapshotModel, snap_entity.id)
        summary = _snapshot_summary(snap_model)

        assert summary["paranoiaLevel"] == 1
        assert summary["wafMode"] == "On"
        assert summary["crsVersion"] == "4.9.0"

    def test_no_waf_config_data_env_var_used(self, db_session, monkeypatch):
        """WAF_CONFIG_DATA env var n'est plus utilisée — transition fonctionne sans elle."""
        monkeypatch.delenv("WAF_CONFIG_DATA", raising=False)
        run = _make_pending_run(db_session)
        repo = RunRepository(db_session)

        # Doit fonctionner sans WAF_CONFIG_DATA (fallback sur paramètre défaut)
        updated_run, snapshot = repo.transition_to_adapter_ready(run.id)
        assert snapshot.config_data == "{}"
