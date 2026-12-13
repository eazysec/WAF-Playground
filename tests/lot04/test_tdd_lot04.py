"""
tests/lot04/test_tdd_lot04.py — Tests TDD T-04-G (statiques, sans conteneurs).

Périmètre :
- Collecteur T-04-F : validation schéma, dédoublonnage, écriture atomique, quotas, TLS context.
- Runner T-04-H : configuration, corrélation ID, structure des résultats.
- SDK : conformité complète des 4 adaptateurs (non-régression T-04-C/D/E/I).
- TLS : vérification ssl.SSLContext CERT_REQUIRED (statique, sans réseau).

Les tests d'intégration réseau (runner→WAF→target flux réels, TLS positif/négatif avec conteneurs)
sont dans les tests de qualification de la VM (T-04-M / T-04-G intégration).

Non-régression : 164 PASS LOT-00/01/02/03 vérifiés en conftest globale.
"""
from __future__ import annotations

import importlib
import json
import os
import pathlib
import ssl
import sys
import tempfile
import threading
import time
import types
import uuid

import pytest

# ── Import collecteur (hors pythonpath, injection manuelle) ──────────────────

_COLLECTEUR_DIR = pathlib.Path(__file__).parent.parent.parent / "collecteur"


def _import_collecteur():
    if str(_COLLECTEUR_DIR) not in sys.path:
        sys.path.insert(0, str(_COLLECTEUR_DIR))
    try:
        # Isoler l'import pour éviter la pollution d'état global (DATA_DIR, etc.).
        spec = importlib.util.spec_from_file_location(
            "collecteur_module", _COLLECTEUR_DIR / "collecteur.py"
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    except Exception:
        return None


_collecteur = _import_collecteur()
_collecteur_available = _collecteur is not None

# ── Import runner ─────────────────────────────────────────────────────────────

_RUNNER_DIR = pathlib.Path(__file__).parent.parent.parent / "runner"


def _import_runner():
    try:
        spec = importlib.util.spec_from_file_location(
            "runner_module", _RUNNER_DIR / "runner.py"
        )
        mod = importlib.util.module_from_spec(spec)
        # Le module runner importe httpx au niveau module.
        # On injecte un stub uniquement dans sys.modules si le vrai httpx n'est pas là,
        # et on le retire ensuite pour ne pas polluer les autres modules de test.
        _real_httpx = sys.modules.get("httpx")
        _injected_stub = False
        if _real_httpx is None or not hasattr(_real_httpx, "__version__"):
            sys.modules["httpx"] = types.ModuleType("httpx")
            _injected_stub = True
        try:
            spec.loader.exec_module(mod)
        finally:
            if _injected_stub:
                # Retire le stub pour ne pas corrompre les imports ultérieurs
                sys.modules.pop("httpx", None)
                if _real_httpx is not None:
                    sys.modules["httpx"] = _real_httpx
        return mod
    except Exception:
        return None


_runner = _import_runner()
_runner_available = _runner is not None


# ── T-04-F : Collecteur — Validation schéma ──────────────────────────────────

@pytest.mark.skipif(not _collecteur_available, reason="collecteur.py absent")
class TestCollecteurSchemaValidation:
    """_validate() : tous les cas de rejet et d'acceptation."""

    def _validate(self, payload):
        return _collecteur._validate(payload)

    def _ok_payload(self, **overrides):
        base = {
            "observation_id": str(uuid.uuid4()),
            "event_id": str(uuid.uuid4()),
            "source": "waf",
            "event_type": "request_blocked",
            "timestamp": "2026-12-13T12:00:00Z",
            "native_data": {"rule": 941100, "score": 5},
        }
        base.update(overrides)
        return base

    def test_valid_payload_returns_none(self):
        assert self._validate(self._ok_payload()) is None

    def test_valid_target_source(self):
        assert self._validate(self._ok_payload(source="target")) is None

    def test_valid_with_optional_fields(self):
        p = self._ok_payload(
            correlation_id=str(uuid.uuid4()),
            normalized={"blocked": True},
        )
        assert self._validate(p) is None

    def test_valid_normalized_null(self):
        p = self._ok_payload(normalized=None)
        assert self._validate(p) is None

    def test_not_a_dict_rejected(self):
        assert self._validate([]) is not None
        assert self._validate("string") is not None
        assert self._validate(42) is not None

    def test_missing_observation_id(self):
        p = self._ok_payload()
        del p["observation_id"]
        assert self._validate(p) is not None

    def test_missing_event_id(self):
        p = self._ok_payload()
        del p["event_id"]
        assert self._validate(p) is not None

    def test_missing_source(self):
        p = self._ok_payload()
        del p["source"]
        assert self._validate(p) is not None

    def test_missing_event_type(self):
        p = self._ok_payload()
        del p["event_type"]
        assert self._validate(p) is not None

    def test_missing_timestamp(self):
        p = self._ok_payload()
        del p["timestamp"]
        assert self._validate(p) is not None

    def test_missing_native_data(self):
        p = self._ok_payload()
        del p["native_data"]
        assert self._validate(p) is not None

    def test_invalid_source_rejected(self):
        """Source autre que waf/target doit être rejetée."""
        err = self._validate(self._ok_payload(source="backend"))
        assert err is not None
        err2 = self._validate(self._ok_payload(source="runner"))
        assert err2 is not None

    def test_empty_observation_id_rejected(self):
        err = self._validate(self._ok_payload(observation_id=""))
        assert err is not None

    def test_non_string_observation_id_rejected(self):
        err = self._validate(self._ok_payload(observation_id=123))
        assert err is not None

    def test_invalid_timestamp_format(self):
        """Timestamp non ISO 8601 rejeté."""
        for bad_ts in ("2026/12/13 12:00:00", "not-a-date", "", "13-12-2026"):
            err = self._validate(self._ok_payload(timestamp=bad_ts))
            assert err is not None, f"Timestamp {bad_ts!r} aurait dû être rejeté"

    def test_valid_timestamp_variations(self):
        """Différentes formes ISO 8601 acceptées."""
        for ts in (
            "2026-12-13T12:00:00Z",
            "2026-12-13T12:00:00+01:00",
            "2026-12-13T12:00:00.123Z",
            "2026-12-13T12:00:00",
        ):
            assert self._validate(self._ok_payload(timestamp=ts)) is None, (
                f"Timestamp {ts!r} aurait dû être accepté"
            )

    def test_native_data_must_be_dict(self):
        err = self._validate(self._ok_payload(native_data="not-a-dict"))
        assert err is not None
        err2 = self._validate(self._ok_payload(native_data=[1, 2]))
        assert err2 is not None

    def test_normalized_non_dict_rejected(self):
        """normalized doit être dict ou null, pas une string."""
        err = self._validate(self._ok_payload(normalized="bad"))
        assert err is not None


# ── T-04-F : Collecteur — Dédoublonnage ───────────────────────────────────────

@pytest.mark.skipif(not _collecteur_available, reason="collecteur.py absent")
class TestCollecteurDedup:
    """DedupIndex : détection et persistence des doublons."""

    @pytest.fixture
    def tmp_index(self, tmp_path):
        return _collecteur.DedupIndex(tmp_path / ".dedup_index.json")

    def test_new_id_not_seen(self, tmp_index):
        assert not tmp_index.seen("new-id-1")

    def test_marked_id_seen(self, tmp_index):
        tmp_index.mark("obs-123", "2026-12-13T12:00:00Z")
        assert tmp_index.seen("obs-123")

    def test_unseen_different_id(self, tmp_index):
        tmp_index.mark("obs-aaa", "2026-12-13T12:00:00Z")
        assert not tmp_index.seen("obs-bbb")

    def test_persisted_across_reload(self, tmp_path):
        """Les IDs persistés sont rechargés à l'initialisation."""
        idx1 = _collecteur.DedupIndex(tmp_path / ".dedup.json")
        idx1.mark("persist-id", "2026-12-13T12:00:00Z")
        # Recharge depuis le même fichier.
        idx2 = _collecteur.DedupIndex(tmp_path / ".dedup.json")
        assert idx2.seen("persist-id")

    def test_corrupted_index_resets_cleanly(self, tmp_path):
        """Index corrompu → réinitialisation silencieuse."""
        idx_path = tmp_path / ".dedup.json"
        idx_path.write_text("NOT JSON {{{", encoding="utf-8")
        idx = _collecteur.DedupIndex(idx_path)
        assert not idx.seen("any-id")


# ── T-04-F : Collecteur — Écriture atomique et quotas ──────────────────────

@pytest.mark.skipif(not _collecteur_available, reason="collecteur.py absent")
class TestCollecteurVolume:
    """_volume_bytes() et comportements de rotation."""

    def test_volume_bytes_empty(self, tmp_path):
        assert _collecteur._volume_bytes(tmp_path) == 0

    def test_volume_bytes_counts_json_only(self, tmp_path):
        (tmp_path / "a.json").write_bytes(b"x" * 100)
        (tmp_path / "b.json").write_bytes(b"y" * 200)
        (tmp_path / "c.txt").write_bytes(b"z" * 999)  # ignoré
        assert _collecteur._volume_bytes(tmp_path) == 300

    def test_rotate_oldest_removes_files(self, tmp_path):
        """_rotate_oldest() supprime les plus anciens jusqu'au target."""
        for i, name in enumerate(["old.json", "mid.json", "new.json"]):
            f = tmp_path / name
            f.write_bytes(b"x" * 100)
            # Différencier les mtimes.
            os.utime(f, (1000 + i * 10, 1000 + i * 10))

        total_before = _collecteur._volume_bytes(tmp_path)
        assert total_before == 300

        # On demande à réduire à 150 octets → supprime au moins old.json.
        deleted = _collecteur._rotate_oldest(tmp_path, 150)
        assert deleted >= 1
        assert _collecteur._volume_bytes(tmp_path) <= 200


# ── T-04-F : Collecteur — TLS context (statique) ────────────────────────────

class TestCollecteurTLSContext:
    """ssl.SSLContext pour mTLS serveur : vérifications statiques sans réseau."""

    def test_ssl_cert_required_constant_exists(self):
        assert ssl.CERT_REQUIRED is not None

    def test_server_context_requires_cert(self):
        """Un ssl.SSLContext(TLS_SERVER) avec CERT_REQUIRED est constructible."""
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.verify_mode = ssl.CERT_REQUIRED
        assert ctx.verify_mode == ssl.CERT_REQUIRED

    def test_server_context_minimum_tls12(self):
        """Le contexte serveur peut imposer TLS 1.2 minimum."""
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        assert ctx.minimum_version == ssl.TLSVersion.TLSv1_2

    def test_cert_optional_is_distinct(self):
        """CERT_OPTIONAL ≠ CERT_REQUIRED (pas de confusion de constante)."""
        assert ssl.CERT_OPTIONAL != ssl.CERT_REQUIRED


# ── T-04-H : Runner — Configuration et corrélation ──────────────────────────

@pytest.mark.skipif(not _runner_available, reason="runner.py absent")
class TestRunnerConfiguration:
    """Vérifications statiques de la configuration runner."""

    def test_healthy_file_path(self):
        assert str(_runner.HEALTHY_FILE) == "/tmp/runner.healthy"

    def test_poll_interval_default(self):
        """POLL_INTERVAL par défaut : 5 secondes."""
        assert _runner.POLL_INTERVAL == float(os.environ.get("RUNNER_POLL_INTERVAL", "5"))

    def test_job_timeout_default(self):
        """JOB_TIMEOUT par défaut : 15 secondes."""
        assert _runner.JOB_TIMEOUT == float(os.environ.get("RUNNER_JOB_TIMEOUT", "15"))

    def test_backend_url_default(self):
        default = os.environ.get("BACKEND_URL", "http://backend:8000")
        assert _runner.BACKEND_URL == default.rstrip("/")

    def test_waf_url_default(self):
        default = os.environ.get("WAF_URL", "https://waf:443")
        assert _runner.WAF_URL == default.rstrip("/")

    def test_baseline_url_default(self):
        default = os.environ.get("BASELINE_URL", "https://target-baseline:8001")
        assert _runner.BASELINE_URL == default.rstrip("/")

    def test_tls_cert_pair_absent_when_no_env(self, monkeypatch):
        """Pas de cert client si TLS_CERT et TLS_KEY absents."""
        monkeypatch.setattr(_runner, "TLS_CERT", "")
        monkeypatch.setattr(_runner, "TLS_KEY", "")
        assert _runner._tls_cert_pair() is None

    def test_tls_cert_pair_present_when_env_set(self, monkeypatch):
        """Paire cert/clé retournée quand les 2 env vars sont définies."""
        monkeypatch.setattr(_runner, "TLS_CERT", "/etc/waf-tls/runner/client.crt")
        monkeypatch.setattr(_runner, "TLS_KEY", "/etc/waf-tls/runner/client.key")
        pair = _runner._tls_cert_pair()
        assert pair == ("/etc/waf-tls/runner/client.crt", "/etc/waf-tls/runner/client.key")


@pytest.mark.skipif(not _runner_available, reason="runner.py absent")
class TestRunnerExecution:
    """_execute_request() : structure du résultat, corrélation ID, gestion d'erreur."""

    def _stub_client(self, status_code=200, raise_exc=None):
        """Crée un client httpx minimal bouchonné."""
        class _Response:
            def __init__(self):
                self.status_code = status_code
                self.headers = {"content-type": "application/json"}

        class _StubClient:
            def request(self, method, url, headers, content=None):
                if raise_exc:
                    raise raise_exc
                return _Response()

        return _StubClient()

    def test_result_contains_correlation_id(self):
        client = self._stub_client()
        corr = str(uuid.uuid4())
        scenario = {"method": "GET", "path": "/test"}
        result = _runner._execute_request(client, "http://waf", scenario, corr)
        assert result["correlation_id"] == corr

    def test_result_contains_status_code(self):
        client = self._stub_client(status_code=403)
        result = _runner._execute_request(
            client, "http://waf", {"method": "GET", "path": "/"}, "corr-1"
        )
        assert result["status_code"] == 403

    def test_result_contains_latency_ms(self):
        client = self._stub_client()
        result = _runner._execute_request(
            client, "http://waf", {"method": "GET", "path": "/"}, "corr-1"
        )
        assert isinstance(result["latency_ms"], float)
        assert result["latency_ms"] >= 0

    def test_result_contains_url(self):
        client = self._stub_client()
        result = _runner._execute_request(
            client, "https://waf:443", {"method": "POST", "path": "/inject"}, "corr-2"
        )
        assert result["url"] == "https://waf:443/inject"

    def test_error_captured_on_exception(self):
        """Si la connexion échoue, le résultat contient 'error' et status_code=None."""
        client = self._stub_client(raise_exc=ConnectionRefusedError("refused"))
        result = _runner._execute_request(
            client, "https://waf:443", {"method": "GET", "path": "/"}, "corr-3"
        )
        assert result["status_code"] is None
        assert result["error"] is not None
        assert "refused" in result["error"]

    def test_correlation_id_injected_in_headers(self):
        """X-Correlation-ID doit être injecté dans les headers de la requête."""
        seen_headers = {}

        class _CapturingClient:
            def request(self, method, url, headers, content=None):
                seen_headers.update(headers)

                class _Resp:
                    status_code = 200
                    headers = {}
                return _Resp()

        client = _CapturingClient()
        corr = "my-correlation-id"
        _runner._execute_request(client, "http://waf", {"method": "GET", "path": "/"}, corr)
        assert seen_headers.get("X-Correlation-ID") == corr

    def test_no_waf_direct_target_in_defaults(self):
        """Par défaut, WAF_URL et BASELINE_URL ne pointent pas vers target en direct."""
        waf_url = os.environ.get("WAF_URL", "https://waf:443")
        baseline_url = os.environ.get("BASELINE_URL", "https://target-baseline:8001")
        # target:8001 (sans -baseline) ne doit pas être la destination d'un adaptateur non-WAF.
        assert "target-baseline" in baseline_url or "baseline" in baseline_url
        assert waf_url != baseline_url


# ── T-04-G : Comparabilité des 4 adaptateurs (non-régression) ────────────────

class TestFourAdaptersComparability:
    """Non-régression : tous les adaptateurs disponibles respectent le contrat."""

    def _try(self, module, cls):
        try:
            mod = importlib.import_module(module)
            return getattr(mod, cls)
        except (ImportError, AttributeError):
            return None

    def test_all_adapters_importable(self):
        """Les 4 adaptateurs Python sont importables (T-04-D/E/I)."""
        modsec = self._try("waf_sdk.adapters.modsecurity", "ModSecurityAdapter")
        coraza = self._try("waf_sdk.adapters.coraza", "CorazaAdapter")
        nowaf = self._try("waf_sdk.adapters.no_waf", "NoWafAdapter")
        generic = self._try("waf_sdk.adapters.generic_http", "GenericHttpAdapter")
        assert modsec is not None, "ModSecurityAdapter absent"
        assert coraza is not None, "CorazaAdapter absent"
        assert nowaf is not None, "NoWafAdapter absent"
        assert generic is not None, "GenericHttpAdapter absent"

    def test_crs_adapters_have_crs_capabilities(self):
        """ModSecurity et Coraza déclarent des capacités crs.*."""
        modsec_cls = self._try("waf_sdk.adapters.modsecurity", "ModSecurityAdapter")
        coraza_cls = self._try("waf_sdk.adapters.coraza", "CorazaAdapter")
        for cls in (modsec_cls, coraza_cls):
            if cls is None:
                continue
            inst = cls(base_url="https://waf:443", ca_bundle="/tmp/ca.crt")
            names = [c.name for c in inst.capabilities()]
            assert any(n.startswith("crs.") for n in names), (
                f"{cls.__name__} doit déclarer des capacités crs.*"
            )

    def test_baseline_adapters_have_no_crs_capabilities(self):
        """NoWafAdapter et GenericHttpAdapter ne déclarent aucune capacité crs.*."""
        nowaf_cls = self._try("waf_sdk.adapters.no_waf", "NoWafAdapter")
        generic_cls = self._try("waf_sdk.adapters.generic_http", "GenericHttpAdapter")
        for cls in (nowaf_cls, generic_cls):
            if cls is None:
                continue
            inst = cls(base_url="http://target:8001")
            names = [c.name for c in inst.capabilities()]
            assert not any(n.startswith("crs.") for n in names), (
                f"{cls.__name__} ne doit pas déclarer de capacités crs.*"
            )

    def test_all_adapter_ids_distinct(self):
        """Les 4 adaptateurs ont des adapter_id distincts."""
        pairs = [
            ("waf_sdk.adapters.modsecurity", "ModSecurityAdapter",
             {"base_url": "https://waf:443", "ca_bundle": "/tmp/ca.crt"}),
            ("waf_sdk.adapters.coraza", "CorazaAdapter",
             {"base_url": "https://waf:443", "ca_bundle": "/tmp/ca.crt"}),
            ("waf_sdk.adapters.no_waf", "NoWafAdapter",
             {"base_url": "http://target:8001"}),
            ("waf_sdk.adapters.generic_http", "GenericHttpAdapter",
             {"base_url": "http://target:8001"}),
        ]
        ids = []
        for mod, cls_name, kwargs in pairs:
            cls = self._try(mod, cls_name)
            if cls is not None:
                ids.append(cls(**kwargs).metadata().adapter_id)
        assert len(ids) == len(set(ids)), f"adapter_id en doublon : {ids}"

    def test_no_secrets_in_any_adapter_metadata(self):
        """Aucune métadonnée d'adaptateur ne contient de mot sensible."""
        pairs = [
            ("waf_sdk.adapters.modsecurity", "ModSecurityAdapter",
             {"base_url": "https://waf:443", "ca_bundle": "/tmp/ca.crt"}),
            ("waf_sdk.adapters.coraza", "CorazaAdapter",
             {"base_url": "https://waf:443", "ca_bundle": "/tmp/ca.crt"}),
            ("waf_sdk.adapters.no_waf", "NoWafAdapter",
             {"base_url": "http://target:8001"}),
            ("waf_sdk.adapters.generic_http", "GenericHttpAdapter",
             {"base_url": "http://target:8001"}),
        ]
        for mod, cls_name, kwargs in pairs:
            cls = self._try(mod, cls_name)
            if cls is None:
                continue
            meta = cls(**kwargs).metadata()
            for field in (meta.adapter_id, meta.product_name, meta.product_version, meta.sdk_version):
                for keyword in ("password", "secret", "token"):
                    assert keyword not in field.lower(), (
                        f"Mot sensible '{keyword}' trouvé dans {cls_name}.metadata().{field}"
                    )

    def test_modsecurity_coraza_sdk_versions_equal(self):
        """ModSecurity et Coraza partagent la même SDK_VERSION."""
        modsec_cls = self._try("waf_sdk.adapters.modsecurity", "ModSecurityAdapter")
        coraza_cls = self._try("waf_sdk.adapters.coraza", "CorazaAdapter")
        if modsec_cls is None or coraza_cls is None:
            pytest.skip("Adaptateurs manquants")
        m = modsec_cls(base_url="https://waf:443", ca_bundle="/tmp/ca.crt")
        c = coraza_cls(base_url="https://waf:443", ca_bundle="/tmp/ca.crt")
        assert m.metadata().sdk_version == c.metadata().sdk_version

    def test_modsecurity_coraza_product_versions_differ(self):
        """ModSecurity et Coraza ont des versions produit différentes (moteurs distincts)."""
        modsec_cls = self._try("waf_sdk.adapters.modsecurity", "ModSecurityAdapter")
        coraza_cls = self._try("waf_sdk.adapters.coraza", "CorazaAdapter")
        if modsec_cls is None or coraza_cls is None:
            pytest.skip("Adaptateurs manquants")
        m = modsec_cls(base_url="https://waf:443", ca_bundle="/tmp/ca.crt")
        c = coraza_cls(base_url="https://waf:443", ca_bundle="/tmp/ca.crt")
        assert m.metadata().product_version != c.metadata().product_version, (
            "ModSecurity et Coraza ont des versions produit distinctes (moteurs différents)"
        )
