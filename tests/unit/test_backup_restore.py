import os
import pytest
import sqlite3
import json
from pathlib import Path
from alembic.config import Config
from alembic import command
from core.services.backup_service import BackupService, BackupError


def _make_cfg(db_url: str) -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", "src/backend/infrastructure/db/migrations")
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


@pytest.fixture
def fresh_db(tmp_path):
    db_path = tmp_path / "waf_playground.db"
    db_url = f"sqlite:///{db_path}"
    cfg = _make_cfg(db_url)
    command.upgrade(cfg, "head")
    conn = sqlite3.connect(str(db_path))
    conn.execute(
        "INSERT INTO campaigns (id, name, status, created_at, updated_at) "
        "VALUES ('test-id', 'Test', 'draft', '2026-12-12T00:00:00Z', '2026-12-12T00:00:00Z')"
    )
    conn.commit()
    conn.close()
    return db_path


# --- Backup ---

def test_backup_creates_file_and_manifest(tmp_path, fresh_db):
    svc = BackupService(str(fresh_db))
    result = svc.backup(output_path=str(tmp_path / "backup.db"))
    assert Path(result["path"]).exists()
    assert Path(result["manifest"]).exists()
    manifest = json.loads(Path(result["manifest"]).read_text())
    assert "sha256" in manifest
    assert manifest["sha256"] == result["sha256"]


def test_backup_sha256_in_manifest(tmp_path, fresh_db):
    svc = BackupService(str(fresh_db))
    result = svc.backup(output_path=str(tmp_path / "backup.db"))
    manifest = json.loads(Path(result["manifest"]).read_text())
    assert len(manifest["sha256"]) == 64


def test_backup_permissions_0600(tmp_path, fresh_db):
    """Le fichier de backup et son manifeste sont créés en 0600."""
    svc = BackupService(str(fresh_db))
    result = svc.backup(output_path=str(tmp_path / "backup.db"))
    backup_mode = oct(os.stat(result["path"]).st_mode)[-4:]
    manifest_mode = oct(os.stat(result["manifest"]).st_mode)[-4:]
    assert backup_mode == "0600", f"backup en {backup_mode}, attendu 0600"
    assert manifest_mode == "0600", f"manifest en {manifest_mode}, attendu 0600"


def test_backup_default_path(tmp_path, fresh_db):
    """Sans output_path, le fichier est créé dans backups/."""
    svc = BackupService(str(fresh_db))
    result = svc.backup()
    assert Path(result["path"]).exists()
    assert "backups" in result["path"]


# --- Restore ---

def test_restore_success(tmp_path, fresh_db):
    svc = BackupService(str(fresh_db))
    backup_path = str(tmp_path / "backup.db")
    svc.backup(output_path=backup_path)

    conn = sqlite3.connect(str(fresh_db))
    conn.execute(
        "INSERT INTO campaigns (id, name, status, created_at, updated_at) "
        "VALUES ('new-id', 'New', 'draft', '2026-12-12T00:00:00Z', '2026-12-12T00:00:00Z')"
    )
    conn.commit()
    conn.close()

    svc.restore(backup_path)

    conn = sqlite3.connect(str(fresh_db))
    rows = conn.execute("SELECT id FROM campaigns").fetchall()
    conn.close()
    ids = [r[0] for r in rows]
    assert "test-id" in ids
    assert "new-id" not in ids  # restauré à l'état d'avant


def test_restore_safety_backup_permissions_0600(tmp_path, fresh_db):
    """Le safety backup créé lors d'un restore est en 0600."""
    svc = BackupService(str(fresh_db))
    backup_path = str(tmp_path / "backup.db")
    svc.backup(output_path=backup_path)
    svc.restore(backup_path)

    safety_path = Path(str(fresh_db) + ".current.bak")
    assert safety_path.exists(), "Safety backup absent"
    mode = oct(os.stat(safety_path).st_mode)[-4:]
    assert mode == "0600", f"Safety backup en {mode}, attendu 0600"


def test_restore_db_permissions_0600(tmp_path, fresh_db):
    """La base restaurée est en 0600."""
    svc = BackupService(str(fresh_db))
    backup_path = str(tmp_path / "backup.db")
    svc.backup(output_path=backup_path)
    svc.restore(backup_path)

    mode = oct(os.stat(fresh_db).st_mode)[-4:]
    assert mode == "0600", f"DB restaurée en {mode}, attendu 0600"


