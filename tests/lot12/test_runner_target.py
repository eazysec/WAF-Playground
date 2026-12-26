"""
tests/lot12/test_runner_target.py — Tests TDD LOT-12 : runner multi-target.

Périmètre :
- _execute_scenario_request avec waf_vhost="juice-shop" : Host envoyé = "juice-shop",
  le header Host apprenant est absent
- _execute_scenario_request avec waf_vhost=None : headers apprenant préservés
- Validation baseline_url non autorisée → exception, pas de fallback
- execute_run avec baseline_url non autorisée → retourne [] et marque FAILED
"""
from __future__ import annotations

from unittest.mock import MagicMock, patch, call

import pytest


# ── Import conditionnel httpx ─────────────────────────────────────────────────

try:
    import httpx
    _HTTPX_AVAILABLE = True
except ImportError:
    _HTTPX_AVAILABLE = False

pytestmark = pytest.mark.skipif(not _HTTPX_AVAILABLE, reason="httpx absent")


import runner.runner_lot05 as _runner_mod
from runner.runner_lot05 import (
    _execute_scenario_request,
    _validate_baseline_url,
    _load_baseline_urls,
    _build_scenario_result,
    execute_run,
    BASELINE_URL,
)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _make_mock_response(status_code: int = 200, content: bytes = b"ok") -> MagicMock:
    resp = MagicMock()
    resp.status_code = status_code
    resp.content = content
    resp.headers = {}
    return resp


def _make_scenario(method: str = "GET", path: str = "/", headers: dict | None = None) -> dict:
    return {
        "id": "sc-1",
        "method": method,
        "path": path,
        "headers": headers or {},
        "body": None,
        "classification": "test",
    }


# ── Tests _execute_scenario_request ───────────────────────────────────────────

class TestExecuteScenarioRequestHostHeader:
    @patch("runner.runner_lot05._validate_url")
    def test_waf_vhost_injects_host_header(self, mock_validate):
        """waf_vhost='juice-shop' : le header Host envoyé est 'juice-shop'."""
        client = MagicMock()
        mock_resp = _make_mock_response(200)
        client.request.return_value = mock_resp

        scenario = _make_scenario(headers={"Host": "attacker.com", "X-Custom": "val"})
        _execute_scenario_request(client, "https://waf:443", scenario, waf_vhost="juice-shop")

        call_kwargs = client.request.call_args
        sent_headers = call_kwargs.kwargs.get("headers") or call_kwargs.args[2] if len(call_kwargs.args) > 2 else call_kwargs.kwargs.get("headers", {})
        # En cas de positional args, récupérer depuis kwargs
        if call_kwargs.kwargs:
            sent_headers = call_kwargs.kwargs.get("headers", {})
        else:
            sent_headers = {}

        # Récupérer depuis l'appel client.request
        actual_call = client.request.call_args
        headers_sent = actual_call[1].get("headers") if actual_call[1] else actual_call[0][3] if len(actual_call[0]) > 3 else {}

        assert headers_sent.get("Host") == "juice-shop", (
            f"Host header attendu 'juice-shop', obtenu {headers_sent!r}"
        )

    @patch("runner.runner_lot05._validate_url")
    def test_waf_vhost_removes_learner_host(self, mock_validate):
        """waf_vhost fourni : le header Host de l'apprenant est supprimé avant injection."""
        client = MagicMock()
        client.request.return_value = _make_mock_response()

        scenario = _make_scenario(headers={"host": "malicious.example.com", "Accept": "text/plain"})
        _execute_scenario_request(client, "https://waf:443", scenario, waf_vhost="juice-shop")

        actual_call = client.request.call_args
        headers_sent = actual_call[1].get("headers") or {}
        # Vérifier qu'il n'y a pas de header host/Host avec la valeur originale
        host_values = [v for k, v in headers_sent.items() if k.lower() == "host"]
        assert "malicious.example.com" not in host_values

    @patch("runner.runner_lot05._validate_url")
    def test_no_waf_vhost_preserves_learner_headers(self, mock_validate):
        """waf_vhost=None : les headers de l'apprenant sont préservés tels quels."""
        client = MagicMock()
        client.request.return_value = _make_mock_response()

        scenario = _make_scenario(headers={"Host": "myapp.local", "X-Custom": "original"})
        _execute_scenario_request(client, "https://target-baseline:8001", scenario, waf_vhost=None)

        actual_call = client.request.call_args
        headers_sent = actual_call[1].get("headers") or {}
        assert headers_sent.get("Host") == "myapp.local"
        assert headers_sent.get("X-Custom") == "original"

    @patch("runner.runner_lot05._validate_url")
    def test_waf_vhost_none_with_no_host_header(self, mock_validate):
        """waf_vhost=None sans header Host apprenant : pas d'injection."""
        client = MagicMock()
        client.request.return_value = _make_mock_response()

        scenario = _make_scenario(headers={})
        _execute_scenario_request(client, "https://target-baseline:8001", scenario, waf_vhost=None)

        actual_call = client.request.call_args
        headers_sent = actual_call[1].get("headers") or {}
        assert "Host" not in headers_sent


# ── Tests _validate_baseline_url ─────────────────────────────────────────────

