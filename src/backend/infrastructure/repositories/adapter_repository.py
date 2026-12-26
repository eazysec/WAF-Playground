from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from backend.infrastructure.db.models import Adapter as AdapterModel
from core.domain.entities import Adapter
from core.domain.exceptions import NotFoundError, ConflictError
from typing import Optional


class AdapterRepository:
    def __init__(self, db: Session):
        self.db = db

    def create(
        self,
        name: str,
        adapter_type: str,
        contract_version: str,
        version: Optional[str] = None,
    ) -> Adapter:
        obj = AdapterModel(
            name=name,
            adapter_type=adapter_type,
            contract_version=contract_version,
            version=version,
        )
        self.db.add(obj)
        try:
            self.db.flush()
            self.db.refresh(obj)
        except IntegrityError:
            self.db.rollback()
            raise ConflictError("Adapter", "name", name)
        return Adapter(
            id=obj.id,
            name=obj.name,
            adapter_type=obj.adapter_type,
            version=obj.version,
            contract_version=obj.contract_version,
            is_active=obj.is_active,
            created_at=obj.created_at,
            updated_at=obj.updated_at,
        )

    def get(self, id: str) -> Adapter:
        obj = self.db.get(AdapterModel, id)
        if obj is None:
            raise NotFoundError("Adapter", id)
        return Adapter(
            id=obj.id,
            name=obj.name,
            adapter_type=obj.adapter_type,
            version=obj.version,
            contract_version=obj.contract_version,
            is_active=obj.is_active,
            created_at=obj.created_at,
            updated_at=obj.updated_at,
        )

    def list(self) -> list[Adapter]:
        rows = self.db.query(AdapterModel).all()
        return [
            Adapter(
                id=r.id,
                name=r.name,
                adapter_type=r.adapter_type,
                version=r.version,
                contract_version=r.contract_version,
                is_active=r.is_active,
                created_at=r.created_at,
                updated_at=r.updated_at,
            )
            for r in rows
        ]

    def activate_by_type(self, adapter_type: str) -> bool:
        """Positionne is_active=True pour le type donné, False pour tous les autres.

        Retourne True si un adaptateur du type a été trouvé et activé, False sinon.
        """
        rows = self.db.query(AdapterModel).all()
        found = False
        for row in rows:
            new_active = row.adapter_type == adapter_type
            if new_active:
                found = True
            if row.is_active != new_active:
                row.is_active = new_active
        return found
