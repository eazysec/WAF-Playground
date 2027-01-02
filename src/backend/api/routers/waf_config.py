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
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.config.settings import settings
from backend.infrastructure.db.session import get_db
from backend.infrastructure.db.models import (
    AuditLog,
    Run,
    RunSnapshot,
    ScenarioResult,
    WafTuningOperation,
)
from backend.services.run_evaluation import (
    _completeness,
    _conditions,
    _evaluate_persisted_run,
)
from core.services.metrics_engine import compare_conditions, compare_verdicts

router = APIRouter(tags=["waf-config"])

# ── Statuts de run bloquant une modification de config ────────────────────────
_BLOCKING_RUN_STATUSES = {"PENDING", "ADAPTER_READY", "RUNNING", "COMPLETING"}

# ── Statuts constituant un rétablissement effectif de la config WAF ───────────
_RECOVERY_STATUSES = ("APPLIED", "COMPENSATED", "ROLLBACK_APPLIED")

# ── Paramètres autorisés ──────────────────────────────────────────────────────
_ALLOWED_PARAMS: set[str] = {
    "paranoia_level", "exclusions", "rule_engine", "inbound_anomaly_threshold",
    "custom_fragment", "audit_engine",  # F85
}
_PARANOIA_RANGE = range(1, 5)  # 1-4 inclus
_VALID_RULE_ENGINES = {"blocking", "inspection"}
_THRESHOLD_RANGE = range(1, 101)  # 1-100 inclus
_VALID_AUDIT_ENGINES = {"Off", "RelevantOnly", "On"}  # F85 Phase C
_FRAGMENT_MAX_LEN = 10_000  # F85 Phase B
# Patterns interdits dans custom_fragment (reflet exact des interdictions watcher)
import re as _re
_FRAGMENT_FORBIDDEN_PATTERNS = [
    r"SecAuditLog",
    r"exec:",
    r"@inspectFile",
    r"x-waf-",
    r"x-request-id",
    r"\bInclude\b",
    r"\bIncludeOptional\b",
]
_FRAGMENT_FORBIDDEN_RE = _re.compile("|".join(_FRAGMENT_FORBIDDEN_PATTERNS))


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
    # F85 Phase B — custom_fragment
    cf = params.get("custom_fragment")
    if cf is not None:
        if not isinstance(cf, str):
            raise ValueError("custom_fragment: must be a string")
        if len(cf) > _FRAGMENT_MAX_LEN:
            raise ValueError(
                f"custom_fragment: too_long ({len(cf)} chars, max {_FRAGMENT_MAX_LEN})"
            )
        if cf and _FRAGMENT_FORBIDDEN_RE.search(cf):
            raise ValueError(
                "custom_fragment: forbidden pattern detected "
                "(SecAuditLog, exec:, @inspectFile, x-waf-*, x-request-id, Include)"
            )
    # F85 Phase C — audit_engine
    ae = params.get("audit_engine")
    if ae is not None:
        if not isinstance(ae, str) or ae not in _VALID_AUDIT_ENGINES:
            raise ValueError(
                f"audit_engine: {ae!r} is invalid; allowed values are 'Off', 'RelevantOnly', 'On'"
            )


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


def read_current_waf_config_data() -> str:
    """Lit la config WAF effective pour le snapshot d'un run.

    Retourne le JSON de adapter.config_read() (overlay config-request.json inclus).
    Fallback : '{}' si l'adaptateur n'est pas disponible ou ne supporte pas config_read.
    Utilisé par les routers qui appellent transition_to_adapter_ready().
    """
    try:
        adapter = _make_adapter()
        return json.dumps(adapter.config_read())
    except Exception:
        return "{}"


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


def _get_waf_uncertain(db: Session, ack_volume_path: "Path | None") -> "WafTuningOperation | None":
    """Retourne le COMPENSATION_FAILED actif si la config WAF est actuellement incertaine.

    L'incertitude est présente si et seulement si le COMPENSATION_FAILED le plus récent
    sur le moteur actif n'est pas suivi d'un rétablissement effectif (APPLIED, COMPENSATED
    ou ROLLBACK_APPLIED) sur ce même moteur.

    Absence de COMPENSATION_FAILED → HEALTHY (pas d'incertitude).
    COMPENSATION_FAILED présent sans rétablissement → UNCERTAIN (absence d'information ≠ HEALTHY).
    FAILED_APPLICATION et REFUSED ne constituent pas un rétablissement.

    Apply et Rollback ne sont pas bloqués : ils constituent les opérations de récupération.
    Les expériences (campagnes, shots, fuzzer) sont bloquées pour préserver la validité expérimentale.
    """
    active_adapter = os.environ.get("WAF_ADAPTER", "no-waf")
    comp_failed = (
        db.query(WafTuningOperation)
        .filter(
            WafTuningOperation.status == "COMPENSATION_FAILED",
            WafTuningOperation.adapter_type == active_adapter,
        )
        .order_by(WafTuningOperation.updated_at.desc())
        .first()
    )
    if comp_failed is None:
        return None
    recovery = (
        db.query(WafTuningOperation)
        .filter(
            WafTuningOperation.status.in_(list(_RECOVERY_STATUSES)),
            WafTuningOperation.adapter_type == active_adapter,
            WafTuningOperation.updated_at > comp_failed.updated_at,
        )
        .first()
    )
    return None if recovery else comp_failed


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


