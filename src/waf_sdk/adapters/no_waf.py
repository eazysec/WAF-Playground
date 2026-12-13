"""
waf_sdk.adapters.no_waf — Adaptateur pass-through explicite (T-04-I).

Représente l'absence de WAF : toutes les requêtes passent, aucune règle CRS active.
Utilisé comme baseline pour mesurer le delta de protection apporté par un WAF réel.

Différences structurelles vs ModSecurity/Coraza :
    - Aucune capacité CRS (pas de paranoia_level, pas de seuil d'anomalie)
    - Mode "passthrough" fixe
    - Pas de TLS client (pas de mTLS vers collecteur)
    - adapter_id distinct de GenericHttpAdapter
"""
from __future__ import annotations

from typing import Any

from waf_sdk._version import SDK_VERSION
from waf_sdk.adapter import WafAdapterBase
from waf_sdk.types import AdapterMetadata, Capability


class NoWafAdapter(WafAdapterBase):
    """
    Adaptateur pass-through : aucun filtrage, aucune capacité CRS.

    Utilisé en baseline (T-04-I) pour mesurer le delta de protection.
    Les capacités sont intentionnellement vides : l'absence de CRS est
    une propriété documentée, non une omission.
    """

    def __init__(self, base_url: str) -> None:
        self._base_url = base_url

    def metadata(self) -> AdapterMetadata:
        return AdapterMetadata(
            adapter_id="no-waf-passthrough",
            product_name="no-WAF",
            product_version="0.0.0",
            sdk_version=SDK_VERSION,
        )

    def capabilities(self) -> list[Capability]:
        """
        Aucune capacité CRS.

        L'absence est intentionnelle : no-WAF ne filtre pas,
        il n'y a rien à déclarer.
        """
        return []

    def health(self) -> dict[str, Any]:
        return {
            "status": "healthy",
            "adapter": "no-waf-passthrough",
            "note": "pass-through explicite, aucun filtrage actif",
        }

    def endpoint(self) -> str:
        return self._base_url

    def mode(self) -> str:
        return "passthrough"

    def config_read(self) -> dict[str, Any]:
        return {
            "mode": "passthrough",
            "crs": None,
            "note": "no-WAF : aucune configuration CRS",
        }
