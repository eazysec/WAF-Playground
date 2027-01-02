"""Tests unitaires pour src/backend/infrastructure/watchdog_state.py."""
import json
import pathlib
import time
import pytest
from backend.infrastructure.watchdog_state import (
    WatchdogState, read_watchdog_state, STALE_THRESHOLD_S
)


class TestReadWatchdogStateAbsent:
    def test_returns_none_when_file_missing(self, tmp_path):
        result = read_watchdog_state(state_file=tmp_path / "missing.json")
        assert result is None


class TestReadWatchdogStateUnreadable:
    def test_returns_unknown_on_permission_error(self, tmp_path):
        p = tmp_path / "state.json"
        p.write_text('{"state":"HEALTHY"}')
        p.chmod(0o000)
        try:
            result = read_watchdog_state(state_file=p)
            assert result is not None
            assert result.state == "UNKNOWN"
        finally:
            p.chmod(0o644)

    def test_returns_unknown_on_invalid_json(self, tmp_path):
        p = tmp_path / "state.json"
        p.write_text("not json {{{")
        result = read_watchdog_state(state_file=p)
        assert result is not None
        assert result.state == "UNKNOWN"
        assert not result.is_fresh

    def test_returns_unknown_on_wrong_structure(self, tmp_path):
        p = tmp_path / "state.json"
        p.write_text("[1,2,3]")
        result = read_watchdog_state(state_file=p)
        assert result is not None
        assert result.state == "UNKNOWN"


class TestReadWatchdogStateStale:
    def _make_state(self, tmp_path, *, offset_seconds: int) -> pathlib.Path:
        """Crée un fichier watchdog avec heartbeat décalé de offset_seconds."""
        ts = time.time() - offset_seconds
        heartbeat_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts))
        p = tmp_path / "state.json"
        p.write_text(json.dumps({
            "state": "HEALTHY",
            "heartbeat_at": heartbeat_at,
            "controls": {"GV-1": "PASS"},
            "actions_taken": [],
            "updated_at": heartbeat_at,
        }))
        return p

    def test_returns_stale_when_heartbeat_too_old(self, tmp_path):
        p = self._make_state(tmp_path, offset_seconds=STALE_THRESHOLD_S + 30)
        result = read_watchdog_state(state_file=p)
        assert result is not None
        assert result.state == "STALE"
        assert result.heartbeat_at is not None
        assert not result.is_fresh

    def test_returns_fresh_when_heartbeat_recent(self, tmp_path):
        p = self._make_state(tmp_path, offset_seconds=30)
        result = read_watchdog_state(state_file=p)
        assert result is not None
        assert result.state == "HEALTHY"
        assert result.is_fresh

    def test_stale_has_empty_controls(self, tmp_path):
        """STALE ne doit pas exposer les contrôles (données trop anciennes)."""
        p = self._make_state(tmp_path, offset_seconds=STALE_THRESHOLD_S + 30)
        result = read_watchdog_state(state_file=p)
        assert result.controls == {}


class TestReadWatchdogStateHealthy:
    def _make_state(self, tmp_path, state="HEALTHY", controls=None):
        heartbeat_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        p = tmp_path / "state.json"
        p.write_text(json.dumps({
            "state": state,
            "heartbeat_at": heartbeat_at,
            "controls": controls or {"GV-1": "PASS", "GV-10": "PASS"},
            "actions_taken": [],
            "updated_at": heartbeat_at,
        }))
        return p

    def test_healthy_state(self, tmp_path):
        p = self._make_state(tmp_path, "HEALTHY")
        result = read_watchdog_state(state_file=p)
        assert result.state == "HEALTHY"
        assert result.is_fresh

    def test_degraded_is_fresh(self, tmp_path):
        """DEGRADED = contrôle non-critique fail, mais donnée fraîche et exploitable."""
        p = self._make_state(tmp_path, "DEGRADED", controls={"GV-10": "FAIL"})
        result = read_watchdog_state(state_file=p)
        assert result.state == "DEGRADED"
        assert result.is_fresh
        assert result.controls["GV-10"] == "FAIL"

    def test_failed_is_fresh(self, tmp_path):
        """FAILED = donnée fraîche, état critique."""
        p = self._make_state(tmp_path, "FAILED", controls={"GV-3": "FAIL"})
        result = read_watchdog_state(state_file=p)
        assert result.state == "FAILED"
        assert result.is_fresh

    def test_unknown_state_normalized(self, tmp_path):
        """État inconnu émis par le watchdog → normalisé en UNKNOWN."""
        heartbeat_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        p = tmp_path / "state.json"
        p.write_text(json.dumps({
            "state": "INVALID_STATE",
            "heartbeat_at": heartbeat_at,
            "controls": {},
            "actions_taken": [],
        }))
        result = read_watchdog_state(state_file=p)
        assert result.state == "UNKNOWN"

    def test_controls_invalid_values_normalized(self, tmp_path):
        heartbeat_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        p = tmp_path / "state.json"
        p.write_text(json.dumps({
            "state": "HEALTHY",
            "heartbeat_at": heartbeat_at,
            "controls": {"GV-1": "PASS", "GV-2": "INVALID", "GV-3": 42},
            "actions_taken": [],
        }))
        result = read_watchdog_state(state_file=p)
        assert result.controls["GV-1"] == "PASS"
        assert result.controls["GV-2"] == "UNKNOWN"
        assert "GV-3" not in result.controls  # int ignoré (pas str)


class TestWatchdogStateIsFresh:
    """Vérifie la cohérence de is_fresh avec state — ne peut jamais être incohérent."""

    @pytest.mark.parametrize("state,expected", [
        ("HEALTHY", True),
        ("DEGRADED", True),
        ("FAILED", True),
        ("STALE", False),
        ("UNKNOWN", False),
    ])
    def test_is_fresh_derived_from_state(self, state, expected):
        ws = WatchdogState(
            state=state, heartbeat_at=None, actions_taken=[], controls={}, updated_at=None
        )
        assert ws.is_fresh == expected


class TestWatchdogStateCustomThreshold:
    """Vérifie que le seuil de péremption est paramétrable (tests avec seuils courts)."""

    def test_custom_stale_threshold(self, tmp_path):
        heartbeat_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 10))
        p = tmp_path / "state.json"
        p.write_text(json.dumps({
            "state": "HEALTHY",
            "heartbeat_at": heartbeat_at,
            "controls": {},
            "actions_taken": [],
        }))
        result = read_watchdog_state(state_file=p, stale_threshold_s=5)
        assert result.state == "STALE"