# ── F85 — helper et endpoint GET /api/waf/config/effective ───────────────────

def _compute_effective_response(
    config_volume_path: Path | None,
    ack_volume_path: Path | None,
    adapter_type: str,
) -> dict:
    """Construit la réponse pour GET /api/waf/config/effective.

    Retourne :
      config   — config_read() overlay depuis config-request.json
      ack      — applied_at + in_sync (config_hash == ack.config_hash)
    """
    from waf_sdk.adapters import make_adapter
    base_url = os.environ.get("WAF_URL", "http://waf:443")
    ca_bundle = os.environ.get("WAF_CA_BUNDLE", "")
    adapter = make_adapter(
        adapter_type,
        base_url=base_url,
        ca_bundle=ca_bundle,
        config_volume_path=config_volume_path,
        ack_volume_path=ack_volume_path,
    )
    try:
        config_data = adapter.config_read()
    except Exception:
        config_data = {}

    ack_info: dict = {}
    if ack_volume_path is not None:
        ack_path = Path(ack_volume_path) / "config-ack.json"
        if ack_path.exists():
            try:
                ack_info = json.loads(ack_path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                pass

    config_hash: str | None = None
    if config_volume_path is not None:
        req_path = Path(config_volume_path) / "config-request.json"
        if req_path.exists():
            try:
                config_hash = hashlib.sha256(req_path.read_bytes()).hexdigest()
            except OSError:
                pass

    ack_hash = ack_info.get("config_hash")
    in_sync = bool(config_hash and ack_hash and config_hash == ack_hash)

    return {
        "config": config_data,
        "ack": {
            "applied_at": ack_info.get("applied_at"),
            "in_sync": in_sync,
        },
    }


@router.get("/waf/config/effective")
async def get_waf_config_effective():
    """Lit la config sur disque (config-request.json) et l'état du dernier ack.

    Distingue :
    - config sur disque (ce que le backend a écrit)
    - config effectivement chargée (dernier nginx -s reload confirmé par le watcher)
    via le champ ack.in_sync et ack.applied_at.
    """
    vol = settings.waf_config_volume_path
    ack_vol = _get_waf_ack_volume_path()
    adapter_type = os.environ.get("WAF_ADAPTER", "no-waf")
    return _compute_effective_response(
        config_volume_path=vol,
        ack_volume_path=ack_vol,
        adapter_type=adapter_type,
    )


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
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return _problem(409, "A tuning operation is already in progress (concurrent INTENT)")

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

    # Vérifier qu'aucune saga INTENT n'est en cours (F-RLB-CONC)
    pending = _get_pending_intent(db)
    if pending:
        return _problem(409, f"Cannot rollback: tuning operation {pending.id} in progress (INTENT)")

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

    # Extraire les params à restaurer — toutes les dimensions connues présentes dans le snapshot.
    # Pour les champs à fichier override (custom_fragment, audit_engine) absents du snapshot "before" :
    # passer explicitement la valeur vide/neutre afin que le watcher supprime le fichier override.
    # Sans cela, le watcher laisse l'override en place (comportement idempotent quand absent).
    rollback_params: dict[str, Any] = {k: before[k] for k in _ALLOWED_PARAMS if k in before}
    _CLEARABLE = {"custom_fragment": "", "audit_engine": ""}
    for field, empty_val in _CLEARABLE.items():
        if field not in rollback_params:
            rollback_params[field] = empty_val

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
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return _problem(409, "Cannot rollback: a tuning operation is already in progress (concurrent INTENT)")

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

    Métriques calculées depuis les observations réelles (run_evaluation) au lieu des
    tables MetricResult/EvaluationResult qui ne sont jamais alimentées.
    ETag calculé sur : id des runs + identifiants de snapshots.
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

    snap_a = db.query(RunSnapshot).filter(RunSnapshot.run_id == id_a).first()
    snap_b = db.query(RunSnapshot).filter(RunSnapshot.run_id == id_b).first()

    # ETag
    etag_parts = [id_a, id_b, snap_a.id if snap_a else "none", snap_b.id if snap_b else "none"]
    etag = hashlib.sha256(":".join(etag_parts).encode()).hexdigest()[:32]

    config_diff = _compute_config_diff(snap_a, snap_b)

    # Evaluate each run from persisted observations
    eval_a = _evaluate_persisted_run(db, id_a, execution_path=run_a.execution_path)
    eval_b = _evaluate_persisted_run(db, id_b, execution_path=run_b.execution_path)

    # Comparability via shared conditions
    cond_comparison = compare_conditions(
        _conditions(run_a), _conditions(run_b),
        study_variables=_study_vars(run_a, run_b),
    )
    comparability = cond_comparison["comparability"]
    comparability_reasons = cond_comparison["comparability_factors"]
    study_variable_differences = cond_comparison["study_variable_differences"]

    # Verdict comparison
    verdict_result = compare_verdicts(eval_a["verdicts"], eval_b["verdicts"])

    # Effective scope from ScenarioResults
    scenarios_a = db.query(ScenarioResult).filter(ScenarioResult.run_id == id_a).all()
    scenarios_b = db.query(ScenarioResult).filter(ScenarioResult.run_id == id_b).all()
    ids_a = {s.scenario_id for s in scenarios_a}
    ids_b = {s.scenario_id for s in scenarios_b}

    # Data completeness
    comp_a = _completeness(db, id_a)
    comp_b = _completeness(db, id_b)

    # Runner-inferred summary (raw runner decisions, not from WAF native events)
    runner_inferred = _runner_inferred(scenarios_a, scenarios_b)

    computed_at = _utcnow()

    # Noms de campagne pour le breadcrumb du mode comparaison libre
    from backend.infrastructure.db.models import Campaign as _Campaign
    campaign_a = db.get(_Campaign, run_a.campaign_id)
    campaign_b = db.get(_Campaign, run_b.campaign_id)

    response = {
        "runA": {
            "id": run_a.id,
            "startedAt": getattr(run_a, "reserved_at", None),
            "completedAt": run_a.completed_at,
            "configSnapshotId": snap_a.id if snap_a else None,
            "executionPath": run_a.execution_path,
            "campaignId": run_a.campaign_id,
            "campaignName": campaign_a.name if campaign_a else None,
        },
        "runB": {
            "id": run_b.id,
            "startedAt": getattr(run_b, "reserved_at", None),
            "completedAt": run_b.completed_at,
            "configSnapshotId": snap_b.id if snap_b else None,
            "executionPath": run_b.execution_path,
            "campaignId": run_b.campaign_id,
            "campaignName": campaign_b.name if campaign_b else None,
        },
        "configDiff": config_diff,
        "comparability": comparability,
        "comparabilityReasons": comparability_reasons,
        "studyVariableDifferences": study_variable_differences,
        "effectiveScope": {
            "scenarioIdsA": sorted(ids_a),
            "scenarioIdsB": sorted(ids_b),
            "commonScenarioIds": sorted(ids_a & ids_b),
            "corpusHashA": snap_a.scenario_corpus_hash if snap_a else None,
            "corpusHashB": snap_b.scenario_corpus_hash if snap_b else None,
            "isPartialA": False,
            "isPartialB": False,
            "nonPairableExecutions": verdict_result["unmatched_a"] + verdict_result["unmatched_b"],
            "proofReferences": [],
        },
        "metrics": _build_metrics_from_evaluation(eval_a, eval_b),
        "verdictTransitions": verdict_result["transitions"],
        "fpCorrected": verdict_result["fp_corrected"],
        "fpIntroduced": verdict_result["fp_introduced"],
        "fnCorrected": verdict_result["fn_corrected"],
        "fnIntroduced": verdict_result["fn_introduced"],
        "dataCompleteness": {
            "runA": comp_a["data_completeness"],
            "runB": comp_b["data_completeness"],
            "missingObservationsA": comp_a["dropped_count"],
            "missingObservationsB": comp_b["dropped_count"],
            "impactSimulatedA": False,
            "impactSimulatedB": False,
        },
        "runnerInferred": runner_inferred,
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
        "paranoia_level": {
            "a": config_a.get("paranoia_level"),
            "b": config_b.get("paranoia_level"),
        },
        "exclusionsAdded": sorted(excl_b - excl_a),
        "exclusionsRemoved": sorted(excl_a - excl_b),
        "annotationsChanged": {},
    }


def _study_vars(run_a, run_b) -> tuple[str, ...]:
    """Retourne les variables volontairement différentes entre les 2 runs."""
    # Multi-WAF comparison: adapter types differ but corpus is the same → adapter_type is a study var.
    # Note: adapter_type is not a compare_conditions key; returned for future extensibility.
    snap_a = run_a.run_snapshot
    snap_b = run_b.run_snapshot
    same_corpus = (
        snap_a is not None and snap_b is not None
        and snap_a.scenario_corpus_hash == snap_b.scenario_corpus_hash
    )
    if run_a.adapter_type != run_b.adapter_type and same_corpus:
        return ("adapter_type",)
    return ()


def _ratio_pair(eval_a: dict, eval_b: dict, domain: str, metric: str) -> dict:
    ma = eval_a.get("metrics", {}).get(domain, {}).get(metric, {})
    mb = eval_b.get("metrics", {}).get(domain, {}).get(metric, {})
    va = ma.get("value")
    vb = mb.get("value")
    result: dict = {
        "a": va, "b": vb,
        "naReasonA": ma.get("na_reason"),
        "naReasonB": mb.get("na_reason"),
    }
    if va is not None and vb is not None:
        result["delta"] = round(vb - va, 6)
    return result


def _count_pair_from_eval(eval_a: dict, eval_b: dict, domain: str, metric: str) -> dict:
    """Extract numerator (count) pair from a matrix ratio."""
    ma = eval_a.get("metrics", {}).get(domain, {}).get(metric, {})
    mb = eval_b.get("metrics", {}).get(domain, {}).get(metric, {})
    return {
        "a": ma.get("numerator"),
        "b": mb.get("numerator"),
        "naReasonA": ma.get("na_reason") or (None if ma.get("numerator") is not None else "no_data"),
        "naReasonB": mb.get("na_reason") or (None if mb.get("numerator") is not None else "no_data"),
    }


def _build_metrics_from_evaluation(eval_a: dict, eval_b: dict) -> dict:
    """Build D-46 metrics structure from evaluate_run() outputs."""
    return {
        "detection": {
            "counts": {
                "TP": _count_pair_from_eval(eval_a, eval_b, "detection", "recall"),
                "FN": _count_pair_from_eval(eval_a, eval_b, "detection", "fnr"),
                "FP": _count_pair_from_eval(eval_a, eval_b, "detection", "fpr"),
                "TN": _count_pair_from_eval(eval_a, eval_b, "detection", "accuracy"),
            },
            "ratios": {
                "recallDet": _ratio_pair(eval_a, eval_b, "detection", "recall"),
                "fprDet": _ratio_pair(eval_a, eval_b, "detection", "fpr"),
            },
        },
        "prevention": {
            "counts": {
                "TP": _count_pair_from_eval(eval_a, eval_b, "prevention", "recall"),
                "FP": _count_pair_from_eval(eval_a, eval_b, "prevention", "fpr"),
            },
            "ratios": {
                "recallPrev": _ratio_pair(eval_a, eval_b, "prevention", "recall"),
                "fprPrev": _ratio_pair(eval_a, eval_b, "prevention", "fpr"),
            },
        },
        "latency": {
            "blockedP50Ms": _ratio_pair(eval_a, eval_b, "performance", "latency_p50_ms_blocked"),
            "blockedP95Ms": _ratio_pair(eval_a, eval_b, "performance", "latency_p95_ms_blocked"),
            "blockedP99Ms": _ratio_pair(eval_a, eval_b, "performance", "latency_p99_ms_blocked"),
            "passedP50Ms": _ratio_pair(eval_a, eval_b, "performance", "latency_p50_ms_passed"),
            "passedP95Ms": _ratio_pair(eval_a, eval_b, "performance", "latency_p95_ms_passed"),
            "passedP99Ms": _ratio_pair(eval_a, eval_b, "performance", "latency_p99_ms_passed"),
        },
    }


def _runner_inferred(scenarios_a: list, scenarios_b: list) -> dict:
    """Summarise raw runner decisions (waf_decision_observed) for both runs."""
    def _summarise(scenarios: list) -> dict:
        from collections import Counter
        by_decision: Counter = Counter()
        by_classification: dict = {}
        for s in scenarios:
            d = s.waf_decision_observed
            if d is None:
                continue
            by_decision[d] += 1
            cls = s.scenario_classification or "unknown"
            by_classification.setdefault(cls, {})
            by_classification[cls][d] = by_classification[cls].get(d, 0) + 1
        return {
            "total": sum(by_decision.values()),
            "by_decision": dict(by_decision),
            "by_classification": by_classification,
            "provenance": "runner_inferred",
            "note": (
                "Raw runner decisions (waf_decision_observed). "
                "Not from WAF native events — treat as indicative only."
            ),
        }
    return {"runA": _summarise(scenarios_a), "runB": _summarise(scenarios_b)}
