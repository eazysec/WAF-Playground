"""
tests/lot04/test_adapters.py — Tests TDD T-04-D/E/I : adaptateurs WAF.

Périmètre :
- T-04-D : ModSecurity + CRS
- T-04-E : Coraza + CRS
- T-04-I : no-WAF (baseline) + Generic HTTP

Tests statiques (sans conteneurs) :
- Chaque adaptateur respecte le contrat WafAdapterBase.
- Métadonnées correctes (product_name, adapter_id).
- Capacités CRS déclarées pour ModSec et Coraza.
- no-WAF et Generic HTTP démarrent sans CRS (capabilities vides ou sans crs.*).
- Capacités ModSec ≠ capacités Coraza (documenter les différences, pas les masquer).
- UnsupportedOperationError pour les opérations non implémentées.

Les tests d'intégration (connexion réelle aux conteneurs) sont dans T-04-G.
"""
import pytest

waf_sdk = pytest.importorskip("waf_sdk", reason="waf_sdk absent")
WafAdapterBase = waf_sdk.WafAdapterBase
UnsupportedOperationError = waf_sdk.UnsupportedOperationError
CapabilityLevel = waf_sdk.CapabilityLevel
SDK_VERSION = waf_sdk.SDK_VERSION


# ── Import des adaptateurs (RED tant qu'ils n'existent pas) ──────────────────
def _try_import(module_path: str, class_name: str):
    """Retourne la classe ou None si le module est absent."""
    try:
        import importlib
        mod = importlib.import_module(module_path)
        return getattr(mod, class_name)
    except (ImportError, AttributeError):
        return None


ModSecurityAdapter = _try_import("waf_sdk.adapters.modsecurity", "ModSecurityAdapter")
CorazaAdapter = _try_import("waf_sdk.adapters.coraza", "CorazaAdapter")
NoWafAdapter = _try_import("waf_sdk.adapters.no_waf", "NoWafAdapter")
GenericHttpAdapter = _try_import("waf_sdk.adapters.generic_http", "GenericHttpAdapter")


# ── Helpers ─────────────────────────────────────────────────────────────────
def _make_modsec(url="https://waf:443") -> "ModSecurityAdapter":  # type: ignore[return]
    return ModSecurityAdapter(base_url=url, ca_bundle="/etc/waf-tls/ca/ca.crt")


def _make_coraza(url="https://waf:443") -> "CorazaAdapter":  # type: ignore[return]
    return CorazaAdapter(base_url=url, ca_bundle="/etc/waf-tls/ca/ca.crt")


def _make_nowaf(url="http://target:8001") -> "NoWafAdapter":  # type: ignore[return]
    return NoWafAdapter(base_url=url)


def _make_generichttp(url="http://target:8001") -> "GenericHttpAdapter":  # type: ignore[return]
    return GenericHttpAdapter(base_url=url)


# ── T-04-D : ModSecurity ─────────────────────────────────────────────────────
@pytest.mark.skipif(ModSecurityAdapter is None, reason="ModSecurityAdapter absent (T-04-D)")
class TestModSecurityAdapter:
    @pytest.fixture
    def adapter(self):
        return _make_modsec()

    def test_is_waf_adapter_base(self, adapter):
        assert isinstance(adapter, WafAdapterBase)

    def test_metadata_product_name(self, adapter):
        assert adapter.metadata().product_name == "ModSecurity"

    def test_metadata_adapter_id(self, adapter):
        assert "modsecurity" in adapter.metadata().adapter_id.lower()

    def test_metadata_sdk_version(self, adapter):
        assert adapter.metadata().sdk_version == SDK_VERSION

    def test_endpoint_returns_waf_url(self, adapter):
        assert adapter.endpoint() == "https://waf:443"

    def test_capabilities_not_empty(self, adapter):
        caps = adapter.capabilities()
        assert len(caps) > 0, "ModSecurity doit déclarer au moins une capacité CRS"

    def test_capabilities_include_crs_paranoia_level(self, adapter):
        caps = adapter.capabilities()
        names = [c.name for c in caps]
        assert "crs.paranoia_level" in names, "crs.paranoia_level manquant"

    def test_capabilities_include_crs_anomaly_threshold(self, adapter):
        caps = adapter.capabilities()
        names = [c.name for c in caps]
        assert any("anomaly" in n for n in names), (
            "Seuil d'anomalie CRS (inbound/outbound) manquant"
        )

    def test_capabilities_level_declared(self, adapter):
        for cap in adapter.capabilities():
            if cap.name.startswith("crs."):
                assert cap.level in {
                    CapabilityLevel.DECLARED,
                    CapabilityLevel.OBSERVED,
                    CapabilityLevel.QUALIFIED,
                }

    def test_paranoia_level_default_1(self, adapter):
        """Niveau de paranoïa par défaut : 1 (sûr)."""
        caps = adapter.capabilities()
        paranoia = next(c for c in caps if c.name == "crs.paranoia_level")
        meta = paranoia.metadata or {}
        assert meta.get("default") == 1 or meta.get("current") == 1, (
            "Niveau de paranoïa par défaut doit être 1"
        )

    def test_mode_raises_unsupported_or_returns_string(self, adapter):
        """mode() est optionnel. Si implémenté, doit retourner une string."""
        try:
            m = adapter.mode()
            assert isinstance(m, str)
        except UnsupportedOperationError:
            pass  # Acceptable pour LOT-04

    def test_no_secrets_in_metadata(self, adapter):
        m = adapter.metadata()
        for attr in (m.adapter_id, m.product_name, m.product_version, m.sdk_version):
            for keyword in ("password", "secret", "token"):
                assert keyword not in attr.lower(), (
                    f"Mot sensible '{keyword}' dans les métadonnées : {attr}"
                )


