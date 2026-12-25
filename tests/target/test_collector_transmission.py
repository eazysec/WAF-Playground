from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from target.transmission import ObservationTransmitter


@pytest.mark.asyncio
async def test_collector_transmission_minimizes_envelope_and_uses_mtls(monkeypatch):
    context = Mock()
    monkeypatch.setattr("target.transmission.ssl.create_default_context", Mock(return_value=context))
    post = AsyncMock(return_value=SimpleNamespace(status_code=201))
    client = AsyncMock()
    client.__aenter__.return_value = SimpleNamespace(post=post)
    factory = Mock(return_value=client)
    monkeypatch.setattr("httpx.AsyncClient", factory)

    transmitter = ObservationTransmitter.for_collector(
        "https://collecteur:8003", ca="ca.pem", cert="target.pem", key="target.key",
        max_retries=1, retry_delay=0,
    )
    assert await transmitter.send_async({
        "observation_id": "observation", "correlation_id": "correlation",
        "created_at": "2026-12-17T00:00:00Z", "status": 204, "content_observed": "fixture secret",
    })
    context.load_cert_chain.assert_called_once_with(certfile="target.pem", keyfile="target.key")
    factory.assert_called_once_with(timeout=5.0, verify=context, trust_env=False)
    post.assert_awaited_once_with("https://collecteur:8003/observations", json={
        "observation_id": "observation", "event_id": "observation", "correlation_id": "correlation",
        "timestamp": "2026-12-17T00:00:00Z", "source": "target", "event_type": "response",
        "native_data": {"http_status": 204},
    })


def test_collector_transmission_rejects_plain_http():
    with pytest.raises(ValueError, match="HTTPS"):
        ObservationTransmitter.for_collector(
            "http://collecteur:8003", ca="ca.pem", cert="target.pem", key="target.key",
            max_retries=1, retry_delay=0,
        )


@pytest.mark.asyncio
async def test_legacy_transport_minimizes_payload_and_does_not_retry_rejection(monkeypatch):
    post = AsyncMock(return_value=SimpleNamespace(status_code=422))
    client = AsyncMock()
    client.__aenter__.return_value = SimpleNamespace(post=post)
    monkeypatch.setattr("httpx.AsyncClient", Mock(return_value=client))
    transmitter = ObservationTransmitter("http://backend:8000", max_retries=3, retry_delay=0)
    minimal = {
        "observation_id": "observation", "correlation_id": "correlation",
        "created_at": "2026-12-17T00:00:00Z", "status": 204,
    }

    assert not await transmitter.send_async({**minimal, "content_observed": "fixture secret"})
    post.assert_awaited_once_with("http://backend:8000/api/observations", json=minimal)
    assert not await transmitter.send_async({"observation_id": "incomplete"})
    assert post.await_count == 1
