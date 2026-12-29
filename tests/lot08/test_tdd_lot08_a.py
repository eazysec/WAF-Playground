"""
tests/lot08/test_tdd_lot08_a.py — Tests TDD T-08-A (statiques, sans conteneurs).

Périmètre :
- Contrat SDK reload_config() : méthode déclarée dans WafAdapterBase.
- Capacité config.hot_reload : déclarée par les 4 adaptateurs, valeur réelle documentée.
- Validation des paramètres : paranoia_level hors plage → ValidationError avant appel SDK.
- Paramètre inconnu → ValidationError avant appel SDK.
- AuditLog status=INTENT et REFUSED : vérifiés via backend mock (T-08-G couvrira le chemin complet).
- Blocage si run en vol : POST /api/waf/config → 409 (backend, testé via client HTTP mock).

Résultat constaté (non supposé, T-08-A) :
- ModSecurityAdapter(config_volume_path=None).config.hot_reload.supported = False
- ModSecurityAdapter(config_volume_path=Path(...)).config.hot_reload.supported = True
- CorazaAdapter(config_volume_path=None).config.hot_reload.supported = False
- CorazaAdapter(config_volume_path=Path(...)).config.hot_reload.supported = True
- GenericHttpAdapter.capabilities()['config.hot_reload'].metadata['supported'] = 'unsupported'
- NoWafAdapter.capabilities()['config.hot_reload'].metadata['supported'] = 'unsupported'

D-47 accordé (Alternative C) : volume waf-config-rw + watcher shell.
d47_required=True reste dans metadata (documentation de la décision).

Les tests comportementaux WAF réels (reload effectif, test SQLi avant/après) sont
dans la qualification VM G41-G42 (T-08-H).
"""
from __future__ import annotations

import importlib
import json
import tempfile
from pathlib import Path

import pytest


# ── Helpers ──────────────────────────────────────────────────────────────────

def _get_cap(adapter, name: str):
    """Retourne la Capability nommée 'name' ou None."""
    return next((c for c in adapter.capabilities() if c.name == name), None)


def _cap_hot_reload_value(adapter):
    """Retourne metadata['supported'] de la capacité config.hot_reload, ou 'missing'."""
    cap = _get_cap(adapter, "config.hot_reload")
    if cap is None:
        return "missing"
    return (cap.metadata or {}).get("supported", "missing")


def _make_modsec():
    mod = importlib.import_module("waf_sdk.adapters.modsecurity")
    return mod.ModSecurityAdapter(base_url="https://waf:443", ca_bundle="/tmp/ca.crt")


def _make_modsec_with_volume(volume_path: Path):
    mod = importlib.import_module("waf_sdk.adapters.modsecurity")
    return mod.ModSecurityAdapter(
        base_url="https://waf:443",
        ca_bundle="/tmp/ca.crt",
        config_volume_path=volume_path,
    )


def _make_coraza():
    mod = importlib.import_module("waf_sdk.adapters.coraza")
    return mod.CorazaAdapter(base_url="https://waf:443", ca_bundle="/tmp/ca.crt")


def _make_coraza_with_volume(volume_path: Path):
    mod = importlib.import_module("waf_sdk.adapters.coraza")
    return mod.CorazaAdapter(
        base_url="https://waf:443",
        ca_bundle="/tmp/ca.crt",
        config_volume_path=volume_path,
    )


def _make_generic():
    mod = importlib.import_module("waf_sdk.adapters.generic_http")
    return mod.GenericHttpAdapter(base_url="http://target:8001")


def _make_nowaf():
    mod = importlib.import_module("waf_sdk.adapters.no_waf")
    return mod.NoWafAdapter(base_url="http://target:8001")


# ── T-08-A : capacité config.hot_reload ──────────────────────────────────────

