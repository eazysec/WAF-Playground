"""Configuration et validation du mode de la cible."""
import os
from enum import Enum


class TargetMode(str, Enum):
    OBSERVE = "observe"
    SIMULATE = "simulate"
    VULNERABLE = "vulnerable"
    SECURE = "secure"


def get_mode() -> TargetMode:
    raw = os.environ.get("WAF_TARGET_MODE", "simulate").strip().lower()
    try:
        return TargetMode(raw)
    except ValueError:
        raise ValueError(
            f"WAF_TARGET_MODE invalide : '{raw}'. "
            f"Valeurs acceptées : {[m.value for m in TargetMode]}"
        )


def assert_vulnerable_authorized() -> None:
    """Lève RuntimeError si le mode Vulnerable est demandé sans autorisation explicite."""
    mode = get_mode()
    if mode == TargetMode.VULNERABLE:
        authorized = os.environ.get("WAF_TARGET_VULNERABLE_AUTHORIZED", "")
        if authorized != "1":
            raise RuntimeError(
                "Le mode Vulnerable nécessite WAF_TARGET_VULNERABLE_AUTHORIZED=1. "
                "Démarrage refusé."
            )


MAX_CAPTURE_BYTES: int = int(os.environ.get("WAF_TARGET_MAX_CAPTURE_BYTES", "4096"))
MAX_READ_BYTES: int = int(os.environ.get("WAF_TARGET_MAX_READ_BYTES", str(1024 * 1024)))
DATA_DIR: str = os.environ.get("WAF_TARGET_DATA_DIR", "/data/target")
BACKEND_URL: str = os.environ.get("WAF_BACKEND_URL", "http://backend:8000")
TRANSMISSION_MAX_RETRIES: int = int(os.environ.get("WAF_TARGET_MAX_RETRIES", "3"))
TRANSMISSION_RETRY_DELAY: float = float(os.environ.get("WAF_TARGET_RETRY_DELAY", "1.0"))
