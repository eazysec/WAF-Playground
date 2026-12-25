import json

import pytest

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from backend.api.routers import observability, observations
from backend.infrastructure.db.models import (
    Base, CollectorCursor, NormalizedEvent, Observation, RawWafEvent, Run, TestExecution as Execution,
)
from backend.infrastructure.db.session import get_db
from backend.infrastructure.repositories.collector_poll import poll_collector
from waf_sdk.adapters.modsecurity import ModSecurityAdapter


def _local_sessions(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'telemetry.db'}")
    Base.metadata.create_all(engine)
    sessions = sessionmaker(engine)
    with sessions.begin() as db:
        db.add(Run(id="fixture", campaign_id="fixture", status="RUNNING", adapter_type="modsecurity"))
        db.add(Execution(id="case", run_id="fixture", campaign_run_id="fixture",
                         correlation_id="correlation", sequence_number=1, started_at="fixture"))
    return sessions


def test_observation_retries_export_and_conflicts(tmp_path, monkeypatch):
    monkeypatch.setattr(observations.settings, "persist_target_observations", True)
    sessions = _local_sessions(tmp_path)
    app = FastAPI()
    app.include_router(observations.router)
    app.include_router(observability.router)

    def test_db():
        with sessions() as db:
            yield db

    app.dependency_overrides[get_db] = test_db
    payload = {
        "observation_id": "observation", "correlation_id": "correlation",
        "created_at": "2026-12-17T01:00:00+01:00", "status": 200,
        "content_observed": "fixture secret",
    }
    with TestClient(app) as client:
        assert client.post("/observations", json=payload).status_code == 201
        assert client.post("/observations", json=payload).status_code == 201
        assert client.post("/observations", json={
            **payload, "created_at": "2026-12-17T00:00:00Z",
        }).status_code == 201
        assert client.post("/observations", json={**payload, "status": 201}).status_code == 409
        assert client.post("/observations", json={**payload, "correlation_id": "other"}).status_code == 409
        result, = client.get("/runs/fixture/observations").json()["items"]
        assert result["timestamp"] == "2026-12-17T00:00:00+00:00"
        assert result["httpStatus"] == 200
        event, = client.get("/runs/fixture/events?source=target&order=timestamp").json()["items"]
        assert event["observationId"] == result["observationId"]
        assert event["detectionStatus"] == "unknown"
        report = client.get("/runs/fixture/reports/json").json()
        assert report["data_completeness"] == "unknown"
        assert report["metrics"] == client.get("/runs/fixture/metrics").json()["metrics"]
        assert "fixture secret" not in client.get("/runs/fixture/reports/html").text
    with sessions() as db:
        row, = db.scalars(select(Observation))
        assert row.metadata_ is None
        assert row.headers is None


def test_collector_resumes_after_size_limit_and_stores_only_minimized_data(tmp_path):
    sessions = _local_sessions(tmp_path)
    volume = tmp_path / "volume"
    volume.mkdir()
    (volume / "20261217T000000_large.json").write_bytes(b"X" * 2048)
    (volume / "20261217T000001_fixture.json").write_text(json.dumps({
        "source": "waf", "event_type": "rule_match", "event_id": "fixture",
        "timestamp": "2026-12-17T00:00:01Z", "correlation_id": "correlation",
        "native_data": {"rule": 123, "TX:anomaly_score": 4, "cookie": "fixture secret"},
    }))
    adapter = ModSecurityAdapter("", "", collector_directory=volume, max_event_size=1024)
    for expected in (0, 1, 0):
        assert poll_collector(sessions, run_id="fixture", adapter=adapter,
                              source_name="audit", batch_size=1) == expected
    with sessions() as db:
        raw, = db.scalars(select(RawWafEvent))
        assert json.loads(raw.raw_data) == {"rule": 123, "TX:anomaly_score": 4, "omitted": "[REDACTED]"}
        cursor, = db.scalars(select(CollectorCursor))
        assert cursor.dropped_count == 1
        assert cursor.drop_reason == "size_exceeded"

    for entry in volume.iterdir():
        entry.unlink()
    assert poll_collector(sessions, run_id="fixture", adapter=adapter,
                          source_name="audit", batch_size=1) == 0
    with sessions() as db:
        cursor, = db.scalars(select(CollectorCursor))
        assert cursor.dropped_count == 1
        assert cursor.drop_reason == "mixed"


def test_collector_opens_envelopes_with_symlinks_and_blocking_open_disabled(tmp_path, monkeypatch):
    import os
    from waf_sdk import collector_events

    entry = tmp_path / "20261217T000001_fixture.json"
    entry.write_text("{}")
    original_open = os.open
    opened = []

    def checked_open(path, flags):
        opened.append(path)
        assert flags & os.O_NOFOLLOW
        assert flags & os.O_NONBLOCK
        return original_open(path, flags)

    monkeypatch.setattr(os, "open", checked_open)
    record, = collector_events.read_events(tmp_path, None, 1024)
    assert record["event"] == {}
    assert opened == [entry]


