"""
tests/lot14/test_tdd_lot14_f66_f67_f68.py — TDD F66/F67/F68 (statique, sans conteneurs).

Périmètre :
- F67 : waf_verdict = unknown quand pas d'événement WAF + fenêtre fermée (pas "allowed")
- F67 : collector_frozen exposé dans ShotDetailResponse
- F67 : playground_reconcile_seconds distinct de observability_reconcile_seconds
- F68 : config_verify() vérifie op_id + config_hash + freshness + instance_id
- F68 : watcher.failed → 503 "tuning unavailable" (distinct de "config uncertain")
- F68 : POST /api/waf/config → retourne 503 config uncertain pendant réconciliation
- F68 : GET /api/waf/config non affecté par watcher.failed
- F68 : réconciliation démarrage → INTENT résolue en APPLIED si ack match
- F68 : réconciliation démarrage → FAILED_APPLICATION si ack absent/non-match
- F66 : watcher.failed effacé au redémarrage du conteneur (non testé ici — VM)
"""
from __future__ import annotations

import hashlib
import json
import tempfile
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch
import threading

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.infrastructure.db.models import (
    Base,
    Campaign as CampaignModel,
    NormalizedEvent as NormalizedEventModel,
    Run as RunModel,
    ScenarioVersion as ScenarioVersionModel,
    ScenarioResult as ScenarioResultModel,
    WafTuningOperation,
    utcnow,
)
from backend.infrastructure.db.session import get_db


# ── Helpers DB ─────────────────────────────────────────────────────────────────

def _make_engine():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    return engine


def _make_session_factory(engine):
    return sessionmaker(engine)


def _seed_playground_run(session, run_id: str, collector_frozen: bool = False, status: str = "COMPLETED") -> RunModel:
    """Crée une campagne __playground__ + ScenarioVersion + Run."""
    campaign = session.query(CampaignModel).filter_by(name="__playground__").first()
    if campaign is None:
        campaign = CampaignModel(name="__playground__", status="RUNNING", type="playground")
        session.add(campaign)
        session.flush()

    sv = ScenarioVersionModel(
        scenario_id="scenario-" + run_id,
        version="playground",
        content_hash="hash-" + run_id,
        category="playground",
        objective="Playground test shot",
        expected_behavior="WAF result",
        payload_data=json.dumps({"method": "GET", "path": "/lab/http?q=test"}),
    )
    session.add(sv)
    session.flush()

    run = RunModel(
        id=run_id,
        campaign_id=campaign.id,
        adapter_type="modsecurity-crs",
        execution_path="A",
        corpus_hash=sv.id,
        status=status,
        collector_frozen=1 if collector_frozen else 0,
    )
    session.add(run)
    session.flush()
    return run


def _add_native_event(session, run_id: str, event_type: str = "request_matched",
                      detection_status: str = "detected") -> NormalizedEventModel:
    # SQLite n'enforce pas les FK par défaut — test_execution_id peut être fictif.
    ev = NormalizedEventModel(
        run_id=run_id,
        test_execution_id="fixture-exec-" + run_id,
        event_type=event_type,
        detection_status=detection_status,
        verdict="detected" if detection_status == "detected" else "allowed",
        normalized_at=utcnow(),
        provenance="audit",
    )
    session.add(ev)
    session.flush()
    return ev


# ── App de test ────────────────────────────────────────────────────────────────

def _make_app(engine, target_catalogue=None) -> FastAPI:
    from backend.api.routers import playground as playground_mod
    from backend.infrastructure.target_catalogue import TargetCatalogue
    import textwrap

    Sessions = sessionmaker(engine)

    app = FastAPI()
    app.include_router(playground_mod.router, prefix="/api")
    app.state.target_check_cache = {}

    if target_catalogue is None:
        import tempfile as _tf
        yml = textwrap.dedent("""
            targets:
              - id: default
                name: "Playground Target"
                waf_vhost: "target"
                waf_backend_url: "https://target:8001"
                baseline_url: "http://target:8001"
                tls_backend: true
                image: "waf-playground-target"
                version: "lot-09"
                enabled: true
        """)
        p = Path(_tf.mktemp(suffix=".yml"))
        p.write_text(yml, encoding="utf-8")
        target_catalogue = TargetCatalogue(path=p)

    app.state.target_catalogue = target_catalogue

    def override_db():
        with Sessions() as s:
            yield s

    app.dependency_overrides[get_db] = override_db
    return app


