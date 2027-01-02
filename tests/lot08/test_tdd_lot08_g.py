"""
tests/lot08/test_tdd_lot08_g.py — TDD LOT-08 T-08-G : saga backend de tuning WAF.

Couvre les 7 états AuditLog de WafTuningOperation :
    INTENT, APPLIED, FAILED_APPLICATION, COMPENSATED, COMPENSATION_FAILED,
    REFUSED, ROLLBACK_APPLIED.

Et les chemins nominal + dégradé de la saga :
    - Paramètres invalides → REFUSED (422)
    - Run en vol → 409 (aucune opération créée)
    - COMPENSATION_FAILED (WAF incertain) → statut tuning_uncertain, Apply autorisé (récupération), expériences bloquées
    - Saga INTENT déjà en cours → 409
    - Adaptateur sans hot_reload → REFUSED (422)
    - Chemin nominal → APPLIED (200)
    - reload_config() échoue → FAILED_APPLICATION (500)
    - Rollback nominal → ROLLBACK_APPLIED
    - GET /api/waf/config → config_read() OK
    - GET /api/waf/config/snapshots → liste APPLIED
    - Compare D-46 runs terminés → 200 avec ETag
    - Compare run non terminé → 409
    - Compare run inexistant → 404
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch, PropertyMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.infrastructure.db.models import Base, Run, WafTuningOperation, RunSnapshot
from backend.infrastructure.db.session import get_db
from backend.main import app


# ── Fixtures DB en mémoire ─────────────────────────────────────────────────────

@pytest.fixture(scope="function")
def db_engine():
    # StaticPool : toutes les sessions partagent la même connexion in-memory.
    # Indispensable car SQLite :memory: crée une DB vide par connexion distincte —
    # sans ça, le middleware d'audit voit une DB différente de celle du test.
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture(scope="function")
def db_session(db_engine):
    SessionLocal = sessionmaker(bind=db_engine)
    session = SessionLocal()
    yield session
    session.close()


@pytest.fixture(scope="function")
def client(db_engine, db_session):
    """Client FastAPI avec DB en mémoire injectée — middleware d'audit inclus."""
    from sqlalchemy.orm import sessionmaker as _sessionmaker
    import backend.infrastructure.db.session as _session_module

    TestSessionLocal = _sessionmaker(bind=db_engine)

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    # Rediriger la factory de session du middleware d'audit vers la DB de test.
    # Sans ça, le middleware tente d'écrire dans la DB de production (inexistante ici)
    # et force un 500 en annulant la réponse du router.
    _orig = _session_module.SessionLocal
    _session_module.SessionLocal = TestSessionLocal
    try:
        with TestClient(app, raise_server_exceptions=False) as c:
            yield c
    finally:
        _session_module.SessionLocal = _orig
        app.dependency_overrides.clear()


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _new_id() -> str:
    return str(uuid.uuid4())


# ── Helpers de création de runs ────────────────────────────────────────────────

def _add_run(db_session, status: str) -> Run:
    from backend.infrastructure.db.models import Campaign
    # Créer une campagne si nécessaire
    camp = db_session.query(Campaign).first()
    if camp is None:
        camp = Campaign(id=_new_id(), name="test-campaign", status="active",
                        created_at=_utcnow(), updated_at=_utcnow())
        db_session.add(camp)
        db_session.flush()

    run = Run(
        id=_new_id(),
        campaign_id=camp.id,
        adapter_type="modsecurity-nginx-crs",
        status=status,
        execution_id=_new_id(),
        created_at=_utcnow(),
    )
    db_session.add(run)
    db_session.commit()
    return run


