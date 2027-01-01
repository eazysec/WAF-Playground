"""
tests/unit/test_auth_lab.py — TDD : module auth_lab.

Couvre :
  - GET /lab/auth/ → index avec liste des routes
  - POST /lab/auth/login → authentification par mode
  - Mode OBSERVE → body minimal
  - Mode SIMULATE → vérification credentials admin/password123
  - Mode SECURE → même comportement que SIMULATE
  - Mode VULNERABLE → toujours authenticated=True
"""
from __future__ import annotations

import os
from unittest.mock import patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient


def _make_app():
    from target.modules.auth_lab import router
    app = FastAPI()
    app.include_router(router)
    return app


class _ClientCtx:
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
    patch.dict(os.environ, {
        "WAF_TARGET_MODE": mode,
        "WAF_TARGET_VULNERABLE_AUTHORIZED": "1",
    }).start()
    return TestClient(_make_app(), raise_server_exceptions=True)


# ── INDEX ─────────────────────────────────────────────────────────────────────

class TestAuthIndex:
    def test_get_returns_200(self):
        with _ClientCtx("simulate") as c:
            r = c.get("/lab/auth/")
            assert r.status_code == 200

    def test_body_contains_routes(self):
        with _ClientCtx("simulate") as c:
            r = c.get("/lab/auth/")
            body = r.json()
            assert "routes" in body

    def test_routes_include_login(self):
        with _ClientCtx("simulate") as c:
            r = c.get("/lab/auth/")
            body = r.json()
            paths = [route["path"] for route in body["routes"]]
            assert "/lab/auth/login" in paths


# ── LOGIN OBSERVE ─────────────────────────────────────────────────────────────

class TestAuthLoginObserve:
    def test_post_returns_200(self):
        with _ClientCtx("observe") as c:
            r = c.post("/lab/auth/login", json={"username": "admin", "password": "password123"})
            assert r.status_code == 200

    def test_body_minimal(self):
        with _ClientCtx("observe") as c:
            r = c.post("/lab/auth/login", json={"username": "admin", "password": "test"})
            body = r.json()
            assert body["module"] == "auth"
            assert body["mode"] == "observe"
            assert "observed" in body
            assert "correlation_id" in body
            assert "authenticated" not in body


# ── LOGIN SIMULATE ────────────────────────────────────────────────────────────

class TestAuthLoginSimulate:
    def test_correct_credentials_authenticated(self):
        with _ClientCtx("simulate") as c:
            r = c.post("/lab/auth/login", json={"username": "admin", "password": "password123"})
            assert r.status_code == 200
            body = r.json()
            assert body["authenticated"] is True

    def test_correct_credentials_token_present(self):
        with _ClientCtx("simulate") as c:
            r = c.post("/lab/auth/login", json={"username": "admin", "password": "password123"})
            body = r.json()
            assert "token" in body
            assert body["token"]  # non vide

    def test_wrong_password_not_authenticated(self):
        with _ClientCtx("simulate") as c:
            r = c.post("/lab/auth/login", json={"username": "admin", "password": "wrong"})
            assert r.status_code == 200
            body = r.json()
            assert body["authenticated"] is False

    def test_wrong_password_no_token(self):
        with _ClientCtx("simulate") as c:
            r = c.post("/lab/auth/login", json={"username": "admin", "password": "wrong"})
            body = r.json()
            assert "token" not in body

    def test_username_in_response(self):
        with _ClientCtx("simulate") as c:
            r = c.post("/lab/auth/login", json={"username": "testuser", "password": "wrong"})
            body = r.json()
            assert body["username"] == "testuser"

    def test_attempt_note_present(self):
        with _ClientCtx("simulate") as c:
            r = c.post("/lab/auth/login", json={"username": "admin", "password": "wrong"})
            body = r.json()
            assert "attempt_note" in body
            assert len(body["attempt_note"]) > 0

    def test_http_200_both_cases(self):
        with _ClientCtx("simulate") as c:
            r1 = c.post("/lab/auth/login", json={"username": "admin", "password": "password123"})
            r2 = c.post("/lab/auth/login", json={"username": "admin", "password": "wrong"})
            assert r1.status_code == 200
            assert r2.status_code == 200

    def test_module_and_mode_fields(self):
        with _ClientCtx("simulate") as c:
            r = c.post("/lab/auth/login", json={"username": "admin", "password": "password123"})
            body = r.json()
            assert body["module"] == "auth"
            assert body["mode"] == "simulate"


# ── LOGIN SECURE ──────────────────────────────────────────────────────────────

class TestAuthLoginSecure:
    def test_correct_credentials_authenticated(self):
        with _ClientCtx("secure") as c:
            r = c.post("/lab/auth/login", json={"username": "admin", "password": "password123"})
            assert r.status_code == 200
            body = r.json()
            assert body["authenticated"] is True

    def test_wrong_credentials_not_authenticated(self):
        with _ClientCtx("secure") as c:
            r = c.post("/lab/auth/login", json={"username": "admin", "password": "bad"})
            assert r.status_code == 200
            body = r.json()
            assert body["authenticated"] is False

    def test_http_200(self):
        with _ClientCtx("secure") as c:
            r = c.post("/lab/auth/login", json={"username": "x", "password": "y"})
            assert r.status_code == 200


# ── LOGIN VULNERABLE ──────────────────────────────────────────────────────────

class TestAuthLoginVulnerable:
    def test_always_authenticated_empty_password(self):
        with _ClientCtx("vulnerable") as c:
            r = c.post("/lab/auth/login", json={"username": "anyone", "password": ""})
            assert r.status_code == 200
            body = r.json()
            assert body["authenticated"] is True

    def test_token_present(self):
        with _ClientCtx("vulnerable") as c:
            r = c.post("/lab/auth/login", json={"username": "anyone", "password": ""})
            body = r.json()
            assert "token" in body
            assert body["token"]

    def test_http_200(self):
        with _ClientCtx("vulnerable") as c:
            r = c.post("/lab/auth/login", json={"username": "x", "password": "wrong"})
            assert r.status_code == 200


# ── ALL MODES ─────────────────────────────────────────────────────────────────

class TestAuthAllModes:
    @pytest.mark.parametrize("mode", ["observe", "simulate", "secure", "vulnerable"])
    def test_post_login_returns_200_all_modes(self, mode):
        with _ClientCtx(mode) as c:
            r = c.post("/lab/auth/login", json={"username": "admin", "password": "password123"})
            assert r.status_code == 200
