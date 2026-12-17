"""Add local observability storage for LOT-06."""

import sqlalchemy as sa
from alembic import op

revision = "0a1b2c3d4e5f"
down_revision = "f8b9c0d1e2f3"
branch_labels = None
depends_on = None

_EVENT_TEXT = (
    "schema_version", "adapter_id", "engine_version", "detection_status",
    "action", "provenance", "correlation_quality", "waf_mode", "masked_at",
)


def upgrade():
    for name in _EVENT_TEXT:
        op.add_column("normalized_events", sa.Column(name, sa.Text()))
    op.add_column("normalized_events", sa.Column("impact_simulated", sa.Boolean()))
    with op.batch_alter_table("metric_results") as batch:
        batch.alter_column("metric_value", existing_type=sa.Float(), nullable=True)
        for name, kind in (("na_reason", sa.Text), ("numerator", sa.Integer),
                           ("denominator", sa.Integer), ("metric_category", sa.Text)):
            batch.add_column(sa.Column(name, kind()))
        batch.create_check_constraint(
            "ck_metric_results_value_or_reason", "metric_value IS NOT NULL OR na_reason IS NOT NULL",
        )
    op.create_table(
        "collector_cursors",
        sa.Column("id", sa.Text(36), primary_key=True),
        sa.Column("run_id", sa.Text(36), sa.ForeignKey("runs.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("adapter_instance_id", sa.Text(), nullable=False),
        sa.Column("source_name", sa.Text(), nullable=False),
        sa.Column("cursor_value", sa.Text(), nullable=False),
        sa.Column("dropped_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("drop_reason", sa.Text()),
        sa.Column("updated_at", sa.Text(), nullable=False),
        sa.Column("finalized", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.UniqueConstraint("run_id", "adapter_instance_id", "source_name", name="uq_collector_cursor_source"),
    )


def downgrade():
    if op.get_bind().execute(sa.text(
        "SELECT 1 FROM metric_results WHERE metric_value IS NULL LIMIT 1"
    )).scalar() is not None:
        raise RuntimeError("LOT-05 cannot represent metrics with a null value")
    op.drop_table("collector_cursors")
    with op.batch_alter_table("metric_results") as batch:
        batch.drop_constraint("ck_metric_results_value_or_reason", type_="check")
        for name in ("na_reason", "numerator", "denominator", "metric_category"):
            batch.drop_column(name)
        batch.alter_column("metric_value", existing_type=sa.Float(), nullable=False)
    with op.batch_alter_table("normalized_events") as batch:
        for name in (*_EVENT_TEXT, "impact_simulated"):
            batch.drop_column(name)
