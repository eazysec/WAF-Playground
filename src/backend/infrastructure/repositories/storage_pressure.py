"""Conservative accounting for SQLite shared with observability tables."""

from pathlib import Path

from sqlalchemy.orm import Session

from backend.config.settings import settings


def observability_pressure(db: Session) -> dict | None:
    quota = settings.observability_quota_bytes
    if quota is None:
        return None

    warn = settings.observability_warning_percent
    critical = settings.observability_critical_percent
    if not 0 < warn < critical <= 100:
        raise ValueError("Invalid observability pressure thresholds")

    filename = db.connection().exec_driver_sql("PRAGMA database_list").fetchone()[2]
    if not filename:
        return {"state": "unknown", "quota_bytes": quota}
    total = 0
    for name in (filename, filename + "-wal", filename + "-shm"):
        try:
            total += Path(name).stat().st_size
        except FileNotFoundError:
            continue
    percent = 100 * total / quota
    state = "critical" if percent >= critical else "warning" if percent >= warn else "normal"
    return {"state": state, "used_bytes": total, "quota_bytes": quota,
            "accounting": "shared_sqlite"}
