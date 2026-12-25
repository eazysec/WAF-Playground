"""
Chargement et validation des scénarios WAF.

Toujours yaml.safe_load — jamais yaml.load.
"""

from __future__ import annotations

from typing import List

import yaml
from pydantic import ValidationError

from .models import ScenarioModel


class ScenarioValidationError(Exception):
    """Levée quand un scénario YAML ne respecte pas le schéma."""


class CatalogueDuplicateIdError(Exception):
    """Levée quand 2 scénarios du catalogue partagent le même id."""


def load_scenario(yaml_text: str) -> ScenarioModel:
    """
    Charge et valide un scénario depuis une chaîne YAML.

    Lève ScenarioValidationError si :
    - Le YAML est invalide ou contient des tags Python (safe_load)
    - Le schéma Pydantic n'est pas respecté
    - request.path est une URL absolue ou ne commence pas par /
    - fixture contient du code exécutable
    - Un champ inconnu est présent
    """
    try:
        data = yaml.safe_load(yaml_text)
    except yaml.YAMLError as exc:
        raise ScenarioValidationError(f"YAML invalide : {exc}") from exc

    if not isinstance(data, dict):
        raise ScenarioValidationError(
            f"Le document YAML doit être un dict, obtenu : {type(data).__name__}"
        )

    try:
        return ScenarioModel.model_validate(data)
    except ValidationError as exc:
        raise ScenarioValidationError(str(exc)) from exc


def load_catalogue(yaml_texts: List[str]) -> List[ScenarioModel]:
    """
    Charge une liste de scénarios YAML et vérifie l'unicité des id.

    Lève CatalogueDuplicateIdError si 2 scénarios ont le même id.
    Lève ScenarioValidationError sur tout scénario invalide.
    """
    scenarios: List[ScenarioModel] = []
    seen_ids: dict[str, int] = {}

    for idx, yaml_text in enumerate(yaml_texts):
        scenario = load_scenario(yaml_text)
        if scenario.id in seen_ids:
            raise CatalogueDuplicateIdError(
                f"id en double : {scenario.id!r} "
                f"(scénarios {seen_ids[scenario.id]} et {idx})"
            )
        seen_ids[scenario.id] = idx
        scenarios.append(scenario)

    return scenarios
