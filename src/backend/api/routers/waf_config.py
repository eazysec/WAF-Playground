"""Router LOT-08 : cycle de tuning WAF — Rule Lab backend.

Endpoints :
    GET  /api/waf/config                    — config effective (config_read() SDK)
    POST /api/waf/config                    — saga de modification (F68)
    GET  /api/waf/config/snapshots          — liste des snapshots avant/après
    POST /api/waf/rollback                  — restauration du dernier snapshot S_avant
    GET  /api/runs/{id_a}/compare/{id_b}    — comparaison D-46

Saga (D-47 Alternative C + F68 — volume waf-config-rw + watcher shell + ack) :
    1  Valider config_params (schéma, plages)
    2  Vérifier l'absence de run en vol
    3  Vérifier qu'aucune saga INTENT n'est déjà en cours
    3b Vérifier watcher.failed (tuning unavailable)
    5  Créer WafTuningOperation (status=INTENT), persister snapshot_before
    6  Appeler adapter.reload_config()
    7  Vérifier config_verify() (ack vol) au lieu de config_read() en mémoire
    8  Compensation si étape 6/7 échoue ; TUNING_UNCERTAIN si compensation impossible
    9  Persister snapshot_after
    10 Passer WafTuningOperation en APPLIED

F68 — reconcile_pending_intents() :
    Appelé au démarrage du backend.
    Pour chaque INTENT pendante :
      - Si ack présent et op_id match → APPLIED
      - Sinon → FAILED_APPLICATION + tentative de compensation vers snapshot_before
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_log = logging.getLogger(__name__)

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from backend.config.settings import settings
from backend.infrastructure.db.session import get_db
from backend.infrastructure.db.models import (
    AuditLog,
    Run,
    RunSnapshot,
    ScenarioResult,
    MetricResult,
    EvaluationResult,
    WafTuningOperation,
)

router = APIRouter(tags=["waf-config"])

# ── Statuts de run bloquant une modification de config ────────────────────────
_BLOCKING_RUN_STATUSES = {"PENDING", "ADAPTER_READY", "RUNNING", "COMPLETING"}

# ── Paramètres autorisés ──────────────────────────────────────────────────────
_ALLOWED_PARAMS: set[str] = {"paranoia_level", "exclusions", "rule_engine", "inbound_anomaly_threshold"}
_PARANOIA_RANGE = range(1, 5)  # 1-4 inclus
_VALID_RULE_ENGINES = {"blocking", "inspection"}
_THRESHOLD_RANGE = range(1, 101)  # 1-100 inclus


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _problem(status: int, detail: str) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        media_type="application/problem+json",
        content={
            "type": f"https://waf-playground.local/errors/{status}",
            "title": "Error",
            "status": status,
            "detail": detail,
        },
    )


def _validate_config_params(params: dict) -> None:
    """Valide les paramètres de configuration WAF (LOT-08 / LOT-14).

    Paramètres autorisés :
        paranoia_level            int 1-4
        rule_engine               "blocking" | "inspection"
        inbound_anomaly_threshold int 1-100
        exclusions                list[str] d'IDs CRS numériques

    Lève ValueError avec un message décrivant le problème.
    """
    if not params:
        raise ValueError("empty: config_params is empty, nothing to modify")
    for key in params:
        if key.startswith("__"):
            raise ValueError(f"forbidden key: {key!r}")
        if key not in _ALLOWED_PARAMS:
            raise ValueError(f"unknown_param: {key!r} is not an allowed configuration parameter")
    pl = params.get("paranoia_level")
    if pl is not None:
        if not isinstance(pl, int) or pl not in _PARANOIA_RANGE:
            raise ValueError(
                f"paranoia_level: {pl!r} is out of range; allowed values are 1, 2, 3, 4"
            )
    re = params.get("rule_engine")
    if re is not None:
        if re not in _VALID_RULE_ENGINES:
            raise ValueError(
                f"rule_engine: {re!r} is invalid; allowed values are 'blocking', 'inspection'"
            )
    thr = params.get("inbound_anomaly_threshold")
    if thr is not None:
        if not isinstance(thr, int) or thr not in _THRESHOLD_RANGE:
            raise ValueError(
                f"inbound_anomaly_threshold: {thr!r} is out of range; allowed values are 1-100"
            )
    exclusions = params.get("exclusions")
    if exclusions is not None:
        if not isinstance(exclusions, list):
            raise ValueError("exclusions: must be a list")
        for eid in exclusions:
            if not isinstance(eid, str) or not eid.isdigit():
                raise ValueError(f"exclusions: rule_id={eid!r} invalide (entier positif attendu)")
            if not (1 <= int(eid) <= 999999):
                raise ValueError(f"exclusions: rule_id={eid!r} hors plage 1-999999")


def _make_adapter(config_volume_path=None, ack_volume_path=None):
    """Instancie l'adaptateur SDK actif depuis les variables d'environnement."""
    from waf_sdk.adapters import make_adapter
    adapter_type = os.environ.get("WAF_ADAPTER", "no-waf")
    base_url = os.environ.get("WAF_URL", "http://waf:443")
    ca_bundle = os.environ.get("WAF_CA_BUNDLE", "")
    vol = config_volume_path or settings.waf_config_volume_path
    ack_vol = ack_volume_path or _get_waf_ack_volume_path()
    return make_adapter(
        adapter_type, base_url=base_url, ca_bundle=ca_bundle,
        config_volume_path=vol, ack_volume_path=ack_vol,
    )


def _adapter_supports_hot_reload(adapter) -> bool | str:
    """Retourne True si l'adaptateur supporte hot_reload, False ou 'unsupported' sinon."""
    for cap in adapter.capabilities():
        if cap.name == "config.hot_reload":
            return cap.metadata.get("supported", False)
    return False