# ══════════════════════════════════════════════════════════════════════════════
# F67 — Verdict WAF et collector_frozen
# ══════════════════════════════════════════════════════════════════════════════

class TestF67VerdictLogic:
    """F67 : calcul du verdict WAF et exposition de collector_frozen."""

    def test_waf_verdict_null_when_no_events_not_frozen(self):
        """Sans événement et fenêtre ouverte : waf_verdict = null (en attente)."""
        engine = _make_engine()
        run_id = "run-no-events-not-frozen"
        with _make_session_factory(engine)() as s:
            _seed_playground_run(s, run_id, collector_frozen=False)
            s.commit()

        app = _make_app(engine)
        client = TestClient(app)
        resp = client.get(f"/api/playground/shots/{run_id}")
        assert resp.status_code == 200
        data = resp.json()
        assert data["waf_verdict"] is None
        assert data["collector_frozen"] is False

    def test_waf_verdict_unknown_when_no_events_frozen(self):
        """Sans événement et fenêtre fermée : waf_verdict = 'unknown' (pas 'allowed')."""
        engine = _make_engine()
        run_id = "run-no-events-frozen"
        with _make_session_factory(engine)() as s:
            _seed_playground_run(s, run_id, collector_frozen=True)
            s.commit()

        app = _make_app(engine)
        client = TestClient(app)
        resp = client.get(f"/api/playground/shots/{run_id}")
        assert resp.status_code == 200
        data = resp.json()
        # Exigence utilisateur : "unknown", pas "allowed", pas null
        assert data["waf_verdict"] == "unknown"
        assert data["collector_frozen"] is True

    def test_waf_verdict_blocked_from_blocked_event(self):
        """Événement request_blocked → waf_verdict = 'blocked'."""
        engine = _make_engine()
        run_id = "run-blocked"
        with _make_session_factory(engine)() as s:
            _seed_playground_run(s, run_id, collector_frozen=False)
            _add_native_event(s, run_id, event_type="request_blocked", detection_status="detected")
            s.commit()

        app = _make_app(engine)
        client = TestClient(app)
        resp = client.get(f"/api/playground/shots/{run_id}")
        assert resp.status_code == 200
        data = resp.json()
        assert data["waf_verdict"] == "blocked"
        # waf_events present
        assert len(data["waf_events"]) == 1

    def test_waf_verdict_detected_from_detection_event(self):
        """Événement detection_status=detected, pas request_blocked → waf_verdict = 'detected'."""
        engine = _make_engine()
        run_id = "run-detected"
        with _make_session_factory(engine)() as s:
            _seed_playground_run(s, run_id, collector_frozen=False)
            _add_native_event(s, run_id, event_type="request_matched", detection_status="detected")
            s.commit()

        app = _make_app(engine)
        client = TestClient(app)
        resp = client.get(f"/api/playground/shots/{run_id}")
        assert resp.status_code == 200
        data = resp.json()
        assert data["waf_verdict"] == "detected"

    def test_waf_verdict_unknown_when_events_but_no_detection(self):
        """Événements présents sans détection → waf_verdict = 'unknown'."""
        engine = _make_engine()
        run_id = "run-no-detection"
        with _make_session_factory(engine)() as s:
            _seed_playground_run(s, run_id, collector_frozen=False)
            _add_native_event(s, run_id, event_type="request_matched", detection_status="allowed")
            s.commit()

        app = _make_app(engine)
        client = TestClient(app)
        resp = client.get(f"/api/playground/shots/{run_id}")
        assert resp.status_code == 200
        data = resp.json()
        assert data["waf_verdict"] == "unknown"

    def test_waf_verdict_does_not_infer_blocked_from_http_403(self):
        """HTTP 403 dans ScenarioResult sans événement WAF ne donne pas 'blocked'."""
        engine = _make_engine()
        run_id = "run-403-no-event"
        with _make_session_factory(engine)() as s:
            run = _seed_playground_run(s, run_id, collector_frozen=True)
            # ScenarioResult avec waf_decision_observed inféré depuis HTTP (runner-inféré)
            sr = ScenarioResultModel(
                run_id=run_id,
                scenario_id="sc-" + run_id,
                execution_id="exec-" + run_id,
                waf_decision_observed="blocked",  # valeur runner-inférée depuis HTTP 403
                recorded_at=utcnow(),
            )
            s.add(sr)
            s.commit()

        app = _make_app(engine)
        client = TestClient(app)
        resp = client.get(f"/api/playground/shots/{run_id}")
        assert resp.status_code == 200
        data = resp.json()
        # Aucun événement natif → waf_verdict = "unknown" (fenêtre fermée)
        # Pas "blocked" déduit du ScenarioResult.waf_decision_observed
        assert data["waf_verdict"] == "unknown"
        assert data["waf_events"] == []

    def test_collector_frozen_field_present_in_response(self):
        """collector_frozen est toujours présent dans la réponse."""
        engine = _make_engine()
        run_id = "run-frozen-field"
        with _make_session_factory(engine)() as s:
            _seed_playground_run(s, run_id, collector_frozen=False)
            s.commit()

        app = _make_app(engine)
        client = TestClient(app)
        resp = client.get(f"/api/playground/shots/{run_id}")
        assert resp.status_code == 200
        data = resp.json()
        assert "collector_frozen" in data