def _mock_modsec_adapter(config_before=None, config_after=None, reload_raises=None):
    """Crée un mock d'adaptateur ModSecurity supportant hot_reload."""
    from waf_sdk.types import Capability, CapabilityLevel

    adapter = MagicMock()
    cap = Capability(
        name="config.hot_reload",
        level=CapabilityLevel.DECLARED,
        description="hot_reload",
        metadata={"supported": True},
    )
    adapter.capabilities.return_value = [cap]

    if config_before is None:
        config_before = {"paranoia_level": 1, "exclusions": []}
    if config_after is None:
        config_after = {"paranoia_level": 2, "exclusions": []}

    adapter.config_read.side_effect = [config_before, config_after]

    if reload_raises:
        adapter.reload_config.side_effect = reload_raises
    else:
        adapter.reload_config.return_value = {"ok": True, "op_id": _new_id(), "paranoia_level": 2}

    return adapter


def _mock_no_hot_reload_adapter():
    """Crée un mock d'adaptateur sans hot_reload."""
    from waf_sdk.types import Capability, CapabilityLevel

    adapter = MagicMock()
    cap = Capability(
        name="config.hot_reload",
        level=CapabilityLevel.DECLARED,
        description="no hot_reload",
        metadata={"supported": False},
    )
    adapter.capabilities.return_value = [cap]
    return adapter


# ── Tests REFUSED ──────────────────────────────────────────────────────────────

class TestRefused:
    """État REFUSED : validation ou vérification d'état préalable échoue."""

    def test_empty_params_refused(self, client, db_session):
        """Paramètres vides → REFUSED, 422."""
        with patch("backend.api.routers.waf_config._make_adapter") as mock:
            mock.return_value = _mock_modsec_adapter()
            resp = client.post("/api/waf/config", json={"params": {}})

        assert resp.status_code == 422
        op = db_session.query(WafTuningOperation).first()
        assert op is not None
        assert op.status == "REFUSED"

    def test_unknown_param_refused(self, client, db_session):
        """Paramètre inconnu → REFUSED, 422."""
        with patch("backend.api.routers.waf_config._make_adapter") as mock:
            mock.return_value = _mock_modsec_adapter()
            resp = client.post("/api/waf/config", json={"params": {"unknown_key": "x"}})

        assert resp.status_code == 422
        op = db_session.query(WafTuningOperation).first()
        assert op.status == "REFUSED"

    def test_paranoia_out_of_range_refused(self, client, db_session):
        """paranoia_level=5 → REFUSED, 422."""
        with patch("backend.api.routers.waf_config._make_adapter") as mock:
            mock.return_value = _mock_modsec_adapter()
            resp = client.post("/api/waf/config", json={"params": {"paranoia_level": 5}})

        assert resp.status_code == 422
        op = db_session.query(WafTuningOperation).first()
        assert op.status == "REFUSED"

    def test_proto_pollution_refused(self, client, db_session):
        """Clé __proto__ → REFUSED, 422."""
        with patch("backend.api.routers.waf_config._make_adapter") as mock:
            mock.return_value = _mock_modsec_adapter()
            resp = client.post("/api/waf/config", json={"params": {"__proto__": "x"}})

        assert resp.status_code == 422
        op = db_session.query(WafTuningOperation).first()
        assert op.status == "REFUSED"

    def test_no_hot_reload_adapter_refused(self, client, db_session):
        """Adaptateur sans hot_reload → REFUSED, 422."""
        with patch("backend.api.routers.waf_config._make_adapter") as mock:
            mock.return_value = _mock_no_hot_reload_adapter()
            resp = client.post("/api/waf/config", json={"params": {"paranoia_level": 2}})

        assert resp.status_code == 422
        assert "not supported" in resp.json()["detail"]
        op = db_session.query(WafTuningOperation).first()
        assert op.status == "REFUSED"

    def test_refused_audit_log_created(self, client, db_session):
        """AuditLog REFUSED créé quand validation échoue."""
        from backend.infrastructure.db.models import AuditLog
        with patch("backend.api.routers.waf_config._make_adapter") as mock:
            mock.return_value = _mock_modsec_adapter()
            client.post("/api/waf/config", json={"params": {}})

        log = db_session.query(AuditLog).filter(AuditLog.action == "waf_tuning_refused").first()
        assert log is not None
        assert log.outcome == "rejected"


