"""drop env_status and watchdog_incidents tables (non-intrusive watchdog)

Revision ID: 7182930415b6
Revises: 6071829304a5
Create Date: 2026-12-24 00:00:00.000000
"""
from alembic import op

revision = "7182930415b6"
down_revision = "6071829304a5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("DROP TABLE IF EXISTS env_status")
    op.execute("DROP TABLE IF EXISTS watchdog_incidents")


def downgrade() -> None:
    op.execute(
        """CREATE TABLE IF NOT EXISTS env_status (
            id INTEGER PRIMARY KEY,
            status TEXT NOT NULL DEFAULT 'healthy',
            updated_at TEXT NOT NULL
        )"""
    )
    op.execute(
        """CREATE TABLE IF NOT EXISTS watchdog_incidents (
            incident_id TEXT PRIMARY KEY,
            created_at TEXT NOT NULL,
            reason TEXT NOT NULL DEFAULT '',
            runs_interrupted INTEGER NOT NULL DEFAULT 0
        )"""
    )
