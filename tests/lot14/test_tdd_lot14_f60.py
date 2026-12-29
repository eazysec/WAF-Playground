"""
tests/lot14/test_tdd_lot14_f60.py — Tests TDD F60 : statut cibles, check on-demand.

Périmètre :
- _get_active_target_ids() : logique env var + default toujours inclus
- _fetch_last_observation() : DB vide → None, shot existant → LastObservation
- POST /playground/shots : target non activée → 400
- GET /playground/targets : uniquement activées, format {targets: []}
- GET /playground/targets?scope=all : toutes déclarées y compris enabled=false
- GET /playground/targets/{id}/check : 404 inconnue, 409 non activée
- GET /playground/targets/{id}/check : probe HTTP (mocks httpx)
- Cache TTL 30 s : 2e appel < 30 s → même résultat sans probe
- Cache invalidation : dict remplacé → probe rejoué
- Test négatif pollution : probe → 0 ScenarioResult créé
"""
from __future__ import annotations

import json
import os
import textwrap
import time
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.api.routers import playground
from backend.api.routers.playground import _get_active_target_ids, _fetch_last_observation
from backend.infrastructure.db.models import Base, Campaign, Run, ScenarioVersion, ScenarioResult
from backend.infrastructure.db.session import get_db
from backend.infrastructure.target_catalogue import TargetCatalogue


# ── Fixtures ──────────────────────────────────────────────────────────────────

_CATALOGUE_YAML = textwrap.dedent("""
    targets:
      - id: default
        name: "Playground Target"
        waf_vhost: "target"
        waf_backend_url: "https://target:8001"
        baseline_url: "http://target-baseline:8001"
        tls_backend: true
        image: "waf-playground-target"
        version: "lot-09"
        default_path: "/"
        enabled: true

      - id: juice-shop
        name: "OWASP Juice Shop"
        waf_vhost: "juice-shop"
        waf_backend_url: "http://juice-shop-protected:3000"
        baseline_url: "http://juice-shop-baseline:3000"
        tls_backend: false
        image: "bkimminich/juice-shop"
        version: "v17.1.1"
        default_path: "/rest/products/search"
        enabled: true

      - id: dvwa
        name: "DVWA"
        waf_vhost: "dvwa"
        waf_backend_url: "http://dvwa-protected:80"
        baseline_url: "http://dvwa-baseline:80"
        tls_backend: false
        image: "vulnerables/web-dvwa"
        version: "latest"
        default_path: "/"
        enabled: false
""")


def _make_sessions(tmp_path: Path):
    engine = create_engine(f"sqlite:///{tmp_path / 'f60.db'}")
    Base.metadata.create_all(engine)
    return sessionmaker(engine)


def _make_catalogue(tmp_path: Path) -> TargetCatalogue:
    p = tmp_path / "targets.yml"
    p.write_text(_CATALOGUE_YAML, encoding="utf-8")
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


# ── Tests _get_active_target_ids ───────────────────────────────────────────────

class TestGetActiveTargetIds:
    def test_empty_env_returns_only_default(self, monkeypatch):
        """PLAYGROUND_ACTIVE_TARGETS vide → {default}."""
        monkeypatch.setenv("PLAYGROUND_ACTIVE_TARGETS", "")
        assert _get_active_target_ids() == {"default"}

    def test_unset_env_returns_only_default(self, monkeypatch):
        """PLAYGROUND_ACTIVE_TARGETS absent → {default}."""
        monkeypatch.delenv("PLAYGROUND_ACTIVE_TARGETS", raising=False)
        assert _get_active_target_ids() == {"default"}

    def test_single_target_includes_default(self, monkeypatch):
        """PLAYGROUND_ACTIVE_TARGETS=juice-shop → {default, juice-shop}."""
        monkeypatch.setenv("PLAYGROUND_ACTIVE_TARGETS", "juice-shop")
        ids = _get_active_target_ids()
        assert "default" in ids
        assert "juice-shop" in ids
        assert len(ids) == 2

    def test_multiple_targets(self, monkeypatch):
        """PLAYGROUND_ACTIVE_TARGETS=juice-shop,dvwa → {default, juice-shop, dvwa}."""
        monkeypatch.setenv("PLAYGROUND_ACTIVE_TARGETS", "juice-shop,dvwa")
        ids = _get_active_target_ids()
        assert ids == {"default", "juice-shop", "dvwa"}

    def test_whitespace_trimmed(self, monkeypatch):
        """Les espaces autour des IDs sont ignorés."""
        monkeypatch.setenv("PLAYGROUND_ACTIVE_TARGETS", " juice-shop , dvwa ")
        ids = _get_active_target_ids()
        assert "juice-shop" in ids
        assert "dvwa" in ids


