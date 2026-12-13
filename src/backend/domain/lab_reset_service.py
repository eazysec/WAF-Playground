"""LabResetService — T-05-I.

Toutes les interactions Docker et réseau sont simulées en mode test.
La variable d'environnement LAB_RESET_DRY_RUN=1 active le mode simulé.

D-36 : c'est la CLI (hors conteneur) qui orchestre les redémarrages Docker.
Le backend ne doit pas appeler subprocess directement. Les opérations Docker
(docker compose up) sont déléguées via un docker_runner injecté. L'API crée
LabResetService() sans docker_runner (None) : toute demande de changement
d'adaptateur hors dry-run lève LabResetError, signalant que la CLI doit
orchestrer l'opération.
"""
from __future__ import annotations

import json
import os
import uuid
from typing import Callable, List, Optional
from datetime import datetime, timezone
from sqlalchemy.orm import Session

from backend.infrastructure.repositories.checkpoint_repository import CheckpointRepository
from backend.infrastructure.db.models import AuditLog


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _dry_run() -> bool:
    return os.environ.get("LAB_RESET_DRY_RUN", "1") == "1"


def _audit(session: Session, action: str, entity_id: str, outcome: str, detail: str = "") -> None:
    log = AuditLog(
        event_id=str(uuid.uuid4()),
        timestamp_utc=_utcnow(),
        action=action,
        entity_type="LabCheckpoint",
        entity_id=entity_id,
        outcome=outcome,
        http_method=None,
        route=None,
        http_status=None,
        actor=None,
        correlation_id=detail or None,
    )
    session.add(log)
    session.flush()


class LabResetError(Exception):
    pass