# ── Tests blocage par état ─────────────────────────────────────────────────────

class TestBlockingStates:
    """409 quand l'état du labo bloque la modification."""

    def test_run_pending_blocks(self, client, db_session):
        """Run PENDING → 409, aucune WafTuningOperation créée."""
        _add_run(db_session, "PENDING")
        resp = client.post("/api/waf/config", json={"params": {"paranoia_level": 2}})

        assert resp.status_code == 409
        ops = db_session.query(WafTuningOperation).all()
        assert len(ops) == 0

    def test_run_running_blocks(self, client, db_session):
        """Run RUNNING → 409."""
        _add_run(db_session, "RUNNING")
        resp = client.post("/api/waf/config", json={"params": {"paranoia_level": 2}})

        assert resp.status_code == 409

    def test_run_adapter_ready_blocks(self, client, db_session):
        """Run ADAPTER_READY → 409."""
        _add_run(db_session, "ADAPTER_READY")
        resp = client.post("/api/waf/config", json={"params": {"paranoia_level": 2}})

        assert resp.status_code == 409

    def test_compensation_failed_signals_uncertain(self, client, db_session):
        """COMPENSATION_FAILED sur le moteur actif → GET /api/resets/status retourne tuning_uncertain."""
        import os
        active_adapter = os.environ.get("WAF_ADAPTER", "no-waf")
        op = WafTuningOperation(
            id=_new_id(), status="COMPENSATION_FAILED",
            adapter_type=active_adapter,
            params=json.dumps({"paranoia_level": 2}),
            created_at=_utcnow(), updated_at=_utcnow(),
        )
        db_session.add(op)
        db_session.commit()
        resp = client.get("/api/resets/status")
        assert resp.status_code == 200
        assert resp.json()["status"] == "tuning_uncertain"

    def test_compensation_failed_apply_still_allowed(self, client, db_session):
        """COMPENSATION_FAILED → Apply WAF config reste autorisé (chemin de récupération, pas de deadlock)."""
        import os
        active_adapter = os.environ.get("WAF_ADAPTER", "no-waf")
        op = WafTuningOperation(
            id=_new_id(), status="COMPENSATION_FAILED",
            adapter_type=active_adapter,
            params=json.dumps({"paranoia_level": 2}),
            created_at=_utcnow(), updated_at=_utcnow(),
        )
        db_session.add(op)
        db_session.commit()
        with patch("backend.api.routers.waf_config._make_adapter") as mock:
            mock.return_value = _mock_modsec_adapter()
            resp = client.post("/api/waf/config", json={"params": {"paranoia_level": 1}})
        assert resp.status_code == 200

    def test_restore_in_progress_blocks_apply(self, client, db_session):
        """WafTuningOperation INTENT en cours → Apply → 409 avec 'INTENT' dans le detail."""
        op = WafTuningOperation(
            id=_new_id(), status="INTENT",
            adapter_type="modsecurity-nginx-crs",
            params=json.dumps({"paranoia_level": 1}),
            created_at=_utcnow(), updated_at=_utcnow(),
        )
        db_session.add(op)
        db_session.commit()
        resp = client.post("/api/waf/config", json={"params": {"paranoia_level": 2}})
        assert resp.status_code == 409
        assert "INTENT" in resp.json()["detail"]

    def test_recovery_lifts_tuning_uncertain(self, client, db_session):
        """COMPENSATION_FAILED + APPLIED postérieur → GET /api/resets/status → healthy.

        Vérifie que le record COMPENSATION_FAILED est préservé en DB (historique immuable).
        """
        import os, time
        active_adapter = os.environ.get("WAF_ADAPTER", "no-waf")
        t1 = _utcnow()
        op_failed = WafTuningOperation(
            id=_new_id(), status="COMPENSATION_FAILED",
            adapter_type=active_adapter,
            params=json.dumps({"paranoia_level": 2}),
            created_at=t1, updated_at=t1,
        )
        db_session.add(op_failed)
        db_session.commit()
        # APPLIED postérieur (timestamp ultérieur)
        t2 = datetime.now(timezone.utc).isoformat()
        op_recovery = WafTuningOperation(
            id=_new_id(), status="APPLIED",
            adapter_type=active_adapter,
            params=json.dumps({"paranoia_level": 1}),
            created_at=t2, updated_at=t2,
        )
        db_session.add(op_recovery)
        db_session.commit()
        resp = client.get("/api/resets/status")
        assert resp.status_code == 200
        assert resp.json()["status"] == "healthy"
        # Historique préservé : COMPENSATION_FAILED toujours en DB
        count = db_session.query(WafTuningOperation).filter(
            WafTuningOperation.status == "COMPENSATION_FAILED"
        ).count()
        assert count == 1

    def test_ongoing_intent_blocks(self, client, db_session):
        """WafTuningOperation INTENT déjà en cours → 409."""
        op = WafTuningOperation(
            id=_new_id(), status="INTENT",
            adapter_type="modsecurity-nginx-crs",
            params=json.dumps({"paranoia_level": 1}),
            created_at=_utcnow(), updated_at=_utcnow(),
        )
        db_session.add(op)
        db_session.commit()

        resp = client.post("/api/waf/config", json={"params": {"paranoia_level": 2}})
        assert resp.status_code == 409
        assert "already in progress" in resp.json()["detail"]

    def test_completed_run_does_not_block(self, client, db_session):
        """Run COMPLETED → ne bloque pas la modification."""
        _add_run(db_session, "COMPLETED")
        with patch("backend.api.routers.waf_config._make_adapter") as mock:
            mock.return_value = _mock_modsec_adapter()
            resp = client.post("/api/waf/config", json={"params": {"paranoia_level": 2}})

        assert resp.status_code == 200


