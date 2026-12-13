"""Value objects — WAF Playground core domain."""
from dataclasses import dataclass


@dataclass(frozen=True)
class AdapterType:
    value: str

    VALID = ("modsecurity-crs", "coraza-crs", "no-waf")

    def __post_init__(self):
        if self.value not in self.VALID:
            raise ValueError(f"AdapterType invalide : {self.value!r}. Valeurs acceptées : {self.VALID}")


@dataclass(frozen=True)
class CampaignStatus:
    value: str

    VALID = ("draft", "running", "completed", "failed", "archived")

    def __post_init__(self):
        if self.value not in self.VALID:
            raise ValueError(f"CampaignStatus invalide : {self.value!r}")
