"""Stockage local des observations en SQLite (persistance avant transmission)."""
import os
import shutil
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

from target.config import DATA_DIR


def _db_path() -> Path:
    return Path(DATA_DIR) / "observations.db"


def init_db() -> None:
    """Initialise la base SQLite avec permissions restreintes."""
    db = _db_path()
    db.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(db.parent, 0o750)
    conn = sqlite3.connect(str(db))
    conn.execute("""
        CREATE TABLE IF NOT EXISTS observations (
            observation_id TEXT PRIMARY KEY,
            correlation_id TEXT NOT NULL,
            created_at     TEXT NOT NULL,
            method         TEXT NOT NULL,
            path           TEXT NOT NULL,
            captured_bytes INTEGER NOT NULL,
            content_type   TEXT,
            content_observed  TEXT,
            content_simulated TEXT,
            content_inferred  TEXT,
            status         INTEGER,
            transmitted    INTEGER NOT NULL DEFAULT 0
        )
    """)
    conn.commit()
    conn.close()
    db.chmod(0o600)


def save_observation(obs: dict) -> None:
    """Enregistre une observation. Idempotent si observation_id déjà présent."""
    db = _db_path()
    if not db.exists():
        init_db()
    conn = sqlite3.connect(str(db))
    conn.execute(
        """
        INSERT OR IGNORE INTO observations
            (observation_id, correlation_id, created_at, method, path,
             captured_bytes, content_type,
             content_observed, content_simulated, content_inferred,
             status, transmitted)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,0)
        """,
        (
            obs["observation_id"],
            obs["correlation_id"],
            obs["created_at"],
            obs["method"],
            obs["path"],
            obs["captured_bytes"],
            obs.get("content_type"),
            obs.get("content_observed"),
            obs.get("content_simulated"),
            obs.get("content_inferred"),
            obs.get("status"),
        ),
    )
    conn.commit()
    conn.close()


def mark_transmitted(observation_id: str) -> None:
    db = _db_path()
    if not db.exists():
        return
    conn = sqlite3.connect(str(db))
    conn.execute(
        "UPDATE observations SET transmitted=1 WHERE observation_id=?",
        (observation_id,),
    )
    conn.commit()
    conn.close()


def get_untransmitted() -> list[dict]:
    db = _db_path()
    if not db.exists():
        return []
    conn = sqlite3.connect(str(db))
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT * FROM observations WHERE transmitted=0 ORDER BY created_at"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def count_observations() -> int:
    db = _db_path()
    if not db.exists():
        return 0
    conn = sqlite3.connect(str(db))
    (n,) = conn.execute("SELECT COUNT(*) FROM observations").fetchone()
    conn.close()
    return n


def reset_observations() -> str:
    """Archive puis efface les observations. Retourne le chemin de l'archive."""
    db = _db_path()
    if not db.exists():
        return ""
    archive_dir = db.parent / "archives"
    archive_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    archive_path = archive_dir / f"observations_{ts}_{uuid.uuid4().hex}.db"
    # Réservation atomique : O_CREAT|O_EXCL garantit qu'aucun concurrent ne peut
    # créer le même fichier entre la vérification et la copie (élimination TOCTOU).
    try:
        fd = os.open(str(archive_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(fd)
    except FileExistsError:
        raise RuntimeError(f"Archive déjà présente, conservation garantie : {archive_path}")
    # Copier d'abord, effacer ensuite (aucune perte si l'effacement échoue).
    shutil.copy2(str(db), str(archive_path))
    conn = sqlite3.connect(str(db))
    conn.execute("DELETE FROM observations")
    conn.commit()
    conn.close()
    return str(archive_path)