# ── Tests INTENT → APPLIED (chemin nominal) ────────────────────────────────────

class TestNominalSaga:
    """Chemin nominal : INTENT → APPLIED."""

    def test_nominal_applied(self, client, db_session):
        """Saga nominale : WafTuningOperation passe en APPLIED."""
        with patch("backend.api.routers.waf_config._make_adapter") as mock:
            mock.return_value = _mock_modsec_adapter(
                config_before={"paranoia_level": 1, "exclusions": []},
                config_after={"paranoia_level": 2, "exclusions": []},
            )
            resp = client.post("/api/waf/config", json={"params": {"paranoia_level": 2}})

        assert resp.status_code == 200
        body = resp.json()
        assert body["ok"] is True
        assert "op_id" in body

        op = db_session.query(WafTuningOperation).first()
        assert op is not None
        assert op.status == "APPLIED"
        assert op.snapshot_before is not None
        assert op.snapshot_after is not None

    def test_nominal_snapshot_before_stored(self, client, db_session):
        """snapshot_before contient la config avant modification."""
        config_before = {"paranoia_level": 1, "exclusions": []}
        with patch("backend.api.routers.waf_config._make_adapter") as mock:
            mock.return_value = _mock_modsec_adapter(config_before=config_before)
            client.post("/api/waf/config", json={"params": {"paranoia_level": 2}})

        op = db_session.query(WafTuningOperation).first()
        stored = json.loads(op.snapshot_before)
        assert stored["paranoia_level"] == 1

    def test_nominal_snapshot_after_stored(self, client, db_session):
        """snapshot_after contient la config après modification."""
        config_after = {"paranoia_level": 2, "exclusions": []}
        with patch("backend.api.routers.waf_config._make_adapter") as mock:
            mock.return_value = _mock_modsec_adapter(config_after=config_after)
            client.post("/api/waf/config", json={"params": {"paranoia_level": 2}})

        op = db_session.query(WafTuningOperation).first()
        stored = json.loads(op.snapshot_after)
        assert stored["paranoia_level"] == 2

    def test_nominal_audit_log_intent_then_applied(self, client, db_session):
        """AuditLog : entrées INTENT puis APPLIED créées dans l'ordre."""
        from backend.infrastructure.db.models import AuditLog
        with patch("backend.api.routers.waf_config._make_adapter") as mock:
            mock.return_value = _mock_modsec_adapter()
            client.post("/api/waf/config", json={"params": {"paranoia_level": 2}})

        intent_log = db_session.query(AuditLog).filter(
            AuditLog.action == "waf_tuning_intent"
        ).first()
        applied_log = db_session.query(AuditLog).filter(
            AuditLog.action == "waf_tuning_applied"
        ).first()
        assert intent_log is not None
        assert applied_log is not None
        assert intent_log.outcome == "attempted"
        assert applied_log.outcome == "success"

    def test_nominal_reload_config_called_with_params(self, client, db_session):
        """reload_config() est appelé avec exactement les params fournis."""
        adapter = _mock_modsec_adapter()
        with patch("backend.api.routers.waf_config._make_adapter", return_value=adapter):
            client.post("/api/waf/config", json={"params": {"paranoia_level": 3}})

        adapter.reload_config.assert_called_once_with({"paranoia_level": 3})

    def test_nominal_exclusion_applied(self, client, db_session):
        """Exclusion CRS incluse dans les params → passée à reload_config()."""
        adapter = _mock_modsec_adapter()
        with patch("backend.api.routers.waf_config._make_adapter", return_value=adapter):
            client.post(
                "/api/waf/config",
                json={"params": {"paranoia_level": 2, "exclusions": ["930110"]}},
            )

        call_args = adapter.reload_config.call_args[0][0]
        assert call_args["exclusions"] == ["930110"]


