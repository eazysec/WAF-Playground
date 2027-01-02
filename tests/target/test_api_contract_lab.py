"""T-W16 — Module api_contract_lab : gap entre spec OpenAPI et validation applicative.

Teste les 4 modes (simulate, observe, secure, vulnerable) et la cohérence de la spec.
"""
import pytest
from httpx import AsyncClient, ASGITransport


# ──────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────

async def _post(app, path: str, json: dict | None = None, headers: dict | None = None):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        return await c.post(path, json=json or {}, headers=headers or {})


async def _get(app, path: str):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        return await c.get(path)


# ──────────────────────────────────────────────────────
# Spec endpoint
# ──────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_spec_returns_openapi_fragment(app_simulate):
    r = await _get(app_simulate, "/lab/api-contract/spec")
    assert r.status_code == 200
    body = r.json()
    assert "openapi" in body
    assert "components" in body
    schema = body["components"]["schemas"]["Item"]
    # owner doit être déclaré format email dans la spec
    assert schema["properties"]["owner"]["format"] == "email"
    # done doit être déclaré type boolean
    assert schema["properties"]["done"]["type"] == "boolean"
    # priority doit avoir minimum et maximum
    assert schema["properties"]["priority"]["minimum"] == 1
    assert schema["properties"]["priority"]["maximum"] == 5


@pytest.mark.asyncio
async def test_spec_same_in_all_modes(app_secure):
    """La spec ne change pas selon le mode applicatif."""
    r = await _get(app_secure, "/lab/api-contract/spec")
    assert r.status_code == 200
    assert "components" in r.json()


# ──────────────────────────────────────────────────────
# Mode OBSERVE
# ──────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_observe_items(app_observe):
    r = await _post(app_observe, "/lab/api-contract/items",
                    json={"owner": "test@example.com", "done": True})
    assert r.status_code == 200
    assert r.json()["mode"] == "observe"


# ──────────────────────────────────────────────────────
# Mode SIMULATE — app permissive (comme Spring Boot par défaut)
# ──────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_simulate_accepts_well_formed(app_simulate):
    """Requête conforme à la spec : HTTP 200, accepted=True."""
    r = await _post(app_simulate, "/lab/api-contract/items",
                    json={"owner": "alice@example.com", "description": "task", "priority": 3, "done": True})
    assert r.status_code == 200
    body = r.json()
    assert body["accepted"] is True
    assert body["mode"] == "simulate"


@pytest.mark.asyncio
async def test_simulate_accepts_malformed_owner(app_simulate):
    """owner non-email : HTTP 200 (app permissive, pas de validation)."""
    r = await _post(app_simulate, "/lab/api-contract/items",
                    json={"owner": "not-an-email", "done": True})
    assert r.status_code == 200
    body = r.json()
    assert body["accepted"] is True
    # La spec_violations liste les champs qui violent le contrat
    assert any(v["field"] == "owner" for v in body["spec_violations"])


@pytest.mark.asyncio
async def test_simulate_accepts_done_as_string(app_simulate):
    """done en string : HTTP 200 (app permissive)."""
    r = await _post(app_simulate, "/lab/api-contract/items",
                    json={"owner": "alice@example.com", "done": "maybe"})
    assert r.status_code == 200
    body = r.json()
    assert body["accepted"] is True
    assert any(v["field"] == "done" for v in body["spec_violations"])


@pytest.mark.asyncio
async def test_simulate_accepts_priority_out_of_range(app_simulate):
    """priority=99 hors range [1-5] : HTTP 200 (app permissive)."""
    r = await _post(app_simulate, "/lab/api-contract/items",
                    json={"owner": "alice@example.com", "priority": 99, "done": True})
    assert r.status_code == 200
    assert r.json()["accepted"] is True
    assert any(v["field"] == "priority" for v in r.json()["spec_violations"])


@pytest.mark.asyncio
async def test_simulate_no_violations_on_valid(app_simulate):
    """Requête valide : aucune violation de spec."""
    r = await _post(app_simulate, "/lab/api-contract/items",
                    json={"owner": "alice@example.com", "priority": 2, "done": False})
    assert r.status_code == 200
    assert r.json()["spec_violations"] == []


@pytest.mark.asyncio
async def test_simulate_missing_required_owner_still_accepted(app_simulate):
    """owner manquant (champ required dans la spec) : HTTP 200 (app permissive)."""
    r = await _post(app_simulate, "/lab/api-contract/items",
                    json={"done": True, "priority": 1})
    assert r.status_code == 200
    body = r.json()
    assert body["accepted"] is True
    assert any(v["field"] == "owner" for v in body["spec_violations"])


# ──────────────────────────────────────────────────────
# Mode SECURE — validation applicative active
# ──────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_secure_accepts_well_formed(app_secure):
    """Requête valide en mode SECURE : HTTP 200."""
    r = await _post(app_secure, "/lab/api-contract/items",
                    json={"owner": "alice@example.com", "priority": 2, "done": False})
    assert r.status_code == 200
    body = r.json()
    assert body["accepted"] is True
    assert body["mode"] == "secure"


@pytest.mark.asyncio
async def test_secure_rejects_malformed_owner(app_secure):
    """owner non-email en mode SECURE : HTTP 400."""
    r = await _post(app_secure, "/lab/api-contract/items",
                    json={"owner": "not-an-email", "done": True})
    assert r.status_code == 400
    body = r.json()
    assert body["blocked"] is True
    assert body["validation_error"]["field"] == "owner"


@pytest.mark.asyncio
async def test_secure_rejects_done_as_string(app_secure):
    """done en string en mode SECURE : HTTP 400."""
    r = await _post(app_secure, "/lab/api-contract/items",
                    json={"owner": "alice@example.com", "done": "maybe"})
    assert r.status_code == 400
    body = r.json()
    assert body["blocked"] is True
    assert body["validation_error"]["field"] == "done"


@pytest.mark.asyncio
async def test_secure_rejects_priority_out_of_range(app_secure):
    """priority hors [1-5] en mode SECURE : HTTP 400."""
    r = await _post(app_secure, "/lab/api-contract/items",
                    json={"owner": "alice@example.com", "priority": 99, "done": True})
    assert r.status_code == 400
    body = r.json()
    assert body["blocked"] is True
    assert body["validation_error"]["field"] == "priority"


@pytest.mark.asyncio
async def test_secure_rejects_missing_owner(app_secure):
    """owner manquant (required) en mode SECURE : HTTP 400."""
    r = await _post(app_secure, "/lab/api-contract/items",
                    json={"done": True})
    assert r.status_code == 400
    body = r.json()
    assert body["blocked"] is True
    assert body["validation_error"]["field"] == "owner"


# ──────────────────────────────────────────────────────
# Mode VULNERABLE — identique à SIMULATE (permissif)
# ──────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_vulnerable_accepts_malformed(app_vulnerable):
    """Mode VULNERABLE : aussi permissif que SIMULATE."""
    r = await _post(app_vulnerable, "/lab/api-contract/items",
                    json={"owner": "not-email", "done": "string", "priority": -1})
    assert r.status_code == 200
    assert r.json()["accepted"] is True


# ──────────────────────────────────────────────────────
# Corrélation ID
# ──────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_correlation_id_propagated(app_simulate):
    cid = "test-w16-correl-456"
    r = await _post(app_simulate, "/lab/api-contract/items",
                    json={"owner": "x@y.com", "done": True},
                    headers={"X-Correlation-ID": cid})
    assert r.json()["correlation_id"] == cid