@pytest.mark.parametrize("batch_size", [1, 100])
@pytest.mark.parametrize("change", [{"native_data": {"rule": 456}}, {"waf_mode": "prevention"}])
def test_collector_counts_conflicting_event_replays_without_overwriting(tmp_path, batch_size, change):
    sessions = _local_sessions(tmp_path)
    payload = {"source": "waf", "event_type": "rule_match", "event_id": "same-id",
               "correlation_id": "correlation", "native_data": {"rule": 123}, "waf_mode": "detection"}
    (tmp_path / "20261217T000001_fixture.json").write_text(json.dumps(payload))
    (tmp_path / "20261217T000002_fixture.json").write_text(json.dumps({
        **payload, **change,
    }))
    adapter = ModSecurityAdapter("", "", collector_directory=tmp_path)
    for _ in range(3):
        poll_collector(sessions, run_id="fixture", adapter=adapter,
                       source_name="audit", batch_size=batch_size)
    with sessions() as db:
        event, = db.scalars(select(RawWafEvent))
        assert json.loads(event.raw_data) == {"rule": 123}
        assert db.scalar(select(NormalizedEvent)).waf_mode == "detection"
        cursor = db.scalar(select(CollectorCursor))
        assert cursor.dropped_count == 1
        assert cursor.drop_reason == "read_error"


@pytest.mark.parametrize("stored_payload", [
    '{"rule": 123, "TX:anomaly_score": 4}', '{"retention":"expired"}',
])
def test_collector_replay_accepts_reordered_or_expired_payload(tmp_path, stored_payload):
    sessions = _local_sessions(tmp_path)
    payload = {"source": "waf", "event_type": "rule_match", "event_id": "same-id",
               "correlation_id": "correlation", "native_data": {"rule": 123, "TX:anomaly_score": 4}}
    (tmp_path / "20261217T000001_fixture.json").write_text(json.dumps(payload))
    adapter = ModSecurityAdapter("", "", collector_directory=tmp_path)
    options = dict(run_id="fixture", adapter=adapter, source_name="audit")
    assert poll_collector(sessions, **options) == 1
    with sessions.begin() as db:
        raw = db.scalar(select(RawWafEvent))
        assert raw.raw_data == '{"TX:anomaly_score": 4, "rule": 123}'
        raw.raw_data = stored_payload
    (tmp_path / "20261217T000002_fixture.json").write_text(json.dumps(payload))
    assert poll_collector(sessions, **options) == 0
    with sessions() as db:
        assert db.scalar(select(CollectorCursor)).dropped_count == 0
        assert db.scalar(select(RawWafEvent)).raw_data == stored_payload


def test_collector_replay_detects_different_json_types():
    from backend.infrastructure.repositories.collector_poll import _matches_raw_payload

    assert not _matches_raw_payload('{"rule": true}', {"rule": 1})
    assert not _matches_raw_payload('{"rule": 1.0}', {"rule": 1})


def test_collector_finalizes_only_when_terminal_source_seal_matches(tmp_path):
    sessions = _local_sessions(tmp_path)
    volume = tmp_path / "volume"
    volume.mkdir()
    (volume / "20261217T000001_fixture.json").write_text(json.dumps({
        "source": "waf", "event_type": "rule_match", "event_id": "fixture",
        "correlation_id": "correlation", "native_data": {"rule": 123},
    }))
    adapter = ModSecurityAdapter("", "", collector_directory=volume)
    seal = next(adapter.events(None))["cursor"]
    with sessions.begin() as db:
        db.get(Run, "fixture").status = "COMPLETED"
    args = {"run_id": "fixture", "adapter": adapter, "source_name": "audit"}
    assert poll_collector(sessions, **args, sealed_cursor="different") == 1
    with sessions() as db:
        assert not db.scalar(select(CollectorCursor)).finalized
    assert poll_collector(sessions, **args, sealed_cursor=seal) == 0
    with sessions() as db:
        assert db.scalar(select(CollectorCursor)).finalized


def test_unknown_rotation_size_still_reports_partial_coverage(tmp_path):
    sessions = _local_sessions(tmp_path)
    with sessions.begin() as db:
        db.add(CollectorCursor(run_id="fixture", adapter_instance_id="modsecurity",
                               source_name="audit", cursor_value="", dropped_count=0,
                               drop_reason="rotation"))
    with sessions() as db:
        assert observability._completeness(db, "fixture") == {
            "data_completeness": "partial", "dropped_count": 0, "drop_reasons": ["rotation"],
        }


def test_quota_reports_pressure_and_blocks_campaign_creation(tmp_path, monkeypatch):
    from backend.api.routers import campaigns, checkpoints
    from backend.config.settings import settings

    sessions = _local_sessions(tmp_path)
    monkeypatch.setattr(settings, "observability_quota_bytes", 1)
    monkeypatch.setattr(settings, "observability_warning_percent", 70)
    monkeypatch.setattr(settings, "observability_critical_percent", 90)
    app = FastAPI()
    app.include_router(campaigns.router)
    app.include_router(checkpoints.router)

    def test_db():
        with sessions() as db:
            yield db

    app.dependency_overrides[get_db] = test_db
    with TestClient(app) as client:
        status = client.get("/resets/status").json()
        assert status["observabilityPressure"]["state"] == "critical"
        assert client.post("/campaigns", json={"name": "fixture"}).status_code == 507


@pytest.mark.parametrize("adapter_type", ["modsecurity", "modsecurity-crs", "modsecurity-nginx-crs",
                                          "coraza", "coraza-crs", "coraza-nginx-crs"])
