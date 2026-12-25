"""Adaptateur SDK WAF de base."""


class UnsupportedOperationError(Exception):
    """Levée quand l'opération n'est pas supportée par cet adaptateur."""


class BaseAdapter:
    def __init__(self, base_url: str, ca_bundle: str = "") -> None:
        self.base_url = base_url
        self.ca_bundle = ca_bundle

    def config_apply(self, snap_data: dict) -> None:
        raise UnsupportedOperationError(
            f"{type(self).__name__} ne supporte pas config_apply. "
            "Rechargement manuel de la configuration WAF requis."
        )
