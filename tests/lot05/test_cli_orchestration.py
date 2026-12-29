"""
tests/lot05/test_cli_orchestration.py — TDD T-05-D : CLI orchestration LOT-05.

Périmètre :
- waf experiment status <id> → affiche l'état (mock httpx)
- waf adapter switch modsecurity-crs → écrit .waf-adapter.env
- waf adapter switch suivi de switch différent → fichier mis à jour
- waf experiment start <id> --dry-run → affiche actions sans exécuter, ne crée pas de fichier
- waf checkpoint list → affiche les checkpoints (mock httpx)
- waf reset target --dry-run → affiche sans exécuter
- waf env status → affiche healthy/needs-verification
"""
from __future__ import annotations

import os
import sys
import pathlib
import unittest.mock as mock
from unittest.mock import MagicMock, patch

import pytest
from typer.testing import CliRunner

# Ajout du répertoire src au path pour importer le module CLI
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent.parent / "src"))

from cli.main import app

runner = CliRunner(mix_stderr=False)


# ── Helpers mock httpx ────────────────────────────────────────────────────────

def _mock_httpx_get(url: str, **kwargs):
    """Simule httpx.get selon l'URL demandée."""
    resp = MagicMock()
    resp.is_success = True
    if "/api/experiments/" in url:
        resp.status_code = 200
        resp.json.return_value = {
            "id": "exp-001",
            "name": "Test Exp",
            "status": "RUNNING",
            "runs": [
                {
                    "id": "run-001",
                    "adapter_type": "modsecurity-crs",
                    "status": "PENDING",
                    "experiment_order": 0,
                }
            ],
        }
    elif "/api/checkpoints" in url:
        resp.status_code = 200
        resp.json.return_value = [
            {
                "id": "cp-001",
                "name": "factory-default",
                "role": "factory",
                "protected": True,
            },
            {
                "id": "cp-002",
                "name": "user-cp",
                "role": "user",
                "protected": False,
            },
        ]
    elif "/api/resets/status" in url:
        resp.status_code = 200
        resp.json.return_value = {"status": "healthy", "activeRuns": 0}
    elif "/api/waf/health" in url:
        resp.status_code = 200
        resp.json.return_value = {"ok": True, "status": "healthy", "adapter_type": "modsecurity-crs"}
    elif "/api/adapters" in url:
        resp.status_code = 200
        resp.json.return_value = {
            "items": [
                {
                    "name": "modsecurity",
                    "adapter_type": "modsecurity-crs",
                    "version": "3.3.0",
                }
            ],
            "total": 1,
        }
    else:
        resp.status_code = 200
        resp.json.return_value = {}
    return resp


def _mock_httpx_post(url: str, **kwargs):
    resp = MagicMock()
    resp.is_success = True
    resp.status_code = 200
    resp.json.return_value = {"ok": True}
    return resp


# ── Tests experiment status ───────────────────────────────────────────────────

def test_experiment_status_affiche_etat(monkeypatch, tmp_path):
    monkeypatch.setenv("WAF_BACKEND_URL", "http://test-backend:8000")
    monkeypatch.setenv("WAF_PROJECT_DIR", str(tmp_path))

    with patch("cli.main.httpx.get", side_effect=_mock_httpx_get):
        result = runner.invoke(app, ["experiment", "status", "exp-001"])

    assert result.exit_code == 0
    assert "exp-001" in result.output
    assert "RUNNING" in result.output
    assert "run-001" in result.output


def test_experiment_status_affiche_runs(monkeypatch, tmp_path):
    monkeypatch.setenv("WAF_BACKEND_URL", "http://test-backend:8000")
    monkeypatch.setenv("WAF_PROJECT_DIR", str(tmp_path))

    with patch("cli.main.httpx.get", side_effect=_mock_httpx_get):
        result = runner.invoke(app, ["experiment", "status", "exp-001"])

    assert "modsecurity-crs" in result.output
    assert "PENDING" in result.output


# ── Tests adapter switch ──────────────────────────────────────────────────────

