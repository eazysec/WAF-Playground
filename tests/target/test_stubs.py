"""T-03-D — 11 stubs : réponse 501 avec corps capabilities."""
import pytest
from httpx import AsyncClient, ASGITransport

_STUB_ENDPOINTS = [
    "/lab/uploads/",
    "/lab/json/",
    "/lab/xml/",
    "/lab/graphql/",
    "/lab/auth/",
    "/lab/session/",
    "/lab/protocol/",
    "/lab/business/",
    "/lab/response/",
    "/lab/benign/",
    "/lab/performance/",
]


@pytest.mark.asyncio
@pytest.mark.parametrize("path", _STUB_ENDPOINTS)
async def test_stub_returns_501(path, app_simulate):
    async with AsyncClient(transport=ASGITransport(app=app_simulate), base_url="http://test") as c:
        r = await c.get(path)
    assert r.status_code == 501, f"{path} devrait retourner 501, reçu {r.status_code}"


@pytest.mark.asyncio
@pytest.mark.parametrize("path", _STUB_ENDPOINTS)
async def test_stub_has_capabilities(path, app_simulate):
    async with AsyncClient(transport=ASGITransport(app=app_simulate), base_url="http://test") as c:
        r = await c.get(path)
    body = r.json()
    assert body["status"] == "not_implemented"
    assert isinstance(body["capabilities"], list)
    assert len(body["capabilities"]) > 0


@pytest.mark.asyncio
@pytest.mark.parametrize("path", _STUB_ENDPOINTS)
async def test_stub_post_also_501(path, app_simulate):
    """Les stubs répondent 501 aussi en POST."""
    async with AsyncClient(transport=ASGITransport(app=app_simulate), base_url="http://test") as c:
        r = await c.post(path)
    assert r.status_code == 501


@pytest.mark.asyncio
async def test_stubs_count(app_simulate):
    """Exactement 11 endpoints stub."""
    assert len(_STUB_ENDPOINTS) == 11