# ── Tests _fetch_last_observation ─────────────────────────────────────────────

class TestFetchLastObservation:
    def test_empty_db_returns_none(self, tmp_path):
        """DB vide → _fetch_last_observation retourne None (pas "Jamais observé")."""
        sessions = _make_sessions(tmp_path)
        with sessions() as db:
            result = _fetch_last_observation(db, "nonexistent-campaign", "default")
        assert result is None

    def test_no_matching_shot_returns_none(self, tmp_path):
        """Shots pour une autre target → None."""
        sessions = _make_sessions(tmp_path)
        with sessions() as db:
            campaign = Campaign(name="__playground__", status="RUNNING", type="playground")
            db.add(campaign)
            db.flush()
            # Shot pour 'other-target', pas pour 'default'
            sv = ScenarioVersion(
                id="sv-001", scenario_id="sc-001", version="1", content_hash="h1",
                category="playground", objective="x", expected_behavior="x",
                payload_data=json.dumps({"target_snapshot": {"target_id": "other-target"}}),
            )
            db.add(sv)
            db.flush()
            result = _fetch_last_observation(db, campaign.id, "default")
        assert result is None

    def test_existing_shot_returns_observation(self, tmp_path):
        """Shot existant pour 'default' → LastObservation avec les bons champs."""
        from backend.infrastructure.db.models import utcnow
        sessions = _make_sessions(tmp_path)
        with sessions() as db:
            campaign = Campaign(name="__playground__", status="RUNNING", type="playground")
            db.add(campaign)
            db.flush()

            sv = ScenarioVersion(
                id="sv-002", scenario_id="sc-002", version="1", content_hash="h2",
                category="playground", objective="x", expected_behavior="x",
                payload_data=json.dumps({
                    "method": "GET", "path": "/",
                    "target_snapshot": {"target_id": "default"},
                }),
            )
            db.add(sv)
            db.flush()

            run = Run(
                id="run-001", campaign_id=campaign.id, corpus_hash="sv-002",
                adapter_type="modsecurity", status="COMPLETED", hidden=False,
                created_at=utcnow(),
            )
            db.add(run)
            db.flush()

            result = _fetch_last_observation(db, campaign.id, "default")

        assert result is not None
        assert result.run_status == "COMPLETED"
        assert result.ts is not None

    def test_hidden_shot_excluded(self, tmp_path):
        """Shot hidden=True → non retourné."""
        from backend.infrastructure.db.models import utcnow
        sessions = _make_sessions(tmp_path)
        with sessions() as db:
            campaign = Campaign(name="__playground__", status="RUNNING", type="playground")
            db.add(campaign)
            db.flush()

            sv = ScenarioVersion(
                id="sv-003", scenario_id="sc-003", version="1", content_hash="h3",
                category="playground", objective="x", expected_behavior="x",
                payload_data=json.dumps({"target_snapshot": {"target_id": "default"}}),
            )
            db.add(sv)
            db.flush()

            run = Run(
                id="run-002", campaign_id=campaign.id, corpus_hash="sv-003",
                adapter_type="modsecurity", status="COMPLETED", hidden=True,
                created_at=utcnow(),
            )
            db.add(run)
            db.flush()

            result = _fetch_last_observation(db, campaign.id, "default")

        assert result is None


