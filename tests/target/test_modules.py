"""T-03-D — 5 modules opérationnels : réponses correctes et déterministes."""
import pytest
from httpx import AsyncClient, ASGITransport


# ──────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────

async def _get(app, path: str, params: dict | None = None, headers: dict | None = None):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        return await c.get(path, params=params or {}, headers=headers or {})


# ──────────────────────────────────────────────────────
# HTTP module
# ──────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_http_simulate_returns_200(app_simulate):
    r = await _get(app_simulate, "/lab/http/")
    assert r.status_code == 200
    body = r.json()
    assert body["module"] == "http"
    assert body["mode"] == "simulate"
    assert "simulated_status" in body
    assert "correlation_id" in body


@pytest.mark.asyncio
async def test_http_observe_no_analysis(app_observe):
    r = await _get(app_observe, "/lab/http/")
    assert r.status_code == 200
    body = r.json()
    assert body["mode"] == "observe"
    assert body["analysis"] is None


@pytest.mark.asyncio
async def test_http_secure_blocks_header_injection(app_secure):
    r = await _get(app_secure, "/lab/http/", headers={"X-Custom": "value\r\nInjected: header"})
    assert r.status_code == 400
    body = r.json()
    assert body["blocked"] is True


@pytest.mark.asyncio
async def test_http_secure_allows_clean_request(app_secure):
    r = await _get(app_secure, "/lab/http/")
    assert r.status_code == 200
    body = r.json()
    assert body["blocked"] is False


@pytest.mark.asyncio
async def test_http_vulnerable_returns_mode(app_vulnerable):
    r = await _get(app_vulnerable, "/lab/http/")
    assert r.status_code == 200
    assert r.json()["mode"] == "vulnerable"


@pytest.mark.asyncio
async def test_http_simulate_deterministic(app_simulate):
    """2 appels identiques → même simulated_status."""
    r1 = await _get(app_simulate, "/lab/http/")
    r2 = await _get(app_simulate, "/lab/http/")
    assert r1.json()["simulated_status"] == r2.json()["simulated_status"]


@pytest.mark.asyncio
async def test_http_correlation_id_propagated(app_simulate):
    cid = "test-correlation-123"
    r = await _get(app_simulate, "/lab/http/", headers={"X-Correlation-ID": cid})
    assert r.json()["correlation_id"] == cid


# ──────────────────────────────────────────────────────
# SQL module
# ──────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_sql_simulate_no_injection(app_simulate):
    r = await _get(app_simulate, "/lab/sql/", params={"q": "alice"})
    assert r.status_code == 200
    body = r.json()
    assert body["module"] == "sql"
    assert body["mode"] == "simulate"
    assert body["injection_patterns"] == []


@pytest.mark.asyncio
async def test_sql_simulate_detects_injection(app_simulate):
    r = await _get(app_simulate, "/lab/sql/", params={"q": "' OR 1=1 --"})
    body = r.json()
    assert len(body["injection_patterns"]) > 0


@pytest.mark.asyncio
async def test_sql_secure_blocks_injection(app_secure):
    r = await _get(app_secure, "/lab/sql/", params={"q": "' OR 1=1 --"})
    assert r.status_code == 400
    assert r.json()["blocked"] is True


@pytest.mark.asyncio
async def test_sql_secure_allows_clean(app_secure):
    r = await _get(app_secure, "/lab/sql/", params={"q": "alice"})
    assert r.status_code == 200
    assert "rows" in r.json()


@pytest.mark.asyncio
async def test_sql_vulnerable_leaks_rows(app_vulnerable):
    r = await _get(app_vulnerable, "/lab/sql/", params={"q": "' OR 1=1 --"})
    body = r.json()
    assert body["mode"] == "vulnerable"
    # En mode Vulnerable avec injection : fuite simulée (plus de lignes)
    assert len(body["rows"]) > 1


@pytest.mark.asyncio
async def test_sql_observe(app_observe):
    r = await _get(app_observe, "/lab/sql/")
    assert r.json()["mode"] == "observe"
    assert r.json()["analysis"] is None


# ──────────────────────────────────────────────────────
# XSS module
# ──────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_xss_simulate_encodes_input(app_simulate):
    r = await _get(app_simulate, "/lab/xss/", params={"input": "<script>alert(1)</script>"})
    body = r.json()
    assert body["module"] == "xss"
    assert "<script>" not in body.get("reflected", "")  # encodé HTML


