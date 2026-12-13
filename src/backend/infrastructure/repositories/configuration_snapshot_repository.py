from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from backend.infrastructure.db.models import ConfigurationSnapshot as SnapshotModel
from core.domain.entities import ConfigurationSnapshot
from core.domain.exceptions import NotFoundError, ConflictError
from typing import Optional


class ConfigurationSnapshotRepository:
    def __init__(self, db: Session):
        self.db = db

    def create(
        self,
        waf_instance_id: str,
        snapshot_hash: str,
        config_data: str,
        paranoia_level: Optional[int] = None,
        mode: Optional[str] = None,
        exclusions: Optional[str] = None,
        **kwargs,
    ) -> ConfigurationSnapshot:
        obj = SnapshotModel(
            waf_instance_id=waf_instance_id,
            snapshot_hash=snapshot_hash,
            config_data=config_data,
            paranoia_level=paranoia_level,
            mode=mode,
            exclusions=exclusions,
        )
        self.db.add(obj)
        try:
            self.db.commit()
            self.db.refresh(obj)
        except IntegrityError:
            self.db.rollback()
            raise ConflictError("ConfigurationSnapshot", "snapshot_hash", snapshot_hash)
        return ConfigurationSnapshot(
            id=obj.id,
            waf_instance_id=obj.waf_instance_id,
            snapshot_hash=obj.snapshot_hash,
            config_data=obj.config_data,
            paranoia_level=obj.paranoia_level,
            mode=obj.mode,
            exclusions=obj.exclusions,
            created_at=obj.created_at,
        )

    def get(self, id: str) -> ConfigurationSnapshot:
        obj = self.db.get(SnapshotModel, id)
        if obj is None:
            raise NotFoundError("ConfigurationSnapshot", id)
        return ConfigurationSnapshot(
            id=obj.id,
            waf_instance_id=obj.waf_instance_id,
            snapshot_hash=obj.snapshot_hash,
            config_data=obj.config_data,
            paranoia_level=obj.paranoia_level,
            mode=obj.mode,
            exclusions=obj.exclusions,
            created_at=obj.created_at,
        )
