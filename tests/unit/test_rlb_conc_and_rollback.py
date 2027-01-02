"""
tests/unit/test_rlb_conc_and_rollback.py — TDD F-RLB-CONC + F-RLB-01

Couvre :
  F-RLB-CONC — Protections concurrentes
    - Rollback bloqué si INTENT en cours
    - Experiment start bloqué si INTENT en cours
    - Experiment start autorisé si aucune INTENT
    - Index unique partiel Alembic (stratégie pré-check)
    - IntegrityError DB-level : 2e INTENT insérée → IntegrityError levée
    - Exclusion maintenue pendant compensation : INTENT→FAILED_APP bloque nouvelle INTENT
      puis libère après commit

  F-RLB-01 — Rollback complet
    - rollback_params via _ALLOWED_PARAMS (toutes dimensions)
    - SDK custom_fragment: None → "" (watcher supprime z-93)
    - SDK custom_fragment: valeur → transmise telle quelle
    - SDK custom_fragment: absent → non inclus dans payload (idempotent)
    - SDK audit_engine: non-None → transmis
    - SDK audit_engine: None → non inclus dans payload
    - SDK rollback pré-F85 (sans audit_engine ni custom_fragment) → aucune erreur
    - Contrôle négatif : SDK sans custom_fragment ni autres params → ValueError
"""
from __future__ import annotations

import json
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError as SAIntegrityError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _make_modsec(volume_path: Path | None = None):
    from waf_sdk.adapters.modsecurity import ModSecurityAdapter
    return ModSecurityAdapter(
        base_url="http://waf:443",
        ca_bundle="",
        config_volume_path=volume_path,
    )


def _make_coraza(volume_path: Path | None = None):
    from waf_sdk.adapters.coraza import CorazaAdapter
    return CorazaAdapter(
        base_url="http://waf:443",
        ca_bundle="",
        config_volume_path=volume_path,
    )


def _read_payload(vol: Path) -> dict:
    return json.loads((vol / "config-request.json").read_text())


# ─────────────────────────────────────────────────────────────────────────────
# F-RLB-CONC — _get_pending_intent
# ─────────────────────────────────────────────────────────────────────────────

class TestGetPendingIntent:
    def test_returns_none_when_no_intent(self):
        from backend.api.routers.waf_config import _get_pending_intent
        db = MagicMock()
        db.query.return_value.filter.return_value.first.return_value = None
        assert _get_pending_intent(db) is None

    def test_returns_operation_when_intent_exists(self):
        from backend.api.routers.waf_config import _get_pending_intent
        op = MagicMock()
        op.id = "test-id-123"
        db = MagicMock()
        db.query.return_value.filter.return_value.first.return_value = op
        result = _get_pending_intent(db)
        assert result is op
        assert result.id == "test-id-123"


# ─────────────────────────────────────────────────────────────────────────────
# F-RLB-CONC — rollback bloqué par INTENT
# ─────────────────────────────────────────────────────────────────────────────

class TestRollbackBlockedByIntent:
    """Le rollback doit retourner HTTP 409 si une INTENT est en cours."""

    def _make_db_with_intent(self):
        intent_op = MagicMock()
        intent_op.id = "intent-op-456"
        db = MagicMock()

        def query_side_effect(model):
            from backend.infrastructure.db.models import WafTuningOperation, Run
            mock_q = MagicMock()
            if model is WafTuningOperation:
                mock_q.filter.return_value.first.return_value = intent_op
                mock_q.filter.return_value.order_by.return_value.first.return_value = None
                mock_q.filter.return_value.count.return_value = 0
            elif model is Run:
                mock_q.filter.return_value.count.return_value = 0
            return mock_q

        db.query.side_effect = query_side_effect
        return db

    @pytest.mark.asyncio
    async def test_rollback_returns_409_if_intent_in_progress(self):
        from backend.api.routers.waf_config import rollback_waf_config

        db = self._make_db_with_intent()
        request = MagicMock()

        response = await rollback_waf_config(request=request, db=db)

        assert response.status_code == 409
        body = json.loads(response.body)
        assert "intent-op-456" in body["detail"]

    @pytest.mark.asyncio
    async def test_rollback_checks_intent_before_looking_for_applied(self):
        """Le check INTENT doit précéder la recherche de la dernière APPLIED."""
        from backend.api.routers.waf_config import rollback_waf_config

        db = self._make_db_with_intent()
        request = MagicMock()

        response = await rollback_waf_config(request=request, db=db)
        # 409 — pas 404 (ce qui serait retourné si on cherchait APPLIED en premier)
        assert response.status_code == 409