def test_passive_worker_resumes_and_finalizes_from_a_producer_seal(tmp_path, adapter_type):
    from backend.infrastructure.collector_worker import collector_tick

    sessions = _local_sessions(tmp_path)
    with sessions.begin() as db:
        db.get(Run, "fixture").adapter_type = adapter_type
    root = tmp_path / "sources"
    volume = root / "fixture"
    volume.mkdir(parents=True)
    (volume / "20261217T000001_fixture.json").write_text(json.dumps({
        "source": "waf", "event_type": "rule_match", "event_id": "fixture",
        "correlation_id": "correlation", "native_data": {"rule": 123},
    }))
    collector_tick(sessions, root)
    with sessions.begin() as db:
        cursor = db.scalar(select(CollectorCursor))
        assert not cursor.finalized
        (volume / ".sealed-cursor").write_text(cursor.cursor_value)
        db.get(Run, "fixture").status = "COMPLETED"
    collector_tick(sessions, root)
    with sessions() as db:
        assert db.scalar(select(CollectorCursor)).finalized
        assert len(db.scalars(select(RawWafEvent)).all()) == 1
        from backend.infrastructure.db.models import NormalizedEvent
        event = db.scalar(select(NormalizedEvent))
        assert event.correlation_quality == "direct"
        assert event.run_id == "fixture"
        assert not db.scalar(select(CollectorCursor)).source_done


@pytest.mark.parametrize(("seal_run", "cursor", "producer_flags", "confirmed"), [
    ("fixture", "", {"waf": True, "target": True}, True),
    ("other", "", {"waf": True, "target": True}, False),
    ("fixture", "wrong-position", {"waf": True, "target": True}, False),
    ("fixture", "", {"waf": True}, False),
    ("fixture", "", {"waf": True, "target": False}, False),
    ("fixture", "", {"waf": True, "target": 1}, False),
])
def test_dedicated_seal_requires_both_producers_and_matches_the_run(
        tmp_path, seal_run, cursor, producer_flags, confirmed):
    from backend.infrastructure.collector_worker import collector_tick

    sessions = _local_sessions(tmp_path)
    volume = tmp_path / "fixture"
    volume.mkdir()
    (volume / ".sealed-cursor").write_text(json.dumps({
        "run_id": seal_run, "cursor": cursor,
        "producers": {source: {"source_done": done} for source, done in producer_flags.items()},
    }))
    with sessions.begin() as db:
        db.get(Run, "fixture").status = "COMPLETED"
    collector_tick(sessions, tmp_path)
    with sessions() as db:
        stored = db.scalar(select(CollectorCursor))
        if confirmed:
            assert stored.source_done and stored.finalized
        else:
            assert stored is None
        assert observability._completeness(db, "fixture")["data_completeness"] == "unknown"


@pytest.mark.parametrize("seal", [
    '{"run_id":"other","run_id":"fixture","cursor":"",'
    '"producers":{"waf":{"source_done":true},"target":{"source_done":true}}}',
    '{"run_id":"fixture","cursor":"","producers":'
    '{"waf":{"source_done":false,"source_done":true},"target":{"source_done":true}}}',
])
def test_dedicated_seal_rejects_duplicate_confirmation_fields(tmp_path, seal):
    from backend.infrastructure.collector_worker import _read_seal

    (tmp_path / ".sealed-cursor").write_text(seal)
    assert _read_seal(tmp_path, "fixture") == (None, False)


def test_passive_worker_does_not_correlate_another_runs_execution(tmp_path):
    from backend.infrastructure.collector_worker import collector_tick

    sessions = _local_sessions(tmp_path)
    with sessions.begin() as db:
        db.get(Run, "fixture").adapter_type = "modsecurity-crs"
        db.add(Run(id="other", campaign_id="fixture", status="RUNNING", adapter_type="modsecurity-crs"))
        db.add(Execution(run_id="other", correlation_id="other-run", sequence_number=1,
                         started_at="2026-12-17T00:00:00Z"))
    root = tmp_path / "sources"
    volume = root / "fixture"
    volume.mkdir(parents=True)
    (volume / "20261217T000001_fixture.json").write_text(json.dumps({
        "source": "waf", "event_type": "rule_match", "event_id": "fixture",
        "correlation_id": "other-run", "native_data": {"rule": 123},
    }))
    collector_tick(sessions, root)
    with sessions() as db:
        assert db.scalar(select(RawWafEvent)) is None
        cursor = db.scalar(select(CollectorCursor))
        assert (cursor.run_id, cursor.dropped_count, cursor.drop_reason) == ("fixture", 1, "unknown")


@pytest.mark.parametrize("has_event", [False, True])
def test_terminal_collection_expires_without_attestation_and_preserves_cursor(tmp_path, has_event):
    from datetime import datetime, timedelta, timezone
    from backend.infrastructure.collector_worker import collector_tick

    sessions = _local_sessions(tmp_path)
    root = tmp_path / "sources"
    volume = root / "fixture"
    volume.mkdir(parents=True)
    if has_event:
        (volume / "20261217T000001_fixture.json").write_text(json.dumps({
            "source": "waf", "event_type": "rule_match", "event_id": "fixture",
            "correlation_id": "correlation", "native_data": {"rule": 123},
        }))
    terminal_at = datetime(2026, 12, 17, tzinfo=timezone.utc)
    with sessions.begin() as db:
        run = db.get(Run, "fixture")
        run.status = "COMPLETED"
        run.completed_at = terminal_at.isoformat()
    collector_tick(sessions, root, reconcile_seconds=60, now=terminal_at + timedelta(seconds=30))
    with sessions() as db:
        assert not db.get(Run, "fixture").collector_frozen
        row = db.scalar(select(CollectorCursor))
        cursor = row.cursor_value if row else ""
    collector_tick(sessions, root, reconcile_seconds=60, now=terminal_at + timedelta(seconds=61))
    (volume / ".sealed-cursor").write_text(cursor)
    collector_tick(sessions, root, reconcile_seconds=60, now=terminal_at + timedelta(seconds=62))
    with sessions() as db:
        row = db.scalar(select(CollectorCursor))
        assert row.cursor_value == cursor
        assert row.finalized
        assert not row.source_done
        expected = "partial" if has_event else "incomplete"
        assert observability._completeness(db, "fixture")["data_completeness"] == expected


