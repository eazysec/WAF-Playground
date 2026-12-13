"""Transmission des observations vers le backend (best-effort, retry borné)."""
import asyncio
import logging

logger = logging.getLogger(__name__)


class ObservationTransmitter:
    """Envoie une observation au backend avec retry borné."""

    def __init__(self, backend_url: str, max_retries: int, retry_delay: float) -> None:
        self.backend_url = backend_url
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self._endpoint = f"{backend_url}/api/observations"

    async def send_async(self, obs: dict) -> bool:
        """Tente d'envoyer l'observation. Retourne True si succès."""
        try:
            import httpx
        except ImportError:
            logger.warning("httpx non disponible — transmission désactivée")
            return False

        for attempt in range(self.max_retries):
            try:
                async with httpx.AsyncClient(timeout=5.0) as client:
                    r = await client.post(self._endpoint, json=obs)
                    if 200 <= r.status_code < 300:
                        return True
            except Exception as exc:
                logger.debug("Tentative %d échouée : %s", attempt + 1, exc)
            if attempt < self.max_retries - 1:
                await asyncio.sleep(self.retry_delay)
        logger.warning(
            "Observation %s non transmise après %d tentatives",
            obs.get("observation_id"),
            self.max_retries,
        )
        return False
