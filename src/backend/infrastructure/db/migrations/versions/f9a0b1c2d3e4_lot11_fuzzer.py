"""LOT-11 : table fuzzer_jobs + Run.fuzzer_job_id.

Revision ID: f9a0b1c2d3e4
Revises: c4d5e6f7a8b9
Create Date: 2026-12-26 00:00:00.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "f9a0b1c2d3e4"
down_revision: Union[str, None] = "c4d5e6f7a8b9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "fuzzer_jobs",
        sa.Column("id", sa.Text(36), primary_key=True),
        sa.Column("strategy", sa.Text(), nullable=False),
        sa.Column("template_method", sa.Text(), nullable=False),
        sa.Column("template_path", sa.Text(), nullable=False),
        sa.Column("template_headers", sa.Text(), nullable=True),
        sa.Column("template_body", sa.Text(), nullable=True),
        sa.Column("positions", sa.Text(), nullable=False),
        sa.Column("payload_lists", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False, server_default="PENDING"),
        sa.Column("created_at", sa.Text(), nullable=False),
    )
    with op.batch_alter_table("runs") as batch_op:
        batch_op.add_column(sa.Column(
            "fuzzer_job_id", sa.Text(36), nullable=True
        ))


def downgrade() -> None:
    with op.batch_alter_table("runs") as batch_op:
        batch_op.drop_column("fuzzer_job_id")
    op.drop_table("fuzzer_jobs")
