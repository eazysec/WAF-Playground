import pytest
from sqlalchemy import create_engine, event as sa_event, text
from sqlalchemy.orm import sessionmaker
from alembic.config import Config
from alembic import command
from backend.infrastructure.repositories.campaign_repository import CampaignRepository
from backend.infrastructure.repositories.adapter_repository import AdapterRepository
from core.domain.exceptions import NotFoundError, ConflictError


def _make_cfg(db_url: str) -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", "src/backend/infrastructure/db/migrations")
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


@pytest.fixture
def db_session(tmp_path):
    db_path = tmp_path / "test.db"
    db_url = f"sqlite:///{db_path}"
    engine = create_engine(db_url, connect_args={"check_same_thread": False})

    @sa_event.listens_for(engine, "connect")
    def set_pragma(conn, _):
        cursor = conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()

    cfg = _make_cfg(db_url)
    command.upgrade(cfg, "head")

    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()


def test_campaign_create_and_get(db_session):
    repo = CampaignRepository(db_session)
    c = repo.create(name="Test Campaign", description="A test")
    assert c.id is not None
    assert c.name == "Test Campaign"
    fetched = repo.get(c.id)
    assert fetched.id == c.id


def test_campaign_get_unknown_raises(db_session):
    repo = CampaignRepository(db_session)
    with pytest.raises(NotFoundError):
        repo.get("nonexistent-uuid")


def test_adapter_create_and_get(db_session):
    repo = AdapterRepository(db_session)
    a = repo.create(name="modsec-v1", adapter_type="modsecurity-crs", contract_version="1.0")
    assert a.id is not None
    fetched = repo.get(a.id)
    assert fetched.name == "modsec-v1"


def test_adapter_name_unique(db_session):
    repo = AdapterRepository(db_session)
    repo.create(name="unique-name", adapter_type="no-waf", contract_version="1.0")
    with pytest.raises(ConflictError):
        repo.create(name="unique-name", adapter_type="no-waf", contract_version="1.0")


def test_campaign_list_pagination(db_session):
    repo = CampaignRepository(db_session)
    for i in range(5):
        repo.create(name=f"Campaign {i}")
    items, total = repo.list(limit=2, offset=0)
    assert total == 5
    assert len(items) == 2


def test_campaign_update_status(db_session):
    repo = CampaignRepository(db_session)
    c = repo.create(name="Status Test")
    updated = repo.update_status(c.id, "running")
    assert updated.status == "running"


def test_waf_instance_fk_violation(db_session):
    """Insérer un waf_instance avec adapter_id inexistant → IntegrityError."""
    from sqlalchemy.exc import IntegrityError
    from backend.infrastructure.db.models import WafInstance as WafInstanceModel
    from datetime import datetime, timezone

    obj = WafInstanceModel(
        id="test-fk-id",
        adapter_id="nonexistent-adapter-id",
        name="fk-test",
        status="unknown",
        created_at=datetime.now(timezone.utc).isoformat(),
        updated_at=datetime.now(timezone.utc).isoformat(),
    )
    db_session.add(obj)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_campaign_update_status_unknown_raises(db_session):
    repo = CampaignRepository(db_session)
    with pytest.raises(NotFoundError):
        repo.update_status("nonexistent-id", "running")
