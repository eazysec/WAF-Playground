"""Router LOT-07/LOT-09 : Learning workshops catalogue (A-07-2).

GET /api/learning/workshops
  — Sert les métadonnées des ateliers depuis learning/workshops/*.md (lecture seule).
  — Protection path traversal : le paramètre 'path' est rejeté (400).
  — Cache HTTP : ETag (MD5 du contenu) + Last-Modified (mtime max des fichiers).
  — Liste vide si le répertoire est absent ou vide : pas d'erreur fatale.

POST /api/learning/workshops/{id}/start
  — Démarre un atelier : vérifie les préconditions (statut READY, lot_minimum,
    Watchdog HEALTHY, 0 run actif, checkpoint factory/instructor disponible),
    restaure le checkpoint via LabResetService, retourne les consignes de démarrage.
  — D-36 : préconditions vérifiées à l'exécution (SCENARIO_CORPUS_HASH, WAF_IMAGE_DIGEST).
  — D-38 : divergence hash corpus → blocage avec message explicite.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from backend.config.settings import settings
from backend.infrastructure.db.session import get_db
from backend.infrastructure.repositories.checkpoint_repository import CheckpointRepository
from backend.domain.lab_reset_service import LabResetService, LabResetError

router = APIRouter(tags=["learning"])

# ── Constantes ─────────────────────────────────────────────────────────────────

_NIVEAU_LABELS: dict[int, str] = {
    1: "débutant",
    2: "initié",
    3: "intermédiaire",
    4: "avancé",
    5: "expert",
}

_STATUS_NORM: dict[str, str] = {
    "PLANNED": "PLANNED",
    "DRAFT": "DRAFT",
    "READY": "READY",
    "QUALIFIED": "READY",        # équivalent fonctionnel côté frontend
    "TO_REVALIDATE": "DRAFT",    # nécessite revalidation — traité comme brouillon
}


# ── Helpers ────────────────────────────────────────────────────────────────────

def _workshops_root() -> Path:
    """Résout le répertoire des ateliers depuis la config ou depuis __file__.

    En production (conteneur), WAF_LEARNING_ROOT doit être positionné
    (ex. /data/learning via bind mount). Le fallback __file__ sert uniquement
    au développement local (src/backend/api/routers/learning.py → 5 niveaux → racine).
    """
    if settings.learning_root is not None:
        return settings.learning_root / "workshops"
    # Fallback dev local : learning.py est dans src/backend/api/routers/
    # 5 niveaux de .parent → racine du dépôt
    return Path(__file__).parent.parent.parent.parent.parent / "learning" / "workshops"


def _parse_frontmatter(text: str) -> tuple[dict[str, str], int]:
    """Extrait le frontmatter entre les premiers --- markers.

    Retourne (mapping clé→valeur, indice de fin du bloc frontmatter).
    Les listes YAML (modalites: [...]) sont ignorées : non requises par le frontend.
    """
    m = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n", text, re.DOTALL)
    if not m:
        return {}, 0
    fm: dict[str, str] = {}
    for line in m.group(1).splitlines():
        if ":" not in line or line.startswith(" "):
            continue
        key, _, val = line.partition(":")
        val = val.strip()
        # Ignorer les listes YAML
        if val.startswith("["):
            continue
        fm[key.strip()] = val
    return fm, m.end()


def _build_workshop(md_path: Path) -> dict | None:
    """Construit le dictionnaire workshop depuis un fichier markdown.

    Retourne None si le fichier est illisible ou ne contient pas de frontmatter valide.
    """
    try:
        text = md_path.read_text(encoding="utf-8")
    except OSError:
        return None

    fm, body_start = _parse_frontmatter(text)
    if not fm:
        return None

    workshop_id = fm.get("id", md_path.stem)

    # Title : premier H1 dans le corps, sans le préfixe "W-XX — "
    title_m = re.search(r"^#\s+(.+)$", text[body_start:], re.MULTILINE)
    raw_title = title_m.group(1).strip() if title_m else workshop_id
    title = re.sub(r"^W-\d+\s*[—–\-]+\s*", "", raw_title).strip() or raw_title

    # min_lot : LOT-XX → entier (99 si aucun chiffre trouvé → atelier inaccessible)
    lot_raw = fm.get("lot_minimum", "")
    lot_m = re.search(r"(\d+)", lot_raw) if lot_raw else None
    min_lot = int(lot_m.group(1)) if lot_m else 99

    # level : niveau X/5 → libellé
    niv_m = re.search(r"(\d+)", fm.get("niveau", "1"))
    niv = int(niv_m.group(1)) if niv_m else 1
    level = _NIVEAU_LABELS.get(niv, "débutant")

    # duration_min : premier entier de duree
    dur_m = re.search(r"(\d+)", fm.get("duree", "0"))
    duration_min = int(dur_m.group(1)) if dur_m else 0

    raw_status = fm.get("status", "PLANNED")
    status = _STATUS_NORM.get(raw_status, "PLANNED")

    return {
        "id": workshop_id,
        "title": title,
        "status": status,
        "min_lot": min_lot,
        "level": level,
        "duration_min": duration_min,
        "prerequisites": [],
        "required_capabilities": [],
    }


# ── Endpoint ───────────────────────────────────────────────────────────────────

@router.get("/learning/workshops")
async def list_workshops(
    request: Request,
    response: Response,
    path: Optional[str] = Query(None),
) -> dict:
    """Liste les ateliers depuis learning/workshops/*.md.

    Le paramètre 'path' est rejeté (protection traversée de répertoire).
    """
    if path is not None:
        raise HTTPException(
            status_code=400,
            detail="Le paramètre 'path' n'est pas accepté par cet endpoint",
        )

    root = _workshops_root()
    items: list[dict] = []
    latest_mtime: float = 0.0

    if root.is_dir():
        for md_file in sorted(root.glob("*.md")):
            w = _build_workshop(md_file)
            if w is not None:
                items.append(w)
                try:
                    mtime = md_file.stat().st_mtime
                    if mtime > latest_mtime:
                        latest_mtime = mtime
                except OSError:
                    pass

    body = {"items": items}
    body_bytes = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode()

    # ETag : MD5 du contenu JSON
    etag = f'"{hashlib.md5(body_bytes).hexdigest()}"'

    # Last-Modified : mtime du fichier le plus récent
    if latest_mtime:
        last_modified = datetime.fromtimestamp(latest_mtime, tz=timezone.utc).strftime(
            "%a, %d %b %Y %H:%M:%S GMT"
        )
        response.headers["Last-Modified"] = last_modified

    response.headers["ETag"] = etag

    if_none_match = request.headers.get("if-none-match", "")
    if if_none_match == etag:
        return Response(status_code=304)  # type: ignore[return-value]

    return body


# ── Helpers POST start ─────────────────────────────────────────────────────────

def _find_workshop(workshop_id: str) -> tuple[dict, Path] | None:
    """Recherche un atelier par id dans learning/workshops/*.md.

    Retourne (workshop_dict, Path) ou None si introuvable.
    Protection path traversal implicite : seul glob("*.md") est parcouru,
    l'id n'est jamais utilisé directement comme chemin.
    """
    root = _workshops_root()
    if not root.is_dir():
        return None
    for md_file in sorted(root.glob("*.md")):
        w = _build_workshop(md_file)
        if w is not None and w["id"] == workshop_id:
            return w, md_file
    return None


def _extract_body(md_path: Path) -> str:
    """Retourne le corps du fichier markdown après le frontmatter."""
    try:
        text = md_path.read_text(encoding="utf-8")
    except OSError:
        return ""
    m = re.match(r"^---\r?\n.*?\r?\n---\r?\n", text, re.DOTALL)
    if m:
        return text[m.end():]
    return text


def _problem_start(status: int, detail: str) -> JSONResponse:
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


# ── POST /learning/workshops/{id}/start ───────────────────────────────────────

_svc = LabResetService()


@router.post("/learning/workshops/{workshop_id}/start")
async def start_workshop(
    workshop_id: str,
    db: Session = Depends(get_db),
) -> dict:
    """Démarre un atelier : vérifie les préconditions et restaure le checkpoint.

    Préconditions (D-36, D-38) :
    1. Atelier trouvé et status READY.
    2. lot_minimum satisfait (WAF_CURRENT_LOT).
    3. Watchdog HEALTHY (WATCHDOG_STATUS env var).
    4. 0 run actif (status RUNNING ou ADAPTER_READY).
    5. Checkpoint factory ou instructor disponible.
    6. Cohérence SCENARIO_CORPUS_HASH et WAF_IMAGE_DIGEST (D-36/D-38, via LabResetService).
    """
    # 1. Trouver l'atelier
    result = _find_workshop(workshop_id)
    if result is None:
        return _problem_start(404, f"Atelier '{workshop_id}' introuvable")
    workshop, workshop_path = result

    # 2. Status READY
    if workshop["status"] != "READY":
        return _problem_start(422, (
            f"Atelier '{workshop_id}' non disponible : status={workshop['status']}. "
            "Seuls les ateliers READY peuvent être démarrés."
        ))

    # 3. lot_minimum satisfait
    min_lot = workshop["min_lot"]
    current_lot = settings.current_lot
    if current_lot < min_lot:
        return _problem_start(422, (
            f"Atelier '{workshop_id}' requiert LOT-{min_lot:02d} "
            f"(lot actuel : LOT-{current_lot:02d}). "
            "Vérifiez que WAF_CURRENT_LOT est configuré correctement."
        ))

    # 4. Watchdog HEALTHY — vérification précoce pour retourner 503 explicite
    watchdog_status = os.environ.get("WATCHDOG_STATUS", "HEALTHY")
    if watchdog_status != "HEALTHY":
        return _problem_start(503, (
            f"Démarrage de l'atelier bloqué : Watchdog non HEALTHY (état={watchdog_status}). "
            "Résoudre l'état du Watchdog avant de démarrer un atelier."
        ))

    # 5. 0 run actif
    repo = CheckpointRepository(db)
    if repo.has_running_runs():
        return _problem_start(409, (
            "Démarrage de l'atelier bloqué : un run est en cours (RUNNING ou ADAPTER_READY). "
            "Attendre la fin du run avant de démarrer un atelier."
        ))

    # 6. Checkpoint factory ou instructor
    instructor_cps = repo.list(role="instructor")
    factory_cps = repo.list(role="factory")
    # Préférence : instructor (préparé par le formateur), sinon factory (état initial)
    all_cps = instructor_cps + factory_cps
    if not all_cps:
        return _problem_start(422, (
            f"Atelier '{workshop_id}' : aucun checkpoint factory ou instructor disponible. "
            "Créer un checkpoint de référence avant de démarrer un atelier."
        ))
    checkpoint = all_cps[0]

    # 7. Restauration (D-36/D-38 vérifiés à l'exécution par LabResetService._pre_validate)
    try:
        restore_result = _svc.restore_checkpoint(checkpoint.id, db)
        db.commit()
    except LabResetError as e:
        msg = str(e)
        # D-38 : divergence hash corpus → message explicite
        if "scenario_corpus_hash" in msg or "corpus" in msg.lower():
            return _problem_start(422, (
                f"Démarrage bloqué (D-38) : {msg}. "
                "Le corpus de scénarios a changé depuis la création du checkpoint. "
                "Confirmer explicitement le recréation du checkpoint."
            ))
        return _problem_start(422, f"Restauration échouée : {msg}")

    # 8. Consignes de démarrage : corps du fichier markdown
    instructions_md = _extract_body(workshop_path)

    return {
        "ok": True,
        "workshop_id": workshop_id,
        "checkpoint_id": checkpoint.id,
        "restore": restore_result,
        "instructions_md": instructions_md,
    }
