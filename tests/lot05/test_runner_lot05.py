"""
tests/lot05/test_runner_lot05.py — TDD T-05-E : Runner LOT-05.

Périmètre :
- Destination autorisée (backend, waf, target-baseline) → autorisée
- Destination interdite (google.com, 8.8.8.8) → refus (RuntimeError)
- Redirection vers destination autorisée → suivie
- Redirection vers destination interdite → refusée
- Variable HTTP_PROXY présente dans environ → ignorée (non transmise à httpx)
- DNS résolu vers IP externe (8.8.8.8) → refus
- DNS résolu vers IP interne (10.0.0.1) → autorisé
- infer_waf_decision : 403 → "blocked", 200 → "allowed", 500 → "unknown"
- Annulation mid-run : run marqué CANCELLED → arrêt propre, résultats partiels conservés
- Résultats partiels : 5 champs présents dans chaque ScenarioResult
"""
from __future__ import annotations

import hashlib
import os
import sys
import types
import unittest.mock as mock
from unittest.mock import MagicMock, patch, call
import pytest

# ── Import du module sous test ────────────────────────────────────────────────

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent.parent.parent / "runner"))

import runner_lot05 as lot05


# ── Tests infer_waf_decision ──────────────────────────────────────────────────

def test_infer_waf_decision_blocked_403():
    assert lot05.infer_waf_decision(403) == "blocked"


def test_infer_waf_decision_blocked_406():
    assert lot05.infer_waf_decision(406) == "blocked"


def test_infer_waf_decision_allowed_200():
    assert lot05.infer_waf_decision(200) == "allowed"


def test_infer_waf_decision_unknown_500():
    assert lot05.infer_waf_decision(500) == "unknown"


def test_infer_waf_decision_allowed_302():
    """302 Redirect → 'allowed' : le WAF n'a pas bloqué, réponse applicative reçue."""
    assert lot05.infer_waf_decision(302) == "allowed"


def test_infer_waf_decision_allowed_307():
    """307 Temporary Redirect → 'allowed' : le WAF n'a pas bloqué."""
    assert lot05.infer_waf_decision(307) == "allowed"


# ── Tests validation hôte ─────────────────────────────────────────────────────

def test_allowed_host_waf():
    """Hôte 'waf' dans ALLOWED_HOSTS et DNS résolu vers IP privée → autorisé."""
    with patch("runner_lot05.socket.gethostbyname", return_value="10.0.0.1"):
        lot05._validate_host("waf")


def test_allowed_host_backend():
    with patch("runner_lot05.socket.gethostbyname", return_value="10.0.0.1"):
        lot05._validate_host("backend")


def test_allowed_host_baseline():
    with patch("runner_lot05.socket.gethostbyname", return_value="10.0.0.1"):
        lot05._validate_host("target-baseline")


def test_allowed_host_dns_failure_raises():
    """Echec DNS pour un hôte autorisé → RuntimeError (E2 : DNS failure = block)."""
    with patch("runner_lot05.socket.gethostbyname", side_effect=lot05.socket.gaierror("Name or service not known")):
        with pytest.raises(RuntimeError, match="DNS impossible"):
            lot05._validate_host("waf")


def test_forbidden_host_raises():
    """Hôte non autorisé → RuntimeError."""
    with pytest.raises(RuntimeError, match="interdit"):
        lot05._validate_host("google.com")


def test_forbidden_host_ip_raises():
    """Adresse IP brute non dans ALLOWED_HOSTS → RuntimeError."""
    with pytest.raises(RuntimeError, match="interdit"):
        lot05._validate_host("8.8.8.8")


def test_allowed_host_dns_internal_ip():
    """DNS résolu vers IP privée (10.0.0.1) → autorisé."""
    with patch("runner_lot05.socket.gethostbyname", return_value="10.0.0.1"):
        lot05._validate_host("waf")  # ne doit pas lever


def test_allowed_host_dns_external_ip_raises():
    """DNS résolu vers IP externe (8.8.8.8) → RuntimeError."""
    with patch("runner_lot05.socket.gethostbyname", return_value="8.8.8.8"):
        with pytest.raises(RuntimeError, match="externe"):
            lot05._validate_host("waf")


def test_allowed_host_dns_172_private():
    """DNS résolu vers 172.20.0.5 (plage Docker) → autorisé."""
    with patch("runner_lot05.socket.gethostbyname", return_value="172.20.0.5"):
        lot05._validate_host("waf")


def test_allowed_host_dns_192_168_private():
    """DNS résolu vers 192.168.1.1 → autorisé."""
    with patch("runner_lot05.socket.gethostbyname", return_value="192.168.1.1"):
        lot05._validate_host("waf")


# ── Tests _extract_host_from_url ──────────────────────────────────────────────