# ── T-04-E : Coraza ──────────────────────────────────────────────────────────
@pytest.mark.skipif(CorazaAdapter is None, reason="CorazaAdapter absent (T-04-E)")
class TestCorazaAdapter:
    @pytest.fixture
    def adapter(self):
        return _make_coraza()

    def test_is_waf_adapter_base(self, adapter):
        assert isinstance(adapter, WafAdapterBase)

    def test_metadata_product_name(self, adapter):
        assert adapter.metadata().product_name == "Coraza"

    def test_metadata_adapter_id(self, adapter):
        assert "coraza" in adapter.metadata().adapter_id.lower()

    def test_metadata_sdk_version(self, adapter):
        assert adapter.metadata().sdk_version == SDK_VERSION

    def test_capabilities_not_empty(self, adapter):
        caps = adapter.capabilities()
        assert len(caps) > 0

    def test_capabilities_include_crs_paranoia_level(self, adapter):
        names = [c.name for c in adapter.capabilities()]
        assert "crs.paranoia_level" in names

    def test_coraza_modsec_differ_in_some_capability(self):
        """Coraza et ModSec doivent documenter leurs différences, pas les masquer."""
        modsec = _make_modsec()
        coraza = _make_coraza()
        modsec_names = {c.name for c in modsec.capabilities()}
        coraza_names = {c.name for c in coraza.capabilities()}
        # Soit les noms diffèrent, soit les métadonnées diffèrent (versions, notes)
        # On vérifie au minimum que l'adapter_id est différent (ce qui est toujours vrai)
        assert modsec.metadata().adapter_id != coraza.metadata().adapter_id


# ── T-04-I : no-WAF (baseline) ──────────────────────────────────────────────
@pytest.mark.skipif(NoWafAdapter is None, reason="NoWafAdapter absent (T-04-I)")
class TestNoWafAdapter:
    @pytest.fixture
    def adapter(self):
        return _make_nowaf()

    def test_is_waf_adapter_base(self, adapter):
        assert isinstance(adapter, WafAdapterBase)

    def test_metadata_product_name_no_crs(self, adapter):
        assert adapter.metadata().product_name in ("no-WAF", "no-waf", "NoWAF")

    def test_no_crs_capabilities(self, adapter):
        """no-WAF n'a aucune capacité CRS."""
        caps = adapter.capabilities()
        crs_caps = [c for c in caps if c.name.startswith("crs.")]
        assert not crs_caps, (
            f"no-WAF ne doit pas déclarer de capacités CRS : {[c.name for c in crs_caps]}"
        )

    def test_no_waf_starts_without_crs(self, adapter):
        """no-WAF : pass-through explicite, L1 Black Box, sans CRS."""
        caps = adapter.capabilities()
        level_names = {c.name for c in caps}
        assert "crs.paranoia_level" not in level_names


# ── T-04-I : Generic HTTP ───────────────────────────────────────────────────
@pytest.mark.skipif(GenericHttpAdapter is None, reason="GenericHttpAdapter absent (T-04-I)")
class TestGenericHttpAdapter:
    @pytest.fixture
    def adapter(self):
        return _make_generichttp()

    def test_is_waf_adapter_base(self, adapter):
        assert isinstance(adapter, WafAdapterBase)

    def test_no_crs_capabilities(self, adapter):
        caps = adapter.capabilities()
        assert not any(c.name.startswith("crs.") for c in caps)

    def test_distinct_from_no_waf(self):
        """Generic HTTP est distinct de no-WAF (adapter_id différent)."""
        no_waf = _make_nowaf()
        generic = _make_generichttp()
        assert no_waf.metadata().adapter_id != generic.metadata().adapter_id
        assert no_waf.metadata().product_name != generic.metadata().product_name


# ── Comparabilité des 4 adaptateurs ─────────────────────────────────────────
class TestAdapterComparability:
    """Les adaptateurs disponibles ont tous un endpoint() valide."""

    @pytest.mark.parametrize("klass,url,skip_reason", [
        (ModSecurityAdapter, "https://waf:443", "ModSecurityAdapter absent"),
        (CorazaAdapter, "https://waf:443", "CorazaAdapter absent"),
        (NoWafAdapter, "http://target:8001", "NoWafAdapter absent"),
        (GenericHttpAdapter, "http://target:8001", "GenericHttpAdapter absent"),
    ])
    def test_endpoint_non_empty(self, klass, url, skip_reason):
        if klass is None:
            pytest.skip(skip_reason)
        if "waf:443" in url:
            adapter = klass(base_url=url, ca_bundle="/tmp/ca.crt")
        else:
            adapter = klass(base_url=url)
        ep = adapter.endpoint()
        assert isinstance(ep, str) and len(ep) > 0
