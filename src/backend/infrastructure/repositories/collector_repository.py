"""Transactional persistence of already normalized observations."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.infrastructure.db.models import CollectorCursor, NormalizedEvent, utcnow

# Sentinel value stored in raw_data when a RawWafEvent payload is expired by retention.
# Not valid JSON — distinguishable from any real WAF event payload.
EXPIRED_RAW_PAYLOAD: str = "__EXPIRED__"


def save_batch(
    session: Session,
    *,
    run_id: str,
    adapter_instance_id: str,
    source_name: str,
    cursor_value: str,
    events: list[NormalizedEvent],
    dropped_count: int = 0,
    drop_reason: str | None = None,
    rotation_uncertain: bool = False,
) -> CollectorCursor:
    """Flush one batch and its cursor together. The caller owns the transaction."""
    if dropped_count < 0 or bool(dropped_count) != bool(drop_reason):
        raise ValueError("A positive loss count requires a reason")
    cursor = session.scalars(select(CollectorCursor).filter_by(
        run_id=run_id, adapter_instance_id=adapter_instance_id, source_name=source_name,
    )).one_or_none()
    if cursor is None:
        cursor = CollectorCursor(run_id=run_id, adapter_instance_id=adapter_instance_id,
                                 source_name=source_name, dropped_count=0, finalized=False)
        session.add(cursor)
    if cursor.finalized:
        raise ValueError("Cannot advance a finalized cursor")
    with session.no_autoflush:
        session.add_all(events)
        cursor.cursor_value = cursor_value
        cursor.dropped_count += dropped_count
        if drop_reason:
            cursor.drop_reason = drop_reason
        cursor.updated_at = utcnow()
    session.flush()
    return cursor


def reconcile_batch(session: Session, *, expected_cursor: str | None,
                    source_complete: bool, **batch) -> CollectorCursor:
    """Persist the final normalized batch; finalize only on confirmed end-of-source coverage."""
    from backend.infrastructure.db.models import Run, TestExecution

    run = session.get(Run, batch["run_id"])
    if run is None or run.status not in {"COMPLETED", "FAILED", "CANCELLED", "INTERRUPTED"}:
        raise ValueError("Reconciliation requires a terminal run")
    for event in batch["events"]:
        execution = session.get(TestExecution, event.test_execution_id)
        if execution is None or execution.run_id != run.id or not event.masked_at:
            raise ValueError("The event must be masked and explicitly linked to this run")
    cursor = save_batch(session, **batch)
    if source_complete and expected_cursor is not None and cursor.cursor_value == expected_cursor:
        cursor.finalized = True
        session.flush()
    return cursor
