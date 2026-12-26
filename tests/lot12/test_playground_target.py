"""
tests/lot12/test_playground_target.py — Tests TDD LOT-12 : endpoint targets + create_shot avec target.

Périmètre :
- POST /api/playground/shots avec target_id valide → 201
- POST /api/playground/shots avec target_id inconnu → 400
- POST /api/playground/shots avec target disabled → 400
- GET /api/playground/targets → liste des targets enabled, champs id et name uniquement
- GET /api/playground/targets → pas de waf_vhost, pas de baseline_url dans la réponse
"""
from __future__ import annotations

import json
import textwrap
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.api.routers import playground
from backend.infrastructure.db.models import Base
from backend.infrastructure.db.session import get_db
from backend.infrastructure.target_catalogue import TargetCatalogue


# ── Fixtures ──────────────────────────────────────────────────────────────────

def _make_sessions(tmp_path: Path):
    engine = create_engine(f"sqlite:///{tmp_path / 'lot12.db'}")
    Base.metadata.create_all(engine)
    return sessionmaker(engine)


def _make_catalogue(tmp_path: Path) -> TargetCatalogue:
    yml = textwrap.dedent("""
        targets:
          - id: default
            name: "Playground Target"
            waf_vhost: "target"
            waf_backend_url: "https://target:8001"
            baseline_url: "http://target-baseline:8001"
            tls_backend: true
            image: "waf-playground-target"
            version: "lot-09"
            enabled: true

          - id: juice-shop
            name: "OWASP Juice Shop"
            waf_vhost: "juice-shop"
            waf_backend_url: "http://juice-shop-protected:3000"
            baseline_url: "http://juice-shop-baseline:3000"
            tls_backend: false
            image: "bkimminich/juice-shop"
            version: "v17.1.1"
            enabled: true

          - id: disabled-target
            name: "Disabled"
            waf_vhost: "disabled"
            waf_backend_url: "http://disabled:8080"
            baseline_url: "http://disabled-baseline:8080"
            tls_backend: false
            image: "some-image"
            version: "1.0"
            enabled: false
    """)
    p = tmp_path / "targets.yml"
    p.write_text(yml, encoding="utf-8")
    return TargetCatalogue(path=p)


def _make_app(sessions, catalogue: TargetCatalogue) -> FastAPI:
    app = FastAPI()
    app.include_router(playground.router, prefix="/api")
    app.state.target_catalogue = catalogue

    def _db():
        with sessions() as db:
            yield db

    app.dependency_overrides[get_db] = _db
    return app


# ── Tests GET /api/playground/targets ─────────────────────────────────────────

class TestListTargets:
    def test_returns_enabled_targets_only(self, tmp_path):
        """GET /api/playground/targets retourne uniquement les targets enabled."""
        sessions = _make_sessions(tmp_path)
        cat = _make_catalogue(tmp_path)
        app = _make_app(sessions, cat)

        with TestClient(app) as client:
            resp = client.get("/api/playground/targets")
        assert resp.status_code == 200, resp.text
        data = resp.json()
        ids = {t["id"] for t in data}
        assert "default" in ids
        assert "juice-shop" in ids
        assert "disabled-target" not in ids

    def test_response_has_id_and_name_only(self, tmp_path):
        """GET /api/playground/targets ne retourne que id et name, pas waf_vhost ni baseline_url."""
        sessions = _make_sessions(tmp_path)
        cat = _make_catalogue(tmp_path)
        app = _make_app(sessions, cat)

        with TestClient(app) as client:
            resp = client.get("/api/playground/targets")
        assert resp.status_code == 200, resp.text
        data = resp.json()
        for item in data:
            assert "id" in item
            assert "name" in item
            # Champs server-side : ne doivent pas être exposés
            assert "waf_vhost" not in item
            assert "baseline_url" not in item
            assert "waf_backend_url" not in item
            assert "tls_backend" not in item
            assert "image" not in item

    def test_returns_2_items(self, tmp_path):
        """GET /api/playground/targets retourne exactement 2 targets enabled."""
        sessions = _make_sessions(tmp_path)
        cat = _make_catalogue(tmp_path)
        app = _make_app(sessions, cat)

        with TestClient(app) as client:
            resp = client.get("/api/playground/targets")
        assert len(resp.json()) == 2


# ── Tests POST /api/playground/shots avec target ──────────────────────────────

class TestCreateShotWithTarget:
    def _send_shot(self, client, target_id: str = "default"):
        return client.post(
            "/api/playground/shots",
            json={
                "method": "GET",
                "path": "/lab/http",
                "target_id": target_id,
            },
        )

    def test_valid_target_id_returns_201(self, tmp_path):
        """POST avec target_id='default' valide → 201."""
        sessions = _make_sessions(tmp_path)
        cat = _make_catalogue(tmp_path)
        app = _make_app(sessions, cat)

        with TestClient(app) as client:
            resp = self._send_shot(client, "default")
        assert resp.status_code == 201, resp.text
        assert "run_id" in resp.json()

    def test_valid_juice_shop_target_returns_201(self, tmp_path):
        """POST avec target_id='juice-shop' valide → 201."""
        sessions = _make_sessions(tmp_path)
        cat = _make_catalogue(tmp_path)
        app = _make_app(sessions, cat)

        with TestClient(app) as client:
            resp = self._send_shot(client, "juice-shop")
        assert resp.status_code == 201, resp.text

    def test_unknown_target_id_returns_400(self, tmp_path):
        """POST avec target_id inconnu → 400 unknown-target."""
        sessions = _make_sessions(tmp_path)
        cat = _make_catalogue(tmp_path)
        app = _make_app(sessions, cat)

        with TestClient(app) as client:
            resp = self._send_shot(client, "nonexistent")
        assert resp.status_code == 400, resp.text
        assert "unknown-target" in resp.text

    def test_disabled_target_returns_400(self, tmp_path):
        """POST avec target disabled → 400 unknown-target."""
        sessions = _make_sessions(tmp_path)
        cat = _make_catalogue(tmp_path)
        app = _make_app(sessions, cat)

        with TestClient(app) as client:
            resp = self._send_shot(client, "disabled-target")
        assert resp.status_code == 400, resp.text
        assert "unknown-target" in resp.text

    def test_target_snapshot_stored_in_payload_data(self, tmp_path):
        """Le target_snapshot est stocké dans payload_data du ScenarioVersion."""
        from backend.infrastructure.db.models import ScenarioVersion, Run, Campaign
        sessions = _make_sessions(tmp_path)
        cat = _make_catalogue(tmp_path)
        app = _make_app(sessions, cat)

        with TestClient(app) as client:
            resp = self._send_shot(client, "juice-shop")
        assert resp.status_code == 201
        run_id = resp.json()["run_id"]

        with sessions() as db:
            run = db.get(Run, run_id)
            sv = db.get(ScenarioVersion, run.corpus_hash)
            payload = json.loads(sv.payload_data)

        assert "target_snapshot" in payload
        snap = payload["target_snapshot"]
        assert snap["target_id"] == "juice-shop"
        assert snap["waf_vhost"] == "juice-shop"
        assert snap["baseline_url"] == "http://juice-shop-baseline:3000"

    def test_default_target_id_when_not_provided(self, tmp_path):
        """POST sans target_id → target_id='default' par défaut."""
        sessions = _make_sessions(tmp_path)
        cat = _make_catalogue(tmp_path)
        app = _make_app(sessions, cat)

        with TestClient(app) as client:
            resp = client.post(
                "/api/playground/shots",
                json={"method": "GET", "path": "/lab/http"},
            )
        assert resp.status_code == 201, resp.text
