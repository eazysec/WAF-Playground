"""Transactional telemetry retention and explicit offline SQLite maintenance."""

from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from shutil import disk_usage
import sqlite3
from uuid import uuid4

from sqlalchemy import create_engine, delete, insert, select, text, update
from sqlalchemy.pool import NullPool

from backend.infrastructure.db.models import (
    AuditLog, Campaign, CollectorCursor, Experiment, NormalizedEvent, Observation, RawWafEvent, Run, TestExecution,
)
from backend.infrastructure.repositories.collector_repository import EXPIRED_RAW_PAYLOAD
from core.services.retention import RetentionRecord, expired_records

# Retain the raw row and its identifiers for normalized events that outlive the payload.
_POLICIES = (
    ("raw_waf_event", RawWafEvent, RawWafEvent.received_at),
    ("normalized_event", NormalizedEvent, NormalizedEvent.normalized_at),
    ("observation", Observation, Observation.observed_at),
)


def _require_idle(db):
    active_states = ((Run, ("RUNNING", "ADAPTER_READY")),
                     (Experiment, ("RUNNING",)), (Campaign, ("running", "RUNNING")))
    if any(db.scalar(select(model.id).where(model.status.in_(statuses)).limit(1))
           for model, statuses in active_states):
        raise ValueError("Observability maintenance requires an idle environment")


def purge_observability(session_factory, *, cleared_run_ids, now, apply=False,
                        raw_days=7, normalized_days=30, batch_size=100, operator=None):
    """Review or apply one batch per kind using an operator-reviewed run inventory."""
    if not 1 <= batch_size <= 1000:
        raise ValueError("Invalid retention batch size")
    # Validate settings even for an empty inventory.
    expired_records((), now=now, campaign_active=False,
                    raw_days=raw_days, normalized_days=normalized_days)
    if apply and (not operator or not operator.strip()):
        raise ValueError("An operator identifier is required for application")
    counts = dict.fromkeys((kind for kind, _, _ in _POLICIES), 0)
    result = {"scope": "next_batch", "counts": counts, "excluded": {},
              "touched_runs": [], "invalid_timestamps": 0}
    with session_factory() as session, session.begin():
        if apply:
            session.execute(text("BEGIN IMMEDIATE"))
        _require_idle(session)
        terminal = ("COMPLETED", "FAILED", "CANCELLED", "INTERRUPTED")
        known = dict(session.execute(select(Run.id, Run.status).where(
            Run.id.in_(cleared_run_ids),
        )).all())
        pending = set(session.scalars(select(CollectorCursor.run_id).where(
            CollectorCursor.run_id.in_(cleared_run_ids), CollectorCursor.finalized.is_(False),
        )))
        eligible = set()
        for run_id in sorted(cleared_run_ids):
            if run_id not in known:
                result["excluded"][run_id] = "unknown_run"
            elif known[run_id] not in terminal:
                result["excluded"][run_id] = "non_terminal_run"
            elif run_id in pending:
                result["excluded"][run_id] = "collection_open"
            else:
                eligible.add(run_id)
        touched = set()
        affected = {}
        for kind, model, date in _POLICIES:
            query = (select(model.id, date, Run.id).select_from(model)
                     .join(TestExecution, model.test_execution_id == TestExecution.id)
                     .join(Run, TestExecution.run_id == Run.id)
                     .where(Run.id.in_(eligible)).order_by(date, model.id))
            if model is RawWafEvent:
                query = query.where(model.raw_data != EXPIRED_RAW_PAYLOAD)
            with session.execute(query.execution_options(yield_per=batch_size)) as rows:
                ids = []
                for identifier, recorded_at, run_id in rows:
                    try:
                        timestamp = datetime.fromisoformat(recorded_at)
                    except (TypeError, ValueError):
                        result["invalid_timestamps"] += 1
                        continue
                    if timestamp.utcoffset() is None:
                        result["invalid_timestamps"] += 1
                        continue
                    if expired_records((RetentionRecord(identifier, kind, timestamp, False),),
                                       now=now, campaign_active=False,
                                       raw_days=raw_days, normalized_days=normalized_days):
                        ids.append(identifier)
                        touched.add(run_id)
                    if len(ids) == batch_size:
                        break
            counts[kind] = len(ids)
            affected[kind] = ids
            if apply and ids:
                mutation = (update(model).values(raw_data=EXPIRED_RAW_PAYLOAD) if model is RawWafEvent
                            else delete(model))
                session.execute(mutation.where(model.id.in_(ids)))
        result["touched_runs"] = sorted(touched)
        if apply:
            inventory = sorted(cleared_run_ids)
            inventory_hash = sha256(json.dumps(inventory).encode()).hexdigest()
            details = {**result, "inventory": inventory, "inventory_sha256": inventory_hash,
                       "record_ids": affected, "reference_time": now.isoformat(),
                       "raw_days": raw_days, "normalized_days": normalized_days, "batch_size": batch_size}
            session.add(AuditLog(event_id=str(uuid4()), timestamp_utc=now.isoformat(),
                                 action=f"observability retention {json.dumps(details)}",
                                 entity_type="observability", actor=operator, outcome="success"))
    return result


