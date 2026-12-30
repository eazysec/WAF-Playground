"""Persist a bounded defensive telemetry batch from a dedicated collector volume."""

from itertools import islice
import json

from pydantic import ValidationError
from sqlalchemy import select, text

from backend.infrastructure.db.models import CollectorCursor, NormalizedEvent, RawWafEvent, Run, TestExecution
from backend.infrastructure.repositories.collector_repository import EXPIRED_RAW_PAYLOAD, reconcile_batch, save_batch
from backend.infrastructure.repositories.target_observations import (
    ObservationConflict, TargetObservation, save_target_observation,
)
from backend.infrastructure.repositories.telemetry_correlations import normalized_waf_event_id
from waf_sdk.errors import InvalidEventError, RotationDetectedError
from waf_sdk.adapters import AUDIT_ADAPTERS


def poll_collector(session_factory, *, run_id, adapter, source_name, batch_size=100,
                   sealed_cursor=None, shared_source=False, source_done=False):
    """Resume a stream and record a validated terminal seal if it matches."""
    if shared_source and (sealed_cursor is not None or source_done):
        raise ValueError("A shared source cannot attest coverage of one run")
    if not 1 <= batch_size <= 1000:
        raise ValueError("Invalid collector batch size")
    metadata = adapter.metadata()
    statement = select(CollectorCursor).filter_by(
        run_id=run_id, adapter_instance_id=metadata.adapter_id, source_name=source_name,
    )
    with session_factory() as session:
        position = session.scalar(statement)
        if position is not None and position.finalized:
            return 0
        version = _position_version(position)

    cursor = version[0] or None
    rotated = False
    try:
        records = list(islice(adapter.events(cursor), batch_size + 1))
    except RotationDetectedError:
        records = list(islice(adapter.events(None), batch_size + 1))
        rotated = True
    at_end = len(records) <= batch_size
    records = records[:batch_size]
    reached = records[-1]["cursor"] if records else ("" if rotated else cursor or "")
    can_finalize = at_end and sealed_cursor is not None and reached == sealed_cursor
    if not records and not rotated and not can_finalize:
        return 0

    with session_factory() as session, session.begin():
        session.execute(text("BEGIN IMMEDIATE"))
        run = session.get(Run, run_id)
        if run is None or run.status not in {"RUNNING", "COMPLETED", "FAILED", "CANCELLED", "INTERRUPTED"}:
            raise ValueError("Collector requires a running or terminal run")
        if run.collector_frozen:
            return 0
        if shared_source and run.status == "RUNNING":
            raise ValueError("Shared import requires a terminal run")
        if _position_version(session.scalar(statement)) != version:
            return 0
        reasons = []
        events = []
        seen = {}
        observations = 0
        for record in records:
            if "drop_reason" in record:
                reasons.append(record["drop_reason"])
                continue
            envelope = record["event"]
            correlation = envelope.get("correlation_id") if isinstance(envelope, dict) else None
            execution = session.scalar(select(TestExecution.id).filter_by(
                correlation_id=correlation, run_id=run_id,
            )) if isinstance(correlation, str) else None
            if shared_source and execution is None:
                # The shared volume contains other runs; only exact registered links are relevant.
                continue
            target = isinstance(envelope, dict) and envelope.get("source") == "target"
            try:
                event = TargetObservation.from_collector(envelope) if target else adapter.normalize(envelope)
            except (InvalidEventError, ValidationError):
                reasons.append("read_error")
                continue
            if execution is None:
                reasons.append("unknown")
                continue
            if target:
                try:
                    observations += save_target_observation(session, execution, event)
                except ObservationConflict:
                    reasons.append("read_error")
                continue
            event_id = normalized_waf_event_id(run_id, metadata.adapter_id, source_name, event.event_id)
            normalized = event.normalized
            pending = seen.get(event_id)
            existing = pending.raw_waf_event if pending is not None else session.get(RawWafEvent, event_id)
            if existing is not None:
                previous = pending if pending is not None else session.get(NormalizedEvent, event_id)
                if (existing.test_execution_id != execution or existing.event_type != event.event_type
                        or not _matches_raw_payload(existing.raw_data, event.native_data)
                        or (previous is not None and previous.waf_mode is not None
                            and previous.waf_mode != normalized["waf_mode"])):
                    reasons.append("read_error")
                continue
            rule = normalized["rule"]
            raw = RawWafEvent(
                id=event_id, test_execution_id=execution, event_type=event.event_type,
                raw_data=json.dumps(event.native_data), received_at=normalized["masked_at"],
            )
            normalized_event = NormalizedEvent(
                id=event_id, test_execution_id=execution, raw_waf_event=raw,
                run_id=run_id,
                event_type=event.event_type, rule_id_normalized=str(rule) if type(rule) is int else None,
                verdict="unknown", normalized_at=normalized["masked_at"], schema_version="1.0",
                adapter_id=metadata.adapter_id, engine_version=metadata.product_version,
                detection_status=normalized["detection_status"], provenance="OBSERVED",
                waf_mode=normalized["waf_mode"],
                action=normalized.get("action"),
                correlation_quality="direct", masked_at=normalized["masked_at"],
                impact_simulated=normalized["impact_simulated"],
            )
            events.append(normalized_event)
            seen[event_id] = normalized_event
        drop_reason = reasons[0] if reasons else ("rotation" if rotated else None)
        if len(set(reasons)) > 1 or (rotated and reasons):
            drop_reason = "mixed"
        batch = dict(
            run_id=run_id, adapter_instance_id=metadata.adapter_id, source_name=source_name,
            cursor_value=reached, events=events, dropped_count=len(reasons),
            drop_reason=drop_reason, rotation_uncertain=rotated and not reasons,
        )
        if can_finalize:
            reconcile_batch(session, expected_cursor=sealed_cursor, source_complete=True,
                            source_done=source_done, **batch)
        else:
            save_batch(session, **batch)
        return len(events) + observations


def _position_version(position):
    if position is None:
        return None, None, False
    return position.cursor_value, position.updated_at, position.finalized


def _matches_raw_payload(stored: str, incoming: dict) -> bool:
    """Compare payloads after the caller has verified the event identity and type.

    WAF normalization cannot produce the retention marker. Once the payload is
    erased, its equality is indeterminate and creates no conflict on its own.
    """
    if stored == EXPIRED_RAW_PAYLOAD:
        return True
    try:
        return json.dumps(json.loads(stored), sort_keys=True) == json.dumps(incoming, sort_keys=True)
    except (TypeError, ValueError, RecursionError):
        return False
