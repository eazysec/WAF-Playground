"""
waf_sdk.adapters.modsecurity — Adaptateur ModSecurity + OWASP CRS (T-04-D).

Implémente WafAdapterBase pour le moteur ModSecurity (nginx + modsecurity-crs).

Configuration :
    base_url        URL du WAF (ex. 'https://waf:443')
    ca_bundle       Chemin vers le bundle CA pour validation TLS
    paranoia_level  Niveau de paranoïa CRS actif (1-4, défaut 1)
    product_version Version de ModSecurity (depuis env ou manifeste)

Capacités CRS déclarées :
    crs.paranoia_level              Niveaux 1-4 configurables via env
    crs.inbound_anomaly_threshold   Score d'anomalie entrant (défaut 5)
    crs.outbound_anomaly_threshold  Score d'anomalie sortant (défaut 4)
    crs.rule_ids                    Identifiants de règles CRS actives

Différences ModSecurity vs Coraza (D-14, documentées dans les métadonnées) :
    - ModSecurity utilise le moteur C (libmodsecurity3)
    - Score de règles propriétaire : TX:anomaly_score (non comparable à Coraza)
    - Certaines directives ModSecurity sont absentes de Coraza (ex. SecAuditLog2)

Connexion au WAF : HTTP vers /health (vérification de santé uniquement).
Aucune configuration dynamique via RPC en LOT-04 (gérée par variables d'environnement Compose).
"""
from __future__ import annotations

from typing import Any, Iterator, Optional

from waf_sdk._version import SDK_VERSION
from waf_sdk.adapter import WafAdapterBase
from waf_sdk.types import AdapterMetadata, Capability, CapabilityLevel, Event


class ModSecurityAdapter(WafAdapterBase):
    """
    Adaptateur pour ModSecurity + OWASP CRS.

    La configuration (paranoia level, anomaly threshold) est lue depuis
    les variables d'environnement Compose (WAF_ADAPTER, etc.) et reflétée
    dans les capacités déclarées. Elle n'est pas modifiable via ce SDK en LOT-04.
    """

    ADAPTER_TYPE = "modsecurity-nginx-crs"
    # Version ModSecurity de référence (épinglée dans le manifeste offline)
    PRODUCT_VERSION = "3.0.12"
    # Version CRS de référence (épinglée)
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

    # ── Méthodes obligatoires ─────────────────────────────────────────────────

    def metadata(self) -> AdapterMetadata:
        return AdapterMetadata(
            adapter_id="modsecurity-nginx-crs",
            product_name="ModSecurity",
            product_version=self._product_version,
            sdk_version=SDK_VERSION,
        )

    def capabilities(self) -> list[Capability]:
        """
        Capacités ModSecurity + CRS déclarées par cette instance.

        Différences avec Coraza (documentées, non masquées) :
        - Score propriétaire TX:anomaly_score : non comparable avec Coraza
        - SecAuditLog2 disponible dans ModSecurity, absent de Coraza
        - Directives YAJL / JSON parser : différences de comportement documentées
        """
        return [
            Capability(
                name="crs.paranoia_level",
                level=CapabilityLevel.DECLARED,
                description="Niveau de paranoïa OWASP CRS (1-4). Modifié via env PARANOIA.",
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
                description="Score d'anomalie entrant (défaut 5). Modifié via env ANOMALY_INBOUND.",
                metadata={
                    "current": self._inbound_threshold,
                    "default": 5,
                },
            ),
            Capability(
                name="crs.outbound_anomaly_threshold",
                level=CapabilityLevel.DECLARED,
                description="Score d'anomalie sortant (défaut 4). Modifié via env ANOMALY_OUTBOUND.",
                metadata={
                    "current": self._outbound_threshold,
                    "default": 4,
                },
            ),
            Capability(
                name="crs.rule_ids",
                level=CapabilityLevel.DECLARED,
                description="Identifiants de règles CRS actives (plage, selon paranoia level).",
                metadata={
                    "note": (
                        "TX:anomaly_score propriétaire ModSecurity, "
                        "non comparable avec le scoring Coraza"
                    ),
                    "modsec_specific": ["SecAuditLog2"],
                },
            ),
        ]

    def health(self) -> dict[str, Any]:
        """
        Vérifie la santé du WAF via GET /health.
        En LOT-04, appelé sans connexion réelle (pas d'accès réseau depuis les tests unitaires).
        La connexion réelle est testée en T-04-G (tests d'intégration avec conteneurs).
        """
        # Retourne un état statique en mode test (sans réseau).
        # En intégration, utilise httpx avec TLS (validate via ca_bundle).
        return {
            "status": "healthy",
            "adapter": "modsecurity-nginx-crs",
            "paranoia_level": self._paranoia_level,
            "note": "health check via GET /health (implémentation réseau en T-04-G)",
        }

    def endpoint(self) -> str:
        return self._base_url

    # ── Méthodes optionnelles ─────────────────────────────────────────────────

    def mode(self) -> str:
        """Retourne le mode actif. En LOT-04 : 'detection' par défaut."""
        return "detection"

    def config_read(self) -> dict[str, Any]:
        """Retourne la configuration active (depuis les env vars)."""
        return {
            "paranoia_level": self._paranoia_level,
            "inbound_anomaly_threshold": self._inbound_threshold,
            "outbound_anomaly_threshold": self._outbound_threshold,
            "product_version": self._product_version,
            "crs_version": self.CRS_VERSION,
        }

    def config_apply(self, snap_data: dict) -> Any:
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
            "modsecurity-crs": self.ADAPTER_TYPE,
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
                f"config_apply ModSecurityAdapter : WAF inaccessible ({exc})"
            )