# ─────────────────────────────────────────────────────────────────────────────
# F-RLB-CONC — experiment start bloqué par INTENT
# ─────────────────────────────────────────────────────────────────────────────

class TestExperimentStartBlockedByIntent:
    """start_experiment doit retourner HTTP 409 si une INTENT est en cours."""

    @pytest.mark.asyncio
    async def test_start_returns_409_if_intent_in_progress(self):
        from backend.api.routers.experiments import start_experiment
        from backend.infrastructure.db.models import WafTuningOperation

        intent_op = MagicMock()
        intent_op.id = "intent-exp-789"
        db = MagicMock()
        db.query.return_value.filter.return_value.first.return_value = intent_op

        response = await start_experiment(experiment_id="exp-001", db=db)

        assert response.status_code == 409
        body = json.loads(response.body)
        assert "intent-exp-789" in body["detail"]

    @pytest.mark.asyncio
    async def test_start_proceeds_if_no_intent(self):
        """start_experiment doit continuer normalement si aucune INTENT."""
        from backend.api.routers.experiments import start_experiment
        from backend.infrastructure.db.models import WafTuningOperation

        db = MagicMock()

        # _get_pending_intent returns None, _get_waf_uncertain returns None
        def query_side_effect(model):
            mock_q = MagicMock()
            if model is WafTuningOperation:
                mock_q.filter.return_value.first.return_value = None
                mock_q.filter.return_value.order_by.return_value.first.return_value = None
            return mock_q

        db.query.side_effect = query_side_effect

        # exp_repo.update_status → NotFoundError pour experiment inconnu
        from core.domain.exceptions import NotFoundError
        with patch("backend.api.routers.experiments.ExperimentRepository") as MockRepo:
            MockRepo.return_value.update_status.side_effect = NotFoundError("Experiment", "exp-999")
            response = await start_experiment(experiment_id="exp-999", db=db)

        # 404 (expérience non trouvée) — pas 409 (INTENT)
        assert response.status_code == 404


# ─────────────────────────────────────────────────────────────────────────────
# F-RLB-CONC — index unique partiel : stratégie pré-check migration
# ─────────────────────────────────────────────────────────────────────────────

