"""
tests/lot10/test_tdd_lot10.py — Tests TDD LOT-10 : événements WAF natifs dans les shots.

Périmètre (G59 fix) :
- GET /api/playground/shots/{run_id} inclut waf_events et waf_verdict dans la réponse.
- waf_verdict = "blocked" si NormalizedEvent.event_type == "request_blocked".
- waf_verdict = "detected" si detection_status == "detected" sans event_type blocked.
- waf_verdict = None si aucun NormalizedEvent pour ce run.
- waf_events : liste des événements natifs avec rule_id_normalized, severity_normalized.
- Cohérence : mêmes événements accessibles via GET /api/runs/{run_id}/events.
- Verdict natif prend le dessus sur le verdict runner-inféré (HTTP 403 ≠ preuve de blocage WAF).

Ces tests s'exécutent sans VM ni conteneurs (SQLite en mémoire).
"""
from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.api.routers import playground, observability
from backend.infrastructure.db.models import (
    Base,
    Campaign,
    NormalizedEvent,
    Run,
    ScenarioResult,
    ScenarioVersion,
    TestExecution as TE,
)
from backend.infrastructure.db.session import get_db


# ── Fixtures ──────────────────────────────────────────────────────────────────

def _make_sessions(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'lot10.db'}")
    Base.metadata.create_all(engine)
    return sessionmaker(engine)


def _seed_playground_run(sessions, *, run_id: str, status: str = "COMPLETED") -> None:
    """Crée Campaign __playground__ + ScenarioVersion + Run."""
    with sessions.begin() as db:
        campaign = Campaign(
            id="pg-campaign",
            name="__playground__",
            status="RUNNING",
            type="playground",
        )
        db.add(campaign)
        sv = ScenarioVersion(
            id="pg-sv-1",
            scenario_id="pg-scenario-1",
            version="playground",
            content_hash="abc123",
            category="playground",
            objective="Test shot",
            expected_behavior="Dual-path",
            payload_data='{"method":"GET","path":"/lab/sql?id=1 OR 1=1","headers":{},"body":null}',
        )
        db.add(sv)
        run = Run(
            id=run_id,
            campaign_id="pg-campaign",
            adapter_type="modsecurity-crs",
            status=status,
            corpus_hash="pg-sv-1",
            hidden=False,
        )
        db.add(run)


def _add_scenario_result(sessions, *, run_id: str, waf_decision: str = "unknown") -> str:
    """Ajoute un ScenarioResult lié au run ; retourne son id."""
    result_id = f"sr-{run_id}"
    with sessions.begin() as db:
        sr = ScenarioResult(
            id=result_id,
            run_id=run_id,
            scenario_id="pg-scenario-1",
            execution_id="exec-1",
            waf_decision_observed=waf_decision,
            observation_provenance="runner-inferred",
            sequence_number=1,
            recorded_at="2026-12-26T00:00:00+00:00",
        )
        db.add(sr)
    return result_id


def _add_native_events(
    sessions,
    *,
    run_id: str,
    event_type: str = "request_blocked",
    detection_status: str = "detected",
    rule_id: str = "942100",
    severity: str = "CRITICAL",
) -> None:
    """Ajoute TestExecution + NormalizedEvent natif pour le run."""
    te_id = f"te-{run_id}"
    ev_id = f"ev-{run_id}"
    with sessions.begin() as db:
        te = TE(
            id=te_id,
            run_id=run_id,
            campaign_run_id=None,
            correlation_id=f"corr-{run_id}",
            sequence_number=1,
            started_at="2026-12-26T00:00:00+00:00",
        )
        db.add(te)
        ev = NormalizedEvent(
            id=ev_id,
            test_execution_id=te_id,
            run_id=run_id,
            event_type=event_type,
            verdict="blocked",
            rule_id_normalized=rule_id,
            severity_normalized=severity,
            normalized_at="2026-12-26T00:00:00+00:00",
            detection_status=detection_status,
            action="blocked",
            provenance="waf-native",
            waf_mode="prevention",
        )
        db.add(ev)


def _make_app(sessions):
    app = FastAPI()
    app.include_router(playground.router, prefix="/api")
    app.include_router(observability.router, prefix="/api")

    def _db():
        with sessions() as db:
            yield db

    app.dependency_overrides[get_db] = _db
    return app


# ── Tests G59 ─────────────────────────────────────────────────────────────────

