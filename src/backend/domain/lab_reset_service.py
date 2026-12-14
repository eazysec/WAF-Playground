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


def _reload_waf_config_via_sdk(adapter_type: str, snap_data: dict) -> None:  # pragma: no cover
    """Recharge la configuration WAF via le SDK adaptateur (config_apply).

    Instancie l'adapter Python correspondant à adapter_type et appelle config_apply(snap_data).
    Lève LabResetError si l'adapter n'est pas supporté ou si config_apply n'est pas implémenté.
    Cette fonction n'est jamais appelée en mode dry-run (LAB_RESET_DRY_RUN=1).
    """
    _ADAPTER_MODULES = {
        "modsecurity-crs": ("waf_sdk.adapters.modsecurity", "ModSecurityAdapter"),
        "modsecurity-nginx-crs": ("waf_sdk.adapters.modsecurity", "ModSecurityAdapter"),
        "coraza-crs": ("waf_sdk.adapters.coraza", "CorazaAdapter"),
        "coraza-nginx-crs": ("waf_sdk.adapters.coraza", "CorazaAdapter"),
    }
    entry = _ADAPTER_MODULES.get(adapter_type)
    if entry is None:
        raise LabResetError(
            f"Adaptateur non reconnu pour reload_config_via_sdk : {adapter_type!r}. "
            f"Adaptateurs supportés : {list(_ADAPTER_MODULES)}"
        )

    module_name, class_name = entry
    try:
        from importlib import import_module
        module = import_module(module_name)
        cls = getattr(module, class_name)
    except (ImportError, AttributeError) as exc:
        raise LabResetError(
            f"Impossible de charger l'adaptateur SDK {adapter_type!r} : {exc}"
        )

    waf_url = os.environ.get("WAF_URL", "https://waf:443")
    ca_bundle = os.environ.get("TLS_CA", "")
    adapter = cls(base_url=waf_url, ca_bundle=ca_bundle)

    try:
        adapter.config_apply(snap_data)
    except Exception as exc:
        # Intercepte NotImplementedError ET UnsupportedOperationError (waf_sdk.adapter).
        if type(exc).__name__ in ("NotImplementedError", "UnsupportedOperationError"):
            raise LabResetError(
                f"config_apply non implémenté pour {adapter_type!r} : "
                "recharge manuelle de la configuration requise."
            )
        raise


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

        # PV-pre-2 : scenario_corpus_hash présent et cohérent avec l'environnement actuel
        if not cp.scenario_corpus_hash:
            raise LabResetError("scenario_corpus_hash absent")
        current_corpus_hash = os.environ.get("SCENARIO_CORPUS_HASH")
        if current_corpus_hash is None:
            raise LabResetError(
                "SCENARIO_CORPUS_HASH non défini : impossible de vérifier la cohérence du corpus (fail-closed)"
            )
        if current_corpus_hash != cp.scenario_corpus_hash:
            raise LabResetError(
                f"scenario_corpus_hash incohérent : checkpoint={cp.scenario_corpus_hash[:16]}… "
                f"actuel={current_corpus_hash[:16]}…"
            )

        # PV-pre-3 : target_image_digest présent et cohérent avec l'environnement actuel
        if not cp.target_image_digest:
            raise LabResetError("target_image_digest absent")
        current_target_digest = os.environ.get("TARGET_IMAGE_DIGEST")
        if current_target_digest is None:
            raise LabResetError(
                "TARGET_IMAGE_DIGEST non défini : impossible de vérifier l'image cible (fail-closed)"
            )
        if current_target_digest != cp.target_image_digest:
            raise LabResetError(
                f"target_image_digest incohérent : checkpoint={cp.target_image_digest[:16]}… "
                f"actuel={current_target_digest[:16]}…"
            )

        # PV-pre-4 : digest image WAF cohérent avec le checkpoint
        current_waf_image = os.environ.get("WAF_IMAGE_DIGEST")
        if current_waf_image is None:
            raise LabResetError(
                "WAF_IMAGE_DIGEST non défini : impossible de vérifier l'image WAF active (fail-closed)"
            )
        if not cp.waf_image_digest:
            raise LabResetError("waf_image_digest absent du checkpoint : impossible de vérifier l'image WAF")
        if current_waf_image != cp.waf_image_digest:
            raise LabResetError(
                f"Digest image WAF incohérent : actuel={current_waf_image[:16]}… "
                f"checkpoint={cp.waf_image_digest[:16]}…"
            )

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
        # PV-pre-4 : comparer WAF_IMAGE_DIGEST à la référence WAF du checkpoint
        checkpoint_waf_image = cp.waf_image_digest
        if not checkpoint_waf_image:
            raise LabResetError(
                "waf_image_digest absent du checkpoint : impossible de vérifier l'image WAF"
            )
        current_image = os.environ.get("WAF_IMAGE_DIGEST", checkpoint_waf_image)
        # Image Docker WAF changée → bloqué
        if current_image != checkpoint_waf_image:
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
            # Même adaptateur → reload_config via SDK adaptateur (D-38)
            action = "reload_config"
            if not _dry_run():  # pragma: no cover
                _reload_waf_config_via_sdk(checkpoint_adapter, snap_data)

        _audit(session, f"reset_waf:{action}", checkpoint_id, "success")
        return {"ok": True, "action": action, "checkpoint_id": checkpoint_id}

    # ── restore_checkpoint ───────────────────────────────────────────────────

    def restore_checkpoint(self, checkpoint_id: str, session: Session) -> dict:
        """reset_target + reset_waf en séquence, avec pré-validation et post-validation (I5).

        L'état 'healthy' n'est enregistré que si toutes les PV (verify_integrity) passent.
        Fail-closed : toute PV échouée → needs-verification, exception levée.
        """
        self._pre_validate(checkpoint_id, session)

        # Générer un restoration_id unique et démarrer la nouvelle restauration.
        # Les preuves PV-7/11/12 antérieures sont invalidées ; seules les preuves
        # émises via POST /api/env/external-pv avec ce restoration_id seront acceptées
        # par verify_integrity().
        _restoration_id = str(uuid.uuid4())
        from backend.infrastructure.external_pv_store import begin_restore as _begin_restore
        _begin_restore(_restoration_id, checkpoint_id)

        repo = CheckpointRepository(session)
        repo.set_env_status("restoring")

        try:
            target_result = self.reset_target(session)
            waf_result = self.reset_waf(checkpoint_id, session)
        except Exception:
            repo.set_env_status("needs-verification")
            _audit(session, "restore_checkpoint", checkpoint_id, "error")
            raise

        # Marque la phase de reset comme terminée. Les PVs externes (PV-7/11/12)
        # ne sont acceptées par POST /api/env/external-pv qu'à partir de ce point.
        from backend.infrastructure.external_pv_store import mark_resets_done as _mark_resets_done
        _mark_resets_done()

        # Post-validation : ne passer en 'healthy' que si toutes les PV passent (I5).
        # verify_integrity met déjà à jour EnvStatus selon le résultat.
        integrity = self.verify_integrity(checkpoint_id, session, restoration_id=_restoration_id)
        if not integrity["ok"]:
            _audit(session, "restore_checkpoint", checkpoint_id, "error_pv")
            raise LabResetError(
                "Post-validation échouée après restauration : environnement en needs-verification. "
                "Résoudre les PV en échec avant de relancer (POST /api/checkpoints/{id}/verify)."
            )

        _audit(session, "restore_checkpoint", checkpoint_id, "success")
        return {
            "ok": True,
            "checkpoint_id": checkpoint_id,
            "restoration_id": _restoration_id,
            "target": target_result,
            "waf": waf_result,
            "integrity": integrity,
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

    def verify_integrity(self, checkpoint_id: str, session: Session,
                         restoration_id: str = "") -> dict:
        """PV-1 à PV-12. En mode test, résultats selon l'état de la DB.

        restoration_id : si fourni, valide que les PVs externes (PV-7/11/12) appartiennent
        à la restauration correspondante. Doit correspondre au restoration_id généré par
        restore_checkpoint(). Peut aussi être lu depuis external_pv_store si absent.
        """
        cp = self._load_checkpoint(checkpoint_id, session)
        try:
            snap_data = json.loads(cp.target_config_snapshot)
        except (json.JSONDecodeError, TypeError):
            snap_data = {}

        repo = CheckpointRepository(session)

        checks = []

        # En production (WAF_ENV=production), les PV simulés ne peuvent pas être forcés à PASS
        # via des variables d'environnement. Ils restent FAIL jusqu'à l'implémentation des sondes réelles.
        _production_mode = os.environ.get("WAF_ENV") == "production"

        # PV-1 : Healthcheck WAF — sonde HTTP effective en production
        if _production_mode:
            _waf_url = os.environ.get("WAF_URL", "https://waf:443")
            _tls_ca = os.environ.get("TLS_CA", "")
            try:
                import httpx as _httpx
                _verify = _tls_ca if _tls_ca else True
                with _httpx.Client(verify=_verify, timeout=5.0, trust_env=False) as _client:
                    _resp = _client.get(f"{_waf_url}/health")
                    pv1 = "PASS" if _resp.status_code == 200 else "FAIL"
            except Exception:
                pv1 = "FAIL"
        else:
            pv1 = os.environ.get("PV_1_RESULT", "FAIL")
        checks.append({"id": "PV-1", "name": "WAF healthcheck", "result": pv1, "detail": "simulated"})

        # PV-2 : Healthcheck target — sonde HTTP effective en production
        if _production_mode:
            _target_url = os.environ.get("TARGET_URL", "https://target-baseline:8001")
            _tls_ca = os.environ.get("TLS_CA", "")
            try:
                import httpx as _httpx2
                _verify2 = _tls_ca if _tls_ca else True
                with _httpx2.Client(verify=_verify2, timeout=5.0, trust_env=False) as _client2:
                    _resp2 = _client2.get(f"{_target_url}/health")
                    pv2 = "PASS" if _resp2.status_code == 200 else "FAIL"
            except Exception:
                pv2 = "FAIL"
        else:
            pv2 = os.environ.get("PV_2_RESULT", "FAIL")
        checks.append({"id": "PV-2", "name": "Target healthcheck", "result": pv2, "detail": "simulated" if not _production_mode else "probed"})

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

        # PV-7, PV-11, PV-12 : preuves externes, rattachées à la restauration courante.
        # En production : lues depuis external_pv_store ; restoration_id validé.
        # En test : env vars PV_7_RESULT, PV_11_RESULT, PV_12_RESULT.
        # Résoudre the restoration_id : fourni explicitement ou lu depuis le store.
        if _production_mode:
            from backend.infrastructure.external_pv_store import (
                get_pv as _get_pv_ext,
                get_current_restoration_id as _get_rid,
            )
            _rid = restoration_id or _get_rid()

            _pv7_ext = _get_pv_ext("PV-7", restoration_id=_rid)
            pv7, _pv7_detail = _pv7_ext["result"], _pv7_ext["detail"]
        else:
            pv7 = os.environ.get("PV_7_RESULT", "FAIL")
            _pv7_detail = "simulated"
        checks.append({"id": "PV-7", "name": "Config cible par module", "result": pv7, "detail": _pv7_detail})

        # PV-8 : Digest image WAF active = waf_image_digest du checkpoint (rétro-compat target_image_digest)
        checkpoint_waf_image = cp.waf_image_digest or cp.target_image_digest
        current_image = os.environ.get("WAF_IMAGE_DIGEST", checkpoint_waf_image)
        pv8 = "PASS" if current_image == checkpoint_waf_image else "FAIL"
        checks.append({"id": "PV-8", "name": "Digest image WAF", "result": pv8,
                        "detail": f"current={current_image} expected={checkpoint_waf_image}"})

        # PV-9 : Digest image cible active = target_image_digest du checkpoint
        # Comparaison réelle : TARGET_IMAGE_DIGEST doit être explicitement renseigné.
        # Si absent : FAIL (preuve non disponible).
        checkpoint_target_image = cp.target_image_digest
        current_target_image = os.environ.get("TARGET_IMAGE_DIGEST", "")
        if not current_target_image:
            pv9 = "FAIL"
            _pv9_detail = "TARGET_IMAGE_DIGEST absent"
        else:
            pv9 = "PASS" if current_target_image == checkpoint_target_image else "FAIL"
            _pv9_detail = f"current={current_target_image} expected={checkpoint_target_image}"
        checks.append({"id": "PV-9", "name": "Digest image cible", "result": pv9, "detail": _pv9_detail})

        # PV-10 : Hash corpus = scenario_corpus_hash
        current_corpus_hash = os.environ.get("SCENARIO_CORPUS_HASH", cp.scenario_corpus_hash)
        pv10 = "PASS" if current_corpus_hash == cp.scenario_corpus_hash else "FAIL"
        checks.append({"id": "PV-10", "name": "Hash corpus scénarios", "result": pv10,
                        "detail": f"current={current_corpus_hash} expected={cp.scenario_corpus_hash}"})

        # PV-11 : Isolation réseau (subset G1-G5)
        # En production : lu depuis external_pv_store ; restoration_id validé.
        if _production_mode:
            _pv11_ext = _get_pv_ext("PV-11", restoration_id=_rid)
            pv11, _pv11_detail = _pv11_ext["result"], _pv11_ext["detail"]
        else:
            pv11 = os.environ.get("PV_11_RESULT", "FAIL")
            _pv11_detail = "simulated"
        checks.append({"id": "PV-11", "name": "Isolation réseau", "result": pv11, "detail": _pv11_detail})

        # PV-12 : Ports non autorisés (interface host-only)
        # En production : lu depuis external_pv_store ; restoration_id validé.
        if _production_mode:
            _pv12_ext = _get_pv_ext("PV-12", restoration_id=_rid)
            pv12, _pv12_detail = _pv12_ext["result"], _pv12_ext["detail"]
        else:
            pv12 = os.environ.get("PV_12_RESULT", "FAIL")
            _pv12_detail = "simulated"
        checks.append({"id": "PV-12", "name": "Ports non autorisés", "result": pv12, "detail": _pv12_detail})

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