def test_restore_rejects_unmigrated_source(tmp_path, fresh_db):
    """Rejet d'une backup sans révision Alembic (DB vierge) — même si la destination existe."""
    # Créer une DB vierge sans migrations
    virgin_db = tmp_path / "virgin.db"
    conn = sqlite3.connect(str(virgin_db))
    conn.execute("CREATE TABLE dummy (id INTEGER PRIMARY KEY)")
    conn.close()

    # Créer un faux manifest pour passer les vérifications SHA-256 et magic
    sha256_h = __import__("hashlib").sha256()
    with open(virgin_db, "rb") as f:
        sha256_h.update(f.read())
    manifest = {
        "filename": virgin_db.name,
        "sha256": sha256_h.hexdigest(),
        "created_at": "2026-12-12T00:00:00+00:00",
        "schema_version": None,
        "app_version": "0.2.0",
        "size_bytes": virgin_db.stat().st_size,
    }
    Path(str(virgin_db) + ".manifest.json").write_text(json.dumps(manifest))

    svc = BackupService(str(fresh_db))
    with pytest.raises(BackupError, match="Alembic revision"):
        svc.restore(str(virgin_db))


def test_restore_rejects_unmigrated_source_even_if_dest_absent(tmp_path):
    """Rejet d'une backup sans révision Alembic même si la destination n'existe pas encore."""
    virgin_db = tmp_path / "virgin.db"
    conn = sqlite3.connect(str(virgin_db))
    conn.execute("CREATE TABLE dummy (id INTEGER PRIMARY KEY)")
    conn.close()

    sha256_h = __import__("hashlib").sha256()
    with open(virgin_db, "rb") as f:
        sha256_h.update(f.read())
    manifest = {
        "filename": virgin_db.name,
        "sha256": sha256_h.hexdigest(),
        "created_at": "2026-12-12T00:00:00+00:00",
        "schema_version": None,
        "app_version": "0.2.0",
        "size_bytes": virgin_db.stat().st_size,
    }
    Path(str(virgin_db) + ".manifest.json").write_text(json.dumps(manifest))

    dest_db = tmp_path / "new_dest.db"
    assert not dest_db.exists()

    svc = BackupService(str(dest_db))
    with pytest.raises(BackupError, match="Alembic revision"):
        svc.restore(str(virgin_db))


def test_restore_failure_before_rename_leaves_db_recoverable(tmp_path, fresh_db, monkeypatch):
    """Si le rename échoue, la DB courante et le safety backup restent récupérables."""
    svc = BackupService(str(fresh_db))
    backup_path = str(tmp_path / "backup.db")
    svc.backup(output_path=backup_path)

    # Simuler une erreur lors du rename
    import os as _os
    original_rename = _os.rename

    def failing_rename(src, dst):
        raise OSError("simulated rename failure")

    monkeypatch.setattr(_os, "rename", failing_rename)

    with pytest.raises(OSError, match="simulated rename failure"):
        svc.restore(backup_path)

    # La DB courante doit exister et être cohérente
    assert fresh_db.exists(), "DB courante perdue après échec de restore"
    check = sqlite3.connect(str(fresh_db))
    result = check.execute("PRAGMA integrity_check").fetchone()
    check.close()
    assert result[0] == "ok", "DB courante corrompue après échec de restore"

    # Le safety backup doit exister et être cohérent
    safety = Path(str(fresh_db) + ".current.bak")
    assert safety.exists(), "Safety backup absent après échec de restore"
    check2 = sqlite3.connect(str(safety))
    result2 = check2.execute("PRAGMA integrity_check").fetchone()
    check2.close()
    assert result2[0] == "ok", "Safety backup corrompu"

    # Aucun fichier temporaire ne doit traîner
    tmp_files = list(fresh_db.parent.glob("*.restore_tmp_*"))
    assert len(tmp_files) == 0, f"Fichier(s) temporaire(s) non nettoyé(s) : {tmp_files}"