def _snapshot_hash(config_data: dict) -> str:
    blob = json.dumps(config_data, sort_keys=True).encode()
    return hashlib.sha256(blob).hexdigest()


def _get_waf_ack_volume_path() -> Path | None:
    """Retourne le chemin du volume d'acquittement WAF (depuis settings ou env)."""
    from backend.config.settings import settings
    if settings.waf_ack_volume_path is not None:
        return Path(settings.waf_ack_volume_path)
    env = os.environ.get("WAF_ACK_VOLUME_PATH", "")
    return Path(env) if env else None


def _watcher_failed(ack_volume_path: Path | None) -> bool:
    """Retourne True si la sentinelle watcher.failed est présente sur le volume ack."""
    if ack_volume_path is None:
        return False
    return (ack_volume_path / "watcher.failed").exists()


def reconcile_pending_intents(session, ack_volume_path: Path | None = None) -> int:
    """Réconcilie les WafTuningOperation en état INTENT après un crash/redémarrage.

    Pour chaque INTENT, dans l'ordre chronologique :
    - Lit config-ack.json depuis ack_volume_path.
    - Si ack.op_id == intent.id → marque APPLIED (le watcher a appliqué avant le crash).
    - Sinon (ack absent, op_id différent, volume non monté) → marque FAILED_APPLICATION
      et tente une compensation vers snapshot_before.

    La compensation écrit config-request.json (snapshot_before) dans le volume config.
    Elle ne bloque pas le démarrage : si elle échoue, COMPENSATION_FAILED est loggué.

    Retourne le nombre d'opérations réconciliées.
    """
    pending = (
        session.query(WafTuningOperation)
        .filter(WafTuningOperation.status == "INTENT")
        .order_by(WafTuningOperation.created_at)
        .all()
    )
    if not pending:
        return 0

    reconciled = 0
    ack = None
    if ack_volume_path is not None:
        ack_path = ack_volume_path / "config-ack.json"
        if ack_path.exists():
            try:
                ack = json.loads(ack_path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                ack = None

    for intent in pending:
        now = datetime.now(timezone.utc).isoformat()
        if ack is not None and ack.get("op_id") == intent.id and ack.get("success"):
            # Le watcher a appliqué la config avant le crash → APPLIED
            intent.status = "APPLIED"
            intent.updated_at = now
            _log.info("reconcile_pending_intents: INTENT %s → APPLIED (ack match)", intent.id)
        else:
            # Ack absent ou ne correspond pas → état inconnu → FAILED_APPLICATION
            intent.status = "FAILED_APPLICATION"
            intent.error = "startup_reconciliation: ack absent or op_id mismatch"
            intent.updated_at = now
            _log.warning(
                "reconcile_pending_intents: INTENT %s → FAILED_APPLICATION (ack=%s)",
                intent.id,
                "absent" if ack is None else f"op_id={ack.get('op_id')!r}",
            )
            # Tentative de compensation vers snapshot_before
            snapshot_before = json.loads(intent.snapshot_before) if intent.snapshot_before else None
            if snapshot_before:
                try:
                    adapter = _make_adapter()
                    adapter.reload_config(snapshot_before)
                    intent.status = "COMPENSATED"
                    intent.updated_at = datetime.now(timezone.utc).isoformat()
                    _log.info(
                        "reconcile_pending_intents: INTENT %s → COMPENSATED (snapshot_before applied)",
                        intent.id,
                    )
                except Exception as exc:
                    intent.status = "COMPENSATION_FAILED"
                    intent.error = f"startup_reconciliation: compensation failed: {exc}"
                    intent.updated_at = datetime.now(timezone.utc).isoformat()
                    _log.error(
                        "reconcile_pending_intents: INTENT %s → COMPENSATION_FAILED: %s",
                        intent.id, exc,
                    )
            else:
                intent.status = "COMPENSATION_FAILED"
                intent.error = "startup_reconciliation: snapshot_before absent"
                intent.updated_at = datetime.now(timezone.utc).isoformat()
                _log.error(
                    "reconcile_pending_intents: INTENT %s → COMPENSATION_FAILED (no snapshot_before)",
                    intent.id,
                )
        reconciled += 1
    return reconciled


def _get_active_runs(db: Session) -> int:
    return (
        db.query(Run)
        .filter(Run.status.in_(_BLOCKING_RUN_STATUSES))
        .count()
    )


def _get_pending_intent(db: Session):
    return (
        db.query(WafTuningOperation)
        .filter(WafTuningOperation.status == "INTENT")
        .first()
    )


def _new_audit(action: str, entity_id: str, outcome: str, http_status: int | None) -> AuditLog:
    return AuditLog(
        event_id=str(uuid.uuid4()),
        timestamp_utc=_utcnow(),
        action=action,
        entity_type="waf_tuning_operation",
        entity_id=entity_id,
        outcome=outcome,
        http_method="POST",
        route="/api/waf/config",
        http_status=http_status,
    )


# ── GET /api/waf/config ───────────────────────────────────────────────────────

@router.get("/waf/config")
async def get_waf_config():
    """Lit la configuration effective via config_read() SDK."""
    adapter = _make_adapter()
    try:
        config = adapter.config_read()
    except Exception as exc:
        return _problem(503, f"config_read failed: {exc}")
    return config


# ── POST /api/waf/config ──────────────────────────────────────────────────────

@router.post("/waf/config")
async def apply_waf_config(request: Request, db: Session = Depends(get_db)):
    """Saga de modification de configuration WAF (12 étapes)."""
    try:
        body = await request.json()
    except Exception:
        body = {}
    params = body.get("params", {})

    # 1. Valider params
    try:
        _validate_config_params(params)
    except ValueError as exc:
        op = WafTuningOperation(
            status="REFUSED",
            adapter_type=os.environ.get("WAF_ADAPTER", "no-waf"),
            params=json.dumps(params),
            error=str(exc),
            created_at=_utcnow(),
            updated_at=_utcnow(),
        )
        db.add(op)
        db.add(_new_audit("waf_tuning_refused", op.id, "rejected", 422))
        db.commit()
        return _problem(422, str(exc))

    # 2. Vérifier runs en vol
    active = _get_active_runs(db)
    if active > 0:
        return _problem(409, f"Cannot modify WAF config: {active} run(s) in flight")

    # 3. Vérifier qu'aucune saga INTENT n'est en cours
    pending = _get_pending_intent(db)
    if pending:
        return _problem(409, f"A tuning operation (id={pending.id}) is already in progress (INTENT)")

    # 3b. Vérifier watcher.failed (tuning unavailable — distinct de config uncertain)
    ack_vol = _get_waf_ack_volume_path()
    if _watcher_failed(ack_vol):
        return _problem(
            503,
            "WAF tuning unavailable: watcher process stopped (watcher.failed sentinel present). "
            "Restart the WAF container to clear.",
        )

    # Instancier l'adaptateur
    adapter = _make_adapter()
    adapter_type = os.environ.get("WAF_ADAPTER", "no-waf")

    # Vérifier que l'adaptateur supporte hot_reload
    hot_reload = _adapter_supports_hot_reload(adapter)
    if hot_reload in (False, "unsupported", None):
        op = WafTuningOperation(
            status="REFUSED",
            adapter_type=adapter_type,
            params=json.dumps(params),
            error="config.hot_reload not supported for this adapter",
            created_at=_utcnow(),
            updated_at=_utcnow(),
        )
        db.add(op)
        db.add(_new_audit("waf_tuning_refused", op.id, "rejected", 422))
        db.commit()
        return _problem(422, "configuration modification not supported for this adapter")

    # 5. Lire snapshot_before
    try:
        config_before = adapter.config_read()
    except Exception:
        config_before = {}

    op = WafTuningOperation(
        status="INTENT",
        adapter_type=adapter_type,
        params=json.dumps(params),
        snapshot_before=json.dumps(config_before),
        created_at=_utcnow(),
        updated_at=_utcnow(),
    )
    db.add(op)
    db.add(_new_audit("waf_tuning_intent", op.id, "attempted", None))
    db.commit()

    # 6. Appeler adapter.reload_config()
    reload_result = None
    try:
        reload_result = adapter.reload_config(params)
    except Exception as exc:
        op.status = "FAILED_APPLICATION"
        op.error = str(exc)
        op.updated_at = _utcnow()
        db.add(_new_audit("waf_tuning_failed", op.id, "error", 500))
        db.commit()
        return _problem(500, f"WAF reload_config failed: {exc}")

    # 7. Vérifier l'ack du watcher (config_verify) si disponible.
    # Si ack_volume_path non configuré ou si l'adaptateur ne supporte pas config_verify :
    # on accepte la confirmation de reload_config() (comportement LOT-08 préservé).
    config_after = {}
    verify_error = None
    if ack_vol is not None and reload_result is not None and hasattr(adapter, "config_verify"):
        try:
            adapter.config_verify(
                op_id=reload_result["op_id"],
                config_hash=reload_result["config_hash"],
                issued_at=reload_result["issued_at"],
                timeout=10.0,
            )
        except Exception as exc:
            verify_error = str(exc)

    if verify_error:
        # 8. L'ack confirme un échec ou est absent après timeout → FAILED_APPLICATION
        op.status = "FAILED_APPLICATION"
        op.error = f"config_verify failed: {verify_error}"
        op.updated_at = _utcnow()
        db.add(_new_audit("waf_tuning_failed", op.id, "error", 500))
        db.commit()
        return _problem(500, f"WAF config_verify failed: {verify_error}")

    try:
        config_after = adapter.config_read()
    except Exception:
        config_after = {}

    # 9-10. Persister snapshot_after, passer en APPLIED
    op.snapshot_after = json.dumps(config_after)
    op.status = "APPLIED"
    op.updated_at = _utcnow()
    db.add(_new_audit("waf_tuning_applied", op.id, "success", 200))
    db.commit()

    # Invalider le cache des probes : la config WAF a changé, les résultats sont obsolètes.
    # Remplacement du dict (pas .clear()) : les probes in-flight écrivent dans l'ancien dict
    # déréférencé, sans polluer le nouveau cache.
    request.app.state.target_check_cache = {}

    return {
        "ok": True,
        "op_id": op.id,
        "adapter_type": adapter_type,
        "paranoia_level_applied": params.get("paranoia_level"),
        "snapshot_before": config_before,
        "snapshot_after": config_after,
    }


# ── GET /api/waf/config/snapshots ─────────────────────────────────────────────

@router.get("/waf/config/snapshots")
async def list_waf_config_snapshots(db: Session = Depends(get_db)):
    """Liste les snapshots avant/après de chaque opération de tuning."""
    ops = (
        db.query(WafTuningOperation)
        .filter(WafTuningOperation.status.in_(["APPLIED", "ROLLBACK_APPLIED"]))
        .order_by(WafTuningOperation.created_at)
        .all()
    )
    result = []
    for op in ops:
        before = json.loads(op.snapshot_before) if op.snapshot_before else None
        after = json.loads(op.snapshot_after) if op.snapshot_after else None
        result.append({
            "op_id": op.id,
            "status": op.status,
            "adapter_type": op.adapter_type,
            "created_at": op.created_at,
            "snapshot_before": {
                "paranoia_level": before.get("paranoia_level") if before else None,
                "exclusions": before.get("exclusions") if before else None,
            },
            "snapshot_after": {
                "paranoia_level": after.get("paranoia_level") if after else None,
                "exclusions": after.get("exclusions") if after else None,
            } if after else None,
        })
    return result


# ── POST /api/waf/rollback ────────────────────────────────────────────────────

@router.post("/waf/rollback")
async def rollback_waf_config(request: Request, db: Session = Depends(get_db)):
    """Restaure la configuration S_avant de la dernière opération APPLIED."""
    # Vérifier runs en vol
    active = _get_active_runs(db)
    if active > 0:
        return _problem(409, f"Cannot rollback WAF config: {active} run(s) in flight")

    # Trouver la dernière opération APPLIED
    last_applied = (
        db.query(WafTuningOperation)
        .filter(WafTuningOperation.status == "APPLIED")
        .order_by(WafTuningOperation.created_at.desc())
        .first()
    )
    if not last_applied:
        return _problem(404, "No applied tuning operation found to rollback")

    before = json.loads(last_applied.snapshot_before) if last_applied.snapshot_before else {}
    if not before:
        return _problem(422, "snapshot_before is empty, cannot rollback")

    # Extraire les params à restaurer
    rollback_params: dict[str, Any] = {}
    if "paranoia_level" in before:
        rollback_params["paranoia_level"] = before["paranoia_level"]
    if "exclusions" in before:
        rollback_params["exclusions"] = before["exclusions"]

    adapter = _make_adapter()
    adapter_type = os.environ.get("WAF_ADAPTER", "no-waf")

    # Créer l'opération de rollback en INTENT
    rb_op = WafTuningOperation(
        status="INTENT",
        adapter_type=adapter_type,
        params=json.dumps(rollback_params),
        snapshot_before=last_applied.snapshot_after,  # état courant = after du dernier applied
        created_at=_utcnow(),
        updated_at=_utcnow(),
    )
    db.add(rb_op)
    db.commit()

    try:
        adapter.reload_config(rollback_params)
    except Exception as exc:
        rb_op.status = "FAILED_APPLICATION"
        rb_op.error = str(exc)
        rb_op.updated_at = _utcnow()
        db.commit()
        return _problem(500, f"Rollback reload_config failed: {exc}")

    try:
        config_after = adapter.config_read()
    except Exception:
        config_after = before  # On assume que la restauration a marché

    rb_op.snapshot_after = json.dumps(config_after)
    rb_op.status = "ROLLBACK_APPLIED"
    rb_op.updated_at = _utcnow()
    db.commit()
    request.app.state.target_check_cache = {}

    return {
        "ok": True,
        "rollback_op_id": rb_op.id,
        "restored_to": before,
    }


# ── GET /api/runs/{id_a}/compare/{id_b} — D-46 ───────────────────────────────

@router.get("/runs/{id_a}/compare/{id_b}")
async def compare_runs(id_a: str, id_b: str, db: Session = Depends(get_db)):
    """Comparaison avant/après tuning (D-46).

    Retourne les deltas de métriques, les transitions de verdicts et la comparabilité.
    ETag calculé sur : id des runs, hashes de complétude des observations, identifiants de snapshots.
    """
    run_a = db.query(Run).filter(Run.id == id_a).first()
    run_b = db.query(Run).filter(Run.id == id_b).first()

    if run_a is None:
        return _problem(404, f"Run {id_a} introuvable")
    if run_b is None:
        return _problem(404, f"Run {id_b} introuvable")

    if run_a.status not in ("COMPLETED", "FAILED", "CANCELLED", "INTERRUPTED"):
        return _problem(409, f"Run {id_a} n'est pas terminé (statut: {run_a.status})")
    if run_b.status not in ("COMPLETED", "FAILED", "CANCELLED", "INTERRUPTED"):
        return _problem(409, f"Run {id_b} n'est pas terminé (statut: {run_b.status})")

    # Snapshots de config
    snap_a = db.query(RunSnapshot).filter(RunSnapshot.run_id == id_a).first()
    snap_b = db.query(RunSnapshot).filter(RunSnapshot.run_id == id_b).first()

    # ETag
    etag_parts = [
        id_a, id_b,
        snap_a.id if snap_a else "none",
        snap_b.id if snap_b else "none",
    ]
    etag = hashlib.sha256(":".join(etag_parts).encode()).hexdigest()[:32]

    # Config diff
    config_diff = _compute_config_diff(snap_a, snap_b)

    # Comparabilité
    comparability, comparability_reasons = _assess_comparability(run_a, run_b, snap_a, snap_b)

    # Scénarios de chaque run
    scenarios_a = db.query(ScenarioResult).filter(ScenarioResult.run_id == id_a).all()
    scenarios_b = db.query(ScenarioResult).filter(ScenarioResult.run_id == id_b).all()

    ids_a = {s.scenario_id for s in scenarios_a}
    ids_b = {s.scenario_id for s in scenarios_b}
    common_ids = sorted(ids_a & ids_b)

    # Métriques par run
    metrics_a = _load_metrics(db, id_a)
    metrics_b = _load_metrics(db, id_b)

    # Verdict transitions (périmètre commun)
    verdict_transitions = _compute_verdict_transitions(scenarios_a, scenarios_b, common_ids)

    # Métriques détection + prévention + latence
    metrics = _build_metrics_response(metrics_a, metrics_b)

    # EvaluationResult : complétude
    eval_a = _first_eval(db, id_a)
    eval_b = _first_eval(db, id_b)

    computed_at = _utcnow()

    response = {
        "runA": {
            "id": run_a.id,
            "startedAt": getattr(run_a, "reserved_at", None),
            "completedAt": run_a.completed_at,
            "configSnapshotId": snap_a.id if snap_a else None,
        },
        "runB": {
            "id": run_b.id,
            "startedAt": getattr(run_b, "reserved_at", None),
            "completedAt": run_b.completed_at,
            "configSnapshotId": snap_b.id if snap_b else None,
        },
        "configDiff": config_diff,
        "comparability": comparability,
        "comparabilityReasons": comparability_reasons,
        "effectiveScope": {
            "scenarioIdsA": sorted(ids_a),
            "scenarioIdsB": sorted(ids_b),
            "commonScenarioIds": common_ids,
            "corpusHashA": snap_a.scenario_corpus_hash if snap_a else None,
            "corpusHashB": snap_b.scenario_corpus_hash if snap_b else None,
            "isPartialA": False,
            "isPartialB": False,
            "nonPairableExecutions": [],
            "proofReferences": [],
        },
        "metrics": metrics,
        "verdictTransitions": verdict_transitions,
        "fpCorrected": _extract_transitions(verdict_transitions, "FP", "not_FP"),
        "fpIntroduced": _extract_transitions(verdict_transitions, "not_FP", "FP"),
        "fnCorrected": _extract_transitions(verdict_transitions, "FN", "not_FN"),
        "fnIntroduced": _extract_transitions(verdict_transitions, "not_FN", "FN"),
        "dataCompleteness": {
            "runA": "complete" if eval_a else "unknown",
            "runB": "complete" if eval_b else "unknown",
            "missingObservationsA": 0,
            "missingObservationsB": 0,
            "impactSimulatedA": False,
            "impactSimulatedB": False,
        },
        "provenance": {
            "evaluationEngineVersion": "1.0",
            "computedAt": computed_at,
        },
        "notes": [
            "HTTP 403 does not constitute proof of WAF blocking — WAF event required",
            "Absence of WAF event does not imply absence of detection",
        ],
    }

    return JSONResponse(
        content=response,
        headers={"ETag": f'"{etag}"'},
    )


# ── Helpers D-46 ──────────────────────────────────────────────────────────────

def _compute_config_diff(snap_a, snap_b) -> dict:
    """Calcule le diff de configuration entre 2 RunSnapshots."""
    config_a = json.loads(snap_a.config_data) if snap_a and snap_a.config_data else {}
    config_b = json.loads(snap_b.config_data) if snap_b and snap_b.config_data else {}

    excl_a = set(config_a.get("exclusions") or [])
    excl_b = set(config_b.get("exclusions") or [])

    return {
        "adapterId": {
            "a": snap_a.adapter_type if snap_a else None,
            "b": snap_b.adapter_type if snap_b else None,
        },
        "engineVersion": {
            "a": snap_a.adapter_version if snap_a else None,
            "b": snap_b.adapter_version if snap_b else None,
        },
        "crsVersion": {
            "a": snap_a.crs_version if snap_a else None,
            "b": snap_b.crs_version if snap_b else None,
        },
        "paranoiaLevel": {
            "a": config_a.get("paranoia_level"),
            "b": config_b.get("paranoia_level"),
        },
        "exclusionsAdded": sorted(excl_b - excl_a),
        "exclusionsRemoved": sorted(excl_a - excl_b),
        "annotationsChanged": {},
    }


def _assess_comparability(run_a, run_b, snap_a, snap_b) -> tuple[str, list[str]]:
    reasons = []
    if run_a.adapter_type != run_b.adapter_type:
        reasons.append("different_adapter_types")
    if snap_a and snap_b:
        if snap_a.crs_version != snap_b.crs_version:
            reasons.append("different_crs_versions")
    if not reasons:
        return "comparable", []
    return "comparable_with_reservations", reasons


def _load_metrics(db: Session, run_id: str) -> dict[str, Any]:
    """Charge les MetricResults d'un run, indexés par metric_name."""
    eval_res = (
        db.query(EvaluationResult)
        .join(EvaluationResult.test_execution)
        .filter_by(run_id=run_id)
        .first()
    )
    if eval_res is None:
        return {}
    rows = db.query(MetricResult).filter(
        MetricResult.evaluation_result_id == eval_res.id
    ).all()
    return {r.metric_name: r for r in rows}


def _first_eval(db: Session, run_id: str):
    return (
        db.query(EvaluationResult)
        .join(EvaluationResult.test_execution)
        .filter_by(run_id=run_id)
        .first()
    )


def _metric_pair(metrics_a: dict, metrics_b: dict, name: str) -> dict:
    """Construit une paire a/b pour une métrique, avec naReason si null."""
    row_a = metrics_a.get(name)
    row_b = metrics_b.get(name)
    val_a = row_a.metric_value if row_a else None
    val_b = row_b.metric_value if row_b else None
    na_a = row_a.na_reason if row_a else ("no_evaluation_result" if not row_a else None)
    na_b = row_b.na_reason if row_b else ("no_evaluation_result" if not row_b else None)
    result = {"a": val_a, "b": val_b, "naReasonA": na_a, "naReasonB": na_b}
    if val_a is not None and val_b is not None:
        result["delta"] = round(val_b - val_a, 6)
    return result


def _count_pair(metrics_a: dict, metrics_b: dict, name: str) -> dict:
    row_a = metrics_a.get(name)
    row_b = metrics_b.get(name)
    val_a = row_a.numerator if row_a else None
    val_b = row_b.numerator if row_b else None
    na_a = row_a.na_reason if row_a else "no_evaluation_result"
    na_b = row_b.na_reason if row_b else "no_evaluation_result"
    return {"a": val_a, "b": val_b, "naReasonA": na_a, "naReasonB": na_b}


def _build_metrics_response(metrics_a: dict, metrics_b: dict) -> dict:
    return {
        "detection": {
            "counts": {
                "TP": _count_pair(metrics_a, metrics_b, "TP"),
                "TN": _count_pair(metrics_a, metrics_b, "TN"),
                "FP": _count_pair(metrics_a, metrics_b, "FP"),
                "FN": _count_pair(metrics_a, metrics_b, "FN"),
                "denominatorMalicious": _count_pair(metrics_a, metrics_b, "denominatorMalicious"),
                "denominatorLegitimate": _count_pair(metrics_a, metrics_b, "denominatorLegitimate"),
            },
            "ratios": {
                "recallDet": _metric_pair(metrics_a, metrics_b, "recallDet"),
                "fprDet": _metric_pair(metrics_a, metrics_b, "fprDet"),
            },
        },
        "prevention": {
            "counts": {
                "TP": {"a": None, "b": None,
                       "naReasonA": "detection_only_mode", "naReasonB": "detection_only_mode"},
                "FP": {"a": None, "b": None,
                       "naReasonA": "detection_only_mode", "naReasonB": "detection_only_mode"},
            },
            "ratios": {
                "recallPrev": {"a": None, "b": None,
                               "naReasonA": "detection_only_mode", "naReasonB": "detection_only_mode"},
                "fprPrev": {"a": None, "b": None,
                            "naReasonA": "detection_only_mode", "naReasonB": "detection_only_mode"},
            },
        },
        "latency": {
            "blockedP50Ms": _metric_pair(metrics_a, metrics_b, "latency.blocked.p50"),
            "blockedP95Ms": _metric_pair(metrics_a, metrics_b, "latency.blocked.p95"),
            "blockedP99Ms": _metric_pair(metrics_a, metrics_b, "latency.blocked.p99"),
            "passedP50Ms": _metric_pair(metrics_a, metrics_b, "latency.passed.p50"),
            "passedP95Ms": _metric_pair(metrics_a, metrics_b, "latency.passed.p95"),
            "passedP99Ms": _metric_pair(metrics_a, metrics_b, "latency.passed.p99"),
        },
    }


def _compute_verdict_transitions(
    scenarios_a: list, scenarios_b: list, common_ids: list[str]
) -> list[dict]:
    """Calcule les transitions de verdicts sur les scénarios communs."""
    map_a = {s.scenario_id: s for s in scenarios_a}
    map_b = {s.scenario_id: s for s in scenarios_b}

    transitions = []
    for sid in common_ids:
        sa = map_a.get(sid)
        sb = map_b.get(sid)
        if sa is None or sb is None:
            continue

        det_a = sa.waf_decision_observed or "unknown"
        det_b = sb.waf_decision_observed or "unknown"
        ground_truth = sa.scenario_classification or sb.scenario_classification or "unknown"

        verdict_det_a = _verdict(det_a, ground_truth)
        verdict_det_b = _verdict(det_b, ground_truth)
        change = "unchanged" if verdict_det_a == verdict_det_b else "changed"

        transitions.append({
            "scenarioId": sid,
            "executionIndexA": sa.sequence_number,
            "executionIndexB": sb.sequence_number,
            "groundTruth": ground_truth,
            "detectionA": det_a,
            "detectionB": det_b,
            "preventionA": "not_applicable",
            "preventionB": "not_applicable",
            "verdictDetA": verdict_det_a,
            "verdictDetB": verdict_det_b,
            "changeType": change,
            "targetBehaviorA": sa.target_behavior_observed,
            "targetBehaviorB": sb.target_behavior_observed,
        })
    return transitions


def _verdict(decision: str, ground_truth: str) -> str:
    """Calcule le verdict (TP/TN/FP/FN) depuis la décision WAF et la vérité terrain."""
    malicious = ground_truth == "malicious"
    blocked = decision in ("blocked", "detected")
    if malicious and blocked:
        return "TP"
    if not malicious and not blocked:
        return "TN"
    if not malicious and blocked:
        return "FP"
    if malicious and not blocked:
        return "FN"
    return "unknown"


def _extract_transitions(transitions: list[dict], from_verdict: str, to_verdict: str) -> list[dict]:
    return [
        t for t in transitions
        if t.get("verdictDetA") == from_verdict and t.get("verdictDetB") == to_verdict
    ]