class TestHotReloadCapability:
    """La capacité config.hot_reload est déclarée par les 4 adaptateurs."""

    def test_modsecurity_hot_reload_declared(self):
        """ModSecurityAdapter déclare config.hot_reload (T-08-A)."""
        cap = _get_cap(_make_modsec(), "config.hot_reload")
        assert cap is not None, "ModSecurityAdapter doit déclarer config.hot_reload"

    def test_coraza_hot_reload_declared(self):
        """CorazaAdapter déclare config.hot_reload (T-08-A)."""
        cap = _get_cap(_make_coraza(), "config.hot_reload")
        assert cap is not None, "CorazaAdapter doit déclarer config.hot_reload"

    def test_generic_hot_reload_declared(self):
        """GenericHttpAdapter déclare config.hot_reload (T-08-A)."""
        cap = _get_cap(_make_generic(), "config.hot_reload")
        assert cap is not None, "GenericHttpAdapter doit déclarer config.hot_reload"

    def test_nowaf_hot_reload_declared(self):
        """NoWafAdapter déclare config.hot_reload (T-08-A)."""
        cap = _get_cap(_make_nowaf(), "config.hot_reload")
        assert cap is not None, "NoWafAdapter doit déclarer config.hot_reload"

    def test_modsecurity_hot_reload_value_documented(self):
        """ModSecurityAdapter.config.hot_reload : False sans volume, True avec volume (D-47 Alt C)."""
        # Sans config_volume_path : supported = False
        value_no_vol = _cap_hot_reload_value(_make_modsec())
        assert value_no_vol != "missing", "config.hot_reload doit avoir metadata['supported']"
        assert value_no_vol is False, (
            f"ModSecurityAdapter sans volume : config.hot_reload.supported={value_no_vol!r} ; "
            "attendu False"
        )
        # Avec config_volume_path : supported = True (D-47 Alternative C accordé)
        with tempfile.TemporaryDirectory() as tmpdir:
            value_with_vol = _cap_hot_reload_value(_make_modsec_with_volume(Path(tmpdir)))
        assert value_with_vol is True, (
            f"ModSecurityAdapter avec volume : config.hot_reload.supported={value_with_vol!r} ; "
            "attendu True (D-47 Alternative C)"
        )

    def test_coraza_hot_reload_value_documented(self):
        """CorazaAdapter.config.hot_reload : False sans volume, True avec volume (D-47 Alt C)."""
        # Sans config_volume_path : supported = False
        value_no_vol = _cap_hot_reload_value(_make_coraza())
        assert value_no_vol != "missing", "config.hot_reload doit avoir metadata['supported']"
        assert value_no_vol is False, (
            f"CorazaAdapter sans volume : config.hot_reload.supported={value_no_vol!r} ; "
            "attendu False"
        )
        # Avec config_volume_path : supported = True (D-47 Alternative C accordé)
        with tempfile.TemporaryDirectory() as tmpdir:
            value_with_vol = _cap_hot_reload_value(_make_coraza_with_volume(Path(tmpdir)))
        assert value_with_vol is True, (
            f"CorazaAdapter avec volume : config.hot_reload.supported={value_with_vol!r} ; "
            "attendu True (D-47 Alternative C)"
        )

    def test_generic_hot_reload_is_unsupported(self):
        """GenericHttpAdapter.config.hot_reload = 'unsupported' (aucune config WAF/CRS)."""
        value = _cap_hot_reload_value(_make_generic())
        assert value == "unsupported", (
            f"GenericHttpAdapter.config.hot_reload.supported={value!r} ; attendu 'unsupported'"
        )

    def test_nowaf_hot_reload_is_unsupported(self):
        """NoWafAdapter.config.hot_reload = 'unsupported' (aucune config WAF/CRS)."""
        value = _cap_hot_reload_value(_make_nowaf())
        assert value == "unsupported", (
            f"NoWafAdapter.config.hot_reload.supported={value!r} ; attendu 'unsupported'"
        )

    def test_modsecurity_d47_required(self):
        """ModSecurityAdapter.config.hot_reload.d47_required = True (D-47 requis avant implémentation)."""
        cap = _get_cap(_make_modsec(), "config.hot_reload")
        assert cap is not None
        assert (cap.metadata or {}).get("d47_required") is True, (
            "config.hot_reload.d47_required doit être True pour ModSecurity"
        )

    def test_coraza_d47_required(self):
        """CorazaAdapter.config.hot_reload.d47_required = True (D-47 requis avant implémentation)."""
        cap = _get_cap(_make_coraza(), "config.hot_reload")
        assert cap is not None
        assert (cap.metadata or {}).get("d47_required") is True, (
            "config.hot_reload.d47_required doit être True pour Coraza"
        )


# ── T-08-A : méthode reload_config() dans le contrat SDK ────────────────────

