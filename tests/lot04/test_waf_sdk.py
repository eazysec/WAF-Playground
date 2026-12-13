"""
tests/lot04/test_waf_sdk.py — Tests TDD T-04-C : SDK contrat d'adaptateur WAF.

Phase RED → GREEN :
- RED : module waf_sdk absent (tests collectés mais skippés avec un message clair).
- GREEN : module implémenté (T-04-C).

Périmètre :
- Imports et API surface du SDK.
- Mandatory fields (metadata, capabilities, health, endpoint).
- Comportement `unsupported` pour les opérations absentes.
- `unknown` distinct de `unsupported`.
- Niveaux de capacités : Déclarées / Constatées / Qualifiées.
- Erreurs typées (jamais de secrets dans le message).
- Contrat versionné (SDK_VERSION présent).
- Extensions CRS namespacées (crs.paranoia_level, etc.).
- Agnosticisme WAF : implémentation non-CRS ne brise pas le contrat.
"""
import pytest

waf_sdk = pytest.importorskip("waf_sdk", reason="waf_sdk non disponible (créer src/waf_sdk/ — T-04-C)")

WafAdapterBase = waf_sdk.WafAdapterBase
WafError = waf_sdk.WafError
UnsupportedOperationError = waf_sdk.UnsupportedOperationError
UnknownOperationError = waf_sdk.UnknownOperationError
CapabilityLevel = waf_sdk.CapabilityLevel
AdapterMetadata = waf_sdk.AdapterMetadata
Capability = waf_sdk.Capability
SDK_VERSION = waf_sdk.SDK_VERSION


# ── Adaptateurs de test ───────────────────────────────────────────────────────

class _MinimalAdapter(WafAdapterBase):
    """Implémentation minimale : seules les 4 méthodes obligatoires."""

    def metadata(self) -> AdapterMetadata:
        return AdapterMetadata(
            adapter_id="minimal-test",
            product_name="TestWAF",
            product_version="0.0.1",
            sdk_version=SDK_VERSION,
        )

    def capabilities(self):
        return []

    def health(self) -> dict:
        return {"status": "healthy"}

    def endpoint(self) -> str:
        return "http://target:8001"


class _FullAdapter(WafAdapterBase):
    """Adaptateur avec quelques opérations optionnelles implémentées."""

    def metadata(self) -> AdapterMetadata:
        return AdapterMetadata(
            adapter_id="full-test",
            product_name="FullWAF",
            product_version="1.0.0",
            sdk_version=SDK_VERSION,
        )

    def capabilities(self):
        return [
            Capability(
                name="crs.paranoia_level",
                level=CapabilityLevel.DECLARED,
                description="CRS paranoia level 1-4",
            ),
        ]

    def health(self) -> dict:
        return {"status": "healthy", "rules_loaded": 1234}

    def endpoint(self) -> str:
        return "https://waf:443"

    def mode(self) -> str:
        return "detection"

    def config_read(self) -> dict:
        return {"paranoia_level": 1}


# ── Tests API surface ────────────────────────────────────────────────────────
class TestSDKImports:
    def test_sdk_version_is_string(self):
        assert isinstance(SDK_VERSION, str)
        assert len(SDK_VERSION) > 0

    def test_waf_adapter_base_is_abstract(self):
        """Instancier WafAdapterBase directement doit lever TypeError."""
        with pytest.raises(TypeError):
            WafAdapterBase()

    def test_waf_error_is_exception(self):
        assert issubclass(WafError, Exception)

    def test_unsupported_is_waf_error(self):
        assert issubclass(UnsupportedOperationError, WafError)

    def test_unknown_is_waf_error(self):
        assert issubclass(UnknownOperationError, WafError)

    def test_unsupported_distinct_from_unknown(self):
        assert UnsupportedOperationError is not UnknownOperationError
        assert not issubclass(UnsupportedOperationError, UnknownOperationError)
        assert not issubclass(UnknownOperationError, UnsupportedOperationError)

    def test_capability_level_has_three_values(self):
        levels = {CapabilityLevel.DECLARED, CapabilityLevel.OBSERVED, CapabilityLevel.QUALIFIED}
        assert len(levels) == 3


