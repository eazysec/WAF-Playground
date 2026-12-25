"""Fail closed on expired run leases before starting passive collection."""

from datetime import datetime, timedelta, timezone

from sqlalchemy import func, text, update

from backend.infrastructure.db.models import Run


def interrupt_expired_runs(session_factory, *, lease_seconds: int, now: datetime | None = None) -> int:
    if lease_seconds <= 0:
        raise ValueError("Lease duration must be positive")
    now = now or datetime.now(timezone.utc)
    if now.utcoffset() is None:
        raise ValueError("Lease recovery requires an aware timestamp")
    utc_now = now.astimezone(timezone.utc)
    timestamp = utc_now.isoformat()
    cutoff = (utc_now - timedelta(seconds=lease_seconds)).isoformat()
    lease = func.coalesce(Run.heartbeat_at, Run.reserved_at, Run.created_at)
    expired = func.julianday(lease) < func.julianday(cutoff)
    with session_factory() as session, session.begin():
        session.execute(text("BEGIN IMMEDIATE"))
        result = session.execute(
            update(Run).where(Run.status == "RUNNING", expired)
            .values(status="INTERRUPTED", completed_at=timestamp, collector_frozen=True),
        )
        return result.rowcount
