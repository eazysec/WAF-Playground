import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy import event as sa_event
from alembic.config import Config
from alembic import command


def _make_cfg(db_url: str) -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", "src/backend/infrastructure/db/migrations")
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


def test_migration_creates_all_tables(tmp_path):
    """RED: avant migration, tables absentes. GREEN: après upgrade head, toutes présentes."""
    db_path = tmp_path / "test.db"
    db_url = f"sqlite:///{db_path}"
    engine = create_engine(db_url)

    # Vérifier que les tables n'existent pas encore
    insp = inspect(engine)
    assert insp.get_table_names() == []  # RED state si migration pas encore faite

    # Appliquer les migrations
    cfg = _make_cfg(db_url)
    command.upgrade(cfg, "head")

    insp = inspect(engine)
    tables = set(insp.get_table_names())
    expected = {
        "adapters",
        "waf_instances",
        "capabilities",
        "configuration_snapshots",
        "target_instances",
        "scenario_versions",
        "campaigns",
        "campaign_runs",
        "test_executions",
        "observations",
        "ground_truth_events",
        "raw_waf_events",
        "normalized_events",
        "evaluation_results",
        "metric_results",
        "reports",
        "audit_logs",
    }
    assert expected.issubset(tables), f"Tables manquantes: {expected - tables}"


def test_migration_idempotent(tmp_path):
    """downgrade base + upgrade head = mêmes tables."""
    db_path = tmp_path / "test.db"
    db_url = f"sqlite:///{db_path}"
    engine = create_engine(db_url)
    cfg = _make_cfg(db_url)

    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")

    insp = inspect(engine)
    remaining = set(insp.get_table_names()) - {"alembic_version"}
    assert remaining == set(), f"Tables résiduelles après downgrade: {remaining}"

    command.upgrade(cfg, "head")
    insp = inspect(engine)
    tables = insp.get_table_names()
    assert "campaigns" in tables
    assert "audit_logs" in tables


def test_foreign_key_enforced(tmp_path):
    """Un waf_instance avec adapter_id inexistant doit lever IntegrityError."""
    from sqlalchemy.exc import IntegrityError

    db_path = tmp_path / "test.db"
    db_url = f"sqlite:///{db_path}"
    engine = create_engine(db_url, connect_args={"check_same_thread": False})

    @sa_event.listens_for(engine, "connect")
    def set_pragma(conn, _):
        cursor = conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    cfg = _make_cfg(db_url)
    command.upgrade(cfg, "head")

    from sqlalchemy.orm import sessionmaker

    Session = sessionmaker(bind=engine)
    with Session() as session:
        with pytest.raises(IntegrityError):
            session.execute(
                text(
                    "INSERT INTO waf_instances (id, adapter_id, name, status, created_at, updated_at) "
                    "VALUES ('test-id', 'nonexistent-uuid', 'test', 'unknown', '2026-12-12T00:00:00Z', '2026-12-12T00:00:00Z')"
                )
            )
            session.commit()


def test_unique_campaign_name_migration_no_duplicates(tmp_path):
    """upgrade de af98c12c9c64 vers c3d4e5f6a7b8 sans doublons : contraint appliquée."""
    db_path = tmp_path / "test.db"
    db_url = f"sqlite:///{db_path}"
    cfg = _make_cfg(db_url)

    # Mettre la base à la révision initiale (sans contrainte d'unicité)
    command.upgrade(cfg, "af98c12c9c64")

    import sqlite3
    conn = sqlite3.connect(str(db_path))
    conn.execute(
        "INSERT INTO campaigns (id, name, status, created_at, updated_at) "
        "VALUES ('id-1', 'Alpha', 'draft', '2026-12-12T00:00:00Z', '2026-12-12T00:00:00Z')"
    )
    conn.execute(
        "INSERT INTO campaigns (id, name, status, created_at, updated_at) "
        "VALUES ('id-2', 'Beta', 'draft', '2026-12-12T00:00:00Z', '2026-12-12T00:00:00Z')"
    )
    conn.commit()
    conn.close()

    # Upgrade vers head doit réussir (aucun doublon)
    command.upgrade(cfg, "head")

    # La contrainte est en place : un doublon doit lever IntegrityError
    from sqlalchemy.exc import IntegrityError
    engine = create_engine(db_url)
    from sqlalchemy.orm import sessionmaker
    Session = sessionmaker(bind=engine)
    with Session() as session:
        with pytest.raises(IntegrityError):
            session.execute(
                text(
                    "INSERT INTO campaigns (id, name, status, created_at, updated_at) "
                    "VALUES ('id-3', 'Alpha', 'draft', '2026-12-12T00:00:00Z', '2026-12-12T00:00:00Z')"
                )
            )
            session.commit()


def test_unique_campaign_name_migration_with_duplicates(tmp_path):
    """upgrade bloqué si des doublons existent sur campaigns.name."""
    db_path = tmp_path / "test.db"
    db_url = f"sqlite:///{db_path}"
    cfg = _make_cfg(db_url)

    command.upgrade(cfg, "af98c12c9c64")

    import sqlite3
    conn = sqlite3.connect(str(db_path))
    conn.execute(
        "INSERT INTO campaigns (id, name, status, created_at, updated_at) "
        "VALUES ('id-a', 'Doublon', 'draft', '2026-12-12T00:00:00Z', '2026-12-12T00:00:00Z')"
    )
    conn.execute(
        "INSERT INTO campaigns (id, name, status, created_at, updated_at) "
        "VALUES ('id-b', 'Doublon', 'draft', '2026-12-12T00:00:00Z', '2026-12-12T00:00:00Z')"
    )
    conn.commit()
    conn.close()

    # upgrade doit échouer avec un message explicite
    with pytest.raises(RuntimeError, match="doublons détectés"):
        command.upgrade(cfg, "head")

    # La base reste à l'ancienne révision (migration non appliquée)
    engine = create_engine(db_url)
    with engine.connect() as conn_sa:
        rev = conn_sa.execute(text("SELECT version_num FROM alembic_version")).fetchone()
    assert rev[0] == "af98c12c9c64", f"Révision inattendue après échec : {rev[0]}"

    # Les 2 campagnes sont intactes (aucune suppression ni renommage automatique)
    conn = sqlite3.connect(str(db_path))
    rows = conn.execute("SELECT name FROM campaigns").fetchall()
    conn.close()
    assert len(rows) == 2, f"Campagnes modifiées lors de l'échec de migration : {rows}"


def test_wal_mode(tmp_path):
    """PRAGMA journal_mode doit retourner 'wal'."""
    db_path = tmp_path / "test.db"
    db_url = f"sqlite:///{db_path}"
    engine = create_engine(db_url)

    @sa_event.listens_for(engine, "connect")
    def set_wal(conn, _):
        cursor = conn.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()

    with engine.connect() as conn:
        result = conn.execute(text("PRAGMA journal_mode")).fetchone()
        assert result[0] == "wal"