# ── Tests contrat minimal ────────────────────────────────────────────────────
class TestMinimalAdapter:
    @pytest.fixture
    def adapter(self):
        return _MinimalAdapter()

    def test_metadata_has_required_fields(self, adapter):
        m = adapter.metadata()
        assert m.adapter_id == "minimal-test"
        assert m.product_name == "TestWAF"
        assert m.product_version == "0.0.1"
        assert m.sdk_version == SDK_VERSION

    def test_capabilities_returns_list(self, adapter):
        assert isinstance(adapter.capabilities(), list)

    def test_health_returns_dict_with_status(self, adapter):
        h = adapter.health()
        assert isinstance(h, dict) and "status" in h

    def test_endpoint_returns_non_empty_string(self, adapter):
        ep = adapter.endpoint()
        assert isinstance(ep, str) and len(ep) > 0

    def test_mode_raises_unsupported(self, adapter):
        with pytest.raises(UnsupportedOperationError):
            adapter.mode()

    def test_config_read_raises_unsupported(self, adapter):
        with pytest.raises(UnsupportedOperationError):
            adapter.config_read()

    def test_config_apply_raises_unsupported(self, adapter):
        with pytest.raises(UnsupportedOperationError):
            adapter.config_apply({})

    def test_reset_raises_unsupported(self, adapter):
        with pytest.raises(UnsupportedOperationError):
            adapter.reset()

    def test_events_raises_unsupported(self, adapter):
        with pytest.raises(UnsupportedOperationError):
            adapter.events(cursor=None)

    def test_normalize_raises_unsupported(self, adapter):
        with pytest.raises(UnsupportedOperationError):
            adapter.normalize(event={})


# ── Tests contrat avec capacités ─────────────────────────────────────────────
class TestFullAdapter:
    @pytest.fixture
    def adapter(self):
        return _FullAdapter()

    def test_capabilities_returns_capability_objects(self, adapter):
        caps = adapter.capabilities()
        assert all(isinstance(c, Capability) for c in caps)

    def test_capability_has_valid_level(self, adapter):
        valid = {CapabilityLevel.DECLARED, CapabilityLevel.OBSERVED, CapabilityLevel.QUALIFIED}
        for cap in adapter.capabilities():
            assert cap.level in valid

    def test_mode_implemented_returns_string(self, adapter):
        assert isinstance(adapter.mode(), str)

    def test_config_read_implemented_returns_dict(self, adapter):
        assert isinstance(adapter.config_read(), dict)

    def test_config_apply_still_unsupported(self, adapter):
        with pytest.raises(UnsupportedOperationError):
            adapter.config_apply({})

    def test_crs_paranoia_level_namespace(self, adapter):
        """Les extensions CRS utilisent le préfixe 'crs.'."""
        caps = adapter.capabilities()
        paranoia = next((c for c in caps if c.name == "crs.paranoia_level"), None)
        assert paranoia is not None, "crs.paranoia_level manquant"


# ── Tests erreurs sans secrets ────────────────────────────────────────────────
class TestErrors:
    def test_error_message_no_credentials(self):
        err = WafError("Cannot connect to waf:443")
        msg = str(err).lower()
        for keyword in ("password", "secret", "token", "credential"):
            assert keyword not in msg, f"Mot sensible '{keyword}' dans le message d'erreur"

    def test_unsupported_carries_operation_name(self):
        err = UnsupportedOperationError("mode")
        assert "mode" in str(err)

    def test_unknown_carries_operation_name(self):
        err = UnknownOperationError("do_something_weird")
        assert "do_something_weird" in str(err)


# ── Tests agnosticisme WAF ────────────────────────────────────────────────────
class TestNonCRSAdapter:
    """Un adaptateur non-CRS respecte le contrat sans aucune extension crs.*."""

    class _NonCRS(WafAdapterBase):
        def metadata(self):
            return AdapterMetadata(
                adapter_id="non-crs", product_name="NonCRS",
                product_version="1.0", sdk_version=SDK_VERSION,
            )

        def capabilities(self):
            return []

        def health(self):
            return {"status": "healthy"}

        def endpoint(self):
            return "http://non-crs-waf:9000"

    def test_non_crs_satisfies_mandatory_contract(self):
        a = self._NonCRS()
        assert a.metadata().adapter_id == "non-crs"
        assert a.capabilities() == []
        assert a.health()["status"] == "healthy"

    def test_non_crs_unsupported_operations(self):
        a = self._NonCRS()
        with pytest.raises(UnsupportedOperationError):
            a.mode()


# ── Tests capabilités par instance ────────────────────────────────────────────
class TestCapabilityPerInstance:
    """Capacités constatées par instance, pas seulement par produit."""

    class _VarAdapter(WafAdapterBase):
        def __init__(self, instance_id: str, has_crs: bool):
            self._id = instance_id
            self._has_crs = has_crs

        def metadata(self):
            return AdapterMetadata(
                adapter_id=self._id, product_name="ModSec",
                product_version="2.9", sdk_version=SDK_VERSION,
            )

        def capabilities(self):
            if self._has_crs:
                return [Capability(name="crs.paranoia_level", level=CapabilityLevel.DECLARED)]
            return []

        def health(self):
            return {"status": "healthy"}

        def endpoint(self):
            return "https://waf:443"

    def test_same_product_different_instance_capabilities(self):
        a1 = self._VarAdapter("waf-1", has_crs=True)
        a2 = self._VarAdapter("waf-2", has_crs=False)
        assert len(a1.capabilities()) == 1
        assert len(a2.capabilities()) == 0
        assert a1.metadata().adapter_id == "waf-1"
        assert a2.metadata().adapter_id == "waf-2"
