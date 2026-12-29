"""Transmission des observations HTTP avec retry borné."""
import asyncio
import logging
import ssl
from urllib.parse import urlsplit

logger = logging.getLogger(__name__)


class ObservationTransmitter:
    """Transmet une observation au collecteur mTLS ou à l’ancien endpoint."""

    def __init__(self, backend_url: str, max_retries: int, retry_delay: float) -> None:
        self.backend_url = backend_url
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self._endpoint = f"{backend_url}/api/observations"
        self._tls_context = None

    @classmethod
    def for_collector(cls, url, *, ca, cert, key, max_retries, retry_delay):
        parsed = urlsplit(url)
        if (parsed.scheme != "https" or not parsed.hostname or parsed.username is not None
                or parsed.path not in ("", "/") or parsed.query or parsed.fragment):
            raise ValueError("Le collecteur exige une origine HTTPS")
        context = ssl.create_default_context(cafile=ca)
        context.load_cert_chain(certfile=cert, keyfile=key)
        transmitter = cls(url.rstrip("/"), max_retries, retry_delay)
        transmitter._endpoint = f"{url.rstrip('/')}/observations"
        transmitter._tls_context = context
        return transmitter

    async def send_async(self, obs: dict) -> bool:
        """Tente d'envoyer l'observation. Retourne True si succès."""
        try:
            import httpx
        except ImportError:
            logger.warning("httpx non disponible — transmission désactivée")
            return False

        try:
            body = {name: obs[name] for name in ("observation_id", "correlation_id", "created_at", "status")}
        except KeyError:
            logger.warning("Observation HTTP incomplète")
            return False
        options = {"timeout": 5.0}
        if self._tls_context is not None:
            options.update(verify=self._tls_context, trust_env=False)
            body = {
                "observation_id": body["observation_id"], "event_id": body["observation_id"],
                "correlation_id": body["correlation_id"], "timestamp": body["created_at"],
                "source": "target", "event_type": "response",
                "native_data": {"http_status": body["status"]},
            }
        for attempt in range(self.max_retries):
            try:
                async with httpx.AsyncClient(**options) as client:
                    r = await client.post(self._endpoint, json=body)
                    if 200 <= r.status_code < 300:
                        return True
                    if r.status_code < 500 and r.status_code != 429:
                        logger.warning("Observation HTTP refusée (%d)", r.status_code)
                        return False
            except httpx.RequestError as exc:
                logger.debug("Tentative %d échouée (%s)", attempt + 1, type(exc).__name__)
            if attempt < self.max_retries - 1:
                await asyncio.sleep(self.retry_delay)
        logger.warning(
            "Observation %s non transmise après %d tentatives",
            obs.get("observation_id"),
            self.max_retries,
        )
        return False