# ── Tests FAILED_APPLICATION ───────────────────────────────────────────────────

class TestFailedApplication:
    """État FAILED_APPLICATION : reload_config() lève une exception."""

    def test_reload_config_exception_gives_500(self, client, db_session):
        """reload_config() échoue → 500, WafTuningOperation en FAILED_APPLICATION."""
        with patch("backend.api.routers.waf_config._make_adapter") as mock:
            mock.return_value = _mock_modsec_adapter(
                reload_raises=RuntimeError("WAF unreachable")
            )
            resp = client.post("/api/waf/config", json={"params": {"paranoia_level": 2}})

        assert resp.status_code == 500
        op = db_session.query(WafTuningOperation).first()
        assert op.status == "FAILED_APPLICATION"
        assert "WAF unreachable" in op.error

    def test_failed_application_audit_log(self, client, db_session):
        """AuditLog FAILED créé quand reload_config() échoue."""
        from backend.infrastructure.db.models import AuditLog
        with patch("backend.api.routers.waf_config._make_adapter") as mock:
            mock.return_value = _mock_modsec_adapter(reload_raises=RuntimeError("oops"))
            client.post("/api/waf/config", json={"params": {"paranoia_level": 2}})

        log = db_session.query(AuditLog).filter(
            AuditLog.action == "waf_tuning_failed"
        ).first()
        assert log is not None
        assert log.outcome == "error"

    def test_failed_snapshot_before_preserved(self, client, db_session):
        """snapshot_before conservé même si reload_config() échoue."""
        config_before = {"paranoia_level": 1}
        with patch("backend.api.routers.waf_config._make_adapter") as mock:
            mock.return_value = _mock_modsec_adapter(
                config_before=config_before,
                reload_raises=RuntimeError("fail"),
            )
            client.post("/api/waf/config", json={"params": {"paranoia_level": 2}})

        op = db_session.query(WafTuningOperation).first()
        assert op.status == "FAILED_APPLICATION"
        stored = json.loads(op.snapshot_before)
        assert stored["paranoia_level"] == 1


