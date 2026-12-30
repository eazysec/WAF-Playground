from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from backend.infrastructure.db.models import Adapter as AdapterModel, utcnow
from core.domain.entities import Adapter
from core.domain.exceptions import NotFoundError, ConflictError
from typing import Optional


def _to_entity(obj: AdapterModel) -> Adapter:
    return Adapter(
        id=obj.id,
        name=obj.name,
        adapter_type=obj.adapter_type,
        version=obj.version,
        contract_version=obj.contract_version,
        is_active=obj.is_active,
        switch_requested=obj.switch_requested,
        switch_engaged=obj.switch_engaged,
        switch_requested_at=obj.switch_requested_at,
        switch_failed=obj.switch_failed,
        created_at=obj.created_at,
        updated_at=obj.updated_at,
    )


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
        return _to_entity(obj)

    def get(self, id: str) -> Adapter:
        obj = self.db.get(AdapterModel, id)
        if obj is None:
            raise NotFoundError("Adapter", id)
        return _to_entity(obj)

    def get_by_type(self, adapter_type: str) -> Optional[AdapterModel]:
        return (
            self.db.query(AdapterModel)
            .filter(AdapterModel.adapter_type == adapter_type)
            .first()
        )

    def list(self) -> list[Adapter]:
        rows = self.db.query(AdapterModel).all()
        return [_to_entity(r) for r in rows]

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

    def activate_and_clear_switch(self, adapter_type: str) -> bool:
        """Active le type donné + efface switch_engaged/switch_requested sur tous les adapters.

        Appelé après confirmation CLI (fin de bascule réussie).
        Retourne True si un adaptateur du type a été trouvé.
        """
        rows = self.db.query(AdapterModel).all()
        found = False
        for row in rows:
            new_active = row.adapter_type == adapter_type
            if new_active:
                found = True
            row.is_active = new_active
            row.switch_requested = False
            row.switch_engaged = False
            row.switch_failed = False
            row.switch_requested_at = None
        return found

    # ── Méthodes switch ────────────────────────────────────────────────────────

    def request_switch(self, adapter_type: str) -> Optional[AdapterModel]:
        """Marque l'adaptateur cible switch_requested=True.

        Retourne l'objet modifié ou None si le type est introuvable.
        """
        obj = self.get_by_type(adapter_type)
        if obj is None:
            return None
        obj.switch_requested = True
        obj.switch_requested_at = utcnow()
        return obj

    def engage_switch(self, adapter_type: str) -> Optional[AdapterModel]:
        """REQUESTED → ENGAGING.

        Efface switch_requested, pose switch_engaged=True.
        Retourne l'objet ou None si introuvable ou pas en état REQUESTED.
        """
        obj = self.get_by_type(adapter_type)
        if obj is None or not obj.switch_requested:
            return None
        obj.switch_requested = False
        obj.switch_engaged = True
        return obj

    def fail_switch(self, adapter_type: str) -> bool:
        """Efface ENGAGING, marque switch_failed=True, désactive tous les adapters.

        Représente l'état inconnu : on ne sait plus quel moteur est actif.
        Retourne True si l'adaptateur cible a été trouvé.
        """
        rows = self.db.query(AdapterModel).all()
        found = False
        for row in rows:
            row.is_active = False
            if row.adapter_type == adapter_type:
                found = True
                row.switch_engaged = False
                row.switch_failed = True
        return found

    def cancel_switch(self, adapter_type: str) -> bool:
        """Efface switch_requested (et switch_failed si présent) pour l'adaptateur cible.

        Retourne True si trouvé.
        """
        obj = self.get_by_type(adapter_type)
        if obj is None:
            return False
        obj.switch_requested = False
        obj.switch_engaged = False
        obj.switch_failed = False
        obj.switch_requested_at = None
        return True

    def get_switch_pending(self) -> Optional[AdapterModel]:
        """Retourne l'adaptateur en état REQUESTED, ou None."""
        return (
            self.db.query(AdapterModel)
            .filter(AdapterModel.switch_requested.is_(True))
            .first()
        )

    def any_switch_engaging(self) -> bool:
        """True si un adaptateur est en état ENGAGING."""
        return (
            self.db.query(AdapterModel)
            .filter(AdapterModel.switch_engaged.is_(True))
            .first()
        ) is not None

    def any_switch_failed(self) -> bool:
        """True si un adaptateur est en état FAILED."""
        return (
            self.db.query(AdapterModel)
            .filter(AdapterModel.switch_failed.is_(True))
            .first()
        ) is not None
