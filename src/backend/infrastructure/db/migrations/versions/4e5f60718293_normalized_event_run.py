"""Persist verified event runs and explicit producer completion."""

import sqlalchemy as sa
from alembic import op

revision = "4e5f60718293"
down_revision = "3d4e5f607182"
branch_labels = None
depends_on = None

_PARENT_INDEX = "uq_test_executions_id_run_id"
_EXECUTION_RUN_FK = "fk_normalized_events_execution_run"


def upgrade():
    op.add_column("collector_cursors", sa.Column("source_done", sa.Boolean(), nullable=False,
                                                 server_default=sa.text("0")))
    op.create_index(_PARENT_INDEX, "test_executions", ["id", "run_id"], unique=True)
    with op.batch_alter_table("normalized_events") as batch:
        batch.add_column(sa.Column("run_id", sa.Text(36), nullable=True))
        batch.create_foreign_key(_EXECUTION_RUN_FK, "test_executions",
                                 ["test_execution_id", "run_id"], ["id", "run_id"],
                                 ondelete="RESTRICT")
    op.execute(sa.text("""
        UPDATE normalized_events
        SET run_id = (
            SELECT run_id FROM test_executions
            WHERE test_executions.id = normalized_events.test_execution_id
        )
    """))


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT 1 FROM collector_cursors WHERE source_done = 1 LIMIT 1")):
        raise RuntimeError("The previous schema cannot retain producer completion evidence")
    with op.batch_alter_table("normalized_events") as batch:
        batch.drop_constraint(_EXECUTION_RUN_FK, type_="foreignkey")
        batch.drop_column("run_id")
    op.drop_index(_PARENT_INDEX, table_name="test_executions")
    op.drop_column("collector_cursors", "source_done")
