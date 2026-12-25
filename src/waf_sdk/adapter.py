"""
waf_sdk.adapter — Classe de base abstraite WafAdapterBase (T-04-C).

Chaque adaptateur WAF (no-WAF, ModSecurity, Coraza, etc.) hérite de cette classe
et implémente au minimum les 4 méthodes obligatoires.

Méthodes obligatoires (abstraites) :
    metadata()      Retourne AdapterMetadata.
    capabilities()  Retourne la liste des Capability de l'instance.
    health()        Retourne un dict {"status": "healthy"|"degraded"|"unhealthy", ...}.
    endpoint()      Retourne l'URL de destination autorisée.

Méthodes optionnelles (par défaut : lèvent UnsupportedOperationError) :
    mode()                  Lecture du mode actif.
    config_read()           Lecture de la configuration.
    config_validate(cfg)    Validation d'une configuration candidate.
    config_apply(cfg)       Application d'une configuration.
    config_export()         Export de la configuration active.
    reload_config(params)   Rechargement dynamique de configuration (LOT-08, T-08-A).
    rules_list()            Liste des règles actives.
    exclusions_list()       Liste des exclusions actives.
    reset()                 Remise à l'état initial.
    events(cursor)          Flux d'événements (pagination par curseur).
    normalize(event)        Normalisation d'un événement natif (sans perte).

Capacité config.hot_reload (LOT-08) :
    Chaque adaptateur déclare la capacité 'config.hot_reload' dans capabilities().
    metadata={'supported': True}       → rechargement dynamique disponible.
    metadata={'supported': False, ...} → modification bloquée, D-47 requis.
    metadata={'supported': 'unsupported'} → non applicable (pas de config WAF).

Contrat :
    - Opérations absentes → UnsupportedOperationError (l'adaptateur ne les prend pas en charge).
    - Opérations hors-contrat → UnknownOperationError (ne pas lever UnsupportedOperationError).
    - Aucun secret dans les messages d'erreur.
    - Les capacités sont constatées par instance (pas seulement par produit).
"""
from __future__ import annotations

import abc
from typing import Any, Iterator, Optional

from waf_sdk.errors import UnsupportedOperationError
from waf_sdk.types import AdapterMetadata, Capability, Event


class WafAdapterBase(abc.ABC):
    """Classe de base abstraite pour tous les adaptateurs WAF du SDK."""

    # ── Méthodes obligatoires ─────────────────────────────────────────────────

    @abc.abstractmethod
    def metadata(self) -> AdapterMetadata:
        """
        Retourne les métadonnées de l'adaptateur (id, produit, versions).
        Toujours disponible, même si le moteur WAF est arrêté.
        """

    @abc.abstractmethod
    def capabilities(self) -> list[Capability]:
        """
        Retourne la liste des capacités déclarées par cette instance.
        La liste peut varier d'une instance à l'autre du même produit
        (selon la configuration et les modules chargés).
        """

    @abc.abstractmethod
    def health(self) -> dict[str, Any]:
        """
        Retourne l'état de santé de l'adaptateur.
        Doit toujours contenir la clé 'status' avec l'une des valeurs :
            'healthy'   : l'adaptateur fonctionne normalement.
            'degraded'  : l'adaptateur fonctionne partiellement.
            'unhealthy' : l'adaptateur est hors service.
        """

    @abc.abstractmethod
    def endpoint(self) -> str:
        """
        Retourne l'URL de la destination autorisée par cet adaptateur.
        Cette valeur est utilisée par le runner pour vérifier que les requêtes
        sont dirigées vers la bonne cible.
        """

    # ── Méthodes optionnelles ─────────────────────────────────────────────────
    # Par défaut : lèvent UnsupportedOperationError.
    # Un adaptateur qui prend en charge l'opération override la méthode.

    def mode(self) -> str:
        """
        Retourne le mode actif de l'adaptateur.
        Exemples : 'detection', 'prevention', 'off'.
        Lève UnsupportedOperationError si non implémenté.
        """
        raise UnsupportedOperationError("mode")

    def config_read(self) -> dict[str, Any]:
        """
        Retourne la configuration active de l'adaptateur.
        Lève UnsupportedOperationError si non implémenté.
        """
        raise UnsupportedOperationError("config_read")

    def config_validate(self, cfg: dict[str, Any]) -> dict[str, Any]:
        """
        Valide une configuration candidate sans l'appliquer.
        Retourne un dict {"valid": bool, "errors": [...]} .
        Lève UnsupportedOperationError si non implémenté.
        """
        raise UnsupportedOperationError("config_validate")

    def config_apply(self, cfg: dict[str, Any]) -> None:
        """
        Applique une nouvelle configuration à l'adaptateur.
        Lève UnsupportedOperationError si non implémenté.
        """
        raise UnsupportedOperationError("config_apply")

    def reload_config(self, params: dict[str, Any]) -> dict[str, Any]:
        """
        Recharge dynamiquement la configuration du moteur WAF (LOT-08, T-08-A).

        params : dict des paramètres à appliquer. Clés reconnues :
            - 'paranoia_level' (int, 1-4) : niveau CRS
            - 'exclusions' (list[str]) : identifiants de règles à exclure

        Retourne un dict {"ok": True, "applied": {...}} si le rechargement réussit.
        Lève UnsupportedOperationError si l'adaptateur ne supporte pas cette opération.
        La capacité 'config.hot_reload' (metadata['supported']) indique si cette
        méthode est utilisable sur cette instance.
        """
        raise UnsupportedOperationError("reload_config")

    def config_export(self) -> dict[str, Any]:
        """
        Exporte la configuration active dans un format portable.
        Lève UnsupportedOperationError si non implémenté.
        """
        raise UnsupportedOperationError("config_export")

    def rules_list(self) -> list[dict[str, Any]]:
        """
        Retourne la liste des règles actives.
        Lève UnsupportedOperationError si non implémenté.
        """
        raise UnsupportedOperationError("rules_list")

    def exclusions_list(self) -> list[dict[str, Any]]:
        """
        Retourne la liste des exclusions de règles actives.
        Lève UnsupportedOperationError si non implémenté.
        """
        raise UnsupportedOperationError("exclusions_list")

    def reset(self) -> None:
        """
        Remet l'adaptateur à l'état initial (configuration par défaut).
        Lève UnsupportedOperationError si non implémenté.
        """
        raise UnsupportedOperationError("reset")

    def events(self, cursor: Optional[str]) -> Iterator[dict[str, Any]]:
        """
        Retourne un itérateur d'événements WAF depuis le curseur donné.
        cursor=None signifie "depuis le début" ou "depuis maintenant" selon l'implémentation.
        Lève UnsupportedOperationError si non implémenté.
        """
        raise UnsupportedOperationError("events")

    def normalize(self, event: dict[str, Any]) -> Event:
        """
        Normalise un événement natif en Event SDK avec minimisation des données sensibles.
        Lève UnsupportedOperationError si non implémenté.
        """
        raise UnsupportedOperationError("normalize")
