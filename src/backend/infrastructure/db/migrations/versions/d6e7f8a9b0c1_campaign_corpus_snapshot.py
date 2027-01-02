"""F104 : Campaign.corpus_snapshot_json — snapshot immuable du corpus à la création.

Fige le corpus runner (liste sérialisée JSON) au moment de la création de la campagne.
Les anciens runs ont corpus_snapshot_json=NULL (fallback sur corpus actif du registre).

Revision ID: d6e7f8a9b0c1
Revises: c5d6e7f8a9b0
Create Date: 2027-01-02 00:00:00.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "d6e7f8a9b0c1"
down_revision: Union[str, None] = "c5d6e7f8a9b0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("campaigns") as batch_op:
        batch_op.add_column(sa.Column(
            "corpus_snapshot_json", sa.Text(), nullable=True
        ))


def downgrade() -> None:
    with op.batch_alter_table("campaigns") as batch_op:
        batch_op.drop_column("corpus_snapshot_json")
