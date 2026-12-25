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
    op.drop_index("ix_test_executions_run_id", table_name="test_executions")
    op.execute("ALTER TABLE test_executions DROP COLUMN run_id")