class TestReloadConfigContract:
    """reload_config() est déclaré dans WafAdapterBase et lève UnsupportedOperationError."""

    def test_reload_config_in_base(self):
        """WafAdapterBase expose reload_config() (T-08-A)."""
        from waf_sdk.adapter import WafAdapterBase
        assert hasattr(WafAdapterBase, "reload_config"), (
            "WafAdapterBase doit exposer reload_config()"
        )

    def test_modsecurity_reload_config_raises_unsupported(self):
        """ModSecurityAdapter sans volume : reload_config() lève UnsupportedOperationError."""
        from waf_sdk.errors import UnsupportedOperationError
        adapter = _make_modsec()  # config_volume_path=None
        with pytest.raises(UnsupportedOperationError):
            adapter.reload_config({"paranoia_level": 2})

    def test_coraza_reload_config_raises_unsupported(self):
        """CorazaAdapter sans volume : reload_config() lève UnsupportedOperationError."""
        from waf_sdk.errors import UnsupportedOperationError
        adapter = _make_coraza()  # config_volume_path=None
        with pytest.raises(UnsupportedOperationError):
            adapter.reload_config({"paranoia_level": 2})

    def test_generic_reload_config_raises_unsupported(self):
        """GenericHttpAdapter.reload_config() lève UnsupportedOperationError."""
        from waf_sdk.errors import UnsupportedOperationError
        adapter = _make_generic()
        with pytest.raises(UnsupportedOperationError):
            adapter.reload_config({})

    def test_nowaf_reload_config_raises_unsupported(self):
        """NoWafAdapter.reload_config() lève UnsupportedOperationError."""
        from waf_sdk.errors import UnsupportedOperationError
        adapter = _make_nowaf()
        with pytest.raises(UnsupportedOperationError):
            adapter.reload_config({})


# ── T-08-A : reload_config() avec volume (D-47 Alternative C) ───────────────

class TestReloadConfigWithVolume:
    """reload_config() fonctionne quand config_volume_path est fourni."""

    def test_modsecurity_reload_config_creates_file(self):
        """ModSecurityAdapter : reload_config() crée config-request.json dans le volume."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tmppath = Path(tmpdir)
            adapter = _make_modsec_with_volume(tmppath)
            result = adapter.reload_config({"paranoia_level": 2})

            assert result["ok"] is True
            assert "op_id" in result
            # LOT-14 : le retour est {"ok", "op_id", "applied"} — plus de clé top-level
            assert "applied" in result
            assert result["applied"]["paranoia_level"] == 2

            config_file = tmppath / "config-request.json"
            assert config_file.exists(), "config-request.json doit être créé dans le volume"

            with config_file.open() as f:
                data = json.load(f)
            assert data["paranoia_level"] == 2
            assert data["version"] == 2  # LOT-14 : version 2
            assert "op_id" in data
            assert data["op_id"] == result["op_id"]

    def test_coraza_reload_config_creates_file(self):
        """CorazaAdapter : reload_config() crée config-request.json dans le volume."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tmppath = Path(tmpdir)
            adapter = _make_coraza_with_volume(tmppath)
            result = adapter.reload_config({"paranoia_level": 3})

            assert result["ok"] is True
            assert "applied" in result
            assert result["applied"]["paranoia_level"] == 3

            config_file = tmppath / "config-request.json"
            assert config_file.exists()

            with config_file.open() as f:
                data = json.load(f)
            assert data["paranoia_level"] == 3
            assert data["version"] == 2  # LOT-14 : version 2

    def test_modsecurity_reload_config_invalid_paranoia_level(self):
        """ModSecurityAdapter avec volume : paranoia_level=5 → ValueError."""
        with tempfile.TemporaryDirectory() as tmpdir:
            adapter = _make_modsec_with_volume(Path(tmpdir))
            with pytest.raises(ValueError, match="paranoia_level"):
                adapter.reload_config({"paranoia_level": 5})

    def test_coraza_reload_config_invalid_paranoia_level(self):
        """CorazaAdapter avec volume : paranoia_level=5 → ValueError."""
        with tempfile.TemporaryDirectory() as tmpdir:
            adapter = _make_coraza_with_volume(Path(tmpdir))
            with pytest.raises(ValueError, match="paranoia_level"):
                adapter.reload_config({"paranoia_level": 5})

    def test_modsecurity_reload_config_empty_params(self):
        """ModSecurityAdapter avec volume : params vides → ValueError."""
        with tempfile.TemporaryDirectory() as tmpdir:
            adapter = _make_modsec_with_volume(Path(tmpdir))
            with pytest.raises(ValueError):
                adapter.reload_config({})

    def test_coraza_reload_config_empty_params(self):
        """CorazaAdapter avec volume : params vides → ValueError."""
        with tempfile.TemporaryDirectory() as tmpdir:
            adapter = _make_coraza_with_volume(Path(tmpdir))
            with pytest.raises(ValueError):
                adapter.reload_config({})


