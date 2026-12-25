"""lot05 checkpoints

Revision ID: e6f7a8b9c0d1
Revises: d5e6f7a8b9c0
Create Date: 2026-12-13 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e6f7a8b9c0d1"
down_revision: Union[str, None] = "d5e6f7a8b9c0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "lab_checkpoints",
        sa.Column("id", sa.Text(length=36), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("role", sa.Text(), nullable=False),
        sa.Column("protected", sa.Boolean(), nullable=False),
        sa.Column("configuration_snapshot_id", sa.Text(length=36), nullable=True),
        sa.Column("target_mode", sa.Text(), nullable=False),
        sa.Column("target_config_snapshot", sa.Text(), nullable=False),
        sa.Column("target_image_digest", sa.Text(), nullable=False),
        sa.Column("waf_image_digest", sa.Text(), nullable=True),
        sa.Column("scenario_corpus_hash", sa.Text(), nullable=False),
        sa.Column("created_at", sa.Text(), nullable=False),
        sa.CheckConstraint("role IN ('factory', 'instructor', 'user')", name="ck_lab_checkpoints_role"),
        sa.CheckConstraint("target_mode IN ('observe', 'simulate', 'secure')", name="ck_lab_checkpoints_target_mode"),
        sa.ForeignKeyConstraint(
            ["configuration_snapshot_id"],
            ["configuration_snapshots.id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_table(
        "env_status",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("env_status")
    op.drop_table("lab_checkpoints")