# ── Tests POST /playground/shots — target non activée ─────────────────────────

class TestCreateShotActivation:
    def _send_shot(self, client, target_id: str = "default"):
        return client.post(
            "/api/playground/shots",
            json={"method": "GET", "path": "/lab/http", "target_id": target_id},
        )

    def test_non_activated_target_returns_400(self, tmp_path, monkeypatch):
        """POST avec target enabled mais non activée → 400 unknown-target."""
        monkeypatch.delenv("PLAYGROUND_ACTIVE_TARGETS", raising=False)
        sessions = _make_sessions(tmp_path)
        cat = _make_catalogue(tmp_path)
        app = _make_app(sessions, cat)

        with TestClient(app) as client:
            resp = self._send_shot(client, "juice-shop")
        assert resp.status_code == 400, resp.text
        assert "unknown-target" in resp.text

    def test_activated_target_returns_201(self, tmp_path, monkeypatch):
        """POST avec target enabled ET activée → 201."""
        monkeypatch.setenv("PLAYGROUND_ACTIVE_TARGETS", "juice-shop")
        sessions = _make_sessions(tmp_path)
        cat = _make_catalogue(tmp_path)
        app = _make_app(sessions, cat)

        with TestClient(app) as client:
            resp = self._send_shot(client, "juice-shop")
        assert resp.status_code == 201, resp.text


# ── Tests GET /playground/targets/check ───────────────────────────────────────

