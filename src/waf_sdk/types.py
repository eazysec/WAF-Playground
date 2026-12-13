"""
waf_sdk.types — Types de données du SDK WAF (T-04-C).

Dataclasses et enums partagés entre la base du SDK et les adaptateurs concrets.
"""
from __future__ import annotations

import enum
from dataclasses import dataclass, field
from typing import Any, Optional


class CapabilityLevel(enum.Enum):
    """
    Niveau de qualification d'une capacité WAF.

    DECLARED  : ce que l'adaptateur annonce dans son manifeste.
    OBSERVED  : ce que l'instance retourne à l'exécution (capabilities endpoint).
    QUALIFIED : ce qui est couvert par des tests de conformité du SDK.

    Ces 3 niveaux sont indépendants et peuvent diverger (par ex. DECLARED ≠ OBSERVED
    si la configuration de l'instance diffère du manifeste produit).
    """
    DECLARED = "declared"
    OBSERVED = "observed"
    QUALIFIED = "qualified"


@dataclass(frozen=True)
class AdapterMetadata:
    """
    Métadonnées obligatoires de tout adaptateur WAF.

    Champs :
        adapter_id      Identifiant unique de l'instance d'adaptateur (ex. 'modsec-prod-1').
        product_name    Nom du produit WAF (ex. 'ModSecurity', 'Coraza', 'no-waf').
        product_version Version du produit (ex. '2.9.7', '3.0.0').
        sdk_version     Version du SDK utilisé (issue de _version.SDK_VERSION).
    """
    adapter_id: str
    product_name: str
    product_version: str
    sdk_version: str


@dataclass(frozen=True)
class Capability:
    """
    Une capacité déclarée/constatée/qualifiée d'un adaptateur.

    Champs :
        name        Nom de la capacité. Préfixe 'crs.' réservé aux extensions OWASP CRS.
                    Exemples : 'crs.paranoia_level', 'crs.inbound_anomaly_threshold'.
        level       Niveau de qualification (CapabilityLevel).
        description Description courte (optionnelle).
        metadata    Données supplémentaires spécifiques à la capacité (optionnel).

    Convention de nommage :
        'crs.*'     Extensions OWASP CRS (paranoia level, anomaly threshold, rule IDs).
        Tout autre préfixe : extensions propres à un moteur non-CRS.
        Le SDK ne présuppose pas que toutes les capacités utilisent le préfixe 'crs.'.
    """
    name: str
    level: CapabilityLevel
    description: str = ""
    metadata: Optional[dict[str, Any]] = field(default=None, compare=False)


@dataclass
class Event:
    """
    Un événement WAF avec sa provenance préservée.

    Règle : aucune normalisation avec perte — les données natives (logs WAF)
    sont préservées dans `native_data`. Le SDK peut enrichir avec des champs
    normalisés, mais ne supprime pas les données d'origine.

    Champs :
        event_id        Identifiant unique de l'événement (généré par l'adaptateur).
        correlation_id  X-Correlation-ID injecté par le runner (corrélation requête/réponse).
        observation_id  Identifiant d'observation unique (corrélation avec le collecteur).
        source          Nom de la source (ex. 'modsecurity', 'coraza', 'target').
        event_type      Type d'événement (ex. 'rule_match', 'request', 'response').
        native_data     Données brutes de l'événement (logs WAF natifs, non modifiés).
        normalized      Champs normalisés (optionnels, ne remplacent pas native_data).
        timestamp       Horodatage ISO 8601 (fourni par la source).
    """
    event_id: str
    correlation_id: str
    observation_id: str
    source: str
    event_type: str
    native_data: dict[str, Any]
    normalized: Optional[dict[str, Any]] = None
    timestamp: Optional[str] = None