def test_adapter_switch_cree_fichier(monkeypatch, tmp_path):
    """waf adapter switch modsecurity-crs → crée .waf-adapter.env avec le bon contenu."""
    monkeypatch.setenv("WAF_PROJECT_DIR", str(tmp_path))
    monkeypatch.setenv("WAF_BACKEND_URL", "http://test-backend:8000")

    with patch("cli.main.subprocess.run") as mock_proc, \
         patch("cli.main.httpx.get", side_effect=_mock_httpx_get):
        mock_proc.return_value = MagicMock(returncode=0, stderr="")
        result = runner.invoke(app, ["adapter", "switch", "modsecurity-crs"])

    assert result.exit_code == 0
    env_file = tmp_path / ".waf-adapter.env"
    assert env_file.exists()
    content = env_file.read_text()
    assert "WAF_ADAPTER_TYPE=modsecurity-crs" in content


def test_adapter_switch_met_a_jour_fichier(monkeypatch, tmp_path):
    """2 appels successifs avec adaptateurs différents → fichier mis à jour."""
    monkeypatch.setenv("WAF_PROJECT_DIR", str(tmp_path))
    monkeypatch.setenv("WAF_BACKEND_URL", "http://test-backend:8000")

    with patch("cli.main.subprocess.run") as mock_proc, \
         patch("cli.main.httpx.get", side_effect=_mock_httpx_get):
        mock_proc.return_value = MagicMock(returncode=0, stderr="")
        runner.invoke(app, ["adapter", "switch", "modsecurity-crs"])
        env_file = tmp_path / ".waf-adapter.env"
        assert "modsecurity-crs" in env_file.read_text()

        runner.invoke(app, ["adapter", "switch", "coraza-crs"])
        content = env_file.read_text()
        assert "WAF_ADAPTER_TYPE=coraza-crs" in content
        assert "modsecurity-crs" not in content


def test_adapter_switch_appelle_compose_up(monkeypatch, tmp_path):
    """waf adapter switch → appelle docker compose up -d --pull never --no-build waf."""
    monkeypatch.setenv("WAF_PROJECT_DIR", str(tmp_path))
    monkeypatch.setenv("WAF_BACKEND_URL", "http://test-backend:8000")

    def _mock_get_coraza(url: str, **kwargs):
        """Mock adapté : /api/waf/health retourne l'adaptateur demandé (coraza-crs)."""
        resp = MagicMock()
        resp.is_success = True
        if "/api/resets/status" in url:
            resp.status_code = 200
            resp.json.return_value = {"status": "healthy", "activeRuns": 0}
        elif "/api/waf/health" in url:
            resp.status_code = 200
            resp.json.return_value = {"ok": True, "status": "healthy", "adapter_type": "coraza-crs"}
        else:
            resp.status_code = 200
            resp.json.return_value = {}
        return resp

    with patch("cli.main.subprocess.run") as mock_proc, \
         patch("cli.main.httpx.get", side_effect=_mock_get_coraza):
        mock_proc.return_value = MagicMock(returncode=0, stderr="")
        result = runner.invoke(app, ["adapter", "switch", "coraza-crs"])

    assert result.exit_code == 0
    mock_proc.assert_called_once()
    cmd = mock_proc.call_args[0][0]
    assert cmd == ["docker", "compose", "up", "-d", "--pull", "never", "--no-build", "waf"]


def test_adapter_switch_dry_run_pas_compose(monkeypatch, tmp_path):
    """waf adapter switch --dry-run → affiche actions, n'appelle pas subprocess."""
    monkeypatch.setenv("WAF_PROJECT_DIR", str(tmp_path))

    with patch("cli.main.subprocess.run") as mock_proc:
        result = runner.invoke(app, ["adapter", "switch", "modsecurity-crs", "--dry-run"])

    assert result.exit_code == 0
    assert "dry-run" in result.output.lower() or "[dry-run]" in result.output
    mock_proc.assert_not_called()


# ── Tests experiment start --dry-run ─────────────────────────────────────────

