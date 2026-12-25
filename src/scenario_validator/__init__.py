"""
scenario_validator — module de chargement et de validation des scénarios WAF.

Exports publics :
    load_scenario          : charge et valide un scénario depuis une chaîne YAML
    load_catalogue         : charge une liste de scénarios avec contrôle de doublons
    ScenarioValidationError : levée sur tout scénario invalide
    CatalogueDuplicateIdError : levée sur doublon d'id dans le catalogue
"""

from .validator import (
    CatalogueDuplicateIdError,
    ScenarioValidationError,
    load_catalogue,
    load_scenario,
)

__all__ = [
    "load_scenario",
    "load_catalogue",
    "ScenarioValidationError",
    "CatalogueDuplicateIdError",
]
