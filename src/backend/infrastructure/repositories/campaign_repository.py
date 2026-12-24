from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from sqlalchemy import func
from backend.infrastructure.db.models import Campaign as CampaignModel
from core.domain.entities import Campaign
from core.domain.exceptions import NotFoundError, ConflictError
from typing import Optional


class CampaignRepository:
    def __init__(self, db: Session):
        self.db = db

    def create(self, name: str, description: Optional[str] = None) -> Campaign:
        obj = CampaignModel(name=name, description=description)
        self.db.add(obj)
        try:
            self.db.flush()
            self.db.refresh(obj)
        except IntegrityError:
            self.db.rollback()
            raise ConflictError("Campaign", "name", name)
        return Campaign(
            id=obj.id,
            name=obj.name,
            description=obj.description,
            status=obj.status,
            created_at=obj.created_at,
            updated_at=obj.updated_at,
        )

    def get(self, id: str) -> Campaign:
        obj = self.db.get(CampaignModel, id)
        if obj is None:
            raise NotFoundError("Campaign", id)
        return Campaign(
            id=obj.id,
            name=obj.name,
            description=obj.description,
            status=obj.status,
            created_at=obj.created_at,
            updated_at=obj.updated_at,
        )

    def list(self, limit: int = 20, offset: int = 0) -> tuple[list[Campaign], int]:
        total = self.db.query(func.count(CampaignModel.id)).scalar()
        rows = (
            self.db.query(CampaignModel)
            .order_by(CampaignModel.created_at.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )
        items = [
            Campaign(
                id=r.id,
                name=r.name,
                description=r.description,
                status=r.status,
                created_at=r.created_at,
                updated_at=r.updated_at,
            )
            for r in rows
        ]
        return items, total

    def update_status(self, id: str, status: str) -> Campaign:
        obj = self.db.get(CampaignModel, id)
        if obj is None:
            raise NotFoundError("Campaign", id)
        obj.status = status
        self.db.flush()
        self.db.refresh(obj)
        return Campaign(
            id=obj.id,
            name=obj.name,
            description=obj.description,
            status=obj.status,
            created_at=obj.created_at,
            updated_at=obj.updated_at,
        )
