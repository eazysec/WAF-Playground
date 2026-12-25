"""Ajoute target_mode aux tables runs et run_snapshots (lot-09)

Revision ID: a1b2c3d4e5f6
Revises: 7182930415b6
Create Date: 2026-12-25 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, None] = "7182930415b6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("runs") as batch_op:
        batch_op.add_column(sa.Column("target_mode", sa.Text(), nullable=True))

    with op.batch_alter_table("run_snapshots") as batch_op:
        batch_op.add_column(sa.Column("target_mode", sa.Text(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("run_snapshots") as batch_op:
        batch_op.drop_column("target_mode")

    with op.batch_alter_table("runs") as batch_op:
        batch_op.drop_column("target_mode")