# ── Tests ROLLBACK_APPLIED ────────────────────────────────────────────────────

class TestRollback:
    """État ROLLBACK_APPLIED : POST /api/waf/rollback."""

    def _create_applied_op(self, db_session, before: dict, after: dict) -> WafTuningOperation:
        op = WafTuningOperation(
            id=_new_id(),
            status="APPLIED",
            adapter_type="modsecurity-nginx-crs",
            params=json.dumps({"paranoia_level": after.get("paranoia_level", 2)}),
            snapshot_before=json.dumps(before),
            snapshot_after=json.dumps(after),
            created_at=_utcnow(),
            updated_at=_utcnow(),
        )
        db_session.add(op)
        db_session.commit()
        return op

    def test_rollback_nominal(self, client, db_session):
        """Rollback nominal → ROLLBACK_APPLIED, 200."""
        self._create_applied_op(
            db_session,
            before={"paranoia_level": 1},
            after={"paranoia_level": 2},
        )
        with patch("backend.api.routers.waf_config._make_adapter") as mock:
            mock.return_value = _mock_modsec_adapter(
                config_before={"paranoia_level": 2},
                config_after={"paranoia_level": 1},
            )
            resp = client.post("/api/waf/rollback")

        assert resp.status_code == 200
        body = resp.json()
        assert body["ok"] is True
        assert "rollback_op_id" in body

        rb_op = db_session.query(WafTuningOperation).filter(
            WafTuningOperation.status == "ROLLBACK_APPLIED"
        ).first()
        assert rb_op is not None

    def test_rollback_no_applied_op_404(self, client, db_session):
        """Aucune opération APPLIED → 404."""
        resp = client.post("/api/waf/rollback")
        assert resp.status_code == 404

    def test_rollback_blocked_by_run(self, client, db_session):
        """Run RUNNING → rollback bloqué, 409."""
        self._create_applied_op(
            db_session,
            before={"paranoia_level": 1},
            after={"paranoia_level": 2},
        )
        _add_run(db_session, "RUNNING")
        resp = client.post("/api/waf/rollback")
        assert resp.status_code == 409

    def test_rollback_calls_reload_with_before_params(self, client, db_session):
        """reload_config() appelé avec les params du snapshot_before."""
        self._create_applied_op(
            db_session,
            before={"paranoia_level": 1, "exclusions": []},
            after={"paranoia_level": 2, "exclusions": []},
        )
        adapter = _mock_modsec_adapter()
        with patch("backend.api.routers.waf_config._make_adapter", return_value=adapter):
            client.post("/api/waf/rollback")

        call_args = adapter.reload_config.call_args[0][0]
        assert call_args["paranoia_level"] == 1


# ── Tests GET /api/waf/config ─────────────────────────────────────────────────

class TestGetWafConfig:
    """GET /api/waf/config → config_read() SDK."""

    def test_get_config_ok(self, client):
        """config_read() retourne un dict → 200."""
        with patch("backend.api.routers.waf_config._make_adapter") as mock:
            adapter = MagicMock()
            adapter.config_read.return_value = {"paranoia_level": 1, "exclusions": []}
            mock.return_value = adapter
            resp = client.get("/api/waf/config")

        assert resp.status_code == 200
        assert resp.json()["paranoia_level"] == 1

    def test_get_config_error_503(self, client):
        """config_read() lève une exception → 503."""
        with patch("backend.api.routers.waf_config._make_adapter") as mock:
            adapter = MagicMock()
            adapter.config_read.side_effect = RuntimeError("WAF unreachable")
            mock.return_value = adapter
            resp = client.get("/api/waf/config")

        assert resp.status_code == 503


# ── Tests GET /api/waf/config/snapshots ───────────────────────────────────────

