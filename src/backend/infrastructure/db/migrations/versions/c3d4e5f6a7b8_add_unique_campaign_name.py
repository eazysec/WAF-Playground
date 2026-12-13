"""add unique constraint on campaigns.name

Règle métier : deux campagnes ne peuvent pas porter le même nom.
La contrainte est ajoutée via table rebuild (batch_alter_table) pour compatibilité SQLite.
En cas de doublons préexistants, la migration échoue avec un message explicite :
l'opérateur doit les résoudre manuellement avant de relancer.

Revision ID: c3d4e5f6a7b8
Revises: af98c12c9c64
Create Date: 2026-12-12 20:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
from sqlalchemy import text


revision: str = "c3d4e5f6a7b8"
down_revision: Union[str, None] = "af98c12c9c64"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()
    duplicates = conn.execute(
        text(
            "SELECT name, COUNT(*) AS cnt FROM campaigns "
            "GROUP BY name HAVING cnt > 1"
        )
    ).fetchall()
    if duplicates:
        names = ", ".join(repr(row[0]) for row in duplicates)
        raise RuntimeError(
            f"Migration bloquée : doublons détectés sur campaigns.name ({names}). "
            "Résoudre manuellement avant de relancer."
        )

    with op.batch_alter_table("campaigns", schema=None) as batch_op:
        batch_op.create_unique_constraint("uq_campaigns_name", ["name"])


def downgrade() -> None:
    with op.batch_alter_table("campaigns", schema=None) as batch_op:
        batch_op.drop_constraint("uq_campaigns_name", type_="unique")
