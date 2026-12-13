from typing import Optional
from sqlalchemy.orm import Session
from backend.infrastructure.db.models import Experiment as ExperimentModel, Run as RunModel
from core.domain.entities import Experiment, Run
from core.domain.exceptions import NotFoundError

_TERMINAL_STATUSES = {"COMPLETED", "CANCELLED", "FAILED", "INTERRUPTED"}


def _experiment_from_model(obj: ExperimentModel) -> Experiment:
    return Experiment(
        id=obj.id,
        name=obj.name,
        description=obj.description,
        status=obj.status,
        created_at=obj.created_at,
        updated_at=obj.updated_at,
    )


class ExperimentRepository:
    def __init__(self, db: Session):
        self.db = db

    def create(self, name: str, description: Optional[str] = None) -> Experiment:
        obj = ExperimentModel(name=name, description=description)
        self.db.add(obj)
        self.db.flush()
        self.db.refresh(obj)
        return _experiment_from_model(obj)

    def get(self, id: str) -> Experiment:
        obj = self.db.get(ExperimentModel, id)
        if obj is None:
            raise NotFoundError("Experiment", id)
        return _experiment_from_model(obj)

    def update_status(self, id: str, status: str) -> Experiment:
        obj = self.db.get(ExperimentModel, id)
        if obj is None:
            raise NotFoundError("Experiment", id)
        if obj.status in _TERMINAL_STATUSES:
            return _experiment_from_model(obj)
        obj.status = status
        self.db.flush()
        self.db.refresh(obj)
        return _experiment_from_model(obj)

    def list_runs(self, experiment_id: str) -> list[Run]:
        from backend.infrastructure.repositories.run_repository import _run_from_model
        rows = (
            self.db.query(RunModel)
            .filter(RunModel.experiment_id == experiment_id)
            .order_by(RunModel.experiment_order)
            .all()
        )
        return [_run_from_model(r) for r in rows]
