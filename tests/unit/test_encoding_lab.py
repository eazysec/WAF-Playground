"""
tests/unit/test_encoding_lab.py — TDD : module encoding_lab.

Couvre :
  - GET/POST sur /lab/encoding/ → HTTP 200 dans tous les modes
  - Mode OBSERVE → body minimal
  - Mode SIMULATE → analyse complète, champs requis, double-encodage, normalisation, patterns
  - Mode SECURE → blocage si patterns, acceptation si sûr
  - Mode VULNERABLE → toujours accepted=True
"""
from __future__ import annotations

import os
from unittest.mock import patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient


def _make_app():
    from target.modules.encoding_lab import router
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


# ── OBSERVE ───────────────────────────────────────────────────────────────────

class TestEncodingObserve:
    def test_get_returns_200(self):
        with _ClientCtx("observe") as c:
            r = c.get("/lab/encoding/", params={"input": "hello"})
            assert r.status_code == 200

    def test_body_minimal_fields(self):
        with _ClientCtx("observe") as c:
            r = c.get("/lab/encoding/", params={"input": "hello"})
            body = r.json()
            assert body["module"] == "encoding"
            assert body["mode"] == "observe"
            assert "observed" in body
            assert "correlation_id" in body

    def test_no_input_field_in_observe(self):
        with _ClientCtx("observe") as c:
            r = c.get("/lab/encoding/", params={"input": "hello"})
            body = r.json()
            # Mode observe ne renvoie pas l'analyse complète
            assert "input_received" not in body
            assert "accepted" not in body


# ── SIMULATE ──────────────────────────────────────────────────────────────────

class TestEncodingSimulate:
    def test_get_returns_200(self):
        with _ClientCtx("simulate") as c:
            r = c.get("/lab/encoding/", params={"input": "hello"})
            assert r.status_code == 200

    def test_post_returns_200(self):
        with _ClientCtx("simulate") as c:
            r = c.post("/lab/encoding/", json={"input": "hello"})
            assert r.status_code == 200

    def test_required_fields_present(self):
        with _ClientCtx("simulate") as c:
            r = c.get("/lab/encoding/", params={"input": "hello"})
            body = r.json()
            for field in [
                "module", "mode", "context", "input_received",
                "after_extra_decode", "after_normalization",
                "single_decode_changed", "normalization_changed",
                "patterns_detected", "accepted", "correlation_id",
            ]:
                assert field in body, f"Champ manquant : {field}"

    def test_module_and_mode_values(self):
        with _ClientCtx("simulate") as c:
            r = c.get("/lab/encoding/", params={"input": "hello"})
            body = r.json()
            assert body["module"] == "encoding"
            assert body["mode"] == "simulate"
            assert body["context"] == "encoding-analysis"

    def test_input_received_correct_get(self):
        # Le framework URL-décode déjà une fois ; input_received = valeur après 1er décodage
        with _ClientCtx("simulate") as c:
            r = c.get("/lab/encoding/", params={"input": "hello world"})
            body = r.json()
            assert body["input_received"] == "hello world"

    def test_input_received_correct_post(self):
        with _ClientCtx("simulate") as c:
            r = c.post("/lab/encoding/", json={"input": "test value"})
            body = r.json()
            assert body["input_received"] == "test value"

    def test_double_encoding_detected(self):
        # %2527 → framework décode → %27 ; after_extra_decode → '
        # single_decode_changed doit être True
        with _ClientCtx("simulate") as c:
            r = c.get("/lab/encoding/", params={"input": "%27"})
            body = r.json()
            # %27 est l'apostrophe encodée ; après 2e décodage = '
            assert body["single_decode_changed"] is True
            assert body["after_extra_decode"] == "'"

    def test_normalization_detected(self):
        # /../ après normalisation de chemin doit changer
        with _ClientCtx("simulate") as c:
            r = c.get("/lab/encoding/", params={"input": "/foo/../bar"})
            body = r.json()
            assert body["normalization_changed"] is True

    def test_path_traversal_pattern_detected(self):
        with _ClientCtx("simulate") as c:
            r = c.get("/lab/encoding/", params={"input": "/../etc/passwd"})
            body = r.json()
            assert "path-traversal" in body["patterns_detected"]

    def test_sql_keyword_pattern_detected(self):
        with _ClientCtx("simulate") as c:
            r = c.get("/lab/encoding/", params={"input": "UNION SELECT"})
            body = r.json()
            assert "sql-keyword" in body["patterns_detected"]

    def test_git_access_pattern_detected(self):
        with _ClientCtx("simulate") as c:
            r = c.get("/lab/encoding/", params={"input": "/.git/config"})
            body = r.json()
            assert "git-access" in body["patterns_detected"]

    def test_empty_input_accepted(self):
        with _ClientCtx("simulate") as c:
            r = c.get("/lab/encoding/", params={"input": ""})
            body = r.json()
            assert body["accepted"] is True
            assert body["input_received"] == ""

    def test_accepted_always_true_in_simulate(self):
        with _ClientCtx("simulate") as c:
            r = c.get("/lab/encoding/", params={"input": "/../etc/passwd"})
            body = r.json()
            assert body["accepted"] is True


