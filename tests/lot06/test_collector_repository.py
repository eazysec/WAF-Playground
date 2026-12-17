import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.infrastructure.db.models import Base, CollectorCursor, NormalizedEvent
from backend.infrastructure.repositories.collector_repository import save_batch


def test_failed_event_rolls_back_cursor_and_events_together():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    key = dict(run_id="run", adapter_instance_id="adapter", source_name="fixture")
    with Session(engine) as session, session.begin():
        save_batch(session, **key, cursor_value="before", events=[])
    valid = NormalizedEvent(test_execution_id="fixture", event_type="technical",
                            verdict="unknown", normalized_at="fixture")
    invalid = NormalizedEvent(test_execution_id="fixture", normalized_at="fixture")
    with pytest.raises(IntegrityError):
        with Session(engine) as session, session.begin():
            save_batch(session, **key, cursor_value="after", events=[valid, invalid])
    with Session(engine) as session:
        assert session.scalars(select(CollectorCursor)).one().cursor_value == "before"
        assert not session.scalars(select(NormalizedEvent)).all()


@pytest.mark.parametrize(("dropped_count", "drop_reason"), [(1, None), (0, "rotation")])
def test_loss_count_and_reason_must_be_consistent(dropped_count, drop_reason):
    with Session() as session:
        with pytest.raises(ValueError, match="requires a reason"):
            save_batch(session, run_id="run", adapter_instance_id="adapter",
                       source_name="fixture", cursor_value="before", events=[],
                       dropped_count=dropped_count, drop_reason=drop_reason)
        assert not session.new