def test_restore_wal_open_connection_rename_failure(tmp_path, fresh_db, monkeypatch):
    """Régression WAL + connexion ouverte + échec au remplacement.

    Le rename atomique est effectué AVANT la suppression des fichiers WAL/SHM.
    Si le rename échoue, WAL et SHM restent présents — la DB courante (fichier
    principal + WAL) reste cohérente et lisible depuis les connexions ouvertes
    comme depuis les nouvelles connexions, sans disk I/O error.
    """
    # fresh_db contient 1 campagne ('Test')
    # Prendre le backup AVANT d'ajouter la 2ème campagne
    svc = BackupService(str(fresh_db))
    backup_path = str(tmp_path / "backup.db")
    svc.backup(output_path=backup_path)

    # Ajouter une 2ème campagne
    conn_write = sqlite3.connect(str(fresh_db))
    conn_write.execute("PRAGMA journal_mode=WAL")
    conn_write.execute(
        "INSERT INTO campaigns (id, name, status, created_at, updated_at) "
        "VALUES ('wal-id', 'WAL-Data', 'draft', '2026-12-12T00:00:00Z', '2026-12-12T00:00:00Z')"
    )
    conn_write.commit()
    conn_write.close()

    # Ouvrir une connexion concurrente (simule un lecteur ou un serveur encore actif)
    open_conn = sqlite3.connect(str(fresh_db))
    rows_before = open_conn.execute("SELECT COUNT(*) FROM campaigns").fetchone()[0]

    # Faire échouer le rename pour simuler une panne juste avant le remplacement.
    # Le verrou exclusif est acquis AVANT le rename (et donc avant la suppression des
    # fichiers WAL/SHM), ce qui garantit que le fichier principal est complet.
    import os as _os
    def failing_rename(src, dst):
        raise OSError("simulated rename failure during WAL test")
    monkeypatch.setattr(_os, "rename", failing_rename)

    with pytest.raises(OSError, match="simulated rename failure during WAL test"):
        svc.restore(backup_path)

    # DB courante lisible depuis la connexion déjà ouverte (pas de disk I/O error)
    rows_after = open_conn.execute("SELECT COUNT(*) FROM campaigns").fetchone()[0]
    open_conn.close()
    assert rows_after == rows_before, (
        f"DB corrompue pour la connexion ouverte : {rows_before} avant, {rows_after} après"
    )

    # DB courante lisible et cohérente depuis une nouvelle connexion
    fresh_conn = sqlite3.connect(str(fresh_db))
    result = fresh_conn.execute("PRAGMA integrity_check").fetchone()
    names = [r[0] for r in fresh_conn.execute("SELECT name FROM campaigns ORDER BY name").fetchall()]
    fresh_conn.close()
    assert result[0] == "ok", f"DB courante corrompue : {result[0]}"
    assert "WAL-Data" in names, f"Données perdues après échec de restore : {names}"

    # Safety backup lisible et contient toutes les données au moment du restore
    safety_path = Path(str(fresh_db) + ".current.bak")
    assert safety_path.exists(), "Safety backup absent"
    safety_conn = sqlite3.connect(str(safety_path))
    safety_result = safety_conn.execute("PRAGMA integrity_check").fetchone()
    safety_names = [r[0] for r in safety_conn.execute("SELECT name FROM campaigns ORDER BY name").fetchall()]
    safety_conn.close()
    assert safety_result[0] == "ok", f"Safety backup corrompu : {safety_result[0]}"
    assert "WAL-Data" in safety_names, f"Safety backup incomplet : {safety_names}"

    # Aucun fichier temporaire résiduel
    tmp_files = list(fresh_db.parent.glob("*.restore_tmp_*"))
    assert len(tmp_files) == 0, f"Fichiers temporaires non nettoyés : {tmp_files}"