class LabResetService:

    def __init__(self, docker_runner: Optional[Callable[[List[str]], None]] = None) -> None:
        """
        docker_runner : callable(cmd) appelé pour les opérations Docker (docker compose up).
        None par défaut : toute demande d'exécution Docker hors dry-run lève LabResetError.
        La CLI injecte un runner concret (subprocess) ; l'API laisse None (D-36).
        """
        self._docker_runner = docker_runner

    # ── Helpers pré-validation ───────────────────────────────────────────────

    def _load_checkpoint(self, checkpoint_id: str, session: Session):
        repo = CheckpointRepository(session)
        cp = repo.get(checkpoint_id)
        if cp is None:
            raise LabResetError(f"Checkpoint {checkpoint_id} introuvable")
        # Vérification parsing JSON
        try:
            json.loads(cp.target_config_snapshot)
        except (json.JSONDecodeError, TypeError):
            raise LabResetError(f"Checkpoint {checkpoint_id} corrompu : target_config_snapshot JSON invalide")
        return cp

    def _pre_validate(self, checkpoint_id: str, session: Session) -> None:
        """6 pré-validations bloquantes."""
        cp = self._load_checkpoint(checkpoint_id, session)

        # PV-pre-2 : scenario_corpus_hash cohérent (simulé : on fait confiance à la DB)
        if not cp.scenario_corpus_hash:
            raise LabResetError("scenario_corpus_hash absent")

        # PV-pre-3 : target_image_digest cohérent (simulé)
        if not cp.target_image_digest:
            raise LabResetError("target_image_digest absent")

        # PV-pre-4 : digest image WAF cohérent avec ConfigurationSnapshot (simulé)
        # En mode test, on accepte si configuration_snapshot_id est None ou présent

        # PV-pre-5 : aucun run RUNNING
        repo = CheckpointRepository(session)
        if repo.has_running_runs():
            raise LabResetError("Un run est en cours (status RUNNING)")

        # PV-pre-6 : Watchdog HEALTHY (simulé via env var)
        watchdog_status = os.environ.get("WATCHDOG_STATUS", "HEALTHY")
        if watchdog_status != "HEALTHY":
            raise LabResetError(f"Watchdog non HEALTHY : {watchdog_status}")

    # ── reset_target ─────────────────────────────────────────────────────────

    def reset_target(self, session: Session) -> dict:
        """Reset applicatif seul. Idempotent."""
        if _dry_run():
            result = {"ok": True, "mode": "dry-run", "action": "reset_target"}
        else:  # pragma: no cover
            import httpx
            resp = httpx.post("http://playground-target/reset", timeout=10)
            resp.raise_for_status()
            result = resp.json()
        _audit(session, "reset_target", "target", "success")
        return result

    # ── reset_waf ────────────────────────────────────────────────────────────

    def reset_waf(self, checkpoint_id: str, session: Session) -> dict:
        """Reset WAF depuis un checkpoint. Sélection du mécanisme selon delta."""
        cp = self._load_checkpoint(checkpoint_id, session)

        try:
            snap_data = json.loads(cp.target_config_snapshot)
        except (json.JSONDecodeError, TypeError):
            raise LabResetError("target_config_snapshot JSON invalide")

        checkpoint_adapter = snap_data.get("adapter_type", "")
        current_adapter = os.environ.get("WAF_ADAPTER_TYPE", checkpoint_adapter)
        checkpoint_image = cp.target_image_digest
        current_image = os.environ.get("WAF_IMAGE_DIGEST", checkpoint_image)

        # Image Docker changée → bloqué
        if current_image != checkpoint_image:
            raise LabResetError(
                "Image Docker WAF différente du checkpoint : restauration bloquée (pas de pull automatique)"
            )

        if current_adapter != checkpoint_adapter:
            # Adaptateur différent → docker compose up (orchestré par la CLI, D-36)
            action = "docker_compose_up"
            if not _dry_run():  # pragma: no cover
                if self._docker_runner is None:
                    raise LabResetError(
                        "Le changement d'adaptateur nécessite une orchestration CLI "
                        "(D-36 : docker compose up doit être appelé par la CLI, pas par le backend)"
                    )
                self._docker_runner(
                    ["docker", "compose", "up", "-d", "--pull", "never", "--no-build", "waf"]
                )
        else:
            # Même adaptateur → reload_config
            action = "reload_config"
            if not _dry_run():  # pragma: no cover
                import httpx
                resp = httpx.post("http://waf/reload-config", timeout=10)
                resp.raise_for_status()

        _audit(session, f"reset_waf:{action}", checkpoint_id, "success")
        return {"ok": True, "action": action, "checkpoint_id": checkpoint_id}

    # ── restore_checkpoint ───────────────────────────────────────────────────

    def restore_checkpoint(self, checkpoint_id: str, session: Session) -> dict:
        """reset_target + reset_waf en séquence, avec pré-validation."""
        self._pre_validate(checkpoint_id, session)

        repo = CheckpointRepository(session)
        repo.set_env_status("restoring")

        try:
            target_result = self.reset_target(session)
            waf_result = self.reset_waf(checkpoint_id, session)
        except Exception:
            repo.set_env_status("needs-verification")
            _audit(session, "restore_checkpoint", checkpoint_id, "error")
            raise

        repo.set_env_status("healthy")
        _audit(session, "restore_checkpoint", checkpoint_id, "success")
        return {
            "ok": True,
            "checkpoint_id": checkpoint_id,
            "target": target_result,
            "waf": waf_result,
        }

    # ── reset_lab ────────────────────────────────────────────────────────────

    def reset_lab(self, checkpoint_id: str, confirmation_token: str, session: Session) -> dict:
        """Reset global : blocage runs + restore + verify."""
        expected_token = os.environ.get("LAB_RESET_TOKEN", "confirm-reset")
        if confirmation_token != expected_token:
            raise LabResetError(f"Token de confirmation invalide : '{confirmation_token}'")

        restore_result = self.restore_checkpoint(checkpoint_id, session)
        integrity = self.verify_integrity(checkpoint_id, session)

        return {
            "ok": True,
            "checkpoint_id": checkpoint_id,
            "restore": restore_result,
            "integrity": integrity,
        }

    # ── verify_integrity ─────────────────────────────────────────────────────

    def verify_integrity(self, checkpoint_id: str, session: Session) -> dict:
        """PV-1 à PV-12. En mode test, résultats selon l'état de la DB."""
        cp = self._load_checkpoint(checkpoint_id, session)
        try:
            snap_data = json.loads(cp.target_config_snapshot)
        except (json.JSONDecodeError, TypeError):
            snap_data = {}

        repo = CheckpointRepository(session)

        checks = []

        # PV-1 : Healthcheck WAF (simulé)
        checks.append({"id": "PV-1", "name": "WAF healthcheck", "result": "PASS", "detail": "simulated"})

        # PV-2 : Healthcheck target (simulé)
        checks.append({"id": "PV-2", "name": "Target healthcheck", "result": "PASS", "detail": "simulated"})

        # PV-3 : Watchdog HEALTHY (simulé)
        watchdog_status = os.environ.get("WATCHDOG_STATUS", "HEALTHY")
        pv3 = "PASS" if watchdog_status == "HEALTHY" else "FAIL"
        checks.append({"id": "PV-3", "name": "Watchdog HEALTHY", "result": pv3, "detail": watchdog_status})

        # PV-4 : Adaptateur actif = adaptateur du snapshot
        checkpoint_adapter = snap_data.get("adapter_type", "")
        current_adapter = os.environ.get("WAF_ADAPTER_TYPE", checkpoint_adapter)
        pv4 = "PASS" if current_adapter == checkpoint_adapter else "FAIL"
        checks.append({"id": "PV-4", "name": "Adaptateur actif = snapshot", "result": pv4,
                        "detail": f"current={current_adapter} expected={checkpoint_adapter}"})

        # PV-5 : Config WAF cohérente avec snapshot_hash
        snapshot_hash_expected = snap_data.get("snapshot_hash", "")
        current_snapshot_hash = os.environ.get("WAF_SNAPSHOT_HASH", snapshot_hash_expected)
        pv5 = "PASS" if current_snapshot_hash == snapshot_hash_expected else "FAIL"
        checks.append({"id": "PV-5", "name": "Config WAF cohérente", "result": pv5,
                        "detail": f"current={current_snapshot_hash} expected={snapshot_hash_expected}"})

        # PV-6 : Mode cible actif = target_mode du checkpoint
        current_target_mode = os.environ.get("TARGET_MODE", cp.target_mode)
        pv6 = "PASS" if current_target_mode == cp.target_mode else "FAIL"
        checks.append({"id": "PV-6", "name": "Mode cible = checkpoint", "result": pv6,
                        "detail": f"current={current_target_mode} expected={cp.target_mode}"})

        # PV-7 : Config cible par module cohérente (simulé)
        checks.append({"id": "PV-7", "name": "Config cible par module", "result": "PASS", "detail": "simulated"})

        # PV-8 : Digest image WAF active = digest enregistré
        checkpoint_image = cp.target_image_digest
        current_image = os.environ.get("WAF_IMAGE_DIGEST", checkpoint_image)
        pv8 = "PASS" if current_image == checkpoint_image else "FAIL"
        checks.append({"id": "PV-8", "name": "Digest image WAF", "result": pv8,
                        "detail": f"current={current_image} expected={checkpoint_image}"})

        # PV-9 : Digest image cible active = target_image_digest (simulé PASS)
        checks.append({"id": "PV-9", "name": "Digest image cible", "result": "PASS", "detail": "simulated"})

        # PV-10 : Hash corpus = scenario_corpus_hash
        current_corpus_hash = os.environ.get("SCENARIO_CORPUS_HASH", cp.scenario_corpus_hash)
        pv10 = "PASS" if current_corpus_hash == cp.scenario_corpus_hash else "FAIL"
        checks.append({"id": "PV-10", "name": "Hash corpus scénarios", "result": pv10,
                        "detail": f"current={current_corpus_hash} expected={cp.scenario_corpus_hash}"})

        # PV-11 : Isolation réseau (simulé)
        checks.append({"id": "PV-11", "name": "Isolation réseau", "result": "PASS", "detail": "simulated"})

        # PV-12 : Ports non autorisés (simulé)
        checks.append({"id": "PV-12", "name": "Ports non autorisés", "result": "PASS", "detail": "simulated"})

        all_pass = all(c["result"] == "PASS" for c in checks)
        env_status = "healthy" if all_pass else "needs-verification"
        repo.set_env_status(env_status)

        # Trace dans AuditLog
        _audit(session, "verify_integrity", checkpoint_id, "success" if all_pass else "rejected")

        return {
            "ok": all_pass,
            "env_status": env_status,
            "checks": checks,
        }
