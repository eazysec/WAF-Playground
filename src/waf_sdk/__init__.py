"""
waf_sdk — SDK contrat d'adaptateur WAF (T-04-C, LOT-04).

Ce module définit le contrat que chaque adaptateur WAF doit respecter.
Il est agnostique au moteur WAF et extensible sans modification du Core/UI/scénarios.

Exports publics :
    WafAdapterBase         Classe de base abstraite pour tous les adaptateurs.
    WafError               Erreur de base du SDK.
    UnsupportedOperationError  Opération connue mais non implémentée par cet adaptateur.
    UnknownOperationError      Opération inconnue du SDK (non définie dans le contrat).
    CapabilityLevel        Enum : DECLARED / OBSERVED / QUALIFIED.
    AdapterMetadata        Dataclass : metadata obligatoires.
    Capability             Dataclass : une capacité avec son niveau.
    Event                  Dataclass : un événement WAF avec provenance.
    SDK_VERSION            Version du SDK (semver string).
"""
from waf_sdk._version import SDK_VERSION
from waf_sdk.errors import WafError, UnsupportedOperationError, UnknownOperationError
from waf_sdk.types import CapabilityLevel, AdapterMetadata, Capability, Event
from waf_sdk.adapter import WafAdapterBase

__all__ = [
    "SDK_VERSION",
    "WafError",
    "UnsupportedOperationError",
    "UnknownOperationError",
    "CapabilityLevel",
    "AdapterMetadata",
    "Capability",
    "Event",
    "WafAdapterBase",
]
