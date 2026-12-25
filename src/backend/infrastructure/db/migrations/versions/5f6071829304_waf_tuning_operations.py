"""LOT-08 : table waf_tuning_operations — saga de modification de configuration WAF."""
import sqlalchemy as sa
from alembic import op

revision = "5f6071829304"
down_revision = "4e5f60718293"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "waf_tuning_operations",
        sa.Column("id", sa.Text(36), primary_key=True),
        sa.Column(
            "status",
            sa.Text(),
            nullable=False,
            # INTENT|APPLIED|FAILED_APPLICATION|COMPENSATED|COMPENSATION_FAILED|REFUSED|ROLLBACK_APPLIED
        ),
        sa.Column("adapter_type", sa.Text(), nullable=False),
        sa.Column("params", sa.Text(), nullable=False),          # JSON: config_params demandés
        sa.Column("snapshot_before", sa.Text(), nullable=True),  # JSON: config_read() avant
        sa.Column("snapshot_after", sa.Text(), nullable=True),   # JSON: config_read() après
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.Text(), nullable=False),
    )
    op.create_index(
        "ix_waf_tuning_operations_status",
        "waf_tuning_operations",
        ["status"],
    )


def downgrade():
    op.drop_index("ix_waf_tuning_operations_status", table_name="waf_tuning_operations")
    op.drop_table("waf_tuning_operations")