@pytest.mark.asyncio
async def test_xss_simulate_detects_pattern(app_simulate):
    r = await _get(app_simulate, "/lab/xss/", params={"input": "<script>x</script>"})
    assert len(r.json()["xss_patterns"]) > 0


@pytest.mark.asyncio
async def test_xss_secure_blocks_script(app_secure):
    r = await _get(app_secure, "/lab/xss/", params={"input": "<script>alert(1)</script>"})
    assert r.status_code == 400
    assert r.json()["blocked"] is True


@pytest.mark.asyncio
async def test_xss_secure_allows_clean(app_secure):
    r = await _get(app_secure, "/lab/xss/", params={"input": "hello world"})
    assert r.status_code == 200
    assert r.json()["reflected"] == "hello world"


@pytest.mark.asyncio
async def test_xss_vulnerable_reflects_encoded(app_vulnerable):
    r = await _get(app_vulnerable, "/lab/xss/", params={"input": "<script>x</script>"})
    body = r.json()
    assert body["mode"] == "vulnerable"
    # Même en mode Vulnerable, la réflexion est encodée (aucune exécution JS)
    assert "<script>" not in body.get("reflected_encoded", "")


@pytest.mark.asyncio
async def test_xss_observe(app_observe):
    r = await _get(app_observe, "/lab/xss/")
    assert r.json()["mode"] == "observe"


# ──────────────────────────────────────────────────────
# Files module
# ──────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_files_simulate_returns_content(app_simulate):
    r = await _get(app_simulate, "/lab/files/", params={"path": "readme.txt"})
    body = r.json()
    assert body["module"] == "files"
    assert "simulated_content" in body


@pytest.mark.asyncio
async def test_files_simulate_detects_traversal(app_simulate):
    r = await _get(app_simulate, "/lab/files/", params={"path": "../../etc/passwd"})
    body = r.json()
    assert "path-traversal" in body["traversal_patterns"]


@pytest.mark.asyncio
async def test_files_secure_blocks_traversal(app_secure):
    r = await _get(app_secure, "/lab/files/", params={"path": "../../etc/passwd"})
    assert r.status_code == 400
    assert r.json()["blocked"] is True


@pytest.mark.asyncio
async def test_files_secure_allows_clean(app_secure):
    r = await _get(app_secure, "/lab/files/", params={"path": "readme.txt"})
    assert r.status_code == 200
    assert "content" in r.json()


@pytest.mark.asyncio
async def test_files_vulnerable_simulates_read(app_vulnerable):
    r = await _get(app_vulnerable, "/lab/files/", params={"path": "../../etc/passwd"})
    body = r.json()
    assert body["mode"] == "vulnerable"
    assert "simulated_content" in body


@pytest.mark.asyncio
async def test_files_observe(app_observe):
    r = await _get(app_observe, "/lab/files/")
    assert r.json()["mode"] == "observe"


# ──────────────────────────────────────────────────────
# Commands module
# ──────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_commands_simulate_no_injection(app_simulate):
    r = await _get(app_simulate, "/lab/commands/", params={"cmd": "ping"})
    body = r.json()
    assert body["module"] == "commands"
    assert body["mode"] == "simulate"
    assert "simulated_output" in body


@pytest.mark.asyncio
async def test_commands_simulate_detects_injection(app_simulate):
    r = await _get(app_simulate, "/lab/commands/", params={"cmd": "ping; id"})
    assert len(r.json()["injection_patterns"]) > 0


@pytest.mark.asyncio
async def test_commands_secure_blocks_injection(app_secure):
    r = await _get(app_secure, "/lab/commands/", params={"cmd": "ls; whoami"})
    assert r.status_code == 400
    assert r.json()["blocked"] is True


@pytest.mark.asyncio
async def test_commands_secure_allows_clean(app_secure):
    r = await _get(app_secure, "/lab/commands/", params={"cmd": "ping"})
    assert r.status_code == 200
    assert "output" in r.json()


@pytest.mark.asyncio
async def test_commands_vulnerable_simulates_output(app_vulnerable):
    r = await _get(app_vulnerable, "/lab/commands/", params={"cmd": "id"})
    body = r.json()
    assert body["mode"] == "vulnerable"
    assert "simulated_output" in body
    # Sortie fictive — pas d'exécution réelle
    assert "simulated" in body["simulated_output"].lower()


@pytest.mark.asyncio
async def test_commands_observe(app_observe):
    r = await _get(app_observe, "/lab/commands/")
    assert r.json()["mode"] == "observe"
