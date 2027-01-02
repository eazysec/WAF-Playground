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
        "collector_cursors",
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


def test_lot06_migration_preserves_existing_metrics(tmp_path):
    from sqlalchemy.exc import IntegrityError

    url = f"sqlite:///{tmp_path / 'lot05.db'}"
    cfg = _make_cfg(url)
    command.upgrade(cfg, "f8b9c0d1e2f3")
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(text("INSERT INTO metric_results "
                          "(id,evaluation_result_id,metric_name,metric_value,computed_at) "
                          "VALUES ('old','fixture','latency',12,'fixture')"))
    command.upgrade(cfg, "head")
    with engine.begin() as conn:
        assert conn.execute(text("SELECT metric_value FROM metric_results WHERE id='old'")).scalar() == 12
        with pytest.raises(IntegrityError):
            conn.execute(text("UPDATE metric_results SET metric_value=NULL WHERE id='old'"))
        conn.execute(text("UPDATE metric_results SET metric_value=NULL, na_reason='zero_denominator'"))
        assert conn.execute(text("SELECT na_reason FROM metric_results")).scalar() == "zero_denominator"
    assert inspect(engine).get_unique_constraints("collector_cursors")[0]["column_names"] == [
        "run_id", "adapter_instance_id", "source_name",
    ]

def test_lot06_downgrade_refuses_null_metrics(tmp_path):
    url = f"sqlite:///{tmp_path / 'lot06.db'}"
    cfg = _make_cfg(url)
    command.upgrade(cfg, "head")
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(text("INSERT INTO metric_results "
                          "(id,evaluation_result_id,metric_name,na_reason,computed_at) "
                          "VALUES ('fixture','fixture','latency','unavailable','fixture')"))
    with pytest.raises(RuntimeError, match="cannot represent metrics with a null value"):
        command.downgrade(cfg, "f8b9c0d1e2f3")
    with engine.connect() as conn:
        assert conn.execute(text("SELECT na_reason FROM metric_results")).scalar_one() == "unavailable"
    assert "collector_cursors" in inspect(engine).get_table_names()


def test_run_backed_execution_migration_preserves_legacy_observations(tmp_path):
    from sqlalchemy.exc import IntegrityError

    url = f"sqlite:///{tmp_path / 'telemetry.db'}"
    cfg = _make_cfg(url)
    command.upgrade(cfg, "1b2c3d4e5f60")
    engine = create_engine(url)
    # Seed parents and dependent records on the prior schema using raw SQL.
    # NE PAS utiliser model.__table__.insert() ici : les modèles SQLAlchemy courants
    # ont des Python-side defaults sur des colonnes absentes à 1b2c3d4e5f60
    # (Adapter: switch_requested/switch_engaged/switch_failed ajoutés en b3c4d5e6f7a8 ;
    #  Campaign: type ajouté en b2c3d4e5f6a7 ; Run: hidden ajouté en b2c3d4e5f6a7).
    # SQLAlchemy inclut ces colonnes dans l'INSERT → OperationalError "no such column".
    with engine.begin() as conn:
        conn.execute(text(
            "INSERT INTO adapters (id, name, adapter_type, contract_version, is_active, created_at, updated_at) "
            "VALUES ('adapter', 'fixture', 'modsecurity', '1', 0, 'fixture', 'fixture')"
        ))
        conn.execute(text(
            "INSERT INTO waf_instances (id, adapter_id, name, status, created_at, updated_at) "
            "VALUES ('waf', 'adapter', 'fixture', 'unknown', 'fixture', 'fixture')"
        ))
        conn.execute(text(
            "INSERT INTO configuration_snapshots (id, waf_instance_id, snapshot_hash, config_data, created_at) "
            "VALUES ('snapshot', 'waf', 'fixture', '{}', 'fixture')"
        ))
        conn.execute(text(
            "INSERT INTO scenario_versions "
            "(id, scenario_id, version, content_hash, category, objective, expected_behavior, payload_data, created_at) "
            "VALUES ('scenario', 'fixture', '1', 'fixture', 'fixture', 'fixture', 'fixture', '{}', 'fixture')"
        ))
        conn.execute(text(
            "INSERT INTO target_instances (id, name, target_type, internal_endpoint, is_active, created_at, updated_at) "
            "VALUES ('target', 'fixture', 'fixture', 'fixture', 0, 'fixture', 'fixture')"
        ))
        conn.execute(text(
            "INSERT INTO campaigns (id, name, status, created_at, updated_at) "
            "VALUES ('campaign', 'fixture', 'draft', 'fixture', 'fixture')"
        ))
        conn.execute(text(
            "INSERT INTO campaign_runs "
            "(id, campaign_id, configuration_snapshot_id, scenario_version_id, target_instance_id, "
            "adapter_engine_version, runner_version, status, created_at) "
            "VALUES ('legacy', 'campaign', 'snapshot', 'scenario', 'target', 'fixture', 'fixture', 'pending', 'fixture')"
        ))
        conn.execute(text(
            "INSERT INTO runs (id, campaign_id, adapter_type, status, execution_id, created_at) "
            "VALUES ('run', 'campaign', 'modsecurity', 'PENDING', 'exec-fixture', 'fixture')"
        ))
        conn.execute(text("INSERT INTO test_executions "
                          "(id,campaign_run_id,correlation_id,sequence_number,status,started_at) "
                          "VALUES ('old','legacy','old-correlation',0,'completed','fixture')"))
        conn.execute(text("INSERT INTO observations (id,test_execution_id,observer_type,observed_at) "
                          "VALUES ('observation','old','target_asgi','fixture')"))
    command.upgrade(cfg, "head")
    with engine.begin() as conn:
        assert conn.scalar(text("SELECT test_execution_id FROM observations")) == "old"
        assert conn.execute(text("PRAGMA foreign_key_check")).all() == []
        conn.execute(text("INSERT INTO test_executions "
                          "(id,run_id,correlation_id,sequence_number,status,started_at) "
                          "VALUES ('new','run','new-correlation',0,'completed','fixture')"))
        with pytest.raises(IntegrityError):
            conn.execute(text("INSERT INTO test_executions "
                              "(id,correlation_id,sequence_number,status,started_at) "
                              "VALUES ('orphan','orphan-correlation',0,'completed','fixture')"))
    with pytest.raises(RuntimeError, match="cannot retain run-backed"):
        command.downgrade(cfg, "1b2c3d4e5f60")
    assert {fk["referred_table"] for fk in inspect(engine).get_foreign_keys("test_executions")} == {
        "runs", "campaign_runs", "scenario_results",
    }


