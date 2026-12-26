"""LOT-13 : table shot_annotations.

Revision ID: a3b4c5d6e7f8
Revises: f9a0b1c2d3e4
Create Date: 2026-12-26 00:00:00.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "a3b4c5d6e7f8"
down_revision: Union[str, None] = "f9a0b1c2d3e4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "shot_annotations",
        sa.Column("run_id", sa.Text(36), primary_key=True),
        sa.Column("tag", sa.Text(), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("bookmarked", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["run_id"], ["runs.id"], ondelete="CASCADE"),
        sa.CheckConstraint("tag IS NULL OR tag IN ('red','yellow','green')", name="ck_shot_annotations_tag"),
    )


def downgrade() -> None:
    op.drop_table("shot_annotations")
