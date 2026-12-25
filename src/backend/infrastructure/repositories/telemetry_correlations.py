"""Register trusted correlation identifiers for passive telemetry import."""

from datetime import datetime, timezone
import json
from uuid import NAMESPACE_URL, uuid5

from pydantic import AwareDatetime, BaseModel, Field
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from backend.infrastructure.db.models import CollectorCursor, Run, ScenarioResult, TestExecution


def normalized_waf_event_id(run_id: str, adapter_id: str, source: str, event_id: str) -> str:
    return str(uuid5(NAMESPACE_URL, json.dumps([run_id, adapter_id, source, event_id])))


class RecordedExecution(BaseModel):
    model_config = {"extra": "forbid"}

    correlation_id: str = Field(min_length=1, max_length=128, pattern=r"^[a-zA-Z0-9_-]+$")
    scenario_result_id: str | None = Field(default=None, min_length=1, max_length=128)
    sequence_number: int = Field(strict=True, ge=0)
    started_at: AwareDatetime


def register_recorded_executions(session_factory, *, run_id, executions):
    """Import known identifiers atomically without creating runs or issuing requests."""
    try:
        return _register(session_factory, run_id, executions)
    except IntegrityError:
        raise ValueError("Un identifiant de corrélation ou de résultat est déjà utilisé") from None


def _register(session_factory, run_id, executions):
    with session_factory() as session, session.begin():
        session.execute(text("BEGIN IMMEDIATE"))
        if session.get(Run, run_id) is None:
            raise ValueError("Run introuvable")

        import_started = session.scalar(select(CollectorCursor.id).filter_by(
            run_id=run_id, source_name="shared-audit",
        ).limit(1)) is not None
        created = 0
        seen = {}
        for record in executions:
            previous = seen.get(record.correlation_id)
            if previous is not None:
                if previous != record:
                    raise ValueError("Corrélation répétée avec des métadonnées différentes")
                continue
            seen[record.correlation_id] = record
            start = record.started_at.astimezone(timezone.utc).isoformat()
            execution = session.scalar(select(TestExecution).filter_by(
                correlation_id=record.correlation_id,
            ))
            if record.scenario_result_id is not None:
                result = session.get(ScenarioResult, record.scenario_result_id)
                if (result is None or result.run_id != run_id
                        or result.sequence_number not in (None, record.sequence_number)):
                    raise ValueError("Le résultat doit correspondre au run et à la séquence")
            if execution is None:
                if import_started:
                    raise ValueError("L’inventaire est figé après le début de l’import partagé")
                session.add(TestExecution(run_id=run_id, correlation_id=record.correlation_id,
                                          sequence_number=record.sequence_number, started_at=start,
                                          scenario_result_id=record.scenario_result_id,
                                          status="completed"))
                created += 1
            elif (execution.run_id != run_id or execution.sequence_number != record.sequence_number
                  or not _same_start(execution.started_at, record.started_at)
                  or execution.scenario_result_id != record.scenario_result_id):
                raise ValueError("Corrélation déjà attribuée à une autre exécution")
    return created


def _same_start(stored: str, expected: datetime) -> bool:
    try:
        timestamp = datetime.fromisoformat(stored)
    except (TypeError, ValueError):
        return False
    return timestamp.utcoffset() is not None and timestamp == expected
