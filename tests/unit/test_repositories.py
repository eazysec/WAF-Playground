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


def test_activate_by_type_sets_is_active(db_session):
    """activate_by_type() positionne is_active=True pour le type donné, False pour les autres."""
    repo = AdapterRepository(db_session)
    repo.create(name="modsec", adapter_type="modsecurity-nginx-crs", contract_version="1.0")
    repo.create(name="coraza", adapter_type="coraza-nginx-crs", contract_version="1.0")

    found = repo.activate_by_type("modsecurity-nginx-crs")
    db_session.commit()

    assert found is True
    items = repo.list()
    active = {a.adapter_type: a.is_active for a in items}
    assert active["modsecurity-nginx-crs"] is True
    assert active["coraza-nginx-crs"] is False


def test_activate_by_type_unknown_returns_false(db_session):
    """activate_by_type() retourne False si aucun adaptateur du type n'est enregistré."""
    repo = AdapterRepository(db_session)
    repo.create(name="modsec", adapter_type="modsecurity-nginx-crs", contract_version="1.0")

    found = repo.activate_by_type("unknown-adapter-type")
    assert found is False


def test_activate_by_type_switches_active(db_session):
    """activate_by_type() bascule l'adaptateur actif quand il change de type."""
    repo = AdapterRepository(db_session)
    repo.create(name="modsec", adapter_type="modsecurity-nginx-crs", contract_version="1.0")
    repo.create(name="coraza", adapter_type="coraza-nginx-crs", contract_version="1.0")
    repo.activate_by_type("modsecurity-nginx-crs")
    db_session.commit()

    repo.activate_by_type("coraza-nginx-crs")
    db_session.commit()

    items = repo.list()
    active = {a.adapter_type: a.is_active for a in items}
    assert active["coraza-nginx-crs"] is True
    assert active["modsecurity-nginx-crs"] is False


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


from datetime import datetime, timezone, timedelta
from backend.infrastructure.db.models import Run as RunModel
from backend.infrastructure.repositories.run_repository import RunRepository


def _past(seconds: int) -> str:
    """Retourne un timestamp UTC passé de `seconds` secondes."""
    return (datetime.now(timezone.utc) - timedelta(seconds=seconds)).isoformat()


def _make_running_run(db_session, campaign_id: str, run_id: str, corpus_hash=None, heartbeat_ago_s: int = 120):
    """Crée un run RUNNING avec heartbeat expiré dans la DB."""
    run = RunModel(
        id=run_id,
        campaign_id=campaign_id,
        adapter_type="modsecurity-crs",
        execution_path="A",
        corpus_hash=corpus_hash,
        status="RUNNING",
        heartbeat_at=_past(heartbeat_ago_s),
    )
    db_session.add(run)
    db_session.commit()
    return run


# ── Tests heartbeat expiry split (F13) ──────────────────────────────────────

def test_expired_playground_shot_goes_to_interrupted(db_session):
    """Un shot playground RUNNING avec heartbeat expiré → INTERRUPTED (résultat inconnu), pas ADAPTER_READY."""
    repo_camp = CampaignRepository(db_session)
    camp = repo_camp.create(name="__playground__", description="playground")
    db_session.commit()

    run = _make_running_run(db_session, camp.id, "run-pg-1", corpus_hash="sv-id-abc", heartbeat_ago_s=120)

    repo = RunRepository(db_session)
    claimed = repo.claim_next_adapter_ready(heartbeat_expiry_seconds=90)

    db_session.refresh(run)
    assert run.status == "INTERRUPTED", f"Attendu INTERRUPTED, obtenu {run.status}"
    assert run.completed_at is not None, "completed_at doit être renseigné"
    # Le run INTERRUPTED ne peut pas être réclamé → aucun job retourné
    assert claimed is None


