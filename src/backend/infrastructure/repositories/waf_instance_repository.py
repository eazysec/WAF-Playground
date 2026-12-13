from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from backend.infrastructure.db.models import WafInstance as WafInstanceModel
from core.domain.entities import WafInstance
from core.domain.exceptions import NotFoundError, ConflictError
from typing import Optional


class WafInstanceRepository:
    def __init__(self, db: Session):
        self.db = db

    def create(self, adapter_id: str, name: str) -> WafInstance:
        obj = WafInstanceModel(adapter_id=adapter_id, name=name)
        self.db.add(obj)
        try:
            self.db.commit()
            self.db.refresh(obj)
        except IntegrityError:
            self.db.rollback()
            raise ConflictError("WafInstance", "name", name)
        return WafInstance(
            id=obj.id,
            adapter_id=obj.adapter_id,
            name=obj.name,
            container_name=obj.container_name,
            internal_endpoint=obj.internal_endpoint,
            status=obj.status,
            created_at=obj.created_at,
            updated_at=obj.updated_at,
        )

    def get(self, id: str) -> WafInstance:
        obj = self.db.get(WafInstanceModel, id)
        if obj is None:
            raise NotFoundError("WafInstance", id)
        return WafInstance(
            id=obj.id,
            adapter_id=obj.adapter_id,
            name=obj.name,
            container_name=obj.container_name,
            internal_endpoint=obj.internal_endpoint,
            status=obj.status,
            created_at=obj.created_at,
            updated_at=obj.updated_at,
        )
