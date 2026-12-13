"""lot05 runs experiments

Revision ID: d5e6f7a8b9c0
Revises: c3d4e5f6a7b8
Create Date: 2026-12-13 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d5e6f7a8b9c0"
down_revision: Union[str, None] = "c3d4e5f6a7b8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "experiments",
        sa.Column("id", sa.Text(length=36), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("created_at", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    # run_snapshots doit exister avant runs (FK runs.run_snapshot_id → run_snapshots.id)
    # On crée d'abord runs sans la FK run_snapshot_id, puis run_snapshots, puis on ne peut pas
    # ajouter la FK après avec SQLite. Solution : créer run_snapshots avant runs.
    # Mais run_snapshots.run_id → runs.id. Problème circulaire.
    # Solution retenue : créer runs sans FK run_snapshot_id (nullable), puis run_snapshots avec FK.
    # La FK run_snapshot_id sur runs est vérifiée applicativement (pas de FOREIGN KEY déclarée
    # dans la migration pour ce champ uniquement, à cause de la circularité SQLite).
    op.create_table(
        "runs",
        sa.Column("id", sa.Text(length=36), nullable=False),
        sa.Column("campaign_id", sa.Text(length=36), nullable=False),
        sa.Column("execution_path", sa.Text(), nullable=True),
        sa.Column("adapter_type", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("execution_id", sa.Text(), nullable=False),
        sa.Column("heartbeat_at", sa.Text(), nullable=True),
        sa.Column("reserved_at", sa.Text(), nullable=True),
        sa.Column("completed_at", sa.Text(), nullable=True),
        sa.Column("created_at", sa.Text(), nullable=False),
        sa.Column("run_snapshot_id", sa.Text(length=36), nullable=True),
        sa.Column("experiment_id", sa.Text(length=36), nullable=True),
        sa.Column("experiment_order", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["campaign_id"], ["campaigns.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["experiment_id"], ["experiments.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("execution_id"),
    )
    op.create_table(
        "run_snapshots",
        sa.Column("id", sa.Text(length=36), nullable=False),
        sa.Column("run_id", sa.Text(length=36), nullable=False),
        sa.Column("adapter_type", sa.Text(), nullable=False),
        sa.Column("adapter_version", sa.Text(), nullable=True),
        sa.Column("crs_version", sa.Text(), nullable=True),
        sa.Column("waf_image_digest", sa.Text(), nullable=True),
        sa.Column("target_image_digest", sa.Text(), nullable=True),
        sa.Column("scenario_corpus_hash", sa.Text(), nullable=True),
        sa.Column("runtime_profile", sa.Text(), nullable=True),
        sa.Column("config_data", sa.Text(), nullable=True),
        sa.Column("created_at", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["run_id"], ["runs.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("run_id"),
    )
    op.create_table(
        "scenario_results",
        sa.Column("id", sa.Text(length=36), nullable=False),
        sa.Column("run_id", sa.Text(length=36), nullable=False),
        sa.Column("scenario_id", sa.Text(), nullable=False),
        sa.Column("execution_id", sa.Text(), nullable=False),
        sa.Column("scenario_classification", sa.Text(), nullable=True),
        sa.Column("waf_decision_observed", sa.Text(), nullable=True),
        sa.Column("target_behavior_observed", sa.Text(), nullable=True),
        sa.Column("observation_provenance", sa.Text(), nullable=True),
        sa.Column("baseline_comparison", sa.Text(), nullable=True),
        sa.Column("sequence_number", sa.Integer(), nullable=True),
        sa.Column("recorded_at", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["run_id"], ["runs.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("run_id", "execution_id", name="uq_scenario_results_run_execution"),
    )


def downgrade() -> None:
    op.drop_table("scenario_results")
    op.drop_table("run_snapshots")
    op.drop_table("runs")
    op.drop_table("experiments")