def test_experiment_start_refuses_unverified_capabilities(monkeypatch, tmp_path):
    monkeypatch.setenv("WAF_PROJECT_DIR", str(tmp_path))
    with patch("cli.main.httpx.get", side_effect=_mock_httpx_get), \
         patch("cli.main._wait_for_waf_healthcheck", return_value=True), \
         patch("subprocess.run", return_value=MagicMock(returncode=0)), \
         patch("cli.main.httpx.post", return_value=MagicMock(is_success=False)) as post:
        result = runner.invoke(app, ["experiment", "start", "exp-001"])

    assert result.exit_code == 1
    assert "Capacités requises non vérifiées" in result.stderr
    post.assert_not_called()


def test_experiment_start_dry_run_affiche_actions(monkeypatch, tmp_path):
    """--dry-run : affiche les actions, ne crée pas .waf-adapter.env."""
    monkeypatch.setenv("WAF_BACKEND_URL", "http://test-backend:8000")
    monkeypatch.setenv("WAF_PROJECT_DIR", str(tmp_path))

    with patch("cli.main.httpx.get", side_effect=_mock_httpx_get):
        result = runner.invoke(app, ["experiment", "start", "exp-001", "--dry-run"])

    assert result.exit_code == 0
    # Doit afficher des actions dry-run
    assert "dry-run" in result.output.lower() or "[dry-run]" in result.output


def test_experiment_start_dry_run_ne_cree_pas_fichier(monkeypatch, tmp_path):
    """--dry-run ne doit pas créer .waf-adapter.env."""
    monkeypatch.setenv("WAF_BACKEND_URL", "http://test-backend:8000")
    monkeypatch.setenv("WAF_PROJECT_DIR", str(tmp_path))

    with patch("cli.main.httpx.get", side_effect=_mock_httpx_get):
        runner.invoke(app, ["experiment", "start", "exp-001", "--dry-run"])

    env_file = tmp_path / ".waf-adapter.env"
    assert not env_file.exists()


# ── Tests checkpoint list ─────────────────────────────────────────────────────

def test_checkpoint_list_affiche_checkpoints(monkeypatch, tmp_path):
    """waf checkpoint list → affiche les checkpoints."""
    monkeypatch.setenv("WAF_BACKEND_URL", "http://test-backend:8000")
    monkeypatch.setenv("WAF_PROJECT_DIR", str(tmp_path))

    with patch("cli.main.httpx.get", side_effect=_mock_httpx_get):
        result = runner.invoke(app, ["checkpoint", "list"])

    assert result.exit_code == 0
    assert "cp-001" in result.output
    assert "factory-default" in result.output
    assert "user-cp" in result.output


def test_checkpoint_list_affiche_roles(monkeypatch, tmp_path):
    monkeypatch.setenv("WAF_BACKEND_URL", "http://test-backend:8000")

    with patch("cli.main.httpx.get", side_effect=_mock_httpx_get):
        result = runner.invoke(app, ["checkpoint", "list"])

    assert "factory" in result.output
    assert "user" in result.output


# ── Tests reset target --dry-run ──────────────────────────────────────────────

def test_reset_target_dry_run_affiche_sans_executer(monkeypatch, tmp_path):
    """waf reset target --dry-run → affiche l'action sans poster au backend."""
    monkeypatch.setenv("WAF_BACKEND_URL", "http://test-backend:8000")

    with patch("cli.main.httpx.post") as mock_post:
        result = runner.invoke(app, ["reset", "target", "--dry-run"])

    assert result.exit_code == 0
    assert "dry-run" in result.output.lower() or "[dry-run]" in result.output
    # Aucun POST ne doit avoir été envoyé
    mock_post.assert_not_called()


def test_reset_target_dry_run_pas_de_post(monkeypatch, tmp_path):
    monkeypatch.setenv("WAF_BACKEND_URL", "http://test-backend:8000")

    with patch("cli.main.httpx.post") as mock_post:
        runner.invoke(app, ["reset", "target", "--dry-run"])

    mock_post.assert_not_called()


# ── Tests env status ──────────────────────────────────────────────────────────