def test_expired_campaign_run_requeues_and_is_claimed(db_session):
    """Un run de campagne RUNNING avec heartbeat expiré doit être remis en file et re-réclamé."""
    repo_camp = CampaignRepository(db_session)
    camp = repo_camp.create(name="Campagne technique", description="tech")
    db_session.commit()

    run = _make_running_run(db_session, camp.id, "run-tech-1", corpus_hash=None, heartbeat_ago_s=120)

    repo = RunRepository(db_session)
    claimed = repo.claim_next_adapter_ready(heartbeat_expiry_seconds=90)

    db_session.refresh(run)
    # Le run a été remis en ADAPTER_READY puis immédiatement re-réclamé → RUNNING
    assert run.status == "RUNNING", f"Attendu RUNNING (re-réclamé), obtenu {run.status}"
    assert claimed is not None, "Un run de campagne expiré doit être re-réclamé"
    assert claimed.id == run.id


def test_non_expired_run_not_touched(db_session):
    """Un run RUNNING avec heartbeat récent ne doit pas changer de statut."""
    repo_camp = CampaignRepository(db_session)
    camp = repo_camp.create(name="Camp actif", description="actif")
    db_session.commit()

    run = _make_running_run(db_session, camp.id, "run-fresh-1", corpus_hash="sv-recent", heartbeat_ago_s=10)

    repo = RunRepository(db_session)
    repo.claim_next_adapter_ready(heartbeat_expiry_seconds=90)

    db_session.refresh(run)
    assert run.status == "RUNNING", "Un run récent ne doit pas être expiré"


def test_playground_interrupted_shot_has_no_requeue(db_session):
    """Après expiry heartbeat, le shot playground INTERRUPTED ne doit jamais être re-réclamé."""
    repo_camp = CampaignRepository(db_session)
    camp = repo_camp.create(name="__playground__2", description="pg2")
    db_session.commit()

    _make_running_run(db_session, camp.id, "run-pg-2", corpus_hash="sv-id-xyz", heartbeat_ago_s=120)

    repo = RunRepository(db_session)
    # Deux appels successifs : le shot ne doit jamais être re-réclamé
    claimed1 = repo.claim_next_adapter_ready(heartbeat_expiry_seconds=90)
    claimed2 = repo.claim_next_adapter_ready(heartbeat_expiry_seconds=90)

    assert claimed1 is None
    assert claimed2 is None


def _make_adapter_ready_run(db_session, campaign_id: str, run_id: str, created_ago_s: int = 10):
    """Crée un run ADAPTER_READY avec created_at dans le passé."""
    run = RunModel(
        id=run_id,
        campaign_id=campaign_id,
        adapter_type="modsecurity-crs",
        execution_path="A",
        corpus_hash="sv-stale",
        status="ADAPTER_READY",
        created_at=_past(created_ago_s),
    )
    db_session.add(run)
    db_session.commit()
    return run


def test_stale_adapter_ready_playground_shot_gets_cancelled(db_session):
    """Un shot playground ADAPTER_READY depuis > 120 s → CANCELLED (protège contre exécution tardive)."""
    repo_camp = CampaignRepository(db_session)
    camp = repo_camp.create(name="__playground__stale", description="pg_stale")
    db_session.commit()

    run = _make_adapter_ready_run(db_session, camp.id, "run-stale-1", created_ago_s=200)

    repo = RunRepository(db_session)
    claimed = repo.claim_next_adapter_ready(heartbeat_expiry_seconds=90)

    db_session.refresh(run)
    assert run.status == "CANCELLED", f"Attendu CANCELLED, obtenu {run.status}"
    assert run.completed_at is not None
    assert claimed is None, "Un shot stale CANCELLED ne doit pas être réclamé"


def test_fresh_adapter_ready_playground_shot_is_claimed(db_session):
    """Un shot playground ADAPTER_READY récent (< 300 s) est réclamé normalement."""
    repo_camp = CampaignRepository(db_session)
    camp = repo_camp.create(name="__playground__fresh", description="pg_fresh")
    db_session.commit()

    run = _make_adapter_ready_run(db_session, camp.id, "run-fresh-ar-1", created_ago_s=10)

    repo = RunRepository(db_session)
    claimed = repo.claim_next_adapter_ready(heartbeat_expiry_seconds=90)

    db_session.refresh(run)
    assert run.status == "RUNNING", f"Attendu RUNNING (réclamé), obtenu {run.status}"
    assert claimed is not None
    assert claimed.id == run.id