def test_empty_stream_requires_an_explicit_producer_seal(tmp_path):
    from backend.infrastructure.collector_worker import collector_tick

    sessions = _local_sessions(tmp_path)
    volume = tmp_path / "fixture"
    volume.mkdir()
    with sessions.begin() as db:
        db.get(Run, "fixture").status = "COMPLETED"
    collector_tick(sessions, tmp_path)
    with sessions() as db:
        assert db.scalar(select(CollectorCursor)) is None
    (volume / ".sealed-cursor").write_text("[]\n")
    collector_tick(sessions, tmp_path)
    with sessions() as db:
        cursor = db.scalar(select(CollectorCursor))
        assert cursor.finalized
        assert cursor.cursor_value == ""
        assert observability._completeness(db, "fixture")["data_completeness"] == "unknown"


def test_retention_is_previewed_and_audited_and_keeps_unlisted_runs(tmp_path):
    from datetime import datetime, timezone

    from backend.infrastructure.db.models import AuditLog, NormalizedEvent
    from backend.infrastructure.repositories.observability_retention import purge_observability

    sessions = _local_sessions(tmp_path)
    with sessions.begin() as db:
        db.get(Run, "fixture").status = "COMPLETED"
        db.add(Run(id="protected", campaign_id="fixture", status="COMPLETED", adapter_type="modsecurity"))
        db.add(Execution(id="protected-execution", run_id="protected", campaign_run_id="fixture",
                         correlation_id="protected", sequence_number=2, started_at="fixture"))
        for identifier, execution in (("cleared", "case"), ("preserved", "protected-execution")):
            timestamp = "2026-01-01T00:00:00+00:00"
            raw = RawWafEvent(id=identifier, test_execution_id=execution, event_type="technical",
                              raw_data="fixture", received_at=timestamp)
            db.add(NormalizedEvent(id=identifier, test_execution_id=execution, raw_waf_event=raw,
                                   event_type="technical", verdict="unknown", normalized_at=timestamp))
            db.add(Observation(id=identifier, test_execution_id=execution,
                               observer_type="target_asgi", observed_at=timestamp))
    options = dict(cleared_run_ids={"fixture"}, now=datetime(2026, 12, 17, tzinfo=timezone.utc))
    assert purge_observability(sessions, **options)["counts"] == {
        "raw_waf_event": 1, "normalized_event": 1, "observation": 1,
    }
    with sessions() as db:
        assert db.get(Observation, "cleared") is not None
    purge_observability(sessions, **options, apply=True, operator="fixture-operator")
    with sessions() as db:
        assert db.get(Observation, "cleared") is None
        assert db.get(NormalizedEvent, "cleared") is None
        assert json.loads(db.get(RawWafEvent, "cleared").raw_data) == {"retention": "expired"}
        assert db.get(Observation, "preserved") is not None
        assert db.get(RawWafEvent, "preserved").raw_data == "fixture"
        audit = db.scalar(select(AuditLog))
        assert audit.outcome == "success"
        assert audit.actor == "fixture-operator"
        details = json.loads(audit.action.removeprefix("observability retention "))
        assert details["touched_runs"] == ["fixture"]
        assert details["batch_size"] == 100
        assert len(details["inventory_sha256"]) == 64
        assert details["inventory"] == ["fixture"]
        assert details["record_ids"]["observation"] == ["cleared"]
        assert details["reference_time"] == options["now"].isoformat()
    second = purge_observability(sessions, **options, apply=True, operator="fixture-operator")
    assert not any(second["counts"].values())
    with sessions() as db:
        assert len(db.scalars(select(AuditLog)).all()) == 2


def test_offline_vacuum_reclaims_database_pages_and_audits_sizes(tmp_path):
    from backend.infrastructure.db.models import AuditLog
    from backend.infrastructure.repositories.observability_retention import compact_observability

    sessions = _local_sessions(tmp_path)
    engine = sessions.kw["bind"]
    with engine.connect() as connection:
        assert connection.exec_driver_sql("PRAGMA journal_mode=WAL").scalar() == "wal"
    with sessions.begin() as db:
        db.get(Run, "fixture").status = "COMPLETED"
        db.add(RawWafEvent(id="expired", test_execution_id="case", event_type="technical",
                          raw_data="x" * (256 * 1024), received_at="fixture"))
    with sessions.begin() as db:
        db.delete(db.get(RawWafEvent, "expired"))
    engine.dispose()

    result = compact_observability(tmp_path / "telemetry.db", operator="fixture-operator")
    assert result["after"]["database_bytes"] < result["before"]["database_bytes"]
    assert result["after"]["wal_bytes"] == 0
    assert result["before"]["available_bytes"] > 0
    assert result["after"]["available_bytes"] > 0
    with sessions() as db:
        assert db.get(Execution, "case") is not None
        logs = db.scalars(select(AuditLog).order_by(AuditLog.timestamp_utc)).all()
        assert [row.outcome for row in logs] == ["attempted", "success"]
        assert all(row.actor == "fixture-operator" for row in logs)
        assert json.loads(logs[-1].action.removeprefix("observability vacuum ")) == result


