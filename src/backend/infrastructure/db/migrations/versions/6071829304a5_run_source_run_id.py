"""LOT-08 : colonnes source_run_id et corpus_hash sur la table runs (T-08-D)."""
import sqlalchemy as sa
from alembic import op

revision = "6071829304a5"
down_revision = "5f6071829304"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("runs") as batch_op:
        batch_op.add_column(sa.Column("source_run_id", sa.Text(36), nullable=True))
        batch_op.add_column(sa.Column("corpus_hash", sa.Text(), nullable=True))


def downgrade():
    with op.batch_alter_table("runs") as batch_op:
        batch_op.drop_column("corpus_hash")
        batch_op.drop_column("source_run_id")