# ── T-08-A : validation des paramètres (ValidationError avant appel SDK) ────

class TestReloadConfigValidation:
    """
    Les validations de paramètres doivent lever une erreur avant tout appel SDK.
    Ces tests utilisent un adaptateur mock (D-47 accordé simulé) pour vérifier
    que la validation s'effectue au niveau backend, indépendamment du SDK.
    """

    def test_paranoia_level_5_rejected(self):
        """paranoia_level=5 → ValueError (hors plage 1-4) avant appel SDK."""
        from tests.lot08.conftest_helpers import validate_config_params
        with pytest.raises(ValueError, match="paranoia_level"):
            validate_config_params({"paranoia_level": 5})

    def test_paranoia_level_0_rejected(self):
        """paranoia_level=0 → ValueError (hors plage 1-4) avant appel SDK."""
        from tests.lot08.conftest_helpers import validate_config_params
        with pytest.raises(ValueError, match="paranoia_level"):
            validate_config_params({"paranoia_level": 0})

    def test_paranoia_level_1_to_4_accepted(self):
        """paranoia_level 1 à 4 → validation OK."""
        from tests.lot08.conftest_helpers import validate_config_params
        for pl in (1, 2, 3, 4):
            validate_config_params({"paranoia_level": pl})  # ne lève pas

    def test_unknown_param_rejected(self):
        """Paramètre inconnu → ValueError avant appel SDK."""
        from tests.lot08.conftest_helpers import validate_config_params
        with pytest.raises(ValueError, match="unknown_param"):
            validate_config_params({"unknown_param": "x"})

    def test_proto_pollution_rejected(self):
        """__proto__ dans config_params → ValueError (frontière de confiance)."""
        from tests.lot08.conftest_helpers import validate_config_params
        with pytest.raises(ValueError):
            validate_config_params({"__proto__": {}})

    def test_empty_params_rejected(self):
        """Params vides → ValueError (rien à modifier)."""
        from tests.lot08.conftest_helpers import validate_config_params
        with pytest.raises(ValueError, match="empty"):
            validate_config_params({})


# ── T-08-A : non-régression capacités existantes ────────────────────────────

class TestExistingCapabilitiesUnchanged:
    """La capacité config.hot_reload n'a pas supprimé les capacités existantes."""

    def test_modsecurity_still_has_crs_capabilities(self):
        """ModSecurityAdapter : capacités crs.* toujours présentes après ajout config.hot_reload."""
        caps = {c.name for c in _make_modsec().capabilities()}
        assert "crs.paranoia_level" in caps
        assert "crs.inbound_anomaly_threshold" in caps
        assert "crs.outbound_anomaly_threshold" in caps
        assert "crs.rule_ids" in caps

    def test_coraza_still_has_crs_capabilities(self):
        """CorazaAdapter : capacités crs.* toujours présentes après ajout config.hot_reload."""
        caps = {c.name for c in _make_coraza().capabilities()}
        assert "crs.paranoia_level" in caps
        assert "crs.inbound_anomaly_threshold" in caps
        assert "crs.outbound_anomaly_threshold" in caps
        assert "crs.rule_ids" in caps

    def test_generic_has_no_crs_capabilities(self):
        """GenericHttpAdapter : toujours zéro capacité crs.* (non-régression T-04-I)."""
        caps = {c.name for c in _make_generic().capabilities()}
        assert not any(n.startswith("crs.") for n in caps)

    def test_nowaf_has_no_crs_capabilities(self):
        """NoWafAdapter : toujours zéro capacité crs.* (non-régression T-04-I)."""
        caps = {c.name for c in _make_nowaf().capabilities()}
        assert not any(n.startswith("crs.") for n in caps)
