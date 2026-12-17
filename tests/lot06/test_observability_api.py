import pytest

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.api.routers.observability import router
from backend.infrastructure.db.models import Base, CollectorCursor, Run, ScenarioResult
from backend.infrastructure.db.session import get_db


def test_run_restitution_keeps_inferred_blocks_and_incomplete_data_explicit():
    engine = create_engine("sqlite://", poolclass=StaticPool,
                           connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    with Session(engine) as db, db.begin():
        db.add(Run(id="fixture", campaign_id="fixture", adapter_type="fixture"))
        db.add(ScenarioResult(run_id="fixture", scenario_id="case", execution_id="attempt",
                              scenario_classification="malicious", waf_decision_observed="blocked",
                              observation_provenance="runner-inferred",
                              target_behavior_observed='{"private":"not exported"}'))
        db.add(CollectorCursor(run_id="fixture", adapter_instance_id="fixture", source_name="fixture",
                               cursor_value="1", dropped_count=1, drop_reason="rotation"))
    app = FastAPI()
    app.include_router(router, prefix="/api")

    def get_test_db():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = get_test_db
    with TestClient(app) as client:
        response = client.get("/api/runs/fixture/verdicts")
        verdict, = response.json()["items"]
        assert verdict["verdict_det"] is None and verdict["verdict_prev"] is None
        assert "not exported" not in response.text
        assert client.get("/api/runs/fixture/metrics").json()["metrics"]["prevention"]["recall"]["value"] is None
        assert client.get("/api/runs/fixture/completeness").json() == {
            "data_completeness": "partial", "dropped_count": 1, "drop_reasons": ["rotation"],
        }
        assert client.get("/api/runs/absent/metrics").status_code == 404
    engine.dispose()


def test_timeline_only_exposes_explicit_run_links_and_comparison_requires_evidence():
    from backend.infrastructure.db.models import (
        Experiment, NormalizedEvent, Observation, TestExecution as Execution,
    )

    engine = create_engine("sqlite://", poolclass=StaticPool,
                           connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    with Session(engine) as db, db.begin():
        db.add(Experiment(id="exp", name="fixture"))
        for path in ("A", "B", "C"):
            db.add(Run(id=path, campaign_id="fixture", experiment_id="exp",
                       execution_path=path, adapter_type="fixture"))
        for execution, run in (("linked", "A"), ("legacy", None)):
            db.add(Execution(id=execution, run_id=run, campaign_run_id="fixture",
                             correlation_id=execution, sequence_number=1, started_at="fixture"))
            db.add(NormalizedEvent(id=execution, test_execution_id=execution,
                                   event_type="technical", verdict="unknown", normalized_at="fixture"))
            db.add(Observation(id=execution, test_execution_id=execution, observer_type="target_asgi",
                               observed_at="fixture", http_status=200, headers="private header"))
    app = FastAPI()
    app.include_router(router, prefix="/api")

    def get_test_db():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = get_test_db
    with TestClient(app) as client:
        assert [x["id"] for x in client.get("/api/runs/A/events").json()["items"]] == ["linked"]
        assert client.get("/api/runs/B/events/linked").status_code == 404
        assert client.get("/api/runs/A/events/legacy").status_code == 404
        observations = client.get("/api/runs/A/observations").json()["items"]
        assert [x["observationId"] for x in observations] == ["linked"]
        assert "headers" not in observations[0]
        pairs = client.get("/api/experiments/exp/metrics").json()["comparisons"]
        assert [x["paths"] for x in pairs] == [["A", "B"], ["A", "C"], ["B", "C"]]
        assert all(x["comparability"] == "not_comparable" for x in pairs)
        from backend.infrastructure.db.models import RunSnapshot

        with Session(engine) as db, db.begin():
            for run_id, duration in (("A", 30), ("C", 20)):
                snapshot = RunSnapshot(
                    run_id=run_id, adapter_type="fixture", scenario_corpus_hash="same",
                    runtime_profile="minimal",
                    config_data=('{"snapshot":"same","vm_profile":"minimal","tls":"same",'
                                 '"load":"idle","instrumentation":"same","cache":"cold","repetitions":1}'),
                )
                db.add(snapshot)
                db.flush()
                db.get(Run, run_id).run_snapshot_id = snapshot.id
                db.add(ScenarioResult(
                    run_id=run_id, scenario_id="paired", execution_id="attempt",
                    scenario_classification="benign", waf_decision_observed="allowed",
                    observation_provenance="waf-native",
                    target_behavior_observed=f'{{"http_status":200,"latency_ms":{duration}}}',
                ))
        pairs = client.get("/api/experiments/exp/metrics").json()["comparisons"]
        pair = next(pair for pair in pairs if pair["paths"] == ["A", "C"])
        assert pair["comparability"] == "comparable"
        assert pair["relative_overhead"]["value"] == pytest.approx(0.5)
        assert pair["relative_overhead"]["sample_size"] == 1
    engine.dispose()


def test_relative_overhead_excludes_unmatched_and_conflicting_outcomes():
    from dataclasses import replace
    from backend.api.routers.observability import _paired_overhead
    from core.services.metrics_engine import Observation

    baseline = Observation("sample", "benign", "unknown", "allowed", "unknown", "OBSERVED",
                           latency_ms=20, response_status=200)
    measured = replace(baseline, latency_ms=30)
    assert _paired_overhead({"sample": [baseline]}, {"sample": [measured]}, "comparable") == {
        "value": 0.5, "sample_size": 1, "method": "median_paired_relative_overhead",
        "na_reason": None,
    }
    assert _paired_overhead({"sample": [baseline]}, {"sample": [replace(measured, response_status=403)]},
                            "comparable")["value"] is None
