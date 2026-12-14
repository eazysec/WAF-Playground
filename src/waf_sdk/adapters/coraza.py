"""
waf_sdk.adapters.coraza — Adaptateur Coraza + OWASP CRS (T-04-E).

Implémente WafAdapterBase pour Coraza (moteur Go, conteneur nginx-coraza ou caddy-coraza).
Même contrat d'interface que ModSecurity (D-14).

Différences Coraza vs ModSecurity (documentées, non masquées) :
    - Coraza est écrit en Go (libcoraza) ; ModSecurity en C (libmodsecurity3).
    - Score propriétaire : coraza.score (non comparable avec TX:anomaly_score ModSecurity).
    - SecAuditLog2 absent de Coraza.
    - Certaines directives ModSecurity non supportées par Coraza (voir manifeste).
    - Comportement JSON parser peut différer sur certains payloads.

Activation sélective : Coraza et ModSecurity ne tournent pas simultanément par défaut.
L'adaptateur actif est contrôlé par la variable d'environnement WAF_ADAPTER dans Compose.
"""
from __future__ import annotations

from typing import Any

from waf_sdk._version import SDK_VERSION
from waf_sdk.adapter import WafAdapterBase
from waf_sdk.types import AdapterMetadata, Capability, CapabilityLevel


class CorazaAdapter(WafAdapterBase):
    """
    Adaptateur pour Coraza + OWASP CRS.

    Même contrat d'interface que ModSecurityAdapter (D-14).
    Les différences de comportement et de capacités sont documentées explicitement.
    Les scores propriétaires ne sont pas transposés entre moteurs.
    """

    ADAPTER_TYPE = "coraza-nginx-crs"
    PRODUCT_VERSION = "2.0.1"
    CRS_VERSION = "4.9.0"

    def __init__(
        self,
        base_url: str,
        ca_bundle: str,
        paranoia_level: int = 1,
        inbound_anomaly_threshold: int = 5,
        outbound_anomaly_threshold: int = 4,
        product_version: str = PRODUCT_VERSION,
    ) -> None:
        self._base_url = base_url
        self._ca_bundle = ca_bundle
        self._paranoia_level = paranoia_level
        self._inbound_threshold = inbound_anomaly_threshold
        self._outbound_threshold = outbound_anomaly_threshold
        self._product_version = product_version

    def metadata(self) -> AdapterMetadata:
        return AdapterMetadata(
            adapter_id="coraza-nginx-crs",
            product_name="Coraza",
            product_version=self._product_version,
            sdk_version=SDK_VERSION,
        )

    def capabilities(self) -> list[Capability]:
        """
        Capacités Coraza + CRS déclarées par cette instance.

        Différences avec ModSecurity (documentées, non masquées) :
        - Score propriétaire coraza.score : non comparable avec TX:anomaly_score
        - SecAuditLog2 absent de Coraza
        - Moteur Go (libcoraza) vs C (libmodsecurity3)
        """
        return [
            Capability(
                name="crs.paranoia_level",
                level=CapabilityLevel.DECLARED,
                description="Niveau de paranoïa OWASP CRS (1-4). Configuré via env PARANOIA.",
                metadata={
                    "current": self._paranoia_level,
                    "default": 1,
                    "range": [1, 2, 3, 4],
                    "crs_version": self.CRS_VERSION,
                },
            ),
            Capability(
                name="crs.inbound_anomaly_threshold",
                level=CapabilityLevel.DECLARED,
                description="Score d'anomalie entrant (défaut 5).",
                metadata={
                    "current": self._inbound_threshold,
                    "default": 5,
                },
            ),
            Capability(
                name="crs.outbound_anomaly_threshold",
                level=CapabilityLevel.DECLARED,
                description="Score d'anomalie sortant (défaut 4).",
                metadata={
                    "current": self._outbound_threshold,
                    "default": 4,
                },
            ),
            Capability(
                name="crs.rule_ids",
                level=CapabilityLevel.DECLARED,
                description="Identifiants de règles CRS actives.",
                metadata={
                    "score_key": "coraza.score",
                    "note": (
                        "Score coraza.score propriétaire Coraza, "
                        "non comparable avec TX:anomaly_score ModSecurity"
                    ),
                    "absent_vs_modsec": ["SecAuditLog2"],
                    "engine": "Go (libcoraza)",
                },
            ),
        ]

    def health(self) -> dict[str, Any]:
        return {
            "status": "healthy",
            "adapter": "coraza-nginx-crs",
            "paranoia_level": self._paranoia_level,
            "note": "health check via GET /health (implémentation réseau en T-04-G)",
        }

    def endpoint(self) -> str:
        return self._base_url

    def mode(self) -> str:
        return "detection"

    def config_read(self) -> dict[str, Any]:
        return {
            "paranoia_level": self._paranoia_level,
            "inbound_anomaly_threshold": self._inbound_threshold,
            "outbound_anomaly_threshold": self._outbound_threshold,
            "product_version": self._product_version,
            "crs_version": self.CRS_VERSION,
            "engine": "Go (libcoraza)",
        }

    def config_apply(self, snap_data: dict) -> Any:  # noqa: C901
        """Vérifie la configuration WAF active contre le snapshot (post docker-compose up).

        Dans cette architecture, la configuration WAF est appliquée via les variables
        d'environnement Compose (docker compose up waf), pas via API dynamique.
        Cette méthode vérifie que la configuration effectivement active correspond
        au snapshot en sondant GET /health du WAF.

        1. Vérifie adapter_type du snapshot contre ADAPTER_TYPE.
        2. Sonde GET /health du WAF.
        3. Vérifie adapter auto-reporté, version CRS et paranoia_level si présents.
        4. Lève RuntimeError si un champ vérifié ne correspond pas au snapshot.
        """
        expected_adapter = snap_data.get("adapter_type", "") if snap_data else ""
        # Accepter les alias noms courts et noms complets
        _adapter_aliases = {
            "coraza-crs": self.ADAPTER_TYPE,
            self.ADAPTER_TYPE: self.ADAPTER_TYPE,
        }
        resolved_expected = _adapter_aliases.get(expected_adapter, expected_adapter)
        if expected_adapter and resolved_expected != self.ADAPTER_TYPE:
            raise RuntimeError(
                f"config_apply : type d'adaptateur incorrect "
                f"(attendu '{expected_adapter}', actif '{self.ADAPTER_TYPE}')"
            )
        try:
            import httpx
            verify = self._ca_bundle if self._ca_bundle else True
            with httpx.Client(verify=verify, timeout=10.0, trust_env=False) as client:
                resp = client.get(f"{self._base_url}/health")
                resp.raise_for_status()
                try:
                    waf_body = resp.json()
                except Exception:
                    waf_body = {}
            waf_reported_adapter = waf_body.get("adapter", "")
            waf_reported_crs = waf_body.get("crs", "")
            # Vérifier l'identité auto-reportée par le WAF
            if waf_reported_adapter and waf_reported_adapter != self.ADAPTER_TYPE:
                raise RuntimeError(
                    f"config_apply : le WAF auto-reporte '{waf_reported_adapter}', "
                    f"attendu '{self.ADAPTER_TYPE}'"
                )
            # Vérifier la version CRS si présente dans le snapshot et reportée par le WAF
            snap_crs = snap_data.get("crs_version", "") if snap_data else ""
            if snap_crs and waf_reported_crs and snap_crs != waf_reported_crs:
                raise RuntimeError(
                    f"config_apply : version CRS WAF '{waf_reported_crs}' ≠ snapshot '{snap_crs}'"
                )
            # Vérifier paranoia_level si présent dans le snapshot.
            # Le WAF /health ne reporte pas paranoia_level : si le snapshot l'exige,
            # la preuve est absente → fail-secure (RuntimeError).
            waf_reported_pl = waf_body.get("paranoia_level", None)
            snap_pl = snap_data.get("paranoia_level", None) if snap_data else None
            if snap_pl is not None:
                if waf_reported_pl is None:
                    raise RuntimeError(
                        f"config_apply : paranoia_level={snap_pl} dans le snapshot "
                        "mais non reporté par le WAF via /health — configuration non vérifiable"
                    )
                if snap_pl != waf_reported_pl:
                    raise RuntimeError(
                        f"config_apply : paranoia_level WAF {waf_reported_pl} ≠ snapshot {snap_pl}"
                    )
            return {
                "ok": True,
                "adapter": self.ADAPTER_TYPE,
                "waf_reported_adapter": waf_reported_adapter,
                "waf_reported_crs": waf_reported_crs,
                "snap_adapter_verified": bool(expected_adapter),
                "snap_crs_verified": bool(snap_crs and waf_reported_crs),
                "snap_pl_verified": snap_pl is not None and waf_reported_pl is not None,
            }
        except RuntimeError:
            raise
        except Exception as exc:
            raise RuntimeError(
                f"config_apply CorazaAdapter : WAF inaccessible ({exc})"
            )
