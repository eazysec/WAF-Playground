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


def test_reconcile_requires_terminal_run_and_confirmed_cursor():
    from backend.infrastructure.db.models import Run
    from backend.infrastructure.repositories.collector_repository import reconcile_batch

    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    key = dict(run_id="run", adapter_instance_id="adapter", source_name="fixture",
               cursor_value="end", events=[])
    with Session(engine) as session, session.begin():
        session.add(Run(id="run", campaign_id="fixture", adapter_type="fixture", status="RUNNING"))
    with Session(engine) as session, session.begin():
        with pytest.raises(ValueError, match="terminal"):
            reconcile_batch(session, expected_cursor="end", source_complete=True, **key)
        session.get(Run, "run").status = "COMPLETED"
    with Session(engine) as session, session.begin():
        assert not reconcile_batch(session, expected_cursor="other", source_complete=True, **key).finalized
    with Session(engine) as session, session.begin():
        assert reconcile_batch(session, expected_cursor="end", source_complete=True, **key).finalized
    engine.dispose()


def test_reconcile_rejects_linked_event_without_masking():
    from backend.infrastructure.db.models import Run, TestExecution as Execution
    from backend.infrastructure.repositories.collector_repository import reconcile_batch

    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as session, session.begin():
        session.add(Run(id="run", campaign_id="fixture", adapter_type="fixture", status="COMPLETED"))
        session.add(Execution(id="execution", run_id="run", campaign_run_id="fixture",
                              correlation_id="correlation", sequence_number=1, started_at="fixture"))
    with Session(engine) as session, session.begin():
        event = NormalizedEvent(test_execution_id="execution", event_type="technical",
                                verdict="unknown", normalized_at="fixture", masked_at=None)
        with pytest.raises(ValueError, match="masked"):
            reconcile_batch(session, run_id="run", adapter_instance_id="adapter",
                            source_name="fixture", cursor_value="end", expected_cursor="end",
                            events=[event], source_complete=True)
        assert not session.scalars(select(CollectorCursor)).all()
        assert not session.scalars(select(NormalizedEvent)).all()
    engine.dispose()
