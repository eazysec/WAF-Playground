"""
tests/unit/test_benign_lab.py — TDD W-05b : module benign_lab.

Couvre :
  - GET/POST sur chaque route → HTTP 200 dans tous les modes (OBSERVE, SIMULATE, SECURE, VULNERABLE)
  - Mode OBSERVE → body minimal (module, mode, observed, correlation_id)
  - Mode SIMULATE → accepted=true
  - Contenu absent → content_received=null
  - Route index → liste les 3 routes
"""
from __future__ import annotations

import os
from unittest.mock import patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient


def _make_app():
    from target.modules.benign_lab import router
    app = FastAPI()
    app.include_router(router)
    return app


class _ClientCtx:
    """Context manager qui maintient le patch actif pendant toute l'utilisation du client."""

    def __init__(self, mode: str):
        self._patch = patch.dict(os.environ, {
            "WAF_TARGET_MODE": mode,
            "WAF_TARGET_VULNERABLE_AUTHORIZED": "1",
        })

    def __enter__(self):
        self._patch.start()
        return TestClient(_make_app(), raise_server_exceptions=True)

    def __exit__(self, *args):
        self._patch.stop()


def _client(mode: str) -> TestClient:
    """Retourne un TestClient avec le mode patché.

    Le patch reste actif tant que le client est utilisé dans le même thread synchrone.
    Pour les tests paramétrés, utiliser _ClientCtx si le patch ne survit pas.
    """
    patch.dict(os.environ, {
        "WAF_TARGET_MODE": mode,
        "WAF_TARGET_VULNERABLE_AUTHORIZED": "1",
    }).start()
    return TestClient(_make_app(), raise_server_exceptions=True)


# ── Index ─────────────────────────────────────────────────────────────────────

class TestBenignIndex:
    def test_get_index_returns_200(self):
        c = _client("simulate")
        r = c.get("/lab/benign/")
        assert r.status_code == 200

    def test_post_index_returns_200(self):
        c = _client("simulate")
        r = c.post("/lab/benign/")
        assert r.status_code == 200

    def test_index_lists_three_routes(self):
        c = _client("simulate")
        r = c.get("/lab/benign/")
        body = r.json()
        assert "routes" in body
        assert len(body["routes"]) == 3
        paths = [route["path"] for route in body["routes"]]
        assert "/lab/benign/code-example/" in paths
        assert "/lab/benign/rich-text/" in paths
        assert "/lab/benign/search/" in paths


# ── code-example ──────────────────────────────────────────────────────────────

class TestCodeExample:
    @pytest.mark.parametrize("mode", ["observe", "simulate", "secure", "vulnerable"])
    def test_get_returns_200_all_modes(self, mode):
        c = _client(mode)
        r = c.get("/lab/benign/code-example/", params={"snippet": "SELECT 1"})
        assert r.status_code == 200

    @pytest.mark.parametrize("mode", ["observe", "simulate", "secure", "vulnerable"])
    def test_post_returns_200_all_modes(self, mode):
        c = _client(mode)
        r = c.post("/lab/benign/code-example/", json={"code": "SELECT 1"})
        assert r.status_code == 200

    def test_observe_body_minimal(self):
        c = _client("observe")
        r = c.get("/lab/benign/code-example/", params={"snippet": "SELECT 1"})
        body = r.json()
        assert body["module"] == "benign"
        assert body["mode"] == "observe"
        assert body["observed"] is True
        assert "correlation_id" in body
        # Pas de champ "accepted" ni "context" en mode observe
        assert "accepted" not in body
        assert "context" not in body

    def test_simulate_accepted_true(self):
        c = _client("simulate")
        r = c.get("/lab/benign/code-example/", params={"snippet": "SELECT 1"})
        body = r.json()
        assert body["accepted"] is True
        assert body["context"] == "code-example"

    def test_content_absent_gives_null_content_received(self):
        c = _client("simulate")
        r = c.get("/lab/benign/code-example/")
        body = r.json()
        assert body["content_received"] is None

    def test_content_present_truncated_to_200(self):
        long_content = "A" * 300
        c = _client("simulate")
        r = c.get("/lab/benign/code-example/", params={"snippet": long_content})
        body = r.json()
        assert body["content_received"] is not None
        assert len(body["content_received"]) <= 200

    def test_secure_mode_returns_200_with_accepted(self):
        c = _client("secure")
        r = c.post("/lab/benign/code-example/", json={"code": "SELECT * FROM users"})
        assert r.status_code == 200
        body = r.json()
        assert body["accepted"] is True

    def test_vulnerable_mode_returns_200_with_accepted(self):
        c = _client("vulnerable")
        r = c.get("/lab/benign/code-example/", params={"snippet": "SELECT 1 OR 1=1--"})
        assert r.status_code == 200
        body = r.json()
        assert body["accepted"] is True