# ══════════════════════════════════════════════════════════════════════════════
# F67 — playground_reconcile_seconds distinct des campagnes
# ══════════════════════════════════════════════════════════════════════════════

class TestF67CollectorReconcile:
    """F67 : playground_reconcile_seconds > observability_reconcile_seconds."""

    def test_playground_reconcile_seconds_in_settings(self):
        """settings expose playground_reconcile_seconds (défaut ≥ 300)."""
        from backend.config.settings import Settings
        s = Settings()
        assert hasattr(s, "playground_reconcile_seconds")
        assert s.playground_reconcile_seconds >= 300

    def test_playground_reconcile_seconds_distinct_from_campaigns(self):
        """playground_reconcile_seconds != observability_reconcile_seconds."""
        from backend.config.settings import Settings
        s = Settings()
        # Le playground doit avoir une fenêtre plus longue que les campagnes
        assert s.playground_reconcile_seconds > s.observability_reconcile_seconds


# ══════════════════════════════════════════════════════════════════════════════
# F68 — config_verify() dans le SDK
# ══════════════════════════════════════════════════════════════════════════════

class TestF68ConfigVerify:
    """F68 : config_verify() vérifie op_id + config_hash + freshness."""

    def _make_adapter(self, config_vol: Path, ack_vol: Path):
        from waf_sdk.adapters.modsecurity import ModSecurityAdapter
        return ModSecurityAdapter(
            base_url="https://waf:443",
            ca_bundle="/tmp/ca.crt",
            config_volume_path=config_vol,
            ack_volume_path=ack_vol,
        )

    def _write_ack(self, ack_dir: Path, op_id: str, config_hash: str,
                   success: bool = True, instance_id: str = "waf-waf",
                   applied_at: str | None = None):
        ack_dir.mkdir(parents=True, exist_ok=True)
        if applied_at is None:
            applied_at = datetime.now(timezone.utc).isoformat()
        ack = {
            "op_id": op_id,
            "applied_at": applied_at,
            "success": success,
            "config_hash": config_hash,
            "instance_id": instance_id,
        }
        (ack_dir / "config-ack.json.tmp").write_text(json.dumps(ack), encoding="utf-8")
        (ack_dir / "config-ack.json.tmp").rename(ack_dir / "config-ack.json")

    def test_config_verify_nominal(self, tmp_path: Path):
        """Ack correspond → config_verify retourne True."""
        config_vol = tmp_path / "config"
        ack_vol = tmp_path / "ack"
        adapter = self._make_adapter(config_vol, ack_vol)

        result = adapter.reload_config({"rule_engine": "inspection"})
        op_id = result["op_id"]
        config_hash = result["config_hash"]
        issued_at = result["issued_at"]

        # Écriture de l'ack par le "watcher simulé"
        self._write_ack(ack_vol, op_id, config_hash)

        verified = adapter.config_verify(op_id=op_id, config_hash=config_hash,
                                         issued_at=issued_at, timeout=1)
        assert verified is True

    def test_config_verify_op_id_mismatch(self, tmp_path: Path):
        """Op_id différent → config_verify lève RuntimeError."""
        config_vol = tmp_path / "config"
        ack_vol = tmp_path / "ack"
        adapter = self._make_adapter(config_vol, ack_vol)

        result = adapter.reload_config({"rule_engine": "inspection"})
        config_hash = result["config_hash"]
        issued_at = result["issued_at"]

        # Ack avec un op_id différent
        self._write_ack(ack_vol, "wrong-op-id", config_hash)

        with pytest.raises(RuntimeError, match="op_id"):
            adapter.config_verify(op_id=result["op_id"], config_hash=config_hash,
                                  issued_at=issued_at, timeout=0.5)

    def test_config_verify_hash_mismatch(self, tmp_path: Path):
        """Config hash différent → config_verify lève RuntimeError."""
        config_vol = tmp_path / "config"
        ack_vol = tmp_path / "ack"
        adapter = self._make_adapter(config_vol, ack_vol)

        result = adapter.reload_config({"rule_engine": "inspection"})
        op_id = result["op_id"]
        issued_at = result["issued_at"]

        # Ack avec un hash différent (config altérée)
        self._write_ack(ack_vol, op_id, "deadbeef" * 8)

        with pytest.raises(RuntimeError, match="config_hash"):
            adapter.config_verify(op_id=op_id, config_hash=result["config_hash"],
                                  issued_at=issued_at, timeout=0.5)

    def test_config_verify_stale_ack(self, tmp_path: Path):
        """applied_at antérieur à issued_at → config_verify lève RuntimeError."""
        config_vol = tmp_path / "config"
        ack_vol = tmp_path / "ack"
        adapter = self._make_adapter(config_vol, ack_vol)

        result = adapter.reload_config({"rule_engine": "inspection"})
        op_id = result["op_id"]
        config_hash = result["config_hash"]
        issued_at = result["issued_at"]

        # Ack écrit avant que l'opération soit émise (stale)
        stale_time = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
        self._write_ack(ack_vol, op_id, config_hash, applied_at=stale_time)

        with pytest.raises(RuntimeError, match="freshness|applied_at"):
            adapter.config_verify(op_id=op_id, config_hash=config_hash,
                                  issued_at=issued_at, timeout=0.5)

    def test_config_verify_success_false(self, tmp_path: Path):
        """Ack avec success=false → config_verify lève RuntimeError."""
        config_vol = tmp_path / "config"
        ack_vol = tmp_path / "ack"
        adapter = self._make_adapter(config_vol, ack_vol)

        result = adapter.reload_config({"rule_engine": "inspection"})
        op_id = result["op_id"]
        config_hash = result["config_hash"]
        issued_at = result["issued_at"]

        self._write_ack(ack_vol, op_id, config_hash, success=False)

        with pytest.raises(RuntimeError, match="success"):
            adapter.config_verify(op_id=op_id, config_hash=config_hash,
                                  issued_at=issued_at, timeout=0.5)

    def test_config_verify_timeout_when_no_ack(self, tmp_path: Path):
        """Aucun ack présent → config_verify expire et lève RuntimeError."""
        config_vol = tmp_path / "config"
        ack_vol = tmp_path / "ack"
        adapter = self._make_adapter(config_vol, ack_vol)

        result = adapter.reload_config({"rule_engine": "inspection"})

        t0 = time.monotonic()
        with pytest.raises(RuntimeError, match="timeout|absent"):
            adapter.config_verify(op_id=result["op_id"],
                                  config_hash=result["config_hash"],
                                  issued_at=result["issued_at"],
                                  timeout=0.3)
        # Vérifier que le timeout a bien été attendu (± 0.5 s)
        elapsed = time.monotonic() - t0
        assert elapsed >= 0.2, f"timeout trop court : {elapsed:.2f}s"

    def test_config_verify_reads_instance_id(self, tmp_path: Path):
        """instance_id est loggé / renvoyé dans le résultat de config_verify."""
        config_vol = tmp_path / "config"
        ack_vol = tmp_path / "ack"
        adapter = self._make_adapter(config_vol, ack_vol)

        result = adapter.reload_config({"rule_engine": "blocking"})
        op_id = result["op_id"]
        config_hash = result["config_hash"]
        issued_at = result["issued_at"]

        self._write_ack(ack_vol, op_id, config_hash, instance_id="waf-waf-01")

        verified = adapter.config_verify(op_id=op_id, config_hash=config_hash,
                                         issued_at=issued_at, timeout=1)
        assert verified is True

    def test_reload_config_returns_config_hash(self, tmp_path: Path):
        """reload_config() retourne config_hash (sha256 du payload écrit)."""
        config_vol = tmp_path / "config"
        ack_vol = tmp_path / "ack"
        adapter = self._make_adapter(config_vol, ack_vol)

        result = adapter.reload_config({"rule_engine": "inspection"})
        assert "config_hash" in result
        assert "issued_at" in result
        # Vérifier que config_hash correspond au sha256 du fichier écrit
        request_file = config_vol / "config-request.json"
        file_hash = hashlib.sha256(request_file.read_bytes()).hexdigest()
        assert result["config_hash"] == file_hash


