"""LOT-10 : Campaign.type et Run.hidden pour le Playground HTTP.

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2026-12-25 00:00:00.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "b2c3d4e5f6a7"
down_revision: Union[str, None] = "a1b2c3d4e5f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    with op.batch_alter_table("campaigns") as batch_op:
        batch_op.add_column(sa.Column(
            "type", sa.Text(), nullable=False, server_default="technical"
        ))
    with op.batch_alter_table("runs") as batch_op:
        batch_op.add_column(sa.Column(
            "hidden", sa.Boolean(), nullable=False, server_default=sa.text("0")
        ))

def downgrade() -> None:
    with op.batch_alter_table("runs") as batch_op:
        batch_op.drop_column("hidden")
    with op.batch_alter_table("campaigns") as batch_op:
        batch_op.drop_column("type")
