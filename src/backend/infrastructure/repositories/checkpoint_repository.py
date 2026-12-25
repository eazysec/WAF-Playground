"""Repository LabCheckpoint."""
from __future__ import annotations

import json
from typing import Optional
from sqlalchemy.orm import Session
from backend.infrastructure.db.models import LabCheckpoint, Run as RunModel


class CheckpointRepository:
    def __init__(self, db: Session):
        self.db = db

    def create(
        self,
        name: str,
        role: str,
        target_mode: str,
        target_config_snapshot: str,
        target_image_digest: str,
        scenario_corpus_hash: str,
        description: Optional[str] = None,
        configuration_snapshot_id: Optional[str] = None,
        waf_image_digest: Optional[str] = None,
    ) -> LabCheckpoint:
        protected = role in ("factory", "instructor")
        obj = LabCheckpoint(
            name=name,
            description=description,
            role=role,
            protected=protected,
            configuration_snapshot_id=configuration_snapshot_id,
            target_mode=target_mode,
            target_config_snapshot=target_config_snapshot,
            target_image_digest=target_image_digest,
            waf_image_digest=waf_image_digest,
            scenario_corpus_hash=scenario_corpus_hash,
        )
        self.db.add(obj)
        self.db.flush()
        self.db.refresh(obj)
        return obj

    def get(self, checkpoint_id: str) -> Optional[LabCheckpoint]:
        return self.db.get(LabCheckpoint, checkpoint_id)

    def get_by_name(self, name: str) -> Optional[LabCheckpoint]:
        return (
            self.db.query(LabCheckpoint)
            .filter(LabCheckpoint.name == name)
            .first()
        )

    def list(self, role: Optional[str] = None) -> list[LabCheckpoint]:
        q = self.db.query(LabCheckpoint)
        if role is not None:
            q = q.filter(LabCheckpoint.role == role)
        return q.order_by(LabCheckpoint.created_at).all()

    def delete(self, checkpoint_id: str) -> bool:
        obj = self.db.get(LabCheckpoint, checkpoint_id)
        if obj is None:
            return False
        self.db.delete(obj)
        self.db.flush()
        return True

    def has_running_runs(self) -> bool:
        count = (
            self.db.query(RunModel)
            .filter(RunModel.status == "RUNNING")
            .count()
        )
        return count > 0

    # ── Stubs de compatibilité (image Docker legacy) ──────────────────────────
    # lab_reset_service.py embarqué dans l'image appelait set_env_status/get_env_status_row.
    # Ces méthodes sont supprimées de la logique mais conservées comme no-ops pour
    # éviter AttributeError jusqu'au prochain rebuild de l'image backend.

    def set_env_status(self, status: str) -> None:
        pass

    def get_env_status(self) -> str:
        return "healthy"

    def get_env_status_row(self):
        return None

    def get_active_run_count(self) -> int:
        """Nombre de runs RUNNING ou ADAPTER_READY (en cours d'exécution ou réservés)."""
        return (
            self.db.query(RunModel)
            .filter(RunModel.status.in_(["RUNNING", "ADAPTER_READY"]))
            .count()
        )
