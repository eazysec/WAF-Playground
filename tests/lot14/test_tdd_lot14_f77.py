"""
tests/lot14/test_tdd_lot14_f77.py — Tests TDD F77 (sémantique data_completeness).

Périmètre :
- _completeness() : nouvelle sémantique (partial, unknown, incomplete)
- Priorités : pertes effectives > run en cours > WAF applicable > WAF non applicable
- adapter_type fourni vs fallback sur curseur audit
- Chemins A/B/C : modsecurity-crs, coraza-crs, no-waf
"""
from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.infrastructure.db.models import (
    Base, CollectorCursor, NormalizedEvent, Observation, Run, TestExecution,
)
from backend.services.run_evaluation import _completeness


def _make_engine():
    engine = create_engine("sqlite://", poolclass=StaticPool,
                           connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    return engine


def _add_run(db, adapter_type="modsecurity-crs", status="COMPLETED", frozen=True):
    db.add(Run(id="run", campaign_id="run", adapter_type=adapter_type,
               status=status, collector_frozen=frozen))


def _add_audit_cursor(db, finalized=True, dropped=0, drop_reason=None):
    db.add(CollectorCursor(run_id="run", adapter_instance_id="x", source_name="audit",
                           cursor_value="", dropped_count=dropped,
                           drop_reason=drop_reason, finalized=finalized))


def _add_waf_event(db):
    """Ajoute une TestExecution + NormalizedEvent liés au run."""
    db.add(TestExecution(id="exec", run_id="run", campaign_run_id=None,
                         correlation_id="corr-waf", sequence_number=1,
                         started_at="2026-01-01"))
    db.add(NormalizedEvent(id="ev", test_execution_id="exec", run_id="run",
                           event_type="rule_match", verdict="unknown",
                           normalized_at="2026-01-01"))


def _add_target_event(db):
    """Ajoute une TestExecution + Observation HTTP (target_asgi) liée au run."""
    db.add(TestExecution(id="exec-t", run_id="run", campaign_run_id=None,
                         correlation_id="corr-target", sequence_number=1,
                         started_at="2026-01-01"))
    db.add(Observation(id="obs", test_execution_id="exec-t", observer_type="target_asgi",
                       observed_at="2026-01-01"))


# ── Priorité 1 : pertes effectives (dropped > 0 ou drop_reason) ──────────────

class TestCompletenessDropsAlwaysPartial:
    def test_dropped_count_partial_even_when_frozen(self):
        engine = _make_engine()
        with Session(engine) as db, db.begin():
            _add_run(db, frozen=True)
            _add_audit_cursor(db, dropped=2, finalized=True)
        with Session(engine) as db:
            result = _completeness(db, "run", adapter_type="modsecurity-crs")
        assert result["data_completeness"] == "partial"
        assert result["dropped_count"] == 2
        assert result["drop_reasons"] == []

    def test_drop_reason_alone_triggers_partial(self):
        engine = _make_engine()
        with Session(engine) as db, db.begin():
            _add_run(db, frozen=True)
            _add_audit_cursor(db, dropped=0, drop_reason="rotation", finalized=True)
        with Session(engine) as db:
            result = _completeness(db, "run", adapter_type="modsecurity-crs")
        assert result["data_completeness"] == "partial"
        assert result["drop_reasons"] == ["rotation"]

    def test_drops_when_not_frozen_still_partial(self):
        engine = _make_engine()
        with Session(engine) as db, db.begin():
            _add_run(db, frozen=False, status="RUNNING")
            db.add(CollectorCursor(run_id="run", adapter_instance_id="x", source_name="audit",
                                   cursor_value="", dropped_count=1))
        with Session(engine) as db:
            result = _completeness(db, "run", adapter_type="modsecurity-crs")
        assert result["data_completeness"] == "partial"


# ── Priorité 2 : run non gelé (not frozen) ───────────────────────────────────

class TestCompletenessNotFrozen:
    def test_running_no_drops_is_unknown(self):
        engine = _make_engine()
        with Session(engine) as db, db.begin():
            _add_run(db, frozen=False, status="RUNNING")
        with Session(engine) as db:
            result = _completeness(db, "run", adapter_type="modsecurity-crs")
        assert result["data_completeness"] == "unknown"
        assert result["dropped_count"] == 0
        assert result["drop_reasons"] == []


# ── Priorité 3 : frozen, WAF applicable ──────────────────────────────────────

class TestCompletenessFrozenWafApplicable:
    def test_frozen_finalized_audit_with_waf_events_is_unknown(self):
        """Cas nominal : curseur finalisé + événements WAF → unknown (pas partial)."""
        engine = _make_engine()
        with Session(engine) as db, db.begin():
            _add_run(db, frozen=True)
            _add_audit_cursor(db, finalized=True)
            _add_waf_event(db)
        with Session(engine) as db:
            result = _completeness(db, "run", adapter_type="modsecurity-crs")
        assert result["data_completeness"] == "unknown"

    def test_frozen_finalized_audit_with_target_events_only_is_unknown(self):
        """Curseur finalisé + observations cible (sans événement WAF) → unknown."""
        engine = _make_engine()
        with Session(engine) as db, db.begin():
            _add_run(db, frozen=True)
            _add_audit_cursor(db, finalized=True)
            _add_target_event(db)
        with Session(engine) as db:
            result = _completeness(db, "run", adapter_type="modsecurity-crs")
        assert result["data_completeness"] == "unknown"

    def test_frozen_finalized_audit_no_events_is_incomplete(self):
        """Curseur finalisé mais aucun événement → incomplete."""
        engine = _make_engine()
        with Session(engine) as db, db.begin():
            _add_run(db, frozen=True)
            _add_audit_cursor(db, finalized=True)
        with Session(engine) as db:
            result = _completeness(db, "run", adapter_type="modsecurity-crs")
        assert result["data_completeness"] == "incomplete"

    def test_frozen_not_finalized_audit_is_incomplete(self):
        """Curseur présent mais non finalisé → incomplete."""
        engine = _make_engine()
        with Session(engine) as db, db.begin():
            _add_run(db, frozen=True)
            _add_audit_cursor(db, finalized=False)
        with Session(engine) as db:
            result = _completeness(db, "run", adapter_type="modsecurity-crs")
        assert result["data_completeness"] == "incomplete"

    def test_frozen_no_cursors_waf_applicable_is_incomplete(self):
        """Aucun curseur, WAF applicable → incomplete."""
        engine = _make_engine()
        with Session(engine) as db, db.begin():
            _add_run(db, frozen=True)
        with Session(engine) as db:
            result = _completeness(db, "run", adapter_type="modsecurity-crs")
        assert result["data_completeness"] == "incomplete"

    def test_coraza_also_waf_applicable(self):
        """coraza-crs est aussi WAF applicable."""
        engine = _make_engine()
        with Session(engine) as db, db.begin():
            _add_run(db, adapter_type="coraza-crs", frozen=True)
            _add_audit_cursor(db, finalized=True)
            _add_waf_event(db)
        with Session(engine) as db:
            result = _completeness(db, "run", adapter_type="coraza-crs")
        assert result["data_completeness"] == "unknown"


# ── Priorité 4 : frozen, WAF non applicable ───────────────────────────────────

class TestCompletenessFrozenNoWaf:
    def test_no_waf_with_http_events_is_unknown(self):
        """no-waf + observations HTTP → unknown (collecte valide sans WAF)."""
        engine = _make_engine()
        with Session(engine) as db, db.begin():
            _add_run(db, adapter_type="no-waf", frozen=True)
            _add_target_event(db)
        with Session(engine) as db:
            result = _completeness(db, "run", adapter_type="no-waf")
        assert result["data_completeness"] == "unknown"

    def test_no_waf_no_events_is_incomplete(self):
        """no-waf + aucune observation → incomplete."""
        engine = _make_engine()
        with Session(engine) as db, db.begin():
            _add_run(db, adapter_type="no-waf", frozen=True)
        with Session(engine) as db:
            result = _completeness(db, "run", adapter_type="no-waf")
        assert result["data_completeness"] == "incomplete"


# ── Fallback adapter_type=None ────────────────────────────────────────────────

class TestCompletenessAdapterTypeFallback:
    def test_no_adapter_type_audit_cursor_waf_applicable_with_events_is_unknown(self):
        """adapter_type=None, curseur audit → WAF applicable → événements → unknown."""
        engine = _make_engine()
        with Session(engine) as db, db.begin():
            _add_run(db, frozen=True)
            _add_audit_cursor(db, finalized=True)
            _add_waf_event(db)
        with Session(engine) as db:
            result = _completeness(db, "run")  # adapter_type=None
        assert result["data_completeness"] == "unknown"

    def test_no_adapter_type_audit_cursor_no_events_is_incomplete(self):
        """adapter_type=None, curseur audit → WAF applicable → pas d'événements → incomplete."""
        engine = _make_engine()
        with Session(engine) as db, db.begin():
            _add_run(db, frozen=True)
            _add_audit_cursor(db, finalized=True)
        with Session(engine) as db:
            result = _completeness(db, "run")
        assert result["data_completeness"] == "incomplete"

    def test_no_adapter_type_no_audit_cursor_with_target_events_is_unknown(self):
        """adapter_type=None, pas de curseur audit → WAF non applicable → HTTP obs → unknown."""
        engine = _make_engine()
        with Session(engine) as db, db.begin():
            _add_run(db, frozen=True)
            _add_target_event(db)
        with Session(engine) as db:
            result = _completeness(db, "run")
        assert result["data_completeness"] == "unknown"

    def test_no_adapter_type_no_cursors_no_events_is_incomplete(self):
        """adapter_type=None, aucun curseur, aucun événement → incomplete."""
        engine = _make_engine()
        with Session(engine) as db, db.begin():
            _add_run(db, frozen=True)
        with Session(engine) as db:
            result = _completeness(db, "run")
        assert result["data_completeness"] == "incomplete"