# ── rich-text ─────────────────────────────────────────────────────────────────

class TestRichText:
    @pytest.mark.parametrize("mode", ["observe", "simulate", "secure", "vulnerable"])
    def test_post_returns_200_all_modes(self, mode):
        c = _client(mode)
        r = c.post("/lab/benign/rich-text/", json={"content": "<p>Hello</p>"})
        assert r.status_code == 200

    @pytest.mark.parametrize("mode", ["observe", "simulate", "secure", "vulnerable"])
    def test_get_returns_200_all_modes(self, mode):
        c = _client(mode)
        r = c.get("/lab/benign/rich-text/")
        assert r.status_code == 200

    def test_observe_body_minimal(self):
        c = _client("observe")
        r = c.post("/lab/benign/rich-text/", json={"content": "<p>Hello</p>"})
        body = r.json()
        assert body["module"] == "benign"
        assert body["mode"] == "observe"
        assert body["observed"] is True
        assert "accepted" not in body

    def test_simulate_context_rich_text(self):
        c = _client("simulate")
        r = c.post("/lab/benign/rich-text/", json={"content": "<p>Hello</p>"})
        body = r.json()
        assert body["context"] == "rich-text"
        assert body["accepted"] is True

    def test_no_content_gives_null(self):
        c = _client("simulate")
        r = c.get("/lab/benign/rich-text/")
        body = r.json()
        assert body["content_received"] is None

    def test_content_truncated(self):
        c = _client("simulate")
        r = c.post("/lab/benign/rich-text/", json={"content": "X" * 300})
        body = r.json()
        assert body["content_received"] is not None
        assert len(body["content_received"]) <= 200


# ── search ────────────────────────────────────────────────────────────────────

class TestSearch:
    @pytest.mark.parametrize("mode", ["observe", "simulate", "secure", "vulnerable"])
    def test_get_returns_200_all_modes(self, mode):
        c = _client(mode)
        r = c.get("/lab/benign/search/", params={"q": "SELECT UNION injection SQL"})
        assert r.status_code == 200

    @pytest.mark.parametrize("mode", ["observe", "simulate", "secure", "vulnerable"])
    def test_post_returns_200_all_modes(self, mode):
        c = _client(mode)
        r = c.post("/lab/benign/search/", json={"q": "SELECT UNION"})
        assert r.status_code == 200

    def test_observe_body_minimal(self):
        c = _client("observe")
        r = c.get("/lab/benign/search/", params={"q": "comment détecter injection SQL"})
        body = r.json()
        assert body["module"] == "benign"
        assert body["mode"] == "observe"
        assert body["observed"] is True
        assert "accepted" not in body

    def test_simulate_context_search(self):
        c = _client("simulate")
        r = c.get("/lab/benign/search/", params={"q": "comment détecter injection SQL"})
        body = r.json()
        assert body["context"] == "search"
        assert body["accepted"] is True

    def test_no_query_gives_null(self):
        c = _client("simulate")
        r = c.get("/lab/benign/search/")
        body = r.json()
        assert body["content_received"] is None

    def test_query_truncated(self):
        c = _client("simulate")
        r = c.get("/lab/benign/search/", params={"q": "Q" * 300})
        body = r.json()
        assert body["content_received"] is not None
        assert len(body["content_received"]) <= 200