# ── SECURE ────────────────────────────────────────────────────────────────────

class TestEncodingSecure:
    def test_safe_input_accepted_200(self):
        with _ClientCtx("secure") as c:
            r = c.get("/lab/encoding/", params={"input": "hello world"})
            assert r.status_code == 200
            body = r.json()
            assert body["accepted"] is True

    def test_dangerous_input_blocked_400(self):
        with _ClientCtx("secure") as c:
            r = c.get("/lab/encoding/", params={"input": "/../etc/passwd"})
            assert r.status_code == 400
            body = r.json()
            assert body["accepted"] is False

    def test_patterns_detected_not_empty_when_blocked(self):
        with _ClientCtx("secure") as c:
            r = c.get("/lab/encoding/", params={"input": "/../etc/passwd"})
            body = r.json()
            assert len(body["patterns_detected"]) > 0

    def test_post_dangerous_blocked_400(self):
        with _ClientCtx("secure") as c:
            r = c.post("/lab/encoding/", json={"input": "/../etc/passwd"})
            assert r.status_code == 400


# ── VULNERABLE ────────────────────────────────────────────────────────────────

class TestEncodingVulnerable:
    def test_get_always_200(self):
        with _ClientCtx("vulnerable") as c:
            r = c.get("/lab/encoding/", params={"input": "/../etc/passwd"})
            assert r.status_code == 200

    def test_accepted_true_for_path_traversal(self):
        with _ClientCtx("vulnerable") as c:
            r = c.get("/lab/encoding/", params={"input": "/../etc/passwd"})
            body = r.json()
            assert body["accepted"] is True

    def test_patterns_still_renseigned(self):
        # En mode VULNERABLE, on analyse quand même et on montre les patterns
        with _ClientCtx("vulnerable") as c:
            r = c.get("/lab/encoding/", params={"input": "/../etc/passwd"})
            body = r.json()
            assert len(body["patterns_detected"]) > 0

    def test_application_note_present(self):
        with _ClientCtx("vulnerable") as c:
            r = c.get("/lab/encoding/", params={"input": "/../etc/passwd"})
            body = r.json()
            assert "application_note" in body


# ── ALL MODES ─────────────────────────────────────────────────────────────────

class TestEncodingAllModes:
    @pytest.mark.parametrize("mode", ["observe", "simulate", "secure", "vulnerable"])
    def test_get_returns_200_all_modes(self, mode):
        with _ClientCtx(mode) as c:
            r = c.get("/lab/encoding/", params={"input": "hello"})
            assert r.status_code == 200

    @pytest.mark.parametrize("mode", ["observe", "simulate", "secure", "vulnerable"])
    def test_post_returns_200_all_modes(self, mode):
        with _ClientCtx(mode) as c:
            r = c.post("/lab/encoding/", json={"input": "hello"})
            assert r.status_code == 200
