"""Plan retention for normalized records with explicit protection information."""
from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass(frozen=True)
class RetentionRecord:
    id: str
    kind: str
    recorded_at: datetime
    protected: bool | None


def expired_records(records, *, now: datetime, campaign_active: bool,
                    raw_days: int = 7, normalized_days: int = 30) -> tuple[RetentionRecord, ...]:
    """Return eligible candidates. Missing protection metadata preserves the record."""
    if raw_days <= 0 or normalized_days <= 0:
        raise ValueError("Retention durations must be positive")
    if now.utcoffset() is None:
        raise ValueError("Retention requires an aware timestamp")
    if campaign_active:
        return ()
    ttls = {
        "raw_waf_event": timedelta(days=raw_days),
        "normalized_event": timedelta(days=normalized_days),
        "observation": timedelta(days=normalized_days),
    }
    return tuple(
        row for row in records
        if row.protected is False and row.kind in ttls and row.recorded_at.utcoffset() is not None
        and now - row.recorded_at >= ttls[row.kind]
    )
