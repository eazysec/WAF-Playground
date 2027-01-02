"""Router LOT-05 : LabCheckpoint + LabResetService."""
from __future__ import annotations

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from backend.infrastructure.db.session import get_db
from backend.infrastructure.repositories.storage_pressure import observability_pressure
from backend.infrastructure.repositories.checkpoint_repository import CheckpointRepository
from backend.domain.lab_reset_service import LabResetService, LabResetError
from backend.api.schemas.checkpoints import (
    CheckpointCreate,
    CheckpointResponse,
    ResetLabRequest,
    ResetWafRequest,
    EnvStatusResponse,
)
from backend.api.routers.waf_config import _get_waf_uncertain, _get_waf_ack_volume_path

router = APIRouter(tags=["checkpoints"])

_svc = LabResetService()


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


# ── Checkpoints ──────────────────────────────────────────────────────────────

@router.get("/checkpoints", response_model=list[CheckpointResponse])
async def list_checkpoints(
    role: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    repo = CheckpointRepository(db)
    items = repo.list(role=role)
    return [
        CheckpointResponse(
            id=cp.id,
            name=cp.name,
            description=cp.description,
            role=cp.role,
            protected=cp.protected,
            configuration_snapshot_id=cp.configuration_snapshot_id,
            target_mode=cp.target_mode,
            target_config_snapshot=cp.target_config_snapshot,
            target_image_digest=cp.target_image_digest,
            scenario_corpus_hash=cp.scenario_corpus_hash,
            waf_image_digest=cp.waf_image_digest,
            created_at=cp.created_at,
        )
        for cp in items
    ]


@router.get("/checkpoints/{checkpoint_id}", response_model=CheckpointResponse)
async def get_checkpoint(
    checkpoint_id: str,
    db: Session = Depends(get_db),
):
    repo = CheckpointRepository(db)
    cp = repo.get(checkpoint_id)
    if cp is None:
        return _problem(404, f"Checkpoint {checkpoint_id} introuvable")
    return CheckpointResponse(
        id=cp.id,
        name=cp.name,
        description=cp.description,
        role=cp.role,
        protected=cp.protected,
        configuration_snapshot_id=cp.configuration_snapshot_id,
        target_mode=cp.target_mode,
        target_config_snapshot=cp.target_config_snapshot,
        target_image_digest=cp.target_image_digest,
        scenario_corpus_hash=cp.scenario_corpus_hash,
        waf_image_digest=cp.waf_image_digest,
        created_at=cp.created_at,
    )


@router.post("/checkpoints", response_model=CheckpointResponse, status_code=201)
async def create_checkpoint(
    payload: CheckpointCreate,
    db: Session = Depends(get_db),
):
    repo = CheckpointRepository(db)
    if repo.has_running_runs():
        return _problem(409, "Création de checkpoint bloquée : un run est en cours (status RUNNING)")

    # Seul role=user est autorisé via l'API
    if payload.role not in ("user",):
        return _problem(403, "Seul le role 'user' est autorisé à la création via l'API")

    cp = repo.create(
        name=payload.name,
        description=payload.description,
        role=payload.role,
        target_mode=payload.target_mode,
        target_config_snapshot=payload.target_config_snapshot,
        target_image_digest=payload.target_image_digest,
        scenario_corpus_hash=payload.scenario_corpus_hash,
        waf_image_digest=payload.waf_image_digest,
        configuration_snapshot_id=payload.configuration_snapshot_id,
    )
    db.commit()
    return CheckpointResponse(
        id=cp.id,
        name=cp.name,
        description=cp.description,
        role=cp.role,
        protected=cp.protected,
        configuration_snapshot_id=cp.configuration_snapshot_id,
        target_mode=cp.target_mode,
        target_config_snapshot=cp.target_config_snapshot,
        target_image_digest=cp.target_image_digest,
        scenario_corpus_hash=cp.scenario_corpus_hash,
        waf_image_digest=cp.waf_image_digest,
        created_at=cp.created_at,
    )


@router.delete("/checkpoints/{checkpoint_id}", status_code=200)
async def delete_checkpoint(
    checkpoint_id: str,
    db: Session = Depends(get_db),
):
    repo = CheckpointRepository(db)
    cp = repo.get(checkpoint_id)
    if cp is None:
        return _problem(404, f"Checkpoint {checkpoint_id} introuvable")
    if cp.protected:
        return _problem(403, f"Checkpoint {checkpoint_id} protégé (role={cp.role}) : suppression interdite")
    repo.delete(checkpoint_id)
    db.commit()
    return {"ok": True, "deleted": checkpoint_id}


@router.post("/checkpoints/{checkpoint_id}/verify")
async def verify_checkpoint_integrity(
    checkpoint_id: str,
    db: Session = Depends(get_db),
):
    """Re-lance verify_integrity sans refaire les resets.

    Permet à l'opérateur de relancer la post-validation après que le check script
    a émis les signaux PV-7/11/12 via POST /api/env/external-pv, sans avoir à
    recommencer la restauration complète.
    Refuse si le checkpoint_id URL ne correspond pas au checkpoint de la restauration courante.
    """
    try:
        from backend.infrastructure.external_pv_store import (
            get_current_restoration_id,
            get_current_checkpoint_id,
        )
        _rid = get_current_restoration_id()
        _stored_cp = get_current_checkpoint_id()
        # Valider que le checkpoint demandé correspond à la restauration en cours
        if _stored_cp and _stored_cp != checkpoint_id:
            return _problem(409, (
                f"checkpoint_id '{checkpoint_id}' ne correspond pas à la restauration en cours "
                f"(checkpoint '{_stored_cp}')"
            ))
        result = _svc.verify_integrity(checkpoint_id, db, restoration_id=_rid)
        db.commit()
        return result
    except LabResetError as e:
        return _problem(422, str(e))


@router.post("/checkpoints/{checkpoint_id}/restore")
async def restore_checkpoint(
    checkpoint_id: str,
    db: Session = Depends(get_db),
):
    try:
        result = _svc.restore_checkpoint(checkpoint_id, db)
        db.commit()
        return result
    except LabResetError as e:
        msg = str(e)
        if "RUNNING" in msg:
            return _problem(409, msg)
        return _problem(422, msg)


# ── Resets ───────────────────────────────────────────────────────────────────

@router.post("/resets/target")
async def reset_target(db: Session = Depends(get_db)):
    result = _svc.reset_target(db)
    db.commit()
    return result


@router.post("/resets/waf")
async def reset_waf(
    payload: ResetWafRequest = ResetWafRequest(),
    db: Session = Depends(get_db),
):
    repo = CheckpointRepository(db)
    checkpoint_id = payload.checkpoint_id
    if checkpoint_id is None:
        # Cherche le checkpoint factory-default
        cp = repo.get_by_name("factory-default")
        if cp is None:
            return _problem(404, "Checkpoint factory-default introuvable")
        checkpoint_id = cp.id
    try:
        result = _svc.reset_waf(checkpoint_id, db)
        db.commit()
        return result
    except LabResetError as e:
        return _problem(422, str(e))


@router.post("/resets/lab")
async def reset_lab(
    payload: ResetLabRequest,
    db: Session = Depends(get_db),
):
    repo = CheckpointRepository(db)
    checkpoint_id = payload.checkpoint_id
    if checkpoint_id is None:
        cp = repo.get_by_name("factory-default")
        if cp is None:
            return _problem(404, "Checkpoint factory-default introuvable")
        checkpoint_id = cp.id
    try:
        result = _svc.reset_lab(checkpoint_id, payload.confirmation_token, db)
        db.commit()
        return result
    except LabResetError as e:
        msg = str(e)
        if "Token" in msg:
            return _problem(422, msg)
        return _problem(422, msg)


@router.get("/resets/current-restoration")
async def get_current_restoration():
    """Retourne le restoration_id et checkpoint_id de la restauration en cours.

    Le check script externe lit cet endpoint pour rattacher ses preuves à la bonne restauration.
    Retourne restoration_id="" et checkpoint_id="" si aucune restauration n'est en cours.
    """
    from backend.infrastructure.external_pv_store import (
        get_current_restoration_id,
        get_current_checkpoint_id,
        are_resets_done,
    )
    return {
        "restoration_id": get_current_restoration_id(),
        "checkpoint_id": get_current_checkpoint_id(),
        "resets_done": are_resets_done(),
    }


@router.get("/resets/status", response_model=EnvStatusResponse, response_model_exclude_none=True)
async def get_reset_status(db: Session = Depends(get_db)):
    repo = CheckpointRepository(db)
    uncertain = _get_waf_uncertain(db, _get_waf_ack_volume_path())
    env_status = "tuning_uncertain" if uncertain else "healthy"
    return EnvStatusResponse(
        status=env_status,
        active_runs=repo.get_active_run_count(),
        observability_pressure=observability_pressure(db),
    )


@router.post("/env/external-pv", status_code=200)
async def record_external_pv(request: Request, db: Session = Depends(get_db)):
    """Enregistre un résultat PV externe (PV-7, PV-11, PV-12) depuis le check script.

    Requiert le header X-External-Check-Token = EXTERNAL_CHECK_TOKEN env var.
    Corps : {"pv_id": "PV-11", "result": "PASS", "detail": "...", "restoration_id": "uuid" (optionnel)}
    Si restoration_id est fourni et ne correspond pas à la restauration en cours → 409.
    """
    import os, json
    from backend.infrastructure.external_pv_store import set_pv, get_current_restoration_id, are_resets_done
    expected_token = os.environ.get("EXTERNAL_CHECK_TOKEN", "")
    if not expected_token:
        return JSONResponse(status_code=503, content={"error": "EXTERNAL_CHECK_TOKEN non configuré"})
    received_token = request.headers.get("X-External-Check-Token", "")
    if not received_token or received_token != expected_token:
        return JSONResponse(status_code=401, content={"error": "Token externe invalide"})
    try:
        body = await request.json()
    except Exception:
        return JSONResponse(status_code=400, content={"error": "Corps JSON invalide"})
    pv_id = body.get("pv_id", "")
    result = body.get("result", "")
    detail = body.get("detail", "")
    submitted_rid = body.get("restoration_id", "")
    if pv_id not in ("PV-7", "PV-11", "PV-12") or result not in ("PASS", "FAIL"):
        return JSONResponse(status_code=422, content={
            "error": f"pv_id doit être PV-7/PV-11/PV-12 et result doit être PASS/FAIL"
        })
    # restoration_id obligatoire : une preuve sans rattachement est refusée
    if not submitted_rid:
        return JSONResponse(status_code=422, content={
            "error": "restoration_id obligatoire dans le corps de la requête"
        })
    current_rid = get_current_restoration_id()
    if not current_rid:
        return JSONResponse(status_code=409, content={
            "error": "aucune restauration active — preuve refusée",
        })
    if submitted_rid != current_rid:
        return JSONResponse(status_code=409, content={
            "error": "restoration_id ne correspond pas à la restauration en cours",
            "submitted": submitted_rid,
            "current": current_rid,
        })
    if not are_resets_done():
        return JSONResponse(status_code=409, content={
            "error": "resets non terminés — preuve refusée (soumettre après la phase de reset)",
        })
    set_pv(pv_id, result, detail)
    return {"ok": True, "pv_id": pv_id, "result": result}


# Mapping noms complets WAF → noms courts CLI
_WAF_ID_TO_CLI = {
    "modsecurity-nginx-crs": "modsecurity-crs",
    "coraza-nginx-crs": "coraza-crs",
}


@router.get("/waf/health")
async def waf_health(db: Session = Depends(get_db)):
    """Sonde de santé du WAF via proxy backend (D-37).

    GET {WAF_URL}/health → extrait l'identité auto-reportée par le WAF.
    Retourne 503 si le WAF ne répond pas ou n'indique pas son adaptateur.
    """
    import os, httpx
    waf_url = os.environ.get("WAF_URL", "https://waf:443")
    tls_ca = os.environ.get("TLS_CA", "")
    try:
        verify = tls_ca if tls_ca else True
        with httpx.Client(verify=verify, timeout=5.0, trust_env=False) as client:
            resp = client.get(f"{waf_url}/health")
            if resp.status_code == 200:
                try:
                    waf_body = resp.json()
                except Exception:
                    waf_body = {}
                waf_reported = waf_body.get("adapter", "")
                # Normaliser le nom complet vers le nom court CLI
                adapter_type = _WAF_ID_TO_CLI.get(waf_reported, waf_reported)
                if not adapter_type:
                    return JSONResponse(
                        status_code=503,
                        content={"ok": False, "waf_url": waf_url, "status": "unhealthy",
                                 "error": "WAF n'indique pas son identité dans /health"},
                    )
                return {"ok": True, "waf_url": waf_url, "status": "healthy",
                        "adapter_type": adapter_type, "waf_adapter": waf_reported}
            return JSONResponse(
                status_code=503,
                content={"ok": False, "waf_url": waf_url, "status": "unhealthy", "http": resp.status_code},
            )
    except Exception as exc:
        return JSONResponse(
            status_code=503,
            content={"ok": False, "waf_url": waf_url, "status": "unreachable", "error": str(exc)},
        )
