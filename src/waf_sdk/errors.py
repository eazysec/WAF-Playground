"""
waf_sdk.errors — Hiérarchie d'erreurs du SDK WAF (T-04-C).

Règle : aucun message d'erreur ne doit contenir de secrets (mots de passe, tokens, clés).
"""


class WafError(Exception):
    """Erreur de base du SDK WAF. Toutes les erreurs du SDK héritent de celle-ci."""


class UnsupportedOperationError(WafError):
    """
    L'opération est connue du SDK mais non implémentée par cet adaptateur.

    Distinct de UnknownOperationError : ici, le SDK connaît l'opération,
    l'adaptateur a simplement choisi de ne pas la prendre en charge.

    Exemple : un adaptateur no-WAF ne prend pas en charge 'mode()'.
    """

    def __init__(self, operation: str, detail: str = "", *, reason: str | None = None) -> None:
        self.operation = operation
        self.reason = reason
        msg = f"Opération non supportée par cet adaptateur : '{operation}'"
        if detail:
            msg += f" — {detail}"
        super().__init__(msg)


class UnknownOperationError(WafError):
    """
    L'opération n'est pas définie dans le contrat SDK.

    Distinct de UnsupportedOperationError : ici, le SDK lui-même ne reconnaît
    pas l'opération (elle est hors-contrat).

    Exemple : appeler une méthode spécifique à un moteur sans passer par le contrat.
    """

    def __init__(self, operation: str, detail: str = "") -> None:
        self.operation = operation
        msg = f"Opération inconnue du contrat SDK : '{operation}'"
        if detail:
            msg += f" — {detail}"
        super().__init__(msg)


class RotationDetectedError(WafError):
    """The persisted collector position is no longer available."""


class InvalidEventError(WafError):
    """The collector envelope cannot be normalized."""