class TestListSnapshots:
    """GET /api/waf/config/snapshots → liste des snapshots APPLIED."""

    def test_snapshots_empty(self, client, db_session):
        """Aucune opération APPLIED → liste vide."""
        resp = client.get("/api/waf/config/snapshots")
        assert resp.status_code == 200
        assert resp.json() == []

    def test_snapshots_contains_applied(self, client, db_session):
        """WafTuningOperation APPLIED → présente dans la liste."""
        op = WafTuningOperation(
            id=_new_id(), status="APPLIED",
            adapter_type="modsecurity-nginx-crs",
            params=json.dumps({"paranoia_level": 2}),
            snapshot_before=json.dumps({"paranoia_level": 1}),
            snapshot_after=json.dumps({"paranoia_level": 2}),
            created_at=_utcnow(), updated_at=_utcnow(),
        )
        db_session.add(op)
        db_session.commit()

        resp = client.get("/api/waf/config/snapshots")
        assert resp.status_code == 200
        snapshots = resp.json()
        assert len(snapshots) == 1
        assert snapshots[0]["op_id"] == op.id
        assert snapshots[0]["snapshot_before"]["paranoia_level"] == 1
        assert snapshots[0]["snapshot_after"]["paranoia_level"] == 2

    def test_snapshots_excludes_refused(self, client, db_session):
        """WafTuningOperation REFUSED → absente de la liste."""
        op = WafTuningOperation(
            id=_new_id(), status="REFUSED",
            adapter_type="modsecurity-nginx-crs",
            params=json.dumps({}),
            error="validation failed",
            created_at=_utcnow(), updated_at=_utcnow(),
        )
        db_session.add(op)
        db_session.commit()

        resp = client.get("/api/waf/config/snapshots")
        assert resp.json() == []

    def test_snapshots_contains_rollback_applied(self, client, db_session):
        """WafTuningOperation ROLLBACK_APPLIED → présente dans la liste."""
        op = WafTuningOperation(
            id=_new_id(), status="ROLLBACK_APPLIED",
            adapter_type="modsecurity-nginx-crs",
            params=json.dumps({"paranoia_level": 1}),
            snapshot_before=json.dumps({"paranoia_level": 2}),
            snapshot_after=json.dumps({"paranoia_level": 1}),
            created_at=_utcnow(), updated_at=_utcnow(),
        )
        db_session.add(op)
        db_session.commit()

        resp = client.get("/api/waf/config/snapshots")
        assert len(resp.json()) == 1


# ── Tests Compare D-46 ────────────────────────────────────────────────────────

