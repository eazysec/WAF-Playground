"""
waf_sdk.adapters — Implémentations concrètes des adaptateurs WAF (LOT-04).

Adaptateurs disponibles :
    ModSecurityAdapter  T-04-D : ModSecurity + OWASP CRS (référence)
    CorazaAdapter       T-04-E : Coraza + OWASP CRS (second moteur)
    NoWafAdapter        T-04-I : pass-through explicite (baseline)
    GenericHttpAdapter  T-04-I : proxy HTTP sans logs natifs

Registre collector :
    AUDIT_ADAPTERS  Mapping adapter_type → classe adaptateur pour le polling collecteur.
                    À importer depuis waf_sdk.adapters (jamais depuis waf_sdk.adapters.coraza
                    ou waf_sdk.adapters.modsecurity dans le backend).
"""
from waf_sdk.adapters.coraza import CorazaAdapter
from waf_sdk.adapters.modsecurity import ModSecurityAdapter
from waf_sdk.adapters.no_waf import NoWafAdapter

AUDIT_ADAPTERS: dict = {
    "modsecurity": ModSecurityAdapter,
    "modsecurity-crs": ModSecurityAdapter,
    ModSecurityAdapter.ADAPTER_TYPE: ModSecurityAdapter,
    "coraza": CorazaAdapter,
    "coraza-crs": CorazaAdapter,
    CorazaAdapter.ADAPTER_TYPE: CorazaAdapter,
}


def make_adapter(adapter_type: str, base_url: str, ca_bundle: str = "",
                 config_volume_path=None, ack_volume_path=None):
    """Instancie l'adaptateur SDK correspondant à adapter_type.

    À utiliser depuis le backend pour éviter les imports directs vers
    waf_sdk.adapters.coraza / waf_sdk.adapters.modsecurity.
    """
    if adapter_type in ("modsecurity-crs", "modsecurity-nginx-crs", "modsecurity"):
        return ModSecurityAdapter(
            base_url=base_url,
            ca_bundle=ca_bundle,
            config_volume_path=config_volume_path,
            ack_volume_path=ack_volume_path,
        )
    if adapter_type in ("coraza-crs", "coraza-nginx-crs", "coraza"):
        return CorazaAdapter(
            base_url=base_url,
            ca_bundle=ca_bundle,
            config_volume_path=config_volume_path,
            ack_volume_path=ack_volume_path,
        )
    return NoWafAdapter(base_url=base_url)
