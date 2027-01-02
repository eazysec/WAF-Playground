"""Tests de non-régression pour l'endpoint /api/health — bloc watchdog.

Vérifie que les clés JSON retournées par health() sont cohérentes avec
chaque état du watchdog : HEALTHY, DEGRADED, STALE, UNKNOWN, absent.
"""
import json
import time
import pytest
from unittest.mock import patch
from fastapi.testclient import TestClient


@pytest.fixture()
def client():
    from backend.main import app
    return TestClient(app, raise_server_exceptions=True)


def _write_state(path, state, controls=None, offset_seconds=0):
    """Écrit un fichier watchdog-state.json dans tmp_path."""
    ts = time.time() - offset_seconds
    heartbeat_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts))
    payload = {
        "state": state,
        "heartbeat_at": heartbeat_at,
        "controls": controls or {},
        "actions_taken": [],
        "updated_at": heartbeat_at,
    }
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


class TestHealthWatchdogAbsent:
    def test_no_watchdog_key_when_file_missing(self, tmp_path, client):
        missing = tmp_path / "missing.json"
        with patch.dict("os.environ", {"WATCHDOG_STATE_FILE": str(missing)}):
            # Recharge le module pour prendre en compte la nouvelle variable d'env
            import importlib
            import backend.infrastructure.watchdog_state as ws_mod
            importlib.reload(ws_mod)
            resp = client.get("/api/health")
        assert resp.status_code == 200
        data = resp.json()
        assert "watchdog" not in data
        assert "isolation" not in data


class TestHealthWatchdogHealthy:
    def test_healthy_returns_status_healthy(self, tmp_path, client):
        p = _write_state(tmp_path / "state.json", "HEALTHY", controls={"GV-1": "PASS"})
        with patch("backend.api.routers.health.read_watchdog_state") as mock_rws:
            from backend.infrastructure.watchdog_state import WatchdogState
            mock_rws.return_value = WatchdogState(
                state="HEALTHY",
                heartbeat_at="2027-01-01T22:00:00Z",
                actions_taken=[],
                controls={"GV-1": "PASS"},
                updated_at="2027-01-01T22:00:00Z",
            )
            resp = client.get("/api/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["watchdog"]["status"] == "HEALTHY"
        assert data["watchdog"]["causes"] == []
        assert data["isolation"]["status"] == "HEALTHY"
        assert any(c["name"] == "GV-1" and c["result"] == "PASS" for c in data["isolation"]["checks"])

    def test_degraded_state(self, tmp_path, client):
        with patch("backend.api.routers.health.read_watchdog_state") as mock_rws:
            from backend.infrastructure.watchdog_state import WatchdogState
            mock_rws.return_value = WatchdogState(
                state="DEGRADED",
                heartbeat_at="2027-01-01T22:00:00Z",
                actions_taken=[],
                controls={"GV-10": "FAIL"},
                updated_at="2027-01-01T22:00:00Z",
            )
            resp = client.get("/api/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["watchdog"]["status"] == "DEGRADED"
        assert data["isolation"]["status"] == "DEGRADED"
        assert any(c["name"] == "GV-10" and c["result"] == "FAIL" for c in data["isolation"]["checks"])


class TestHealthWatchdogStale:
    def test_stale_state_returns_stale_not_unknown(self, client):
        """Régression principale : STALE doit apparaître comme STALE, pas UNKNOWN."""
        with patch("backend.api.routers.health.read_watchdog_state") as mock_rws:
            from backend.infrastructure.watchdog_state import WatchdogState
            mock_rws.return_value = WatchdogState(
                state="STALE",
                heartbeat_at="2027-01-01T18:00:00Z",
                actions_taken=["Heartbeat périmé"],
                controls={},
                updated_at=None,
            )
            resp = client.get("/api/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["watchdog"]["status"] == "STALE"
        assert "Heartbeat périmé" in data["watchdog"]["causes"]
        # Pas d'isolation block quand les contrôles sont vides
        assert "isolation" not in data

    def test_stale_no_isolation_block(self, client):
        """STALE sans contrôles → pas de bloc isolation dans la réponse."""
        with patch("backend.api.routers.health.read_watchdog_state") as mock_rws:
            from backend.infrastructure.watchdog_state import WatchdogState
            mock_rws.return_value = WatchdogState(
                state="STALE",
                heartbeat_at="2027-01-01T18:00:00Z",
                actions_taken=["Heartbeat périmé"],
                controls={},
                updated_at=None,
            )
            resp = client.get("/api/health")
        data = resp.json()
        assert "isolation" not in data


class TestHealthWatchdogUnknown:
    def test_unknown_state(self, client):
        with patch("backend.api.routers.health.read_watchdog_state") as mock_rws:
            from backend.infrastructure.watchdog_state import WatchdogState
            mock_rws.return_value = WatchdogState(
                state="UNKNOWN",
                heartbeat_at=None,
                actions_taken=["Fichier watchdog corrompu (JSON invalide)"],
                controls={},
                updated_at=None,
            )
            resp = client.get("/api/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["watchdog"]["status"] == "UNKNOWN"
        assert "isolation" not in data