class TestCheckTarget:
    def test_unknown_target_returns_404(self, tmp_path, monkeypatch):
        """check/ sur target inconnue → 404."""
        monkeypatch.setenv("PLAYGROUND_ACTIVE_TARGETS", "juice-shop")
        sessions = _make_sessions(tmp_path)
        cat = _make_catalogue(tmp_path)
        app = _make_app(sessions, cat)

        with TestClient(app) as client:
            resp = client.get("/api/playground/targets/nonexistent/check")
        assert resp.status_code == 404

    def test_disabled_target_returns_404(self, tmp_path, monkeypatch):
        """check/ sur target disabled → 404."""
        monkeypatch.setenv("PLAYGROUND_ACTIVE_TARGETS", "dvwa")  # dvwa est enabled=false
        sessions = _make_sessions(tmp_path)
        cat = _make_catalogue(tmp_path)
        app = _make_app(sessions, cat)

        with TestClient(app) as client:
            resp = client.get("/api/playground/targets/dvwa/check")
        assert resp.status_code == 404

    def test_non_activated_target_returns_409(self, tmp_path, monkeypatch):
        """check/ sur target enabled mais non activée → 409."""
        monkeypatch.delenv("PLAYGROUND_ACTIVE_TARGETS", raising=False)
        sessions = _make_sessions(tmp_path)
        cat = _make_catalogue(tmp_path)
        app = _make_app(sessions, cat)

        with TestClient(app) as client:
            resp = client.get("/api/playground/targets/juice-shop/check")
        assert resp.status_code == 409

    def test_connect_error_returns_waf_unreachable(self, tmp_path, monkeypatch):
        """ConnectError → waf_reachable=false, basis=waf_unreachable."""
        import httpx
        monkeypatch.setenv("PLAYGROUND_ACTIVE_TARGETS", "juice-shop")
        monkeypatch.setenv("WAF_URL", "https://waf-test:443")
        sessions = _make_sessions(tmp_path)
        cat = _make_catalogue(tmp_path)
        app = _make_app(sessions, cat)

        with patch("httpx.Client") as mock_client_cls:
            mock_client = MagicMock()
            mock_client.__enter__ = MagicMock(return_value=mock_client)
            mock_client.__exit__ = MagicMock(return_value=False)
            mock_client.head.side_effect = httpx.ConnectError("refused")
            mock_client_cls.return_value = mock_client

            with TestClient(app) as client:
                resp = client.get("/api/playground/targets/juice-shop/check")

        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["waf_reachable"] is False
        assert data["target_inferred"] is None
        assert data["basis"] == "waf_unreachable"
        assert data["waf_http_status"] is None

    def test_timeout_returns_waf_timeout(self, tmp_path, monkeypatch):
        """TimeoutException → waf_reachable=false, basis=waf_timeout (distinct de waf_unreachable)."""
        import httpx
        monkeypatch.setenv("PLAYGROUND_ACTIVE_TARGETS", "juice-shop")
        monkeypatch.setenv("WAF_URL", "https://waf-test:443")
        sessions = _make_sessions(tmp_path)
        cat = _make_catalogue(tmp_path)
        app = _make_app(sessions, cat)

        with patch("httpx.Client") as mock_client_cls:
            mock_client = MagicMock()
            mock_client.__enter__ = MagicMock(return_value=mock_client)
            mock_client.__exit__ = MagicMock(return_value=False)
            mock_client.head.side_effect = httpx.TimeoutException("timeout")
            mock_client_cls.return_value = mock_client

            with TestClient(app) as client:
                resp = client.get("/api/playground/targets/juice-shop/check")

        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["waf_reachable"] is False
        assert data["basis"] == "waf_timeout"
        # test négatif : waf_timeout ≠ waf_unreachable
        assert data["basis"] != "waf_unreachable"

    def test_http_200_returns_http_success(self, tmp_path, monkeypatch):
        """HTTP 200 → waf_reachable=true, target_inferred=true, basis=http_success."""
        import httpx
        monkeypatch.setenv("PLAYGROUND_ACTIVE_TARGETS", "juice-shop")
        monkeypatch.setenv("WAF_URL", "https://waf-test:443")
        sessions = _make_sessions(tmp_path)
        cat = _make_catalogue(tmp_path)
        app = _make_app(sessions, cat)

        with patch("httpx.Client") as mock_client_cls:
            mock_resp = MagicMock()
            mock_resp.status_code = 200
            mock_client = MagicMock()
            mock_client.__enter__ = MagicMock(return_value=mock_client)
            mock_client.__exit__ = MagicMock(return_value=False)
            mock_client.head.return_value = mock_resp
            mock_client_cls.return_value = mock_client

            with TestClient(app) as client:
                resp = client.get("/api/playground/targets/juice-shop/check")

        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["waf_reachable"] is True
        assert data["target_inferred"] is True
        assert data["basis"] == "http_success"
        assert data["waf_http_status"] == 200

    def test_http_403_returns_http_forbidden(self, tmp_path, monkeypatch):
        """HTTP 403 → waf_reachable=true, target_inferred=null, basis=http_forbidden."""
        import httpx
        monkeypatch.setenv("PLAYGROUND_ACTIVE_TARGETS", "juice-shop")
        monkeypatch.setenv("WAF_URL", "https://waf-test:443")
        sessions = _make_sessions(tmp_path)
        cat = _make_catalogue(tmp_path)
        app = _make_app(sessions, cat)

        with patch("httpx.Client") as mock_client_cls:
            mock_resp = MagicMock()
            mock_resp.status_code = 403
            mock_client = MagicMock()
            mock_client.__enter__ = MagicMock(return_value=mock_client)
            mock_client.__exit__ = MagicMock(return_value=False)
            mock_client.head.return_value = mock_resp
            mock_client_cls.return_value = mock_client

            with TestClient(app) as client:
                resp = client.get("/api/playground/targets/juice-shop/check")

        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["waf_reachable"] is True
        assert data["target_inferred"] is None   # INCONNUE — pas de déduction
        assert data["basis"] == "http_forbidden"
        assert data["waf_http_status"] == 403

    def test_http_405_returns_head_not_allowed(self, tmp_path, monkeypatch):
        """HTTP 405 → waf_reachable=true, target_inferred=null, basis=head_not_allowed.
        Test négatif : 405 ne prouve PAS que la cible est joignable (C1 du plan)."""
        import httpx
        monkeypatch.setenv("PLAYGROUND_ACTIVE_TARGETS", "juice-shop")
        monkeypatch.setenv("WAF_URL", "https://waf-test:443")
        sessions = _make_sessions(tmp_path)
        cat = _make_catalogue(tmp_path)
        app = _make_app(sessions, cat)

        with patch("httpx.Client") as mock_client_cls:
            mock_resp = MagicMock()
            mock_resp.status_code = 405
            mock_client = MagicMock()
            mock_client.__enter__ = MagicMock(return_value=mock_client)
            mock_client.__exit__ = MagicMock(return_value=False)
            mock_client.head.return_value = mock_resp
            mock_client_cls.return_value = mock_client

            with TestClient(app) as client:
                resp = client.get("/api/playground/targets/juice-shop/check")

        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["basis"] == "head_not_allowed"
        assert data["target_inferred"] is None   # test négatif : pas http_success
        assert data["target_inferred"] != True   # 405 ≠ cible joignable prouvée

    def test_http_502_returns_gateway_error(self, tmp_path, monkeypatch):
        """HTTP 502 → waf_reachable=true, target_inferred=false, basis=gateway_error."""
        import httpx
        monkeypatch.setenv("PLAYGROUND_ACTIVE_TARGETS", "juice-shop")
        monkeypatch.setenv("WAF_URL", "https://waf-test:443")
        sessions = _make_sessions(tmp_path)
        cat = _make_catalogue(tmp_path)
        app = _make_app(sessions, cat)

        with patch("httpx.Client") as mock_client_cls:
            mock_resp = MagicMock()
            mock_resp.status_code = 502
            mock_client = MagicMock()
            mock_client.__enter__ = MagicMock(return_value=mock_client)
            mock_client.__exit__ = MagicMock(return_value=False)
            mock_client.head.return_value = mock_resp
            mock_client_cls.return_value = mock_client

            with TestClient(app) as client:
                resp = client.get("/api/playground/targets/juice-shop/check")

        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["waf_reachable"] is True
        assert data["target_inferred"] is False
        assert data["basis"] == "gateway_error"