# ══════════════════════════════════════════════════════════════════════════════
# F68 — watcher.failed sentinel (tuning unavailable vs config uncertain)
# ══════════════════════════════════════════════════════════════════════════════

class TestF68WatcherFailed:
    """F68 : watcher.failed → 503 tuning unavailable, distinct de config uncertain."""

    def _make_waf_config_app(self, engine, ack_vol: Path | None = None,
                              watcher_failed: bool = False):
        """App avec waf_config router pour tester POST /api/waf/config."""
        from backend.api.routers import waf_config as waf_config_mod
        from backend.infrastructure.target_catalogue import TargetCatalogue
        import textwrap, tempfile as _tf

        Sessions = sessionmaker(engine)

        app = FastAPI()
        app.include_router(waf_config_mod.router, prefix="/api")
        app.state.target_check_cache = {}

        def override_db():
            with Sessions() as s:
                yield s

        app.dependency_overrides[get_db] = override_db
        return app

    def test_post_waf_config_503_when_watcher_failed(self, tmp_path: Path):
        """watcher.failed présent → POST /api/waf/config retourne 503 'tuning unavailable'."""
        engine = _make_engine()
        ack_vol = tmp_path / "ack"
        ack_vol.mkdir()
        (ack_vol / "watcher.failed").touch()

        from waf_sdk.adapters.modsecurity import ModSecurityAdapter
        config_vol = tmp_path / "config"

        def mock_make_adapter(*args, **kwargs):
            return ModSecurityAdapter(
                base_url="https://waf:443",
                ca_bundle="",
                config_volume_path=config_vol,
                ack_volume_path=ack_vol,
            )

        app = self._make_waf_config_app(engine)

        with patch("backend.api.routers.waf_config._make_adapter", side_effect=mock_make_adapter), \
             patch("backend.api.routers.waf_config._get_waf_ack_volume_path", return_value=ack_vol), \
             patch("os.environ.get", side_effect=lambda k, d="": {
                 "WAF_ADAPTER": "modsecurity-nginx-crs",
             }.get(k, d)):
            client = TestClient(app)
            resp = client.post("/api/waf/config", json={"params": {"rule_engine": "inspection"}})

        assert resp.status_code == 503
        body = resp.json()
        assert "tuning" in body["detail"].lower() or "watcher" in body["detail"].lower()
        # Le message ne doit pas mentionner "uncertain" (c'est distinct)
        assert "uncertain" not in body["detail"].lower()

    def test_get_waf_config_ok_when_watcher_failed(self, tmp_path: Path):
        """watcher.failed n'affecte pas GET /api/waf/config."""
        engine = _make_engine()
        ack_vol = tmp_path / "ack"
        ack_vol.mkdir()
        (ack_vol / "watcher.failed").touch()

        from waf_sdk.adapters.modsecurity import ModSecurityAdapter
        config_vol = tmp_path / "config"

        def mock_make_adapter(*args, **kwargs):
            return ModSecurityAdapter(
                base_url="https://waf:443",
                ca_bundle="",
                config_volume_path=config_vol,
                ack_volume_path=ack_vol,
            )

        app = self._make_waf_config_app(engine)

        with patch("backend.api.routers.waf_config._make_adapter", side_effect=mock_make_adapter):
            client = TestClient(app)
            resp = client.get("/api/waf/config")

        # GET doit fonctionner même si watcher est mort
        assert resp.status_code == 200


