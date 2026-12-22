"""
waf_sdk.adapters.generic_http — Adaptateur proxy HTTP sans logs natifs (T-04-I).

Représente un proxy HTTP quelconque ne disposant d'aucune capacité WAF/CRS.
Distinct de NoWafAdapter : il peut agir sur le trafic (réécriture, caching…)
mais sans règles de sécurité identifiables depuis le SDK.

Utilisé pour valider que le SDK distingue bien :
    - pas de WAF (no-WAF) : pass-through explicite
    - proxy générique : composant réseau sans profil de sécurité WAF
"""
from __future__ import annotations

from typing import Any

from waf_sdk._version import SDK_VERSION
from waf_sdk.adapter import WafAdapterBase
from waf_sdk.errors import UnsupportedOperationError
from waf_sdk.types import AdapterMetadata, Capability, CapabilityLevel


class GenericHttpAdapter(WafAdapterBase):
    """
    Adaptateur pour un proxy HTTP générique sans capacité WAF/CRS.

    Différences avec NoWafAdapter (documentées) :
    - adapter_id et product_name distincts
    - Peut représenter un reverse proxy (Nginx, Caddy, HAProxy) sans CRS
    - Utilisé pour tester la comparabilité des 4 adaptateurs (T-04-I)
    """

    def events(self, cursor: str | None):
        raise UnsupportedOperationError("events", reason="unknown_adapter")

    def __init__(self, base_url: str) -> None:
        self._base_url = base_url

    def metadata(self) -> AdapterMetadata:
        return AdapterMetadata(
            adapter_id="generic-http-proxy",
            product_name="GenericProxy",
            product_version="0.0.0",
            sdk_version=SDK_VERSION,
        )

    def capabilities(self) -> list[Capability]:
        """
        Aucune capacité CRS.

        Un proxy générique ne déclare pas de règles de sécurité WAF.
        L'absence est structurelle, non une omission.
        La capacité config.hot_reload est déclarée 'unsupported' : sans configuration
        WAF/CRS, la notion de rechargement ne s'applique pas.
        """
        return [
            Capability(
                name="config.hot_reload",
                level=CapabilityLevel.DECLARED,
                description="Non applicable : aucune configuration WAF/CRS sur ce proxy.",
                metadata={"supported": "unsupported"},
            ),
        ]

    def health(self) -> dict[str, Any]:
        return {
            "status": "healthy",
            "adapter": "generic-http-proxy",
            "note": "proxy HTTP générique, sans profil de sécurité WAF",
        }

    def endpoint(self) -> str:
        return self._base_url

    def mode(self) -> str:
        return "proxy"

    def config_read(self) -> dict[str, Any]:
        return {
            "mode": "proxy",
            "crs": None,
            "note": "GenericProxy : aucune configuration WAF/CRS",
        }