@pytest.mark.parametrize("journal_mode", ["delete", "wal"])
def test_maintenance_preview_requires_a_readable_existing_database(tmp_path, monkeypatch, journal_mode):
    import sqlite3
    from backend import observability_maintenance

    filename = tmp_path / "telemetry.db"
    engine = create_engine(f"sqlite:///{filename}")
    monkeypatch.setattr(observability_maintenance, "engine", engine)
    with pytest.raises(sqlite3.OperationalError):
        observability_maintenance.run_maintenance()
    assert not filename.exists()

    with engine.connect() as connection:
        assert connection.exec_driver_sql(f"PRAGMA journal_mode={journal_mode}").scalar() == journal_mode
        Base.metadata.create_all(connection)
        before = filename.read_bytes()
        assert observability_maintenance.run_maintenance() == {"dry_run": True, "db_path": str(filename)}
        if journal_mode == "delete":
            assert filename.read_bytes() == before
    engine.dispose()


def test_maintenance_preview_rejects_non_sqlite_file(tmp_path, monkeypatch):
    import sqlite3
    from backend import observability_maintenance

    filename = tmp_path / "telemetry.db"
    content = b"This is not a SQLite database. " * 20
    filename.write_bytes(content)
    monkeypatch.setattr(observability_maintenance, "engine", create_engine(f"sqlite:///{filename}"))
    with pytest.raises(sqlite3.DatabaseError):
        observability_maintenance.run_maintenance()
    assert filename.read_bytes() == content


def test_offline_vacuum_refuses_active_runs_and_insufficient_space(tmp_path, monkeypatch):
    from backend.infrastructure.db.models import AuditLog
    from backend.infrastructure.repositories import observability_retention as retention

    sessions = _local_sessions(tmp_path)
    path = tmp_path / "telemetry.db"
    with pytest.raises(ValueError, match="idle"):
        retention.compact_observability(path, operator="fixture-operator")
    with sessions.begin() as db:
        db.get(Run, "fixture").status = "COMPLETED"
    monkeypatch.setattr(retention, "disk_usage", lambda _path: type("Disk", (), {"free": 1})())
    with pytest.raises(ValueError, match="space"):
        retention.compact_observability(path, operator="fixture-operator")
    with sessions() as db:
        assert db.scalar(select(AuditLog)) is None


def test_offline_vacuum_refuses_an_unrecordable_attempt(tmp_path):
    from sqlalchemy.exc import IntegrityError
    from backend.infrastructure.repositories.observability_retention import compact_observability

    sessions = _local_sessions(tmp_path)
    with sessions.begin() as db:
        db.get(Run, "fixture").status = "COMPLETED"
        db.connection().exec_driver_sql("""
            CREATE TRIGGER reject_vacuum_audit BEFORE INSERT ON audit_logs
            BEGIN SELECT RAISE(ABORT, 'fixture audit unavailable'); END
        """)
    path = tmp_path / "telemetry.db"
    with pytest.raises(IntegrityError, match="fixture audit unavailable"):
        compact_observability(path, operator="fixture-operator")


def test_collector_batch_failure_does_not_stop_other_runs(tmp_path, monkeypatch, caplog):
    from backend.infrastructure import collector_worker

    sessions = _local_sessions(tmp_path)
    root = tmp_path / "sources"
    (root / "fixture").mkdir(parents=True)
    (root / "other").mkdir()
    with sessions.begin() as db:
        db.add(Run(id="other", campaign_id="fixture", status="RUNNING", adapter_type="modsecurity"))

    processed = []

    def fail_one_run(_sessions, *, run_id, **_options):
        processed.append(run_id)
        if run_id == "fixture":
            raise ValueError("fixture secret")

    monkeypatch.setattr(collector_worker, "poll_collector", fail_one_run)
    collector_worker.collector_tick(sessions, root)
    assert sorted(processed) == ["fixture", "other"]
    assert "ValueError" in caplog.text
    assert "fixture secret" not in caplog.text


def test_target_collector_observations_are_minimal_deduplicated_and_run_scoped(tmp_path):
    sessions = _local_sessions(tmp_path)
    volume = tmp_path / "volume"
    volume.mkdir()
    with sessions.begin() as db:
        db.add(Run(id="other", campaign_id="fixture", status="RUNNING", adapter_type="modsecurity"))
        db.add(Execution(id="other-execution", run_id="other", campaign_run_id="fixture",
                         correlation_id="other-correlation", sequence_number=2, started_at="fixture"))
    envelope = {
        "source": "target", "event_type": "response", "event_id": "target-event",
        "observation_id": "target-observation", "timestamp": "2026-12-17T01:00:00+01:00",
        "correlation_id": "correlation", "native_data": {"http_status": 204, "body": "fixture secret"},
    }
    for index, event in enumerate((
        envelope, envelope,
        {**envelope, "observation_id": "unlinked", "correlation_id": "other-correlation"},
        {**envelope, "native_data": {"http_status": 200}},
    )):
        (volume / f"20261217T00000{index}_fixture.json").write_text(json.dumps(event))

    adapter = ModSecurityAdapter("", "", collector_directory=volume)
    assert poll_collector(sessions, run_id="fixture", adapter=adapter, source_name="audit") == 1
    assert poll_collector(sessions, run_id="fixture", adapter=adapter, source_name="audit") == 0
    with sessions() as db:
        row, = db.scalars(select(Observation))
        assert row.id == "target-observation"
        assert row.test_execution_id == "case"
        assert row.http_status == 204
        assert row.observed_at == "2026-12-17T00:00:00+00:00"
        assert row.headers is None and row.metadata_ is None
        assert db.scalar(select(RawWafEvent)) is None
        cursor, = db.scalars(select(CollectorCursor))
        assert cursor.dropped_count == 2
        assert cursor.drop_reason == "mixed"