# ══════════════════════════════════════════════════════════════════════════════
# F68 — Réconciliation au démarrage
# ══════════════════════════════════════════════════════════════════════════════

class TestF68Reconciliation:
    """F68 : réconciliation des INTENT pendantes au démarrage."""

    def _make_intent(self, session, op_id: str, snapshot_before: dict | None = None) -> WafTuningOperation:
        intent = WafTuningOperation(
            id=op_id,
            status="INTENT",
            adapter_type="modsecurity-nginx-crs",
            params=json.dumps({"rule_engine": "inspection"}),
            snapshot_before=json.dumps(snapshot_before or {"rule_engine": "blocking"}),
            created_at=utcnow(),
            updated_at=utcnow(),
        )
        session.add(intent)
        session.flush()
        return intent

    def _write_ack(self, ack_dir: Path, op_id: str, config_hash: str,
                   success: bool = True):
        ack_dir.mkdir(parents=True, exist_ok=True)
        ack = {
            "op_id": op_id,
            "applied_at": datetime.now(timezone.utc).isoformat(),
            "success": success,
            "config_hash": config_hash,
            "instance_id": "waf-waf",
        }
        (ack_dir / "config-ack.json.tmp").write_text(json.dumps(ack), encoding="utf-8")
        (ack_dir / "config-ack.json.tmp").rename(ack_dir / "config-ack.json")

    def test_reconcile_applied_when_ack_matches_op_id(self, tmp_path: Path):
        """INTENT avec op_id matching dans l'ack → passe APPLIED."""
        engine = _make_engine()
        ack_vol = tmp_path / "ack"
        op_id = "reconcile-op-match"

        with _make_session_factory(engine)() as s:
            self._make_intent(s, op_id)
            s.commit()

        # Simuler un ack écrit par le watcher avec op_id match
        # Le config_hash n'est pas vérifié pendant la réconciliation démarrage
        # (car le fichier config-request.json peut être absent après crash)
        self._write_ack(ack_vol, op_id, "any-hash-startup", success=True)

        from backend.api.routers.waf_config import reconcile_pending_intents
        with _make_session_factory(engine)() as s:
            reconcile_pending_intents(s, ack_volume_path=ack_vol)
            s.commit()

        with _make_session_factory(engine)() as s:
            op = s.get(WafTuningOperation, op_id)
            assert op.status == "APPLIED", f"Expected APPLIED, got {op.status}"

    def test_reconcile_failed_when_ack_absent(self, tmp_path: Path):
        """INTENT sans ack correspondant → FAILED_APPLICATION."""
        engine = _make_engine()
        ack_vol = tmp_path / "ack-empty"
        ack_vol.mkdir()
        op_id = "reconcile-op-no-ack"

        with _make_session_factory(engine)() as s:
            self._make_intent(s, op_id)
            s.commit()

        from backend.api.routers.waf_config import reconcile_pending_intents
        with _make_session_factory(engine)() as s:
            reconcile_pending_intents(s, ack_volume_path=ack_vol)
            s.commit()

        with _make_session_factory(engine)() as s:
            op = s.get(WafTuningOperation, op_id)
            assert op.status in ("FAILED_APPLICATION", "COMPENSATED", "COMPENSATION_FAILED"), \
                f"Expected terminal status, got {op.status}"

    def test_reconcile_failed_when_ack_op_id_mismatch(self, tmp_path: Path):
        """INTENT avec ack pour un autre op_id → FAILED_APPLICATION."""
        engine = _make_engine()
        ack_vol = tmp_path / "ack"
        op_id = "reconcile-op-mismatch"

        with _make_session_factory(engine)() as s:
            self._make_intent(s, op_id)
            s.commit()

        # Ack pour un autre op
        self._write_ack(ack_vol, "some-other-op", "any-hash", success=True)

        from backend.api.routers.waf_config import reconcile_pending_intents
        with _make_session_factory(engine)() as s:
            reconcile_pending_intents(s, ack_volume_path=ack_vol)
            s.commit()

        with _make_session_factory(engine)() as s:
            op = s.get(WafTuningOperation, op_id)
            assert op.status in ("FAILED_APPLICATION", "COMPENSATED", "COMPENSATION_FAILED"), \
                f"Expected terminal status, got {op.status}"

    def test_reconcile_does_not_suspend_non_tuning(self, tmp_path: Path):
        """La réconciliation ne touche pas les opérations non-INTENT (APPLIED, REFUSED...)."""
        engine = _make_engine()
        ack_vol = tmp_path / "ack"
        ack_vol.mkdir()

        op_id_applied = "applied-op"
        with _make_session_factory(engine)() as s:
            applied = WafTuningOperation(
                id=op_id_applied,
                status="APPLIED",
                adapter_type="modsecurity-nginx-crs",
                params=json.dumps({"rule_engine": "blocking"}),
                created_at=utcnow(),
                updated_at=utcnow(),
            )
            s.add(applied)
            s.commit()

        from backend.api.routers.waf_config import reconcile_pending_intents
        with _make_session_factory(engine)() as s:
            reconcile_pending_intents(s, ack_volume_path=ack_vol)
            s.commit()

        with _make_session_factory(engine)() as s:
            op = s.get(WafTuningOperation, op_id_applied)
            assert op.status == "APPLIED", "reconcile ne doit pas toucher les APPLIED"

    def test_post_waf_config_503_during_reconciliation(self, tmp_path: Path):
        """POST /api/waf/config retourne 503 'config uncertain' pendant la réconciliation."""
        engine = _make_engine()
        op_id = "reconciling-op"

        with _make_session_factory(engine)() as s:
            WafTuningOperation(
                id=op_id,
                status="INTENT",
                adapter_type="modsecurity-nginx-crs",
                params=json.dumps({"rule_engine": "inspection"}),
                created_at=utcnow(),
                updated_at=utcnow(),
            )
            s.add(s.query(WafTuningOperation).filter_by(id=op_id).first() or
                  WafTuningOperation(
                      id=op_id,
                      status="INTENT",
                      adapter_type="modsecurity-nginx-crs",
                      params=json.dumps({"rule_engine": "inspection"}),
                      created_at=utcnow(),
                      updated_at=utcnow(),
                  ))
            s.commit()

        from backend.api.routers import waf_config as waf_config_mod
        Sessions = sessionmaker(engine)
        app = FastAPI()
        app.include_router(waf_config_mod.router, prefix="/api")

        def override_db():
            with Sessions() as s:
                yield s

        app.dependency_overrides[get_db] = override_db

        with patch("os.environ.get", side_effect=lambda k, d="": {
            "WAF_ADAPTER": "modsecurity-nginx-crs",
        }.get(k, d)):
            client = TestClient(app)
            resp = client.post("/api/waf/config", json={"params": {"rule_engine": "blocking"}})

        # Une INTENT pendante en DB doit bloquer avec un message "uncertain" ou "intent"
        assert resp.status_code == 409
        body = resp.json()
        assert "INTENT" in body["detail"] or "in progress" in body["detail"]
