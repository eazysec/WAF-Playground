"""Allow a test execution to belong directly to a LOT-05 run."""

from alembic import op
import sqlalchemy as sa

revision = "2c3d4e5f6071"
down_revision = "1b2c3d4e5f60"
branch_labels = None
depends_on = None

_CHECK = "ck_test_executions_parent"
_RESULT_FK = "fk_test_executions_scenario_result"
_RESULT_UNIQUE = "uq_test_executions_scenario_result"
_RESULT_CHECK = "ck_test_executions_result_run"


def upgrade():
    with op.batch_alter_table("test_executions", recreate="always") as batch:
        batch.alter_column("campaign_run_id", existing_type=sa.Text(36), nullable=True)
        batch.create_check_constraint(_CHECK, "campaign_run_id IS NOT NULL OR run_id IS NOT NULL")
        batch.add_column(sa.Column("scenario_result_id", sa.Text(36), nullable=True))
        batch.create_foreign_key(_RESULT_FK, "scenario_results", ["scenario_result_id"], ["id"],
                                 ondelete="RESTRICT")
        batch.create_unique_constraint(_RESULT_UNIQUE, ["scenario_result_id"])
        batch.create_check_constraint(_RESULT_CHECK, "scenario_result_id IS NULL OR run_id IS NOT NULL")


def downgrade():
    db = op.get_bind()
    if db.scalar(sa.text("SELECT 1 FROM test_executions WHERE campaign_run_id IS NULL OR scenario_result_id IS NOT NULL LIMIT 1")):
        raise RuntimeError("The previous schema cannot retain run-backed test executions")
    with op.batch_alter_table("test_executions", recreate="always") as batch:
        batch.drop_constraint(_RESULT_CHECK, type_="check")
        batch.drop_constraint(_RESULT_UNIQUE, type_="unique")
        batch.drop_constraint(_RESULT_FK, type_="foreignkey")
        batch.drop_column("scenario_result_id")
        batch.drop_constraint(_CHECK, type_="check")
        batch.alter_column("campaign_run_id", existing_type=sa.Text(36), nullable=False)