def test_target_observation_rolls_back_when_cursor_cannot_advance(tmp_path, monkeypatch):
    import pytest
    from backend.infrastructure.repositories import collector_poll

    sessions = _local_sessions(tmp_path)
    volume = tmp_path / "volume"
    volume.mkdir()
    (volume / "20261217T000001_fixture.json").write_text(json.dumps({
        "source": "target", "event_type": "response", "event_id": "target-event",
        "correlation_id": "correlation", "observation_id": "target-observation",
        "timestamp": "2026-12-17T00:00:00Z", "native_data": {"http_status": 204},
    }))
    adapter = ModSecurityAdapter("", "", collector_directory=volume)

    def fail_cursor(*_args, **_kwargs):
        raise RuntimeError("fixture interruption")

    monkeypatch.setattr(collector_poll, "save_batch", fail_cursor)
    with pytest.raises(RuntimeError, match="fixture interruption"):
        poll_collector(sessions, run_id="fixture", adapter=adapter, source_name="audit")
    with sessions() as db:
        assert db.get(Observation, "target-observation") is None
        assert db.scalar(select(CollectorCursor)) is None


def test_passive_shared_import_only_accepts_registered_run_events(tmp_path):
    import pytest
    from backend.infrastructure.repositories.telemetry_correlations import (
        RecordedExecution, register_recorded_executions,
    )

    sessions = _local_sessions(tmp_path)
    with sessions.begin() as db:
        db.get(Run, "fixture").status = "COMPLETED"
        db.add(Run(id="other", campaign_id="fixture", status="COMPLETED", adapter_type="modsecurity"))
    known = RecordedExecution(
        correlation_id="registered", sequence_number=2, started_at="2026-12-17T00:00:00Z",
    )
    assert register_recorded_executions(sessions, run_id="fixture", executions=[known, known]) == 1
    assert register_recorded_executions(sessions, run_id="fixture", executions=[known]) == 0
    with pytest.raises(ValueError, match="autre exécution"):
        register_recorded_executions(sessions, run_id="other", executions=[known])

    volume = tmp_path / "shared"
    volume.mkdir()
    for index, correlation in enumerate(("registered", "unregistered")):
        (volume / f"20261217T00000{index}_fixture.json").write_text(json.dumps({
            "source": "target", "event_type": "response", "event_id": f"event-{index}",
            "observation_id": f"observation-{index}", "timestamp": "2026-12-17T00:00:00Z",
            "correlation_id": correlation, "native_data": {"http_status": 204},
        }))
    adapter = ModSecurityAdapter("", "", collector_directory=volume)
    assert poll_collector(sessions, run_id="fixture", adapter=adapter,
                          source_name="shared-audit", shared_source=True) == 1
    with pytest.raises(ValueError, match="figé"):
        register_recorded_executions(
            sessions, run_id="fixture", executions=[known.model_copy(update={"correlation_id": "unregistered"})],
        )
    with sessions() as db:
        observation, = db.scalars(select(Observation))
        execution = db.get(Execution, observation.test_execution_id)
        assert observation.id == "observation-0"
        assert execution.run_id == "fixture" and execution.campaign_run_id is None
        cursor, = db.scalars(select(CollectorCursor))
        assert not cursor.finalized
        assert cursor.dropped_count == 0


@pytest.mark.parametrize(("mode", "expected_mode", "prevention"), [
    (None, "unknown", "unknown"),
    ("detection", "detection", "not_applicable"),
    ("prevention", "prevention", "unknown"),
])
def test_persisted_detection_is_used_only_with_an_explicit_result_binding(
        tmp_path, mode, expected_mode, prevention):
    from backend.infrastructure.db.models import ScenarioResult
    from backend.infrastructure.repositories.telemetry_correlations import (
        RecordedExecution, register_recorded_executions,
    )

    sessions = _local_sessions(tmp_path)
    with sessions.begin() as db:
        db.add_all([
            ScenarioResult(id="exact", run_id="fixture", scenario_id="exact", execution_id="attempt-1",
                           sequence_number=2, scenario_classification="benign",
                           observation_provenance="runner-inferred", waf_decision_observed="blocked"),
            ScenarioResult(id="unlinked", run_id="fixture", scenario_id="unlinked", execution_id="attempt-2",
                           sequence_number=3, scenario_classification="benign",
                           observation_provenance="runner-inferred", waf_decision_observed="blocked"),
        ])
    register_recorded_executions(sessions, run_id="fixture", executions=[RecordedExecution(
        correlation_id="bound", sequence_number=2, scenario_result_id="exact",
        started_at="2026-12-17T00:00:00Z",
    )])
    volume = tmp_path / "volume"
    volume.mkdir()
    for index, correlation in enumerate(("bound", "correlation")):
        (volume / f"20261217T00000{index}_fixture.json").write_text(json.dumps({
            "source": "waf", "event_type": "rule_match", "event_id": f"event-{index}",
            "correlation_id": correlation, "native_data": {"rule": 123}, "waf_mode": mode,
        }))
    adapter = ModSecurityAdapter("", "", collector_directory=volume)
    assert poll_collector(sessions, run_id="fixture", adapter=adapter, source_name="audit") == 2

    app = FastAPI()
    app.include_router(observability.router)

    def test_db():
        with sessions() as session:
            yield session

    app.dependency_overrides[get_db] = test_db
    with TestClient(app) as client:
        response = client.get("/runs/fixture/verdicts")
        assert response.status_code == 200
        verdicts = {row["scenario_id"]: row for row in response.json()["items"]}
        assert verdicts["exact"]["verdict_det"] == "FP"
        assert verdicts["exact"]["correlation_quality"] == "direct"
        assert verdicts["exact"]["waf_mode"] == expected_mode
        assert verdicts["exact"]["prevention_eligibility"] == prevention
        assert verdicts["exact"]["verdict_prev"] is None
        assert verdicts["unlinked"]["verdict_det"] is None
        assert verdicts["unlinked"]["waf_mode"] == "unknown"
        metrics = client.get("/runs/fixture/metrics").json()["metrics"]
        assert metrics["detection"]["fpr"]["numerator"] == 1
        assert client.get("/runs/fixture/reports/json").json()["metrics"] == metrics


