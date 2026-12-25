"""
tests/lot08/conftest_helpers.py — Helpers partagés pour les tests LOT-08.

validate_config_params : validation des paramètres de configuration WAF
avant tout appel SDK. Cette logique sera implémentée côté backend
(src/backend/api/routers/waf_config.py), mais les tests unitaires
l'importent ici pour vérifier le comportement indépendamment du backend.
"""
from __future__ import annotations

_ALLOWED_PARAMS = {"paranoia_level", "exclusions"}
_PARANOIA_RANGE = range(1, 5)  # 1 à 4 inclus


def validate_config_params(params: dict) -> None:
    """
    Valide les paramètres de configuration WAF avant appel SDK.

    Règles :
    - params vide → ValueError("empty")
    - clé inconnue → ValueError("unknown_param: <clé>")
    - paranoia_level hors plage 1-4 → ValueError("paranoia_level: ...")
    - clé commençant par '__' (pollution de prototype) → ValueError

    Lève ValueError avec un message décrivant le problème.
    Ne fait aucun appel réseau ni SDK.
    """
    if not params:
        raise ValueError("empty: config_params is empty, nothing to modify")

    for key in params:
        if key.startswith("__"):
            raise ValueError(f"forbidden key: {key!r}")
        if key not in _ALLOWED_PARAMS:
            raise ValueError(f"unknown_param: {key!r} is not an allowed configuration parameter")

    pl = params.get("paranoia_level")
    if pl is not None:
        if not isinstance(pl, int) or pl not in _PARANOIA_RANGE:
            raise ValueError(
                f"paranoia_level: {pl!r} is out of range; allowed values are 1, 2, 3, 4"
            )
