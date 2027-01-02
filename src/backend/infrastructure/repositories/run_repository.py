import threading
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from backend.infrastructure.db.models import Run as RunModel, RunSnapshot as RunSnapshotModel, ScenarioResult as ScenarioResultModel
from core.domain.entities import Run, RunSnapshot, ScenarioResult
from core.domain.exceptions import NotFoundError, ConflictError

_TERMINAL_STATUSES = {"COMPLETED", "CANCELLED", "FAILED", "INTERRUPTED"}


def _get_corpus_hash_safe() -> Optional[str]:
    """Retourne le hash du corpus actif (F104) ou None si indisponible.

    Priorité 1 : SCENARIO_CORPUS_HASH env var (tests / legacy).
    Priorité 2 : registre déclaratif chargé au démarrage.
    Fallback : None (run créé sans hash, PV-10 = FAIL si vérifié).
    """
    import os
    env_val = os.environ.get("SCENARIO_CORPUS_HASH")
    if env_val:
        return env_val
    try:
        from backend.lib.scenario_registry import get_corpus_hash
        return get_corpus_hash()
    except Exception:
        return None

# Verrou process-local pour sérialiser les appels concurrents à claim_next_adapter_ready.
# Évite le "database is locked" SQLite quand 2 requêtes /api/jobs arrivent simultanément
# (runner + script de qualification) et lancent chacune le même UPDATE depuis asyncio.to_thread.
_claim_lock = threading.Lock()


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _run_from_model(obj: RunModel) -> Run:
    return Run(
        id=obj.id,
        campaign_id=obj.campaign_id,
        execution_path=obj.execution_path,
        adapter_type=obj.adapter_type,
        status=obj.status,
        execution_id=obj.execution_id,
        heartbeat_at=obj.heartbeat_at,
        reserved_at=obj.reserved_at,
        completed_at=obj.completed_at,
        created_at=obj.created_at,
        run_snapshot_id=obj.run_snapshot_id,
        experiment_id=obj.experiment_id,
        experiment_order=obj.experiment_order,
        target_mode=obj.target_mode,
        corpus_hash=obj.corpus_hash,
        hidden=getattr(obj, 'hidden', False),
    )


def _snapshot_from_model(obj: RunSnapshotModel) -> RunSnapshot:
    return RunSnapshot(
        id=obj.id,
        run_id=obj.run_id,
        adapter_type=obj.adapter_type,
        adapter_version=obj.adapter_version,
        crs_version=obj.crs_version,
        waf_image_digest=obj.waf_image_digest,
        target_image_digest=obj.target_image_digest,
        scenario_corpus_hash=obj.scenario_corpus_hash,
        runtime_profile=obj.runtime_profile,
        config_data=obj.config_data,
        target_mode=obj.target_mode,
        created_at=obj.created_at,
    )


def _scenario_result_from_model(obj: ScenarioResultModel) -> ScenarioResult:
    return ScenarioResult(
        id=obj.id,
        run_id=obj.run_id,
        scenario_id=obj.scenario_id,
        execution_id=obj.execution_id,
        scenario_classification=obj.scenario_classification,
        waf_decision_observed=obj.waf_decision_observed,
        target_behavior_observed=obj.target_behavior_observed,
        observation_provenance=obj.observation_provenance,
        baseline_comparison=obj.baseline_comparison,
        sequence_number=obj.sequence_number,
        recorded_at=obj.recorded_at,
    )