def test_restore_wal_not_deleted_before_rename(tmp_path, fresh_db, monkeypatch):
    """Écritures validées dans le WAL + échec du rename : le fichier WAL ne doit
    pas être supprimé avant le rename atomique.

    Si le WAL est supprimé AVANT le rename et que le rename échoue ensuite,
    les frames validées pas encore checkpointées dans le fichier principal sont
    irrécupérables depuis la DB courante. La copie de sécurité les contient,
    mais c'est la DB *courante* qui doit rester lisible et complète.

    Invariant vérifié :
    - Le fichier WAL existe après l'échec (n'a pas été supprimé prématurément).
    - La DB courante (fichier principal + WAL) est lisible depuis une connexion
      ouverte ET depuis une nouvelle connexion.
    """
    svc = BackupService(str(fresh_db))
    backup_path = str(tmp_path / "backup.db")
    svc.backup(output_path=backup_path)

    # Écriture validée dans le WAL. conn_write reste ouvert (non fermé) pendant
    # tout le test afin d'empêcher le close-checkpoint de SQLite de supprimer
    # le fichier WAL : SQLite supprime le WAL lorsque la dernière connexion
    # se ferme et que toutes les frames sont checkpointées. En gardant conn_write
    # ouvert (sans transaction active), le fichier WAL reste présent sur disque.
    conn_write = sqlite3.connect(str(fresh_db))
    conn_write.execute("PRAGMA journal_mode=WAL")
    conn_write.execute(
        "INSERT INTO campaigns (id, name, status, created_at, updated_at) "
        "VALUES ('wal-nc', 'WAL-NotCheckpointed', 'draft', "
        "'2026-12-12T00:00:00Z', '2026-12-12T00:00:00Z')"
    )
    conn_write.commit()
    # conn_write reste ouvert — le fichier WAL existe sur disque

    wal_path = Path(str(fresh_db) + "-wal")
    assert wal_path.exists(), "Le fichier WAL doit exister (conn_write ouvert)"

    # Connexion concurrente ouverte avant le restore (simule un lecteur actif)
    open_conn = sqlite3.connect(str(fresh_db))
    count_before = open_conn.execute("SELECT COUNT(*) FROM campaigns").fetchone()[0]
    assert count_before == 2  # 'Test' + 'WAL-NotCheckpointed'

    # Simuler un échec au remplacement
    import os as _os
    def failing_rename(src, dst):
        raise OSError("simulated rename failure — WAL invariant test")
    monkeypatch.setattr(_os, "rename", failing_rename)

    with pytest.raises(OSError, match="simulated rename failure — WAL invariant test"):
        svc.restore(backup_path)

    # Invariant principal : le fichier WAL ne doit PAS avoir été supprimé avant
    # le rename. Si le WAL est supprimé avant le rename et que le rename échoue
    # ensuite, les écritures validées présentes uniquement dans le WAL (frames
    # non encore checkpointées dans le fichier principal) sont irrécupérables
    # depuis la DB courante — même si la copie de sécurité les contient.
    assert wal_path.exists(), (
        "Le fichier WAL a été supprimé AVANT le rename — "
        "les écritures validées non checkpointées sont irrécupérables depuis la DB courante"
    )

    # DB courante lisible depuis la connexion déjà ouverte
    count_after = open_conn.execute("SELECT COUNT(*) FROM campaigns").fetchone()[0]
    open_conn.close()
    assert count_after == count_before, (
        f"DB corrompue pour la connexion ouverte : {count_before} avant, {count_after} après"
    )

    # DB courante lisible et complète depuis une nouvelle connexion
    # (données soit dans le fichier principal après checkpoint, soit dans le WAL)
    conn_write.close()  # fermé après les assertions — close-checkpoint peut avoir lieu
    fresh_conn = sqlite3.connect(str(fresh_db))
    result = fresh_conn.execute("PRAGMA integrity_check").fetchone()
    names = [r[0] for r in fresh_conn.execute(
        "SELECT name FROM campaigns ORDER BY name"
    ).fetchall()]
    fresh_conn.close()
    assert result[0] == "ok", f"DB courante corrompue : {result[0]}"
    assert "WAL-NotCheckpointed" in names, (
        f"Données perdues après échec de restore : {names}"
    )

    # Pas de fichier temporaire résiduel
    tmp_files = list(fresh_db.parent.glob("*.restore_tmp_*"))
    assert len(tmp_files) == 0, f"Fichier(s) temporaire(s) non nettoyé(s) : {tmp_files}"


def test_restore_corrupted_sha256(tmp_path, fresh_db):
    svc = BackupService(str(fresh_db))
    backup_path = tmp_path / "backup.db"
    result = svc.backup(output_path=str(backup_path))
    manifest = json.loads(Path(result["manifest"]).read_text())
    manifest["sha256"] = "0" * 64
    Path(result["manifest"]).write_text(json.dumps(manifest))
    with pytest.raises(BackupError):
        svc.restore(str(backup_path))


def test_restore_missing_file(tmp_path, fresh_db):
    svc = BackupService(str(fresh_db))
    with pytest.raises(BackupError, match="not found"):
        svc.restore(str(tmp_path / "nonexistent.db"))


def test_restore_missing_manifest(tmp_path, fresh_db):
    svc = BackupService(str(fresh_db))
    backup_path = str(tmp_path / "backup.db")
    result = svc.backup(output_path=backup_path)
    Path(result["manifest"]).unlink()
    with pytest.raises(BackupError, match="Manifest"):
        svc.restore(backup_path)


# --- Cohérence API / CLI ---

def test_settings_database_path_derived_from_url():
    """database_path est toujours dérivé de database_url — API et CLI utilisent le même fichier."""
    from backend.config.settings import Settings
    s = Settings(database_url="sqlite:///./test_data.db")
    assert s.database_path == "./test_data.db"


def test_settings_database_path_follows_url_change():
    """Changer WAF_DATABASE_URL change database_path."""
    from backend.config.settings import Settings
    s1 = Settings(database_url="sqlite:///./a.db")
    s2 = Settings(database_url="sqlite:///./b.db")
    assert s1.database_path != s2.database_path
    assert s1.database_path == "./a.db"
    assert s2.database_path == "./b.db"