class TestValidateBaselineUrl:
    def test_allowed_url_passes(self):
        """Une URL dans la whitelist ne lève pas d'exception."""
        allowed = {"http://target-baseline:8001", "http://juice-shop-baseline:3000"}
        # Ne doit pas lever
        _validate_baseline_url("http://target-baseline:8001", allowed)

    def test_disallowed_url_raises(self):
        """Une URL hors whitelist lève ValueError."""
        allowed = {"http://target-baseline:8001"}
        with pytest.raises(ValueError, match="non autorisée"):
            _validate_baseline_url("http://evil.example.com:8080", allowed)

    def test_empty_allowed_raises_for_any_url(self):
        """Whitelist vide : toute URL est rejetée."""
        with pytest.raises(ValueError):
            _validate_baseline_url("http://target-baseline:8001", set())


# ── Tests _load_baseline_urls ─────────────────────────────────────────────────

class TestLoadBaselineUrls:
    def test_reads_baseline_urls_from_targets_yml(self, tmp_path):
        """Les baseline_url de targets.yml sont toutes chargées dans ALLOWED_BASELINE_URLS."""
        targets = tmp_path / "targets.yml"
        targets.write_text(
            'targets:\n'
            '  - id: default\n'
            '    baseline_url: "http://target-baseline:8001"\n'
            '    enabled: true\n'
            '  - id: juice-shop\n'
            '    baseline_url: "http://juice-shop-baseline:3000"\n'
            '    enabled: true\n'
        )
        urls = _load_baseline_urls(str(targets))
        assert "http://target-baseline:8001" in urls
        assert "http://juice-shop-baseline:3000" in urls

    def test_missing_targets_yml_includes_baseline_url_fallback(self, tmp_path):
        """Si targets.yml absent, retourne au moins BASELINE_URL (env var)."""
        urls = _load_baseline_urls(str(tmp_path / "nonexistent.yml"))
        assert BASELINE_URL in urls

    def test_disabled_target_baseline_excluded(self, tmp_path):
        """Les cibles avec enabled: false ne contribuent pas à la whitelist."""
        targets = tmp_path / "targets.yml"
        targets.write_text(
            'targets:\n'
            '  - id: active\n'
            '    baseline_url: "http://active-baseline:8001"\n'
            '    enabled: true\n'
            '  - id: inactive\n'
            '    baseline_url: "http://inactive-baseline:9999"\n'
            '    enabled: false\n'
        )
        urls = _load_baseline_urls(str(targets))
        assert "http://active-baseline:8001" in urls
        assert "http://inactive-baseline:9999" not in urls

    def test_always_includes_baseline_url(self, tmp_path):
        """BASELINE_URL est toujours inclus même si targets.yml ne le mentionne pas."""
        targets = tmp_path / "targets.yml"
        targets.write_text('targets:\n  - id: other\n    baseline_url: "http://other:8080"\n')
        urls = _load_baseline_urls(str(targets))
        assert BASELINE_URL in urls


# ── Tests execute_run baseline_url non autorisée ──────────────────────────────

class TestExecuteRunBaselineValidation:
    def test_unauthorized_baseline_url_returns_empty_and_marks_failed(self):
        """baseline_url hors de ALLOWED_BASELINE_URLS → retourne [] et marque FAILED."""
        backend_client = MagicMock()
        waf_client = MagicMock()
        baseline_client = MagicMock()

        job = {
            "run_id": "run-evil",
            "execution_id": "exec-1",
            "snapshot": {
                "scenarios": [_make_scenario()],
                "waf_vhost": "juice-shop",
                "baseline_url": "http://evil-external.com:3000",
            },
        }

        # Restreindre ALLOWED_BASELINE_URLS à la baseline par défaut seulement
        with patch.object(_runner_mod, "ALLOWED_BASELINE_URLS", frozenset({BASELINE_URL})):
            results = execute_run(backend_client, waf_client, baseline_client, job)

        assert results == []
        complete_calls = [
            c for c in backend_client.post.call_args_list
            if "complete" in str(c)
        ]
        assert len(complete_calls) > 0

    def test_authorized_baseline_url_proceeds(self):
        """baseline_url dans ALLOWED_BASELINE_URLS → exécution normale."""
        backend_client = MagicMock()
        backend_client.get.return_value = MagicMock(status_code=200, json=lambda: {"status": "RUNNING"})

        waf_client = MagicMock()
        waf_client.request.return_value = _make_mock_response(403)

        baseline_client = MagicMock()
        baseline_client.request.return_value = _make_mock_response(200)

        job = {
            "run_id": "run-auth",
            "execution_id": "exec-auth",
            "snapshot": {
                "scenarios": [_make_scenario()],
                "waf_vhost": "juice-shop",
                "baseline_url": "http://juice-shop-baseline:3000",
            },
        }

        allowed = frozenset({BASELINE_URL, "http://juice-shop-baseline:3000"})
        with patch("runner.runner_lot05._validate_url"), \
             patch.object(_runner_mod, "ALLOWED_BASELINE_URLS", allowed):
            results = execute_run(backend_client, waf_client, baseline_client, job)

        assert len(results) == 1
        assert results[0]["target_id"] == "juice-shop"
        assert results[0]["host_header_injected"] is True