def test_terminal_worker_reads_events_but_does_not_follow_a_symlink_seal(tmp_path):
    from backend.infrastructure.collector_worker import collector_tick

    sessions = _local_sessions(tmp_path)
    root = tmp_path / "sources"
    volume = root / "fixture"
    volume.mkdir(parents=True)
    (volume / "20261217T000001_fixture.json").write_text(json.dumps({
        "source": "waf", "event_type": "rule_match", "event_id": "fixture",
        "correlation_id": "correlation", "native_data": {"rule": 123},
    }))
    adapter = ModSecurityAdapter("", "", collector_directory=volume)
    seal_file = tmp_path / "external-seal"
    seal_file.write_text(next(adapter.events(None))["cursor"])
    (volume / ".sealed-cursor").symlink_to(seal_file)
    with sessions.begin() as db:
        db.get(Run, "fixture").status = "COMPLETED"
    collector_tick(sessions, root)
    with sessions() as db:
        assert db.scalar(select(RawWafEvent)) is not None
        assert not db.scalar(select(CollectorCursor)).finalized


def test_binding_conflict_rolls_back_whole_inventory_and_normalizes_time(tmp_path):
    import pytest
    from backend.infrastructure.db.models import ScenarioResult
    from backend.infrastructure.repositories.telemetry_correlations import (
        RecordedExecution, register_recorded_executions,
    )

    sessions = _local_sessions(tmp_path)
    with sessions.begin() as db:
        db.add(ScenarioResult(id="exact", run_id="fixture", scenario_id="exact", execution_id="attempt",
                              sequence_number=2))
    first = RecordedExecution(
        correlation_id="bound", sequence_number=2, scenario_result_id="exact",
        started_at="2026-12-17T01:00:00+01:00",
    )
    second = first.model_copy(update={"correlation_id": "conflict"})
    with pytest.raises(ValueError, match="est déjà utilisé"):
        register_recorded_executions(sessions, run_id="fixture", executions=[first, second])
    with sessions() as db:
        assert db.scalar(select(Execution).filter_by(correlation_id="bound")) is None

    assert register_recorded_executions(sessions, run_id="fixture", executions=[first]) == 1
    equivalent = RecordedExecution(
        correlation_id="bound", sequence_number=2, scenario_result_id="exact",
        started_at="2026-12-17T00:00:00Z",
    )
    assert register_recorded_executions(sessions, run_id="fixture", executions=[equivalent]) == 0


def test_startup_interrupts_only_expired_leases_and_freezes_output(tmp_path):
    from datetime import datetime, timezone
    from backend.infrastructure.collector_worker import collector_tick
    from backend.infrastructure.repositories.collector_recovery import interrupt_expired_runs

    sessions = _local_sessions(tmp_path)
    root = tmp_path / "sources"
    volume = root / "fixture"
    volume.mkdir(parents=True)
    (volume / "20261217T000001_fixture.json").write_text(json.dumps({
        "source": "waf", "event_type": "rule_match", "event_id": "initial",
        "correlation_id": "correlation", "native_data": {"rule": 123},
    }))
    collector_tick(sessions, root)
    with sessions.begin() as db:
        db.get(Run, "fixture").heartbeat_at = "2026-12-17T00:00:00Z"
        for run_id, heartbeat, reserved in (
            ("active", "2026-12-17T00:01:50Z", "2026-12-17T00:00:00Z"),
            ("boundary", "2026-12-17T00:00:30Z", None),
            ("reserved", None, "2026-12-17T00:00:00Z"),
            ("uncertain", "unknown", "2026-12-17T00:00:00Z"),
            ("unrecorded", None, None),
        ):
            db.add(Run(id=run_id, campaign_id="fixture", status="RUNNING", adapter_type="modsecurity",
                       heartbeat_at=heartbeat, reserved_at=reserved, created_at="2026-12-17T00:00:00Z"))
        before = db.scalar(select(CollectorCursor)).cursor_value
    now = datetime(2026, 12, 17, 0, 2, tzinfo=timezone.utc)
    assert interrupt_expired_runs(sessions, lease_seconds=90, now=now) == 3
    assert interrupt_expired_runs(sessions, lease_seconds=90, now=now) == 0

    (volume / "20261217T000002_fixture.json").write_text(json.dumps({
        "source": "waf", "event_type": "rule_match", "event_id": "late",
        "correlation_id": "correlation", "native_data": {"rule": 123},
    }))
    collector_tick(sessions, root)
    adapter = ModSecurityAdapter("", "", collector_directory=volume)
    assert poll_collector(sessions, run_id="fixture", adapter=adapter, source_name="audit") == 0
    with sessions() as db:
        assert db.get(Run, "fixture").status == "INTERRUPTED"
        assert db.get(Run, "reserved").collector_frozen
        assert db.get(Run, "unrecorded").collector_frozen
        assert db.get(Run, "active").status == "RUNNING"
        assert db.get(Run, "boundary").status == "RUNNING"
        assert db.get(Run, "uncertain").status == "RUNNING"
        assert db.scalar(select(CollectorCursor)).cursor_value == before
        assert observability._completeness(db, "fixture")["data_completeness"] == "incomplete"