# ── Tests cache TTL et invalidation ──────────────────────────────────────────

class TestCheckTargetCache:
    def _mock_200(self):
        """Crée un mock httpx.Client retournant 200."""
        import httpx
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_client = MagicMock()
        mock_client.__enter__ = MagicMock(return_value=mock_client)
        mock_client.__exit__ = MagicMock(return_value=False)
        mock_client.head.return_value = mock_resp
        return mock_client

    def test_cache_hit_within_ttl(self, tmp_path, monkeypatch):
        """2e appel < 30 s → même résultat retourné sans appel httpx."""
        monkeypatch.setenv("PLAYGROUND_ACTIVE_TARGETS", "juice-shop")
        monkeypatch.setenv("WAF_URL", "https://waf-test:443")
        sessions = _make_sessions(tmp_path)
        cat = _make_catalogue(tmp_path)
        app = _make_app(sessions, cat)

        call_count = 0

        def counting_head(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            m = MagicMock()
            m.status_code = 200
            return m

        with patch("httpx.Client") as mock_cls:
            mock_client = MagicMock()
            mock_client.__enter__ = MagicMock(return_value=mock_client)
            mock_client.__exit__ = MagicMock(return_value=False)
            mock_client.head.side_effect = counting_head
            mock_cls.return_value = mock_client

            with TestClient(app) as client:
                r1 = client.get("/api/playground/targets/juice-shop/check")
                r2 = client.get("/api/playground/targets/juice-shop/check")

        assert r1.status_code == 200
        assert r2.status_code == 200
        assert r1.json()["basis"] == r2.json()["basis"]
        assert call_count == 1, f"httpx.head appelé {call_count} fois au lieu de 1 (cache raté)"

    def test_cache_invalidation_replaces_dict(self, tmp_path, monkeypatch):
        """Après remplacement du dict de cache, la prochaine probe est rejouée."""
        monkeypatch.setenv("PLAYGROUND_ACTIVE_TARGETS", "juice-shop")
        monkeypatch.setenv("WAF_URL", "https://waf-test:443")
        sessions = _make_sessions(tmp_path)
        cat = _make_catalogue(tmp_path)
        app = _make_app(sessions, cat)

        call_count = 0

        def counting_head(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            m = MagicMock()
            m.status_code = 200
            return m

        with patch("httpx.Client") as mock_cls:
            mock_client = MagicMock()
            mock_client.__enter__ = MagicMock(return_value=mock_client)
            mock_client.__exit__ = MagicMock(return_value=False)
            mock_client.head.side_effect = counting_head
            mock_cls.return_value = mock_client

            with TestClient(app) as client:
                # 1er appel → probe effectuée
                client.get("/api/playground/targets/juice-shop/check")
                assert call_count == 1

                # Invalider le cache (simule POST /waf/config)
                app.state.target_check_cache = {}

                # 2e appel → cache vide → probe rejouée
                client.get("/api/playground/targets/juice-shop/check")
                assert call_count == 2, f"Probe non rejouée après invalidation (call_count={call_count})"


# ── Test négatif pollution ────────────────────────────────────────────────────

class TestCheckTargetNoPollution:
    def test_probe_creates_no_scenario_result(self, tmp_path, monkeypatch):
        """Probe → 0 ScenarioResult créé en DB (test négatif pollution)."""
        import httpx
        monkeypatch.setenv("PLAYGROUND_ACTIVE_TARGETS", "juice-shop")
        monkeypatch.setenv("WAF_URL", "https://waf-test:443")
        sessions = _make_sessions(tmp_path)
        cat = _make_catalogue(tmp_path)
        app = _make_app(sessions, cat)

        with patch("httpx.Client") as mock_cls:
            mock_resp = MagicMock()
            mock_resp.status_code = 200
            mock_client = MagicMock()
            mock_client.__enter__ = MagicMock(return_value=mock_client)
            mock_client.__exit__ = MagicMock(return_value=False)
            mock_client.head.return_value = mock_resp
            mock_cls.return_value = mock_client

            with TestClient(app) as client:
                # Compter avant
                with sessions() as db:
                    count_before = db.query(ScenarioResult).count()

                # Exécuter la probe
                resp = client.get("/api/playground/targets/juice-shop/check")
                assert resp.status_code == 200

                # Compter après
                with sessions() as db:
                    count_after = db.query(ScenarioResult).count()

        assert count_after == count_before, (
            f"Probe a créé {count_after - count_before} ScenarioResult(s) — pollution détectée"
        )

    def test_probe_creates_no_run(self, tmp_path, monkeypatch):
        """Probe → 0 Run créé en DB (test négatif pollution)."""
        import httpx
        monkeypatch.setenv("PLAYGROUND_ACTIVE_TARGETS", "juice-shop")
        monkeypatch.setenv("WAF_URL", "https://waf-test:443")
        sessions = _make_sessions(tmp_path)
        cat = _make_catalogue(tmp_path)
        app = _make_app(sessions, cat)

        with patch("httpx.Client") as mock_cls:
            mock_resp = MagicMock()
            mock_resp.status_code = 200
            mock_client = MagicMock()
            mock_client.__enter__ = MagicMock(return_value=mock_client)
            mock_client.__exit__ = MagicMock(return_value=False)
            mock_client.head.return_value = mock_resp
            mock_cls.return_value = mock_client

            with TestClient(app) as client:
                with sessions() as db:
                    count_before = db.query(Run).count()

                resp = client.get("/api/playground/targets/juice-shop/check")
                assert resp.status_code == 200

                with sessions() as db:
                    count_after = db.query(Run).count()

        assert count_after == count_before, (
            f"Probe a créé {count_after - count_before} Run(s) — pollution détectée"
        )
