import os
import hashlib
import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional


class BackupError(Exception):
    pass


class BackupService:
    def __init__(self, db_path: str):
        self.db_path = Path(db_path)

    def backup(self, output_path: str = None) -> dict:
        if not self.db_path.exists():
            raise BackupError(f"Database not found: {self.db_path}")

        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        if output_path is None:
            backup_dir = self.db_path.parent / "backups"
            backup_dir.mkdir(exist_ok=True)
            output_path = str(backup_dir / f"waf_playground_{timestamp}.db")

        output_path = Path(output_path)

        # SQLite Online Backup API (WAL-safe)
        src_conn = sqlite3.connect(str(self.db_path))
        dst_conn = sqlite3.connect(str(output_path))
        try:
            src_conn.backup(dst_conn)
        finally:
            src_conn.close()
            dst_conn.close()

        # Restreindre les permissions dès la création
        os.chmod(output_path, 0o600)

        # Vérification d'intégrité
        check_conn = sqlite3.connect(str(output_path))
        try:
            result = check_conn.execute("PRAGMA integrity_check").fetchone()
            if result[0] != "ok":
                raise BackupError(f"Integrity check failed: {result[0]}")
        finally:
            check_conn.close()

        # Calculer SHA-256
        sha256 = self._sha256(output_path)
        size = output_path.stat().st_size

        # Lire schema_version depuis alembic_version
        schema_version = self._get_schema_version(output_path)

        # Écrire le manifeste
        manifest = {
            "filename": output_path.name,
            "sha256": sha256,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "schema_version": schema_version,
            "app_version": "0.2.0",
            "size_bytes": size,
        }
        manifest_path = Path(str(output_path) + ".manifest.json")
        manifest_path.write_text(json.dumps(manifest, indent=2))
        os.chmod(manifest_path, 0o600)

        return {"path": str(output_path), "sha256": sha256, "manifest": str(manifest_path)}

    def restore(self, source_path: str) -> None:
        source_path = Path(source_path)

        if not source_path.exists():
            raise BackupError(f"Backup file not found: {source_path}")

        manifest_path = Path(str(source_path) + ".manifest.json")
        if not manifest_path.exists():
            raise BackupError(f"Manifest not found: {manifest_path}")

        manifest = json.loads(manifest_path.read_text())

        # Vérifier SHA-256
        actual_sha256 = self._sha256(source_path)
        if actual_sha256 != manifest["sha256"]:
            raise BackupError(
                f"SHA-256 mismatch: expected {manifest['sha256']}, got {actual_sha256}"
            )

        # Vérifier format SQLite
        with open(source_path, "rb") as f:
            magic = f.read(16)
        if not magic.startswith(b"SQLite format 3\x00"):
            raise BackupError("Not a valid SQLite database")

        # Vérifier intégrité
        check_conn = sqlite3.connect(str(source_path))
        try:
            result = check_conn.execute("PRAGMA integrity_check").fetchone()
            if result[0] != "ok":
                raise BackupError(f"Source integrity check failed: {result[0]}")
        finally:
            check_conn.close()

        # Vérifier que la source a une révision Alembic valide —
        # refus systématique d'une base non migrée, même si la destination est absente.
        source_schema = self._get_schema_version(source_path)
        if source_schema is None:
            raise BackupError(
                "Backup has no Alembic revision — refusing to restore an unmigrated database"
            )

        if self.db_path.exists():
            current_schema = self._get_schema_version(self.db_path)
            if current_schema is None or source_schema != current_schema:
                raise BackupError(
                    f"Schema version mismatch: backup={source_schema!r}, "
                    f"current={current_schema!r}"
                )

            # Vérifier que personne n'est en train d'écrire (timeout=0 → échec immédiat).
            # NOTE : sqlite3.Connection.backup() ne peut pas être appelé sur une connexion
            # avec une transaction active — le safety backup se fait AVANT l'acquisition
            # du verrou, sur une connexion de lecture séparée.
            try:
                probe = sqlite3.connect(str(self.db_path), timeout=0)
                probe.execute("BEGIN EXCLUSIVE")
                probe.close()
            except sqlite3.OperationalError as e:
                raise BackupError(
                    f"Database is locked — stop the server before restoring: {e}"
                ) from e

            # Safety backup via connexion de lecture (pas de transaction active).
            safety_path = Path(str(self.db_path) + ".current.bak")
            safety_src = sqlite3.connect(str(self.db_path))
            safety_dst = sqlite3.connect(str(safety_path))
            try:
                safety_src.backup(safety_dst)
            finally:
                safety_src.close()
                safety_dst.close()
            os.chmod(safety_path, 0o600)

        # Copier la source vers un fichier temporaire (sans verrou).
        tmp_path = Path(str(self.db_path) + f".restore_tmp_{uuid.uuid4().hex}")
        try:
            src_conn = sqlite3.connect(str(source_path))
            dst_conn = sqlite3.connect(str(tmp_path))
            try:
                src_conn.backup(dst_conn)
            finally:
                src_conn.close()
                dst_conn.close()

            os.chmod(tmp_path, 0o600)

            # Acquérir le verrou exclusif juste avant la suppression et le rename.
            # BEGIN EXCLUSIVE checkpoint le WAL dans la DB courante, garantissant que le
            # fichier principal est complet avant que l'on supprime les fichiers WAL/SHM.
            # Résultat : si le rename échoue ensuite, la DB courante reste cohérente et
            # lisible (même depuis des connexions ouvertes) sans disk I/O error.
            excl_conn = None
            if self.db_path.exists():
                try:
                    excl_conn = sqlite3.connect(str(self.db_path), timeout=0)
                    excl_conn.execute("BEGIN EXCLUSIVE")
                except sqlite3.OperationalError as e:
                    raise BackupError(
                        f"Database locked during rename step — stop the server: {e}"
                    ) from e

            try:
                # Rename atomique EN PREMIER — avant toute suppression de fichiers WAL/SHM.
                # Invariant : si le rename échoue, les fichiers WAL/SHM sont toujours
                # présents et la DB courante (fichier principal + WAL) reste lisible dans
                # son intégralité, y compris pour les écritures validées qui n'auraient
                # pas encore été checkpointées dans le fichier principal.
                # excl_conn reste ouvert pendant le rename (tient l'ancien inode, ce qui
                # protège les lecteurs ouverts contre un disk I/O error).
                os.rename(str(tmp_path), str(self.db_path))
                os.chmod(self.db_path, 0o600)
                # Suppression des fichiers WAL/SHM orphelins — seulement après le
                # rename réussi. Ils appartiennent à l'ancien inode ; le salt SQLite
                # de la nouvelle DB ne correspond pas au leur, donc les nouvelles
                # connexions les ignoreraient de toute façon.
                for ext in ["-wal", "-shm"]:
                    wal_path = Path(str(self.db_path) + ext)
                    if wal_path.exists():
                        try:
                            wal_path.unlink()
                        except OSError:
                            pass  # orphelins — non bloquants
            finally:
                if excl_conn is not None:
                    excl_conn.close()

        except Exception:
            if tmp_path.exists():
                tmp_path.unlink()
            raise

    def _sha256(self, path: Path) -> str:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                h.update(chunk)
        return h.hexdigest()

    def _get_schema_version(self, db_path: Path) -> Optional[str]:
        """Retourne la révision Alembic ou None si absente/indéterminable."""
        try:
            conn = sqlite3.connect(str(db_path))
            result = conn.execute(
                "SELECT version_num FROM alembic_version"
            ).fetchone()
            conn.close()
            return result[0] if result else None
        except Exception:
            return None