class TestCompareRuns:
    """GET /api/runs/{id_a}/compare/{id_b} — D-46."""

    def _create_run(self, db_session, status="COMPLETED") -> Run:
        from backend.infrastructure.db.models import Campaign
        camp = db_session.query(Campaign).first()
        if camp is None:
            camp = Campaign(id=_new_id(), name="camp-compare", status="active",
                            created_at=_utcnow(), updated_at=_utcnow())
            db_session.add(camp)
            db_session.flush()
        run = Run(
            id=_new_id(), campaign_id=camp.id,
            adapter_type="modsecurity-nginx-crs",
            status=status, execution_id=_new_id(),
            completed_at=_utcnow() if status == "COMPLETED" else None,
            created_at=_utcnow(),
        )
        db_session.add(run)
        db_session.flush()
        return run

    def _add_snapshot(self, db_session, run_id: str, pl: int = 1) -> RunSnapshot:
        snap = RunSnapshot(
            id=_new_id(), run_id=run_id,
            adapter_type="modsecurity-nginx-crs",
            adapter_version="3.0.12",
            crs_version="4.9.0",
            config_data=json.dumps({"paranoia_level": pl, "exclusions": []}),
            created_at=_utcnow(),
        )
        db_session.add(snap)
        db_session.flush()
        return snap

    def test_compare_not_found_a(self, client, db_session):
        """Run A inexistant → 404."""
        db_session.commit()
        resp = client.get(f"/api/runs/{_new_id()}/compare/{_new_id()}")
        assert resp.status_code == 404

    def test_compare_not_found_b(self, client, db_session):
        """Run B inexistant → 404."""
        run_a = self._create_run(db_session)
        db_session.commit()
        resp = client.get(f"/api/runs/{run_a.id}/compare/{_new_id()}")
        assert resp.status_code == 404

    def test_compare_run_not_completed(self, client, db_session):
        """Run A non terminé → 409."""
        run_a = self._create_run(db_session, status="RUNNING")
        run_b = self._create_run(db_session, status="COMPLETED")
        db_session.commit()
        resp = client.get(f"/api/runs/{run_a.id}/compare/{run_b.id}")
        assert resp.status_code == 409

    def test_compare_nominal_200(self, client, db_session):
        """2 runs COMPLETED → 200 avec ETag."""
        run_a = self._create_run(db_session)
        run_b = self._create_run(db_session)
        self._add_snapshot(db_session, run_a.id, pl=1)
        self._add_snapshot(db_session, run_b.id, pl=2)
        db_session.commit()

        resp = client.get(f"/api/runs/{run_a.id}/compare/{run_b.id}")
        assert resp.status_code == 200
        assert "ETag" in resp.headers

    def test_compare_etag_present(self, client, db_session):
        """ETag retourné dans les headers."""
        run_a = self._create_run(db_session)
        run_b = self._create_run(db_session)
        db_session.commit()

        resp = client.get(f"/api/runs/{run_a.id}/compare/{run_b.id}")
        assert "etag" in {k.lower() for k in resp.headers}

    def test_compare_structure_d46(self, client, db_session):
        """Réponse contient les champs D-46 obligatoires."""
        run_a = self._create_run(db_session)
        run_b = self._create_run(db_session)
        self._add_snapshot(db_session, run_a.id, pl=1)
        self._add_snapshot(db_session, run_b.id, pl=2)
        db_session.commit()

        resp = client.get(f"/api/runs/{run_a.id}/compare/{run_b.id}")
        body = resp.json()
        assert "runA" in body
        assert "runB" in body
        assert "configDiff" in body
        assert "comparability" in body
        assert "metrics" in body
        assert "verdictTransitions" in body
        assert "effectiveScope" in body
        assert "provenance" in body

    def test_compare_config_diff_paranoia_levels(self, client, db_session):
        """configDiff.paranoia_level expose les niveaux A et B."""
        run_a = self._create_run(db_session)
        run_b = self._create_run(db_session)
        self._add_snapshot(db_session, run_a.id, pl=1)
        self._add_snapshot(db_session, run_b.id, pl=2)
        db_session.commit()

        resp = client.get(f"/api/runs/{run_a.id}/compare/{run_b.id}")
        diff = resp.json()["configDiff"]
        assert diff["paranoia_level"]["a"] == 1
        assert diff["paranoia_level"]["b"] == 2

    def test_compare_null_not_zero(self, client, db_session):
        """Métriques absentes retournent null, jamais 0 (D-46)."""
        run_a = self._create_run(db_session)
        run_b = self._create_run(db_session)
        db_session.commit()

        resp = client.get(f"/api/runs/{run_a.id}/compare/{run_b.id}")
        body = resp.json()
        # Aucun MetricResult → toutes les valeurs de métriques doivent être null
        tp = body["metrics"]["detection"]["counts"]["TP"]
        assert tp["a"] is None
        assert tp["b"] is None
        # naReasonA doit être fourni (pas null remplacé par 0)
        assert tp["naReasonA"] is not None

    def test_compare_idempotent_etag(self, client, db_session):
        """Même requête → même ETag (idempotence)."""
        run_a = self._create_run(db_session)
        run_b = self._create_run(db_session)
        db_session.commit()

        resp1 = client.get(f"/api/runs/{run_a.id}/compare/{run_b.id}")
        resp2 = client.get(f"/api/runs/{run_a.id}/compare/{run_b.id}")
        assert resp1.headers.get("etag") == resp2.headers.get("etag")
