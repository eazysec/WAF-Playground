"""Shared validation and storage of minimal HTTP observation metadata."""

from datetime import timezone

from pydantic import AwareDatetime, BaseModel, Field
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from backend.infrastructure.db.models import Observation


class TargetObservation(BaseModel):
    observation_id: str = Field(min_length=1, max_length=128, pattern=r"^[a-zA-Z0-9_-]+$")
    correlation_id: str = Field(min_length=1, max_length=128)
    created_at: AwareDatetime
    status: int = Field(ge=100, le=599)

    @classmethod
    def from_collector(cls, envelope: dict):
        native = envelope.get("native_data")
        status = native.get("http_status") if isinstance(native, dict) else None
        return cls(
            observation_id=envelope.get("observation_id"),
            correlation_id=envelope.get("correlation_id"),
            created_at=envelope.get("timestamp"),
            status=status if type(status) is int else None,
        )


class ObservationConflict(ValueError):
    """An observation identifier already refers to different telemetry."""


def save_target_observation(db: Session, execution_id: str, payload: TargetObservation) -> bool:
    values = {
        "id": payload.observation_id,
        "test_execution_id": execution_id,
        "observer_type": "target_asgi",
        "http_status": payload.status,
        "observed_at": payload.created_at.astimezone(timezone.utc).isoformat(),
    }
    result = db.execute(insert(Observation).values(**values).on_conflict_do_nothing(
        index_elements=[Observation.id],
    ))
    if result.rowcount:
        return True
    stored = db.get(Observation, payload.observation_id)
    if any(getattr(stored, name) != value for name, value in values.items()):
        raise ObservationConflict
    return False