def test_backend_lifespan_runs_recovery_before_starting_collector(tmp_path, monkeypatch):
    from backend import main

    sessions = _local_sessions(tmp_path)
    root = tmp_path / "sources"
    root.mkdir()
    with sessions.begin() as db:
        db.get(Run, "fixture").reserved_at = "2026-01-01T00:00:00Z"
    monkeypatch.setattr(main._session_module, "SessionLocal", sessions)
    monkeypatch.setattr(main.settings, "observability_collector_root", root)
    monkeypatch.delenv("WATCHDOG_VERIFY_ON_STARTUP", raising=False)

    with TestClient(main.app):
        with sessions() as db:
            row = db.get(Run, "fixture")
            assert row.status == "INTERRUPTED"
            assert row.collector_frozen


def test_backend_rejects_unreadable_collector_before_recovering_runs(tmp_path, monkeypatch):
    from backend import main
    from backend.infrastructure.repositories.checkpoint_repository import CheckpointRepository

    root = tmp_path / "unavailable"
    sessions = _local_sessions(tmp_path)
    with sessions.begin() as db:
        CheckpointRepository(db).set_env_status("healthy")
    monkeypatch.setattr(main._session_module, "SessionLocal", sessions)
    monkeypatch.setattr(main.settings, "observability_collector_root", root)
    monkeypatch.setenv("WATCHDOG_VERIFY_ON_STARTUP", "1")

    def reject_start(*_args, **_kwargs):
        pytest.fail("Collector recovery must wait for a readable volume")

    monkeypatch.setattr(main, "interrupt_expired_runs", reject_start)
    with pytest.raises(RuntimeError, match="Volume de collecte inaccessible"):
        with TestClient(main.app):
            pass
    with sessions() as db:
        assert CheckpointRepository(db).get_env_status_row().status == "needs-verification"


@pytest.mark.parametrize("disk_error", ["full", "corrupt"])
def test_fatal_run_storage_error_latches_health_and_refuses_new_reservations(tmp_path, monkeypatch, disk_error):
    import sqlite3

    from sqlalchemy.exc import DBAPIError, OperationalError
    from backend import main
    from backend.infrastructure.repositories.run_repository import RunRepository

    sessions = _local_sessions(tmp_path)
    monkeypatch.setattr(main._session_module, "SessionLocal", sessions)
    monkeypatch.setattr(main.settings, "observability_collector_root", tmp_path)
    monkeypatch.setattr(main.settings, "runner_api_token", "fixture-token")
    monkeypatch.setattr(main.app.state, "run_storage_failed", False, raising=False)

    def simulate_disk_full(*_args):
        if disk_error == "corrupt":
            error = sqlite3.DatabaseError("fixture corruption")
            error.sqlite_errorcode = sqlite3.SQLITE_CORRUPT
            raise DBAPIError("fixture write", None, error)
        error = sqlite3.OperationalError("fixture disk full")
        error.sqlite_errorcode = sqlite3.SQLITE_FULL
        raise OperationalError("fixture write", None, error)

    monkeypatch.setattr(RunRepository, "update_heartbeat", simulate_disk_full)
    headers = {"Authorization": "Bearer fixture-token"}
    client = TestClient(main.app)
    assert client.get("/api/health").status_code == 200
    assert client.post("/api/jobs/fixture/heartbeat", headers=headers).status_code == 503
    assert client.get("/api/health").json()["status"] == "failed"
    assert client.get("/api/jobs", headers=headers).status_code == 503

    def reject_write(*_args, **_kwargs):
        pytest.fail("The storage latch must reject run updates before persistence")

    monkeypatch.setattr(RunRepository, "update_heartbeat", reject_write)
    monkeypatch.setattr(RunRepository, "add_scenario_result", reject_write)
    assert client.post("/api/jobs/fixture/heartbeat", headers=headers).status_code == 503
    assert client.post("/api/jobs/fixture/results", headers=headers, json={
        "scenarioId": "fixture", "executionId": "fixture",
    }).status_code == 503
    with sessions() as db:
        assert db.get(Run, "fixture").heartbeat_at is None


def test_sqlite_busy_does_not_latch_storage_failure(tmp_path, monkeypatch):
    import sqlite3

    from sqlalchemy.exc import OperationalError
    from backend.api import storage_guard

    app = FastAPI()
    monkeypatch.setattr(storage_guard.settings, "observability_collector_root", tmp_path)
    error = sqlite3.OperationalError("fixture lock")
    error.sqlite_errorcode = sqlite3.SQLITE_BUSY
    assert not storage_guard.record_storage_failure(
        {"app": app, "path": "/api/jobs"}, OperationalError(None, None, error),
    )
    assert not hasattr(app.state, "run_storage_failed")
