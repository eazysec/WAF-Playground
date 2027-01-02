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

    def create(self, name: str, description: Optional[str] = None, type: str = "technical", corpus_scenario_ids: Optional[str] = None, corpus_snapshot_json: Optional[str] = None) -> Campaign:
        obj = CampaignModel(name=name, description=description, type=type, corpus_scenario_ids=corpus_scenario_ids, corpus_snapshot_json=corpus_snapshot_json)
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
            type=obj.type,
            corpus_scenario_ids=obj.corpus_scenario_ids,
            corpus_snapshot_json=obj.corpus_snapshot_json,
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
            type=obj.type,
            corpus_scenario_ids=obj.corpus_scenario_ids,
            corpus_snapshot_json=obj.corpus_snapshot_json,
            created_at=obj.created_at,
            updated_at=obj.updated_at,
        )

    def list(self, limit: int = 20, offset: int = 0, status: Optional[str] = None) -> tuple[list[Campaign], int]:
        base_filter = CampaignModel.type != "playground"
        status_filter = CampaignModel.status == status if status else None
        filters = [base_filter] + ([status_filter] if status_filter is not None else [])
        total = (
            self.db.query(func.count(CampaignModel.id))
            .filter(*filters)
            .scalar()
        )
        rows = (
            self.db.query(CampaignModel)
            .filter(*filters)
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
                type=r.type,
                corpus_scenario_ids=r.corpus_scenario_ids,
                corpus_snapshot_json=r.corpus_snapshot_json,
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
            type=obj.type,
            corpus_scenario_ids=obj.corpus_scenario_ids,
            corpus_snapshot_json=obj.corpus_snapshot_json,
            created_at=obj.created_at,
            updated_at=obj.updated_at,
        )

    def get_by_name(self, name: str) -> Optional[Campaign]:
        obj = self.db.query(CampaignModel).filter(CampaignModel.name == name).first()
        if obj is None:
            return None
        return Campaign(id=obj.id, name=obj.name, description=obj.description,
                        status=obj.status, type=obj.type, corpus_scenario_ids=obj.corpus_scenario_ids,
                        corpus_snapshot_json=obj.corpus_snapshot_json,
                        created_at=obj.created_at, updated_at=obj.updated_at)

    def get_or_create_playground(self) -> Campaign:
        """Retourne la campagne __playground__ (singleton, type='playground')."""
        existing = self.get_by_name("__playground__")
        if existing is not None:
            return existing
        obj = CampaignModel(name="__playground__", description=None,
                            status="RUNNING", type="playground")
        self.db.add(obj)
        try:
            self.db.flush()
            self.db.refresh(obj)
        except IntegrityError:
            self.db.rollback()
            obj = self.db.query(CampaignModel).filter(CampaignModel.name == "__playground__").first()
        return Campaign(id=obj.id, name=obj.name, description=obj.description,
                        status=obj.status, type=obj.type, corpus_scenario_ids=obj.corpus_scenario_ids,
                        corpus_snapshot_json=obj.corpus_snapshot_json,
                        created_at=obj.created_at, updated_at=obj.updated_at)