class RunRepository:
    def __init__(self, db: Session):
        self.db = db

    def create(
        self,
        campaign_id: str,
        adapter_type: str,
        execution_path: Optional[str] = None,
        experiment_id: Optional[str] = None,
        experiment_order: Optional[int] = None,
        target_mode: Optional[str] = None,
    ) -> Run:
        obj = RunModel(
            campaign_id=campaign_id,
            adapter_type=adapter_type,
            execution_path=execution_path,
            experiment_id=experiment_id,
            experiment_order=experiment_order,
            target_mode=target_mode,
        )
        self.db.add(obj)
        self.db.flush()
        self.db.refresh(obj)
        return _run_from_model(obj)

    def get(self, id: str) -> Run:
        obj = self.db.get(RunModel, id)
        if obj is None:
            raise NotFoundError("Run", id)
        return _run_from_model(obj)

    def list_by_campaign(self, campaign_id: str, limit: int = 100, offset: int = 0) -> tuple[list[Run], int]:
        from sqlalchemy import select, func as sa_func
        q = select(RunModel).where(RunModel.campaign_id == campaign_id).order_by(RunModel.created_at.desc())
        total = self.db.execute(select(sa_func.count()).select_from(q.subquery())).scalar_one()
        rows = self.db.execute(q.limit(limit).offset(offset)).scalars().all()
        return [_run_from_model(r) for r in rows], total

    def update_status(self, id: str, status: str) -> Run:
        obj = self.db.get(RunModel, id)
        if obj is None:
            raise NotFoundError("Run", id)
        if obj.status in _TERMINAL_STATUSES:
            # États terminaux immuables
            return _run_from_model(obj)
        obj.status = status
        self.db.flush()
        self.db.refresh(obj)
        return _run_from_model(obj)

    def transition_to_adapter_ready(self, id: str, config_data: str = "{}") -> tuple[Run, RunSnapshot]:
        """PENDING → ADAPTER_READY, crée le RunSnapshot avec métadonnées de qualification (C6).

        config_data : JSON de la configuration WAF effective au moment du run,
        lu par l'appelant via adapter.config_read(). Défaut : '{}' (fallback si
        l'adaptateur n'est pas disponible).
        """
        obj = self.db.get(RunModel, id)
        if obj is None:
            raise NotFoundError("Run", id)
        obj.status = "ADAPTER_READY"
        import os
        snapshot = RunSnapshotModel(
            run_id=obj.id,
            adapter_type=obj.adapter_type,
            adapter_version=os.environ.get("WAF_ADAPTER_VERSION"),
            crs_version=os.environ.get("WAF_CRS_VERSION"),
            waf_image_digest=os.environ.get("WAF_IMAGE_DIGEST"),
            target_image_digest=os.environ.get("TARGET_IMAGE_DIGEST"),
            scenario_corpus_hash=_get_corpus_hash_safe(),
            runtime_profile=os.environ.get("RUNTIME_PROFILE"),
            config_data=config_data,
            target_mode=obj.target_mode,
        )
        self.db.add(snapshot)
        self.db.flush()
        self.db.refresh(snapshot)
        obj.run_snapshot_id = snapshot.id
        self.db.flush()
        self.db.refresh(obj)
        return _run_from_model(obj), _snapshot_from_model(snapshot)

    def claim_next_adapter_ready(self, heartbeat_expiry_seconds: int = 90) -> Optional[Run]:
        """Réservation atomique : prend un run ADAPTER_READY ou expire les heartbeats.

        Expiry heartbeat (2 passes) :
        - Playground shots (corpus_hash IS NOT NULL) : RUNNING → INTERRUPTED + completed_at.
          Résultat inconnu (runner disparu) : INTERRUPTED, pas FAILED. Pas de réexécution.
        - Campaign runs (corpus_hash IS NULL) : RUNNING → ADAPTER_READY.
          Réessai intentionnel : reproductibilité des campagnes.

        Stale ADAPTER_READY (3e passe) :
        - Playground shots ADAPTER_READY depuis > 300 s → CANCELLED.
          Protège contre l'exécution tardive de shots abandonnés après redémarrage runner.

        Réservation atomique ensuite : premier ADAPTER_READY → RUNNING.

        Chaque write est suivi d'un commit() explicite DANS le Lock pour libérer le
        verrou SQLite avant que le thread suivant entre dans la section critique.
        """
        from sqlalchemy import text as sa_text
        with _claim_lock:
            now = _utcnow()

            # Playground shots expirés → INTERRUPTED (résultat inconnu, sans réexécution)
            self.db.execute(
                sa_text(
                    "UPDATE runs SET status = 'INTERRUPTED', completed_at = :now, "
                    "heartbeat_at = NULL, reserved_at = NULL "
                    "WHERE status = 'RUNNING' AND heartbeat_at IS NOT NULL "
                    "AND corpus_hash IS NOT NULL "
                    "AND (julianday(:now) - julianday(heartbeat_at)) * 86400 > :expiry"
                ),
                {"now": now, "expiry": heartbeat_expiry_seconds},
            )
            # Campaign runs expirés → ADAPTER_READY (réessai possible)
            self.db.execute(
                sa_text(
                    "UPDATE runs SET status = 'ADAPTER_READY', "
                    "heartbeat_at = NULL, reserved_at = NULL "
                    "WHERE status = 'RUNNING' AND heartbeat_at IS NOT NULL "
                    "AND corpus_hash IS NULL "
                    "AND (julianday(:now) - julianday(heartbeat_at)) * 86400 > :expiry"
                ),
                {"now": now, "expiry": heartbeat_expiry_seconds},
            )
            # Playground shots ADAPTER_READY trop anciens → CANCELLED (TTL 120 s)
            # 120 s couvre un redémarrage runner normal (< 60 s) avec marge ×2.
            # Un shot plus ancien est stale : l'utilisateur a abandonné la fenêtre.
            # Protège contre l'exécution tardive après redémarrage runner.
            self.db.execute(
                sa_text(
                    "UPDATE runs SET status = 'CANCELLED', completed_at = :now "
                    "WHERE status = 'ADAPTER_READY' AND corpus_hash IS NOT NULL "
                    "AND (julianday(:now) - julianday(created_at)) * 86400 > 120"
                ),
                {"now": now},
            )
            # Playground shots PENDING trop anciens → CANCELLED (TTL 120 s)
            # Couvre le cas où PENDING → ADAPTER_READY a échoué (ex. : DB lock éphémère,
            # redémarrage backend en cours de transaction). Le runner ne voit jamais un
            # shot PENDING : sans cette passe, il resterait bloqué indéfiniment quelle
            # que soit la target. Même TTL qu'ADAPTER_READY stale.
            self.db.execute(
                sa_text(
                    "UPDATE runs SET status = 'CANCELLED', completed_at = :now "
                    "WHERE status = 'PENDING' AND corpus_hash IS NOT NULL "
                    "AND (julianday(:now) - julianday(created_at)) * 86400 > 120"
                ),
                {"now": now},
            )
            # Commit : libère le write lock SQLite
            self.db.commit()

            # Récupère le premier ADAPTER_READY et le réserve atomiquement
            obj = (
                self.db.query(RunModel)
                .filter(RunModel.status == "ADAPTER_READY")
                .first()
            )
            if obj is None:
                return None
            obj.status = "RUNNING"
            obj.reserved_at = now
            obj.heartbeat_at = now
            self.db.commit()
            self.db.refresh(obj)
            return _run_from_model(obj)

    def update_heartbeat(self, id: str) -> Run:
        obj = self.db.get(RunModel, id)
        if obj is None:
            raise NotFoundError("Run", id)
        obj.heartbeat_at = _utcnow()
        self.db.flush()
        self.db.refresh(obj)
        return _run_from_model(obj)

    def complete_run(self, id: str, status: str) -> Run:
        """RUNNING → COMPLETED ou FAILED (runner uniquement).

        - status doit être 'COMPLETED' ou 'FAILED'.
        - Si le run est déjà dans un état terminal, retourne l'état actuel sans modifier.
        - Enregistre completed_at.
        """
        if status not in {"COMPLETED", "FAILED"}:
            raise ValueError(f"Statut invalide pour complete_run : {status!r}")
        obj = self.db.get(RunModel, id)
        if obj is None:
            raise NotFoundError("Run", id)
        if obj.status in _TERMINAL_STATUSES:
            return _run_from_model(obj)
        if obj.status != "RUNNING":
            from core.domain.exceptions import ConflictError
            raise ConflictError(f"Run {id} doit être RUNNING pour être complété (état actuel : {obj.status!r})")
        obj.status = status
        obj.completed_at = _utcnow()
        self.db.flush()
        self.db.refresh(obj)
        return _run_from_model(obj)

    def cancel(self, id: str) -> Run:
        """Annule un run. Les ScenarioResult déjà enregistrés sont conservés."""
        obj = self.db.get(RunModel, id)
        if obj is None:
            raise NotFoundError("Run", id)
        if obj.status in _TERMINAL_STATUSES:
            return _run_from_model(obj)
        obj.status = "CANCELLED"
        obj.completed_at = _utcnow()
        self.db.flush()
        self.db.refresh(obj)
        return _run_from_model(obj)

    def add_scenario_result(
        self,
        run_id: str,
        scenario_id: str,
        execution_id: str,
        scenario_classification: Optional[str] = None,
        waf_decision_observed: Optional[str] = None,
        target_behavior_observed: Optional[str] = None,
        observation_provenance: Optional[str] = None,
        baseline_comparison: Optional[str] = None,
        sequence_number: Optional[int] = None,
    ) -> ScenarioResult:
        """Idempotent via UniqueConstraint(run_id, execution_id)."""
        # Vérifie si déjà existant
        existing = (
            self.db.query(ScenarioResultModel)
            .filter(
                ScenarioResultModel.run_id == run_id,
                ScenarioResultModel.execution_id == execution_id,
            )
            .first()
        )
        if existing is not None:
            return _scenario_result_from_model(existing)

        result = ScenarioResultModel(
            run_id=run_id,
            scenario_id=scenario_id,
            execution_id=execution_id,
            scenario_classification=scenario_classification,
            waf_decision_observed=waf_decision_observed,
            target_behavior_observed=target_behavior_observed,
            observation_provenance=observation_provenance,
            baseline_comparison=baseline_comparison,
            sequence_number=sequence_number,
        )
        self.db.add(result)
        try:
            self.db.flush()
        except IntegrityError:
            self.db.rollback()
            existing = (
                self.db.query(ScenarioResultModel)
                .filter(
                    ScenarioResultModel.run_id == run_id,
                    ScenarioResultModel.execution_id == execution_id,
                )
                .first()
            )
            return _scenario_result_from_model(existing)
        self.db.refresh(result)
        return _scenario_result_from_model(result)

    def list_scenario_results(self, run_id: str, page: int = 1, page_size: int = 50) -> tuple[list[ScenarioResult], int]:
        from sqlalchemy import func
        total = self.db.query(func.count(ScenarioResultModel.id)).filter(ScenarioResultModel.run_id == run_id).scalar()
        offset = (page - 1) * page_size
        rows = (
            self.db.query(ScenarioResultModel)
            .filter(ScenarioResultModel.run_id == run_id)
            .offset(offset)
            .limit(page_size)
            .all()
        )
        return [_scenario_result_from_model(r) for r in rows], total

    def hide_shot(self, run_id: str) -> Run:
        """Soft delete : hidden=True. Interdit sur PENDING/RUNNING (409)."""
        obj = self.db.get(RunModel, run_id)
        if obj is None:
            raise NotFoundError("Run", run_id)
        if obj.status in {"PENDING", "ADAPTER_READY", "RUNNING"}:
            from core.domain.exceptions import ConflictError
            raise ConflictError(f"Run {run_id} ne peut pas être masqué (état: {obj.status!r})")
        obj.hidden = True
        self.db.flush()
        self.db.refresh(obj)
        return _run_from_model(obj)

    def list_playground_shots(self, campaign_id: str, limit: int = 20) -> list[Run]:
        """Retourne les shots visibles du playground (hidden=False), tri desc."""
        rows = (
            self.db.query(RunModel)
            .filter(RunModel.campaign_id == campaign_id, RunModel.hidden == False)
            .order_by(RunModel.created_at.desc())
            .limit(limit)
            .all()
        )
        return [_run_from_model(r) for r in rows]
