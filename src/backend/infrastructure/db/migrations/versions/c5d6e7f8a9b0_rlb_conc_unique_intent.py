"""F-RLB-CONC : index unique partiel sur waf_tuning_operations(status='INTENT').

Empêche 2 opérations INTENT concurrentes au niveau base de données.
SQLite partial unique index : ne viole pas la contrainte pour 0 ou 1 ligne INTENT.

Stratégie sur base existante :
  - 0 INTENT  : crée l'index directement.
  - 1 INTENT  : crée l'index + avertissement (F68 réconciliera au prochain démarrage).
  - 2+ INTENTs : bloque avec diagnostic ; indique de démarrer l'application pour
                 déclencher la réconciliation automatique F68, puis rejouer la migration.

Revision ID: c5d6e7f8a9b0
Revises: b3c4d5e6f7a8
Create Date: 2027-01-02 00:00:00.000000
"""
from typing import Sequence, Union
import logging

from alembic import op
import sqlalchemy as sa

_log = logging.getLogger(__name__)

revision: str = "c5d6e7f8a9b0"
down_revision: Union[str, None] = "b3c4d5e6f7a8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()

    result = bind.execute(
        sa.text(
            "SELECT id, created_at, adapter_type "
            "FROM waf_tuning_operations WHERE status = 'INTENT'"
        )
    ).fetchall()

    count = len(result)

    if count > 1:
        rows_info = "; ".join(
            f"id={r[0]} created_at={r[1]} adapter_type={r[2]}" for r in result
        )
        raise RuntimeError(
            f"Migration c5d6e7f8a9b0 bloquée : {count} opérations INTENT trouvées "
            f"dans waf_tuning_operations, ce qui indique une incohérence préexistante.\n"
            f"Opérations concernées : {rows_info}\n"
            f"Action requise : inspecter manuellement "
            f"'SELECT * FROM waf_tuning_operations WHERE status = ''INTENT''' "
            f"puis démarrer l'application pour déclencher la réconciliation automatique "
            f"(reconcile_pending_intents, F68), et rejouer cette migration."
        )

    if count == 1:
        r = result[0]
        _log.warning(
            "Migration c5d6e7f8a9b0 : 1 opération INTENT trouvée "
            "(id=%s created_at=%s adapter_type=%s). "
            "L'index sera créé. reconcile_pending_intents() la réconciliera au prochain démarrage.",
            r[0], r[1], r[2],
        )

    # SQLite partial unique index via DDL raw (Alembic ne supporte pas WHERE nativement)
    bind.execute(
        sa.text(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_one_intent "
            "ON waf_tuning_operations(status) WHERE status = 'INTENT'"
        )
    )


def downgrade() -> None:
    bind = op.get_bind()
    bind.execute(sa.text("DROP INDEX IF EXISTS uq_one_intent"))
