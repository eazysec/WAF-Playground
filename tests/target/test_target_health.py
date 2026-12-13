"""T-03-D — Health et startup."""
import pytest
import os
from httpx import AsyncClient, ASGITransport


@pytest.mark.asyncio
async def test_health_simulate(app_simulate):
    async with AsyncClient(transport=ASGITransport(app=app_simulate), base_url="http://test") as c:
        r = await c.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["mode"] == "simulate"
    assert body["service"] == "playground-target"


@pytest.mark.asyncio
async def test_health_observe(app_observe):
    async with AsyncClient(transport=ASGITransport(app=app_observe), base_url="http://test") as c:
        r = await c.get("/health")
    assert r.status_code == 200
    assert r.json()["mode"] == "observe"


@pytest.mark.asyncio
async def test_health_secure(app_secure):
    async with AsyncClient(transport=ASGITransport(app=app_secure), base_url="http://test") as c:
        r = await c.get("/health")
    assert r.status_code == 200
    assert r.json()["mode"] == "secure"


@pytest.mark.asyncio
async def test_health_vulnerable(app_vulnerable):
    async with AsyncClient(transport=ASGITransport(app=app_vulnerable), base_url="http://test") as c:
        r = await c.get("/health")
    assert r.status_code == 200
    assert r.json()["mode"] == "vulnerable"


def test_vulnerable_refuses_without_flag(tmp_data_dir, monkeypatch):
    """Mode Vulnerable sans WAF_TARGET_VULNERABLE_AUTHORIZED=1 : RuntimeError."""
    monkeypatch.setenv("WAF_TARGET_MODE", "vulnerable")
    monkeypatch.delenv("WAF_TARGET_VULNERABLE_AUTHORIZED", raising=False)
    from target.config import assert_vulnerable_authorized
    with pytest.raises(RuntimeError, match="WAF_TARGET_VULNERABLE_AUTHORIZED"):
        assert_vulnerable_authorized()


def test_vulnerable_allowed_with_flag(tmp_data_dir, monkeypatch):
    """Mode Vulnerable avec WAF_TARGET_VULNERABLE_AUTHORIZED=1 : pas d'erreur."""
    monkeypatch.setenv("WAF_TARGET_MODE", "vulnerable")
    monkeypatch.setenv("WAF_TARGET_VULNERABLE_AUTHORIZED", "1")
    from target.config import assert_vulnerable_authorized
    assert_vulnerable_authorized()  # ne doit pas lever


def test_invalid_mode_raises(tmp_data_dir, monkeypatch):
    monkeypatch.setenv("WAF_TARGET_MODE", "invalid_mode")
    from target.config import get_mode
    with pytest.raises(ValueError, match="invalide"):
        get_mode()