class TestWafEventsInShot:
    """GET /api/playground/shots/{run_id} inclut waf_events et waf_verdict."""

    def test_no_native_events_waf_verdict_null(self, tmp_path):
        """Sans NormalizedEvent, waf_verdict=null et waf_events=[]."""
        sessions = _make_sessions(tmp_path)
        _seed_playground_run(sessions, run_id="run-no-native")
        _add_scenario_result(sessions, run_id="run-no-native", waf_decision="unknown")

        app = _make_app(sessions)
        with TestClient(app) as client:
            resp = client.get("/api/playground/shots/run-no-native")
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert "waf_verdict" in body, "waf_verdict manquant dans la réponse"
        assert "waf_events" in body, "waf_events manquant dans la réponse"
        assert body["waf_verdict"] is None
        assert body["waf_events"] == []

    def test_request_blocked_event_gives_blocked_verdict(self, tmp_path):
        """NormalizedEvent event_type=request_blocked → waf_verdict='blocked'."""
        sessions = _make_sessions(tmp_path)
        _seed_playground_run(sessions, run_id="run-blocked")
        _add_scenario_result(sessions, run_id="run-blocked", waf_decision="unknown")
        _add_native_events(sessions, run_id="run-blocked", event_type="request_blocked")

        app = _make_app(sessions)
        with TestClient(app) as client:
            resp = client.get("/api/playground/shots/run-blocked")
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["waf_verdict"] == "blocked"

    def test_rule_match_detected_gives_detected_verdict(self, tmp_path):
        """NormalizedEvent event_type=rule_match, detection_status=detected → waf_verdict='detected'."""
        sessions = _make_sessions(tmp_path)
        _seed_playground_run(sessions, run_id="run-detected")
        _add_scenario_result(sessions, run_id="run-detected", waf_decision="unknown")
        _add_native_events(
            sessions,
            run_id="run-detected",
            event_type="rule_match",
            detection_status="detected",
        )

        app = _make_app(sessions)
        with TestClient(app) as client:
            resp = client.get("/api/playground/shots/run-detected")
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["waf_verdict"] == "detected"

    def test_waf_events_contain_rule_id_and_severity(self, tmp_path):
        """waf_events contient rule_id_normalized et severity_normalized."""
        sessions = _make_sessions(tmp_path)
        _seed_playground_run(sessions, run_id="run-rules")
        _add_scenario_result(sessions, run_id="run-rules", waf_decision="unknown")
        _add_native_events(
            sessions,
            run_id="run-rules",
            event_type="request_blocked",
            rule_id="942100",
            severity="CRITICAL",
        )

        app = _make_app(sessions)
        with TestClient(app) as client:
            resp = client.get("/api/playground/shots/run-rules")
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert len(body["waf_events"]) == 1
        ev = body["waf_events"][0]
        assert ev["rule_id_normalized"] == "942100"
        assert ev["severity_normalized"] == "CRITICAL"
        assert ev["event_type"] == "request_blocked"
        assert ev["provenance"] == "waf-native"

    def test_waf_events_consistent_with_runs_events_endpoint(self, tmp_path):
        """Les mêmes événements sont accessibles via GET /api/runs/{run_id}/events."""
        sessions = _make_sessions(tmp_path)
        _seed_playground_run(sessions, run_id="run-consistency")
        _add_scenario_result(sessions, run_id="run-consistency", waf_decision="unknown")
        _add_native_events(sessions, run_id="run-consistency", event_type="request_blocked", rule_id="949110")

        app = _make_app(sessions)
        with TestClient(app) as client:
            shot_resp = client.get("/api/playground/shots/run-consistency")
            events_resp = client.get("/api/runs/run-consistency/events")

        assert shot_resp.status_code == 200, shot_resp.text
        assert events_resp.status_code == 200, events_resp.text

        shot_event_ids = {e["id"] for e in shot_resp.json()["waf_events"]}
        obs_event_ids = {e["id"] for e in events_resp.json()["items"]}
        assert shot_event_ids == obs_event_ids, (
            f"Incohérence : shot waf_events {shot_event_ids} != runs/events {obs_event_ids}"
        )

    def test_native_verdict_overrides_runner_inferred(self, tmp_path):
        """waf_verdict natif 'blocked' même si waf_decision_observed runner vaut 'unknown'."""
        sessions = _make_sessions(tmp_path)
        _seed_playground_run(sessions, run_id="run-override")
        # runner a inféré "unknown" (pas de HTTP 403 observé côté runner)
        _add_scenario_result(sessions, run_id="run-override", waf_decision="unknown")
        # mais l'audit log natif confirme le blocage
        _add_native_events(sessions, run_id="run-override", event_type="request_blocked")

        app = _make_app(sessions)
        with TestClient(app) as client:
            resp = client.get("/api/playground/shots/run-override")
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["waf_verdict"] == "blocked"
        # Le verdict runner-inféré reste accessible dans results[0]
        assert body["results"][0]["waf_decision_observed"] == "unknown"
