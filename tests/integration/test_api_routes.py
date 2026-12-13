import pytest
from httpx import AsyncClient, ASGITransport
from alembic.config import Config
from alembic import command


def _make_cfg(db_url: str) -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", "src/backend/infrastructure/db/migrations")
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


@pytest.fixture(autouse=True)
def fresh_db(tmp_path, monkeypatch):
    """DB fraîche migrée pour chaque test, avec le moteur SQLAlchemy reconfiguré."""
    db_path = tmp_path / "test.db"
    db_url = f"sqlite:///{db_path}"
    monkeypatch.setenv("WAF_DATABASE_URL", db_url)

    cfg = _make_cfg(db_url)
    command.upgrade(cfg, "head")

    from sqlalchemy import create_engine, event as sa_event
    from sqlalchemy.orm import sessionmaker
    import backend.infrastructure.db.session as db_session_module

    test_engine = create_engine(db_url, connect_args={"check_same_thread": False})

    @sa_event.listens_for(test_engine, "connect")
    def set_pragma(conn, _):
        cursor = conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()

    TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

    monkeypatch.setattr(db_session_module, "engine", test_engine)
    monkeypatch.setattr(db_session_module, "SessionLocal", TestSessionLocal)

    yield


@pytest.fixture
async def client():
    from backend.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


# --- Routes de base ---

async def test_health(client):
    resp = await client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


async def test_create_campaign_201(client):
    resp = await client.post("/api/campaigns", json={"name": "Test Campaign"})
    assert resp.status_code == 201
    data = resp.json()
    assert "id" in data
    assert data["name"] == "Test Campaign"


async def test_get_campaign_404(client):
    resp = await client.get("/api/campaigns/nonexistent-id")
    assert resp.status_code == 404
    body = resp.json()
    assert body["status"] == 404


async def test_waf_status_501(client):
    resp = await client.get("/api/waf/status")
    assert resp.status_code == 501


async def test_nonexistent_route_404(client):
    resp = await client.get("/api/this-does-not-exist")
    assert resp.status_code == 404


async def test_camelcase_response(client):
    resp = await client.post("/api/campaigns", json={"name": "CamelTest"})
    assert resp.status_code == 201
    data = resp.json()
    assert "createdAt" in data
    assert "created_at" not in data


async def test_dashboard(client):
    resp = await client.get("/api/dashboard")
    assert resp.status_code == 200
    data = resp.json()
    assert "totalCampaigns" in data


async def test_create_and_get_campaign(client):
    create_resp = await client.post("/api/campaigns", json={"name": "My Campaign"})
    assert create_resp.status_code == 201
    campaign_id = create_resp.json()["id"]

    get_resp = await client.get(f"/api/campaigns/{campaign_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == campaign_id


# --- Liste vide (fixture isolée garantit une DB fraîche) ---

async def test_list_campaigns_empty(client):
    """La liste renvoie 0 campagnes sur une DB fraîche."""
    resp = await client.get("/api/campaigns")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 0, f"total={data['total']} attendu 0 sur DB fraîche"
    assert data["items"] == []


# --- Validation RFC 9457 (A3) ---

async def test_validation_error_422_is_problem_detail(client):
    """Un corps invalide retourne 422 au format ProblemDetail RFC 9457."""
    resp = await client.post("/api/campaigns", json={"unexpected_field": "my-secret-value"})
    assert resp.status_code == 422
    body = resp.json()
    assert "type" in body, "ProblemDetail.type absent"
    assert "title" in body, "ProblemDetail.title absent"
    assert "status" in body, "ProblemDetail.status absent"
    assert body["status"] == 422
    # La valeur brute soumise ne doit pas être exposée (nom du champ OK, valeur non)
    assert "my-secret-value" not in body.get("detail", "")


async def test_validation_error_has_problem_json_content_type(client):
    """422 retourne application/problem+json."""
    resp = await client.post("/api/campaigns", json={"unexpected_field": "x"})
    assert resp.status_code == 422
    ct = resp.headers.get("content-type", "")
    assert "application/problem+json" in ct, f"Content-Type: {ct}"


async def test_validation_error_detail_contains_field_info(client):
    """Le champ 'detail' identifie le problème sans renvoyer la valeur soumise."""
    resp = await client.post("/api/campaigns", json={})
    assert resp.status_code == 422
    body = resp.json()
    # 'name' est requis — le message doit le mentionner
    assert "name" in body.get("detail", "").lower() or "field required" in body.get("detail", "").lower()


# --- OpenAPI schema (A2) ---

async def test_openapi_stubs_declare_501_not_200(client):
    """Les routes stubs déclarent 501 dans le schéma OpenAPI (pas 200)."""
    resp = await client.get("/api/openapi.json")
    assert resp.status_code == 200
    schema = resp.json()

    stub_paths = [
        "/api/waf/status",
        "/api/waf/profiles",
        "/api/scenarios",
        "/api/events",
        "/api/rules",
    ]
    for path in stub_paths:
        path_item = schema.get("paths", {}).get(path, {})
        assert path_item, f"Route {path} absente du schéma"
        for operation in path_item.values():
            assert "200" not in operation.get("responses", {}), (
                f"Route {path} déclare encore 200 dans OpenAPI"
            )
            assert "501" in operation.get("responses", {}), (
                f"Route {path} ne déclare pas 501 dans OpenAPI"
            )


async def test_openapi_422_uses_problem_detail(client):
    """Les routes avec body déclarent 422 avec le schéma ProblemDetail dans l'OpenAPI."""
    resp = await client.get("/api/openapi.json")
    assert resp.status_code == 200
    schema = resp.json()

    # POST /api/campaigns doit avoir 422 → application/problem+json
    campaigns_post = schema["paths"]["/api/campaigns"]["post"]
    responses_422 = campaigns_post.get("responses", {}).get("422", {})
    assert responses_422, "422 absent de POST /api/campaigns dans OpenAPI"
    content = responses_422.get("content", {})
    assert "application/problem+json" in content, (
        f"422 de POST /api/campaigns ne déclare pas application/problem+json. Content: {content}"
    )


# --- 409 Conflict (A3) ---

async def test_create_campaign_conflict_409(client):
    """Doublon de nom → 409 avec corps ProblemDetail."""
    await client.post("/api/campaigns", json={"name": "Doublon-409"})
    resp = await client.post("/api/campaigns", json={"name": "Doublon-409"})
    assert resp.status_code == 409
    body = resp.json()
    assert body["status"] == 409
    assert "type" in body
    assert "title" in body


async def test_create_campaign_conflict_409_has_problem_json_content_type(client):
    """409 retourne application/problem+json."""
    await client.post("/api/campaigns", json={"name": "CT-Doublon"})
    resp = await client.post("/api/campaigns", json={"name": "CT-Doublon"})
    assert resp.status_code == 409
    ct = resp.headers.get("content-type", "")
    assert "application/problem+json" in ct, f"Content-Type: {ct}"


async def test_openapi_campaign_post_declares_409(client):
    """POST /api/campaigns déclare 409 dans le schéma OpenAPI."""
    resp = await client.get("/api/openapi.json")
    assert resp.status_code == 200
    schema = resp.json()
    campaigns_post = schema["paths"]["/api/campaigns"]["post"]
    assert "409" in campaigns_post.get("responses", {}), (
        "409 absent de POST /api/campaigns dans OpenAPI"
    )
    content_409 = campaigns_post["responses"]["409"].get("content", {})
    assert "application/problem+json" in content_409, (
        f"409 ne déclare pas application/problem+json. Content: {content_409}"
    )
