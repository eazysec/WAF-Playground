"""Store the collection freeze applied to an abandoned run."""

from alembic import op
import sqlalchemy as sa

revision = "3d4e5f607182"
down_revision = "2c3d4e5f6071"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("runs", sa.Column("collector_frozen", sa.Boolean(), nullable=False,
                                    server_default=sa.text("0")))


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT 1 FROM runs WHERE collector_frozen = 1 LIMIT 1")):
        raise RuntimeError("The previous schema cannot retain the collection freeze")
    op.drop_column("runs", "collector_frozen")