def test_extract_host_https():
    assert lot05._extract_host_from_url("https://waf:443/path") == "waf"


def test_extract_host_http():
    assert lot05._extract_host_from_url("http://backend:8000/api/jobs") == "backend"


def test_extract_host_no_port():
    assert lot05._extract_host_from_url("https://target-baseline/check") == "target-baseline"


# ── Tests _is_private_ip ──────────────────────────────────────────────────────

def test_private_ip_10():
    assert lot05._is_private_ip("10.0.0.1") is True


def test_private_ip_172():
    assert lot05._is_private_ip("172.20.0.5") is True


def test_private_ip_192_168():
    assert lot05._is_private_ip("192.168.0.1") is True


def test_private_ip_loopback():
    # Loopback exclu de RFC 1918 : le runner refuse de contacter 127.x.x.x (E2).
    assert lot05._is_private_ip("127.0.0.1") is False


def test_external_ip_8_8_8_8():
    assert lot05._is_private_ip("8.8.8.8") is False


def test_external_ip_1_1_1_1():
    assert lot05._is_private_ip("1.1.1.1") is False


# ── Tests proxy ignoré ────────────────────────────────────────────────────────

def test_strip_proxy_env_removes_http_proxy(monkeypatch):
    """HTTP_PROXY présent dans environ → retiré du dict retourné."""
    monkeypatch.setenv("HTTP_PROXY", "http://proxy.evil.com:3128")
    env = lot05._strip_proxy_env()
    assert "HTTP_PROXY" not in env


def test_strip_proxy_env_removes_https_proxy(monkeypatch):
    monkeypatch.setenv("HTTPS_PROXY", "https://proxy.evil.com:3128")
    env = lot05._strip_proxy_env()
    assert "HTTPS_PROXY" not in env


def test_strip_proxy_env_removes_all_proxy(monkeypatch):
    monkeypatch.setenv("ALL_PROXY", "socks5://proxy.evil.com:1080")
    env = lot05._strip_proxy_env()
    assert "ALL_PROXY" not in env


def test_strip_proxy_env_preserves_other_vars(monkeypatch):
    """Les autres variables d'env ne sont pas supprimées."""
    monkeypatch.setenv("MY_VAR", "my_value")
    env = lot05._strip_proxy_env()
    assert "MY_VAR" in env


# ── Tests _build_scenario_result ─────────────────────────────────────────────

def _mock_response(status_code: int, body: bytes = b"") -> MagicMock:
    r = MagicMock()
    r.status_code = status_code
    r.content = body
    return r


def test_build_scenario_result_5_champs_presents():
    """Les 5 champs T-05-C sont présents dans chaque ScenarioResult."""
    waf_resp = _mock_response(403, b"blocked")
    baseline_resp = _mock_response(200, b"ok")

    result = lot05._build_scenario_result(
        execution_id="exec-123",
        scenario={"id": "sc-001", "classification": "sqli"},
        waf_resp=waf_resp,
        waf_latency_ms=12.5,
        baseline_resp=baseline_resp,
        baseline_latency_ms=5.0,
        sequence_number=0,
    )

    # Les 5 champs obligatoires T-05-C
    assert "execution_id" in result
    assert "scenario_id" in result
    assert "scenario_classification" in result
    assert "waf_decision_observed" in result
    assert "target_behavior_observed" in result
    # + champs supplémentaires
    assert "observation_provenance" in result
    assert "baseline_comparison" in result


def test_build_scenario_result_waf_blocked():
    waf_resp = _mock_response(403, b"Forbidden")
    baseline_resp = _mock_response(200, b"OK")
    result = lot05._build_scenario_result(
        execution_id="exec-1",
        scenario={"id": "sc-1", "classification": "sqli"},
        waf_resp=waf_resp,
        waf_latency_ms=10.0,
        baseline_resp=baseline_resp,
        baseline_latency_ms=5.0,
        sequence_number=0,
    )
    assert result["waf_decision_observed"] == "blocked"
    assert result["target_behavior_observed"]["http_status"] == 403
    assert result["baseline_comparison"]["http_status"] == 200
    assert result["observation_provenance"] == "runner-inferred"
    assert result["scenario_classification"] == "sqli"


def test_build_scenario_result_body_hash():
    """Vérifie que body_hash est le sha256 du contenu."""
    body = b"hello world"
    waf_resp = _mock_response(200, body)
    baseline_resp = _mock_response(200, body)
    result = lot05._build_scenario_result(
        execution_id="e",
        scenario={"id": "s", "classification": "benign"},
        waf_resp=waf_resp,
        waf_latency_ms=1.0,
        baseline_resp=baseline_resp,
        baseline_latency_ms=1.0,
        sequence_number=0,
    )
    expected_hash = hashlib.sha256(body).hexdigest()
    assert result["target_behavior_observed"]["body_hash"] == expected_hash
    assert result["baseline_comparison"]["body_hash"] == expected_hash