def test_env_status_affiche_healthy(monkeypatch, tmp_path):
    """waf env status → affiche healthy."""
    monkeypatch.setenv("WAF_BACKEND_URL", "http://test-backend:8000")

    with patch("cli.main.httpx.get", side_effect=_mock_httpx_get):
        result = runner.invoke(app, ["reset", "status"])

    assert result.exit_code == 0
    assert "healthy" in result.output.lower()


def test_env_status_needs_verification(monkeypatch, tmp_path):
    """waf env status → affiche needs-verification."""
    monkeypatch.setenv("WAF_BACKEND_URL", "http://test-backend:8000")

    def mock_get_nv(url, **kwargs):
        resp = MagicMock()
        resp.is_success = True
        resp.status_code = 200
        resp.json.return_value = {"status": "needs-verification"}
        return resp

    with patch("cli.main.httpx.get", side_effect=mock_get_nv):
        result = runner.invoke(app, ["reset", "status"])

    assert result.exit_code == 0
    assert "needs-verification" in result.output


# ── Tests checkpoint restore --dry-run ───────────────────────────────────────

def test_checkpoint_restore_dry_run_ne_poste_pas(monkeypatch, tmp_path):
    """waf checkpoint restore <id> --dry-run → affiche sans poster."""
    monkeypatch.setenv("WAF_BACKEND_URL", "http://test-backend:8000")

    with patch("cli.main.httpx.post") as mock_post:
        result = runner.invoke(app, ["checkpoint", "restore", "cp-001", "--dry-run"])

    assert result.exit_code == 0
    assert "[dry-run]" in result.output
    mock_post.assert_not_called()


def test_adapter_switch_bloque_si_env_needs_verification(monkeypatch, tmp_path):
    """adapter switch est refusé si l'environnement est en needs-verification."""
    monkeypatch.setenv("WAF_PROJECT_DIR", str(tmp_path))
    monkeypatch.setenv("WAF_BACKEND_URL", "http://test-backend:8000")

    def mock_get_nv(url, **kwargs):
        resp = MagicMock()
        resp.is_success = True
        resp.status_code = 200
        if "/api/resets/status" in url:
            resp.json.return_value = {"status": "needs-verification"}
        else:
            resp.json.return_value = {}
        return resp

    with patch("cli.main.subprocess.run") as mock_proc, \
         patch("cli.main.httpx.get", side_effect=mock_get_nv):
        mock_proc.return_value = MagicMock(returncode=0, stderr="")
        result = runner.invoke(app, ["adapter", "switch", "modsecurity-crs"])

    assert result.exit_code != 0
    mock_proc.assert_not_called()


def test_adapter_switch_aborts_if_status_connection_fails(monkeypatch, tmp_path):
    """adapter switch aborte (exit != 0) si la vérification d'état backend échoue."""
    monkeypatch.setenv("WAF_PROJECT_DIR", str(tmp_path))
    monkeypatch.setenv("WAF_BACKEND_URL", "http://test-backend:8000")

    import httpx as _httpx
    with patch("cli.main.httpx.get", side_effect=_httpx.ConnectError("refused")):
        result = runner.invoke(app, ["adapter", "switch", "modsecurity-crs"])

    assert result.exit_code != 0


def test_adapter_switch_bloque_si_runs_actifs(monkeypatch, tmp_path):
    """adapter switch aborte (exit != 0) si des runs sont actifs."""
    monkeypatch.setenv("WAF_PROJECT_DIR", str(tmp_path))
    monkeypatch.setenv("WAF_BACKEND_URL", "http://test-backend:8000")

    def mock_get_active(url, **kwargs):
        resp = MagicMock()
        resp.is_success = True
        resp.status_code = 200
        if "/api/resets/status" in url:
            resp.json.return_value = {"status": "healthy", "activeRuns": 1}
        else:
            resp.json.return_value = {}
        return resp

    with patch("cli.main.httpx.get", side_effect=mock_get_active):
        result = runner.invoke(app, ["adapter", "switch", "modsecurity-crs"])

    assert result.exit_code != 0
