"""Transactional persistence of already normalized observations."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.infrastructure.db.models import CollectorCursor, NormalizedEvent, utcnow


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
