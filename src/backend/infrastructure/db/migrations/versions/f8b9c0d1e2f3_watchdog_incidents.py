"""watchdog_incidents — registre des incidents watchdog (C4/C8)

Revision ID: f8b9c0d1e2f3
Revises: e6f7a8b9c0d1
Create Date: 2026-12-16 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f8b9c0d1e2f3"
down_revision: Union[str, None] = "e6f7a8b9c0d1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "watchdog_incidents",
        sa.Column("incident_id", sa.Text(), nullable=False),
        sa.Column("created_at", sa.Text(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False, server_default=""),
        sa.Column("runs_interrupted", sa.Integer(), nullable=False, server_default="0"),
        sa.PrimaryKeyConstraint("incident_id"),
    )


def downgrade() -> None:
    op.drop_table("watchdog_incidents")