class TestMigrationPrecheck:
    """Vérifie la logique de pré-check de la migration c5d6e7f8a9b0."""

    def _load_migration(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "migration_c5d6e7f8a9b0",
            Path(__file__).parents[2]
            / "src/backend/infrastructure/db/migrations/versions/c5d6e7f8a9b0_rlb_conc_unique_intent.py",
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def _index_was_created(self, bind) -> bool:
        """Vérifie que CREATE UNIQUE INDEX uq_one_intent a été appelé."""
        for call_args in bind.execute.call_args_list:
            arg = call_args[0][0] if call_args[0] else None
            if arg is not None and "uq_one_intent" in str(arg):
                return True
        return False

    def test_zero_intents_proceeds(self):
        mod = self._load_migration()
        bind = MagicMock()
        bind.execute.return_value.fetchall.return_value = []
        with patch("alembic.op.get_bind", return_value=bind):
            mod.upgrade()  # ne doit pas lever
        assert self._index_was_created(bind)

    def test_one_intent_warns_and_proceeds(self, caplog):
        import logging
        mod = self._load_migration()
        bind = MagicMock()
        bind.execute.return_value.fetchall.return_value = [
            ("op-stuck-1", "2027-01-01T00:00:00Z", "modsecurity")
        ]
        with patch("alembic.op.get_bind", return_value=bind):
            with caplog.at_level(logging.WARNING):
                mod.upgrade()  # ne doit pas lever
        assert any("op-stuck-1" in r.message for r in caplog.records)
        assert self._index_was_created(bind)

    def test_two_intents_raises(self):
        mod = self._load_migration()
        bind = MagicMock()
        bind.execute.return_value.fetchall.return_value = [
            ("op-1", "2027-01-01T00:00:00Z", "modsecurity"),
            ("op-2", "2027-01-01T00:01:00Z", "modsecurity"),
        ]
        with patch("alembic.op.get_bind", return_value=bind):
            with pytest.raises(RuntimeError, match="incohérence préexistante"):
                mod.upgrade()


# ─────────────────────────────────────────────────────────────────────────────
# F-RLB-01 — rollback_params via _ALLOWED_PARAMS
# ─────────────────────────────────────────────────────────────────────────────

class TestRollbackParams:
    """_ALLOWED_PARAMS doit couvrir toutes les dimensions dans rollback_params."""

    def test_all_allowed_params_are_restored_when_present(self):
        from backend.api.routers.waf_config import _ALLOWED_PARAMS
        snapshot_before = {
            "paranoia_level": 1,
            "exclusions": ["930130"],
            "rule_engine": "blocking",
            "inbound_anomaly_threshold": 5,
            "custom_fragment": "SecRule ...",
            "audit_engine": "On",
        }
        rollback_params = {k: snapshot_before[k] for k in _ALLOWED_PARAMS if k in snapshot_before}
        assert rollback_params == snapshot_before

    def test_partial_snapshot_only_present_keys_restored(self):
        from backend.api.routers.waf_config import _ALLOWED_PARAMS
        snapshot_before = {"paranoia_level": 2, "exclusions": []}
        rollback_params = {k: snapshot_before[k] for k in _ALLOWED_PARAMS if k in snapshot_before}
        assert rollback_params == {"paranoia_level": 2, "exclusions": []}
        assert "custom_fragment" not in rollback_params
        assert "audit_engine" not in rollback_params

    def test_no_extra_keys_beyond_allowed_params(self):
        from backend.api.routers.waf_config import _ALLOWED_PARAMS
        snapshot_before = {
            "paranoia_level": 3,
            "internal_flag": True,  # clé hors _ALLOWED_PARAMS
        }
        rollback_params = {k: snapshot_before[k] for k in _ALLOWED_PARAMS if k in snapshot_before}
        assert "internal_flag" not in rollback_params
        assert rollback_params == {"paranoia_level": 3}


# ─────────────────────────────────────────────────────────────────────────────
# F-RLB-01 — SDK custom_fragment sémantique
# ─────────────────────────────────────────────────────────────────────────────

class TestSdkCustomFragment:
    """custom_fragment : None → "", valeur → transmise, absent → non inclus."""

    @pytest.mark.parametrize("AdapterFactory", [_make_modsec, _make_coraza])
    def test_custom_fragment_none_writes_empty_string(self, AdapterFactory, tmp_path):
        """custom_fragment=None dans params → payload["custom_fragment"]="" → watcher efface z-93."""
        adapter = AdapterFactory(tmp_path)
        adapter.reload_config({"paranoia_level": 1, "custom_fragment": None})
        payload = _read_payload(tmp_path)
        assert "custom_fragment" in payload
        assert payload["custom_fragment"] == ""

    @pytest.mark.parametrize("AdapterFactory", [_make_modsec, _make_coraza])
    def test_custom_fragment_value_transmitted(self, AdapterFactory, tmp_path):
        """custom_fragment="SecRule ..." → payload["custom_fragment"]="SecRule ..."."""
        adapter = AdapterFactory(tmp_path)
        adapter.reload_config({"custom_fragment": "SecRule ARGS \"sql\" id:9999,block"})
        payload = _read_payload(tmp_path)
        assert payload["custom_fragment"] == "SecRule ARGS \"sql\" id:9999,block"

    @pytest.mark.parametrize("AdapterFactory", [_make_modsec, _make_coraza])
    def test_custom_fragment_absent_not_in_payload(self, AdapterFactory, tmp_path):
        """Clé custom_fragment absente de params → pas dans payload (idempotent)."""
        adapter = AdapterFactory(tmp_path)
        adapter.reload_config({"paranoia_level": 2})
        payload = _read_payload(tmp_path)
        assert "custom_fragment" not in payload

    @pytest.mark.parametrize("AdapterFactory", [_make_modsec, _make_coraza])
    def test_custom_fragment_empty_string_writes_empty(self, AdapterFactory, tmp_path):
        """custom_fragment="" → payload["custom_fragment"]="" (même effet que None)."""
        adapter = AdapterFactory(tmp_path)
        adapter.reload_config({"custom_fragment": ""})
        payload = _read_payload(tmp_path)
        assert "custom_fragment" in payload
        assert payload["custom_fragment"] == ""


# ─────────────────────────────────────────────────────────────────────────────
# F-RLB-01 — SDK audit_engine sémantique
# ─────────────────────────────────────────────────────────────────────────────

class TestSdkAuditEngine:
    """audit_engine : non-None → transmis, None → non inclus."""

    @pytest.mark.parametrize("AdapterFactory", [_make_modsec, _make_coraza])
    @pytest.mark.parametrize("mode", ["Off", "RelevantOnly", "On"])
    def test_audit_engine_valid_value_transmitted(self, AdapterFactory, mode, tmp_path):
        adapter = AdapterFactory(tmp_path)
        adapter.reload_config({"paranoia_level": 1, "audit_engine": mode})
        payload = _read_payload(tmp_path)
        assert payload["audit_engine"] == mode

    @pytest.mark.parametrize("AdapterFactory", [_make_modsec, _make_coraza])
    def test_audit_engine_none_not_in_payload(self, AdapterFactory, tmp_path):
        """audit_engine=None → clé absente du payload → z-95-audit.conf inchangé."""
        adapter = AdapterFactory(tmp_path)
        adapter.reload_config({"paranoia_level": 1, "audit_engine": None})
        payload = _read_payload(tmp_path)
        assert "audit_engine" not in payload

    @pytest.mark.parametrize("AdapterFactory", [_make_modsec, _make_coraza])
    def test_rollback_pre_f85_no_error(self, AdapterFactory, tmp_path):
        """Snapshot pré-F85 sans audit_engine ni custom_fragment → aucune erreur."""
        adapter = AdapterFactory(tmp_path)
        # Rollback vers snapshot pré-F85 : only paranoia_level + exclusions
        adapter.reload_config({"paranoia_level": 1, "exclusions": []})
        payload = _read_payload(tmp_path)
        assert payload["paranoia_level"] == 1
        assert "audit_engine" not in payload
        assert "custom_fragment" not in payload

    @pytest.mark.parametrize("AdapterFactory", [_make_modsec, _make_coraza])
    def test_custom_fragment_none_alone_does_not_raise(self, AdapterFactory, tmp_path):
        """custom_fragment=None seul → valide (rollback efface z-93). Ne lève pas ValueError."""
        adapter = AdapterFactory(tmp_path)
        adapter.reload_config({"custom_fragment": None})  # ne doit pas lever
        payload = _read_payload(tmp_path)
        assert payload["custom_fragment"] == ""

    @pytest.mark.parametrize("AdapterFactory", [_make_modsec, _make_coraza])
    def test_no_params_raises_value_error(self, AdapterFactory, tmp_path):
        """Contrôle négatif : dict vide → ValueError."""
        adapter = AdapterFactory(tmp_path)
        with pytest.raises(ValueError, match="au moins un paramètre"):
            adapter.reload_config({})

    @pytest.mark.parametrize("AdapterFactory", [_make_modsec, _make_coraza])
    def test_only_audit_engine_none_raises_value_error(self, AdapterFactory, tmp_path):
        """audit_engine=None seul → aucun param effectif → ValueError."""
        adapter = AdapterFactory(tmp_path)
        with pytest.raises(ValueError, match="au moins un paramètre"):
            adapter.reload_config({"audit_engine": None})


# ─────────────────────────────────────────────────────────────────────────────
# F-RLB-CONC — IntegrityError DB-level (index UNIQUE partiel réel)
# ─────────────────────────────────────────────────────────────────────────────

def _make_db_with_unique_index():
    """Crée une DB SQLite en mémoire avec le schéma réel + l'index partiel F-RLB-CONC."""
    from backend.infrastructure.db.models import Base, WafTuningOperation

    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    # Appliquer l'index partiel de la migration c5d6e7f8a9b0
    with engine.connect() as conn:
        conn.execute(text(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_one_intent "
            "ON waf_tuning_operations(status) WHERE status='INTENT'"
        ))
        conn.commit()
    return engine


class TestIntegrityErrorConcurrentApply:
    """Garantie DB-level : l'index UNIQUE partiel lève IntegrityError sur la 2e INTENT."""

    def test_second_intent_raises_integrity_error(self):
        """Insérer 2 lignes INTENT dans la même DB → IntegrityError sur la 2e."""
        from backend.infrastructure.db.models import WafTuningOperation

        engine = _make_db_with_unique_index()
        Session = sessionmaker(bind=engine)

        # 1ère INTENT — doit réussir
        s1 = Session()
        op1 = WafTuningOperation(
            status="INTENT",
            adapter_type="modsecurity-crs",
            params="{}",
            created_at="2027-01-03T00:00:00Z",
            updated_at="2027-01-03T00:00:00Z",
        )
        s1.add(op1)
        s1.commit()
        s1.close()

        # 2e INTENT — doit lever IntegrityError (index partiel)
        s2 = Session()
        op2 = WafTuningOperation(
            status="INTENT",
            adapter_type="modsecurity-crs",
            params="{}",
            created_at="2027-01-03T00:00:01Z",
            updated_at="2027-01-03T00:00:01Z",
        )
        s2.add(op2)
        with pytest.raises(SAIntegrityError):
            s2.commit()
        s2.rollback()
        s2.close()

    def test_failed_application_allows_new_intent(self):
        """Après transition INTENT→FAILED_APPLICATION + commit, une nouvelle INTENT est possible."""
        from backend.infrastructure.db.models import WafTuningOperation

        engine = _make_db_with_unique_index()
        Session = sessionmaker(bind=engine)

        # 1ère INTENT
        s = Session()
        op = WafTuningOperation(
            status="INTENT",
            adapter_type="modsecurity-crs",
            params="{}",
            created_at="2027-01-03T00:00:00Z",
            updated_at="2027-01-03T00:00:00Z",
        )
        s.add(op)
        s.commit()

        # Transition vers FAILED_APPLICATION (compensation)
        op.status = "FAILED_APPLICATION"
        op.updated_at = "2027-01-03T00:00:10Z"
        s.commit()
        s.close()

        # Nouvelle INTENT — doit réussir car l'index ne bloque plus FAILED_APPLICATION
        s2 = Session()
        op2 = WafTuningOperation(
            status="INTENT",
            adapter_type="modsecurity-crs",
            params="{}",
            created_at="2027-01-03T00:00:20Z",
            updated_at="2027-01-03T00:00:20Z",
        )
        s2.add(op2)
        s2.commit()  # ne doit pas lever
        count = s2.query(WafTuningOperation).filter(
            WafTuningOperation.status == "INTENT"
        ).count()
        assert count == 1
        s2.close()

    def test_intent_still_blocks_during_uncommitted_failed_application(self):
        """Contrôle négatif : tant que FAILED_APPLICATION n'est pas commité, l'index bloque.

        Simule le cas où la compensation s'exécute dans la même session
        (statut mis à jour en mémoire mais pas encore commité) :
        une 2e session tentant un INSERT INTENT doit être rejetée.
        """
        from backend.infrastructure.db.models import WafTuningOperation

        engine = _make_db_with_unique_index()
        Session = sessionmaker(bind=engine)

        # 1ère session : INTENT commité
        s1 = Session()
        op = WafTuningOperation(
            status="INTENT",
            adapter_type="modsecurity-crs",
            params="{}",
            created_at="2027-01-03T00:00:00Z",
            updated_at="2027-01-03T00:00:00Z",
        )
        s1.add(op)
        s1.commit()

        # Transition en mémoire dans s1 (non commité)
        op.status = "FAILED_APPLICATION"
        # NE PAS commiter ici

        # 2e session : tente un INSERT INTENT → doit lever IntegrityError
        # (la 1ère ligne est toujours INTENT en DB côté persisté)
        s2 = Session()
        op2 = WafTuningOperation(
            status="INTENT",
            adapter_type="modsecurity-crs",
            params="{}",
            created_at="2027-01-03T00:00:05Z",
            updated_at="2027-01-03T00:00:05Z",
        )
        s2.add(op2)
        with pytest.raises(SAIntegrityError):
            s2.commit()
        s2.rollback()
        s2.close()
        s1.rollback()
        s1.close()
