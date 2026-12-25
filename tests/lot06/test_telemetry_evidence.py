import json

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.infrastructure.db.models import Base, CollectorCursor, Run, ScenarioResult
from backend.infrastructure.repositories.collector_poll import poll_collector
from backend.infrastructure.repositories.telemetry_correlations import (
    RecordedExecution, register_recorded_executions,
)
from waf_sdk.adapters.modsecurity import ModSecurityAdapter


@pytest.fixture
def evidence(tmp_path):
    database = tmp_path / "telemetry.db"
    engine = create_engine(f"sqlite:///{database}")
    Base.metadata.create_all(engine)
    sessions = sessionmaker(engine)
    with sessions.begin() as session:
        session.add(Run(id="measured", campaign_id="fixture", adapter_type="modsecurity", status="COMPLETED"))
        session.add(ScenarioResult(id="result", run_id="measured", scenario_id="fixture", execution_id="attempt"))
    register_recorded_executions(sessions, run_id="measured", executions=[
        RecordedExecution(correlation_id="request-1", scenario_result_id="result", sequence_number=0,
                          started_at="2026-12-18T00:00:00Z"),
    ])
    volume = tmp_path / "observations"
    volume.mkdir()
    (volume / "20261218T000001_fixture.json").write_text(json.dumps({
        "source": "waf", "event_type": "observed", "event_id": "waf-1",
        "correlation_id": "request-1", "native_data": {"discarded": "private fixture"},
    }))
    adapter = ModSecurityAdapter("", "", collector_directory=volume)
    end = next(adapter.events(None))["cursor"]
    assert poll_collector(sessions, run_id="measured", adapter=adapter, source_name="audit",
                          sealed_cursor=end, source_done=True) == 1
    yield database, sessions
    engine.dispose()


def _receipt(mode="detection", event="waf-1", correlation="request-1"):
    return ("2026-12-18T00:00:01 [collecteur] INFO Observation WAF admise "
            f"waf_mode={mode} event_id={event} correlation_id={correlation}\n")


def test_evidence_command_matches_persisted_event_receipt_and_dedicated_seal(evidence, tmp_path, capsys):
    from backend.observability_evidence import main

    database, _ = evidence
    log = tmp_path / "collector.log"
    log.write_text("unrelated fixture content\n" + _receipt(event="different-event") + _receipt())
    before = database.read_bytes()
    assert main(["measured", "--database", str(database), "--collector-log", str(log)]) == 0
    output = capsys.readouterr().out
    result = json.loads(output)
    assert result["direct_events"] == 1
    assert result["waf_mode"] == "detection"
    assert result["source_done"] is True
    assert "private fixture" not in output and "unrelated fixture content" not in output
    assert database.read_bytes() == before


@pytest.mark.parametrize(("log_content", "mode"), [
    (_receipt(event="other-event") + _receipt(correlation="other-execution"), "unknown"),
    (_receipt() + _receipt("prevention"), "conflicting"),
])
def test_evidence_requires_a_consistent_mode_and_a_confirmed_terminal_source(
        evidence, tmp_path, capsys, log_content, mode):
    from backend.observability_evidence import main

    database, sessions = evidence
    with sessions.begin() as session:
        session.query(CollectorCursor).one().source_done = False
    log = tmp_path / "collector.log"
    log.write_text(log_content)
    assert main(["measured", "--database", str(database), "--collector-log", str(log)]) == 2
    result = json.loads(capsys.readouterr().out)
    assert result["waf_mode"] == mode
    assert result["source_done"] is False