def test_collection_freeze_downgrade_does_not_discard_protection(tmp_path):
    url = f"sqlite:///{tmp_path / 'collector.db'}"
    cfg = _make_cfg(url)
    command.upgrade(cfg, "head")
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(text("INSERT INTO runs (id,campaign_id,adapter_type,status,execution_id,created_at,"
                          "collector_frozen) VALUES ('frozen','fixture','fixture','INTERRUPTED',"
                          "'attempt','fixture',1)"))
    with pytest.raises(RuntimeError, match="cannot retain the collection freeze"):
        command.downgrade(cfg, "2c3d4e5f6071")
    with engine.connect() as conn:
        assert conn.scalar(text("SELECT collector_frozen FROM runs WHERE id='frozen'")) == 1


def test_normalized_event_run_migration_backfills_only_explicit_execution_links(tmp_path):
    from sqlalchemy.exc import IntegrityError

    url = f"sqlite:///{tmp_path / 'event-runs.db'}"
    cfg = _make_cfg(url)
    command.upgrade(cfg, "3d4e5f607182")
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(text("INSERT INTO runs (id,campaign_id,adapter_type,status,execution_id,created_at) "
                          "VALUES ('run','fixture','fixture','COMPLETED','attempt','fixture'), "
                          "('other','fixture','fixture','COMPLETED','other-attempt','fixture')"))
        conn.execute(text("INSERT INTO test_executions "
                          "(id,run_id,campaign_run_id,correlation_id,sequence_number,status,started_at) "
                          "VALUES ('linked','run',NULL,'direct',0,'completed','fixture'), "
                          "('legacy',NULL,'fixture','old',0,'completed','fixture')"))
        conn.execute(text("INSERT INTO normalized_events (id,test_execution_id,event_type,verdict,normalized_at) "
                          "VALUES ('linked','linked','technical','unknown','fixture'), "
                          "('legacy','legacy','technical','unknown','fixture')"))
        conn.execute(text("INSERT INTO collector_cursors "
                          "(id,run_id,adapter_instance_id,source_name,cursor_value,updated_at,finalized) "
                          "VALUES ('cursor','run','fixture','audit','fixture','fixture',1)"))
    command.upgrade(cfg, "head")
    with engine.begin() as conn:
        conn.exec_driver_sql("PRAGMA foreign_keys=ON")
        assert conn.execute(text("SELECT id,run_id FROM normalized_events ORDER BY id")).all() == [
            ("legacy", None), ("linked", "run"),
        ]
        assert conn.scalar(text("SELECT source_done FROM collector_cursors")) == 0
        with pytest.raises(IntegrityError):
            conn.execute(text("UPDATE normalized_events SET run_id='other' WHERE id='linked'"))
    with engine.begin() as conn:
        conn.execute(text("UPDATE collector_cursors SET source_done=1"))
    with pytest.raises(RuntimeError, match="cannot retain producer completion evidence"):
        command.downgrade(cfg, "3d4e5f607182")
    with engine.begin() as conn:
        conn.execute(text("UPDATE collector_cursors SET source_done=0"))
    command.downgrade(cfg, "3d4e5f607182")
    with engine.connect() as conn:
        assert conn.execute(text("SELECT id,test_execution_id FROM normalized_events ORDER BY id")).all() == [
            ("legacy", "legacy"), ("linked", "linked"),
        ]