# ── Tests redirection ─────────────────────────────────────────────────────────

def test_execute_scenario_request_returns_redirect_as_is():
    """Redirection (301/307) → retournée telle quelle, sans suivi. Pas de requête client.get."""
    mock_client = MagicMock()

    redirect_resp = MagicMock()
    redirect_resp.status_code = 307
    redirect_resp.headers = {"location": "https://waf/new-path/"}
    redirect_resp.content = b""

    mock_client.request.return_value = redirect_resp

    with patch("runner_lot05.socket.gethostbyname", return_value="10.0.0.1"):
        resp, latency = lot05._execute_scenario_request(
            mock_client,
            "https://waf",
            {"method": "GET", "path": "/test"},
        )

    # La réponse de redirection est retournée telle quelle (pas de suivi)
    assert resp.status_code == 307
    mock_client.get.assert_not_called()


def test_execute_scenario_request_no_ssrf_via_redirect():
    """Redirection vers hôte externe (google.com) → retournée telle quelle, pas d'exception."""
    mock_client = MagicMock()

    redirect_resp = MagicMock()
    redirect_resp.status_code = 301
    redirect_resp.headers = {"location": "https://google.com/evil"}
    redirect_resp.content = b""

    mock_client.request.return_value = redirect_resp

    with patch("runner_lot05.socket.gethostbyname", return_value="10.0.0.1"):
        resp, latency = lot05._execute_scenario_request(
            mock_client,
            "https://waf",
            {"method": "GET", "path": "/test"},
        )

    # Aucune requête vers google.com : le runner retourne la redirection sans la suivre
    assert resp.status_code == 301
    mock_client.get.assert_not_called()


# ── Tests annulation mid-run ──────────────────────────────────────────────────

def test_execute_run_cancelled_mid_run_stops_cleanly():
    """Annulation mid-run : arrêt propre, résultats partiels conservés."""
    backend_client = MagicMock()
    waf_client = MagicMock()
    baseline_client = MagicMock()

    # Simule 3 scénarios ; annulation après le 2e
    scenarios = [
        {"id": f"sc-{i}", "classification": "sqli", "method": "GET", "path": "/test"}
        for i in range(3)
    ]
    job = {
        "run_id": "run-abc",
        "execution_id": "exec-abc",
        "execution_path": "A",
        "snapshot": {"scenarios": scenarios},
    }

    waf_resp = _mock_response(403, b"blocked")
    baseline_resp = _mock_response(200, b"ok")
    waf_client.request.return_value = waf_resp
    baseline_client.request.return_value = baseline_resp

    # check_run_cancelled : False, False, True (annulé au 3e)
    cancel_states = [False, False, True]
    call_count = {"n": 0}

    def fake_check_cancelled(client, run_id):
        idx = call_count["n"]
        call_count["n"] += 1
        if idx < len(cancel_states):
            return cancel_states[idx]
        return False

    with patch("runner_lot05.check_run_cancelled", side_effect=fake_check_cancelled):
        with patch("runner_lot05.post_partial_result", return_value=True) as mock_post:
            with patch("runner_lot05.socket.gethostbyname", return_value="10.0.0.1"):
                results = lot05.execute_run(backend_client, waf_client, baseline_client, job)

    # 2 scénarios exécutés avant annulation
    assert len(results) == 2
    assert mock_post.call_count == 2


def test_execute_run_partial_results_have_5_fields():
    """Chaque résultat partiel contient les 5 champs T-05-C."""
    backend_client = MagicMock()
    waf_client = MagicMock()
    baseline_client = MagicMock()

    scenarios = [
        {"id": "sc-1", "classification": "sqli", "method": "GET", "path": "/test"}
    ]
    job = {
        "run_id": "run-xyz",
        "execution_id": "exec-xyz",
        "execution_path": "A",
        "snapshot": {"scenarios": scenarios},
    }

    waf_resp = _mock_response(200, b"ok")
    baseline_resp = _mock_response(200, b"ok")
    waf_client.request.return_value = waf_resp
    baseline_client.request.return_value = baseline_resp

    with patch("runner_lot05.check_run_cancelled", return_value=False):
        with patch("runner_lot05.post_partial_result", return_value=True):
            with patch("runner_lot05.socket.gethostbyname", return_value="10.0.0.1"):
                results = lot05.execute_run(backend_client, waf_client, baseline_client, job)

    assert len(results) == 1
    r = results[0]
    for field in ("execution_id", "scenario_id", "scenario_classification",
                  "waf_decision_observed", "target_behavior_observed"):
        assert field in r, f"Champ manquant : {field}"
