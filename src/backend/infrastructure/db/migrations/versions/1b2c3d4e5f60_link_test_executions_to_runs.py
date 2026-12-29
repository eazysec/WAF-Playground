"""Allow an explicit link between a test execution and a run."""
import sqlalchemy as sa
from alembic import op

revision = "1b2c3d4e5f60"
down_revision = "0a1b2c3d4e5f"
branch_labels = None
depends_on = None


def upgrade():
    # SQLite accepts a nullable inline reference without rebuilding the parent table.
    op.execute("ALTER TABLE test_executions ADD COLUMN run_id TEXT REFERENCES runs(id) ON DELETE RESTRICT")
    op.create_index("ix_test_executions_run_id", "test_executions", ["run_id"])


def downgrade():
    # Later migrations can reflect the inline reference as a table-level foreign key.
    # Remove that constraint explicitly before removing the column.
    names = {"fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s"}
    with op.batch_alter_table("test_executions", recreate="always", naming_convention=names) as batch:
        batch.drop_index("ix_test_executions_run_id")
        batch.drop_constraint("fk_test_executions_run_id_runs", type_="foreignkey")
        batch.drop_column("run_id")