def _disk_sizes(database: Path) -> dict:
    sizes = {"database_bytes": database.stat().st_size, "wal_bytes": 0}
    try:
        sizes["wal_bytes"] = database.with_name(f"{database.name}-wal").stat().st_size
    except FileNotFoundError:
        pass
    sizes["available_bytes"] = disk_usage(database.parent).free
    return sizes


def compact_observability(database: Path, *, operator: str) -> dict:
    """Reclaim free SQLite pages offline, retaining the durable audit of the attempt."""
    if not operator or not operator.strip():
        raise ValueError("An operator identifier is required for compaction")
    database = database.resolve(strict=True)
    if not database.is_file():
        raise ValueError("Compaction requires a SQLite database file")
    uri = f"{database.as_uri()}?mode=rw"
    engine = create_engine("sqlite://", poolclass=NullPool,
                           creator=lambda: sqlite3.connect(uri, uri=True, timeout=1))
    operation_id = str(uuid4())
    audit = insert(AuditLog).values(entity_type="observability", correlation_id=operation_id,
                                   actor=operator)
    with engine.connect() as connection:
        # Acquire exclusivity before reading activity. SQLite retains the lock
        # on this connection across the audit commit and VACUUM.
        with connection.begin():
            connection.exec_driver_sql("PRAGMA locking_mode=EXCLUSIVE")
            connection.exec_driver_sql("BEGIN EXCLUSIVE")
            _require_idle(connection)
            before = _disk_sizes(database)
            page_count = connection.exec_driver_sql("PRAGMA page_count").scalar_one()
            page_size = connection.exec_driver_sql("PRAGMA page_size").scalar_one()
            database_bytes = max(before["database_bytes"], page_count * page_size)
            if before["available_bytes"] < 2 * database_bytes:
                raise ValueError("Insufficient space for SQLite VACUUM")
            connection.execute(audit.values(
                event_id=str(uuid4()), timestamp_utc=datetime.now(timezone.utc).isoformat(),
                action=f"observability vacuum {json.dumps({'before': before})}", outcome="attempted",
            ))
        with connection.begin():
            connection.exec_driver_sql("VACUUM")
            busy, _, _ = connection.exec_driver_sql("PRAGMA wal_checkpoint(TRUNCATE)").one()
            if busy:
                raise ValueError("SQLite WAL checkpoint could not complete")
            result = {"before": before, "after": _disk_sizes(database)}
            connection.execute(audit.values(
                event_id=str(uuid4()), timestamp_utc=datetime.now(timezone.utc).isoformat(),
                action=f"observability vacuum {json.dumps(result)}", outcome="success",
            ))
    return result
