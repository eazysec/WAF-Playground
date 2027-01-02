"""Router LOT-07/LOT-09/Glossaire/FAQ : Learning workshops catalogue (A-07-2) + glossaire bilingue + FAQ.

GET /api/learning/workshops
  — Sert les métadonnées des ateliers depuis learning/workshops/*.md (lecture seule).
  — Protection path traversal : le paramètre 'path' est rejeté (400).
  — Cache HTTP : ETag (MD5 du contenu) + Last-Modified (mtime max des fichiers).
  — Liste vide si le répertoire est absent ou vide : pas d'erreur fatale.

GET /api/learning/workshops/{id}
  — Retourne les métadonnées + content_md (corps markdown après le frontmatter).
  — Toujours accessible quel que soit le statut (DRAFT, PLANNED, READY).

POST /api/learning/workshops/{id}/start
  — Démarre un atelier.
  — Préconditions :
      1. statut READY.
      2. required_capabilities satisfaites (DB adaptateur actif).
      3. Si requires_checkpoint=false : retour immédiat { ok, checkpoint_restored: false }.
      4. Si requires_checkpoint=true : Watchdog HEALTHY, 0 run actif,
         checkpoint factory/instructor disponible, restauration via LabResetService.
  — D-36 : préconditions vérifiées à l'exécution (SCENARIO_CORPUS_HASH, WAF_IMAGE_DIGEST).
  — D-38 : divergence hash corpus → blocage avec message explicite.

GET /api/learning/faq
  — Sert les métadonnées des articles FAQ depuis learning/faq/*.{lang}.md.
  — Convention fichiers : {id}.fr.md et {id}.en.md.
  — Fallback FR si lang=en et fichier .en.md absent pour un article.
  — Cache HTTP : ETag + Last-Modified identiques aux workshops.
  — Liste vide si répertoire absent ou vide : pas d'erreur fatale.
  — Article avec parsing erreur → ignoré, log, autres retournés normalement.
  — Aucun import de ce module depuis le reste du code (invariant de découplage).

GET /api/learning/faq/{id}
  — Retourne métadonnées + content_md (corps markdown après frontmatter).
  — Fallback FR si lang=en et .en.md absent.
  — 404 si aucun fichier pour cet id (ni EN ni FR).
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import yaml

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from backend.config.settings import settings
from backend.infrastructure.db.models import (
    Adapter as AdapterModel,
    Capability as CapabilityModel,
    WafInstance as WafInstanceModel,
)
from backend.infrastructure.db.session import get_db
from backend.infrastructure.repositories.checkpoint_repository import CheckpointRepository
from backend.domain.lab_reset_service import LabResetService, LabResetError

router = APIRouter(tags=["learning"])
_log = logging.getLogger(__name__)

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

# ── Allowlists F62 : Journey Declarative ───────────────────────────────────────

_NATURE_VALUES: frozenset[str] = frozenset({"theoretical", "practical", "administrative"})

_ALLOWED_DESTINATION_PATHS: frozenset[str] = frozenset({
    "/checkpoints",
    "/investigation",
    "/investigation/studio",
    "/benchmark",
    "/rule-lab",
})

# Pour chaque path, les onglets autorisés (vide = pas d'onglets)
_ALLOWED_DESTINATION_TABS: dict[str, frozenset[str]] = {
    "/investigation": frozenset({"analyse", "playground", "encoder", "fuzzer"}),
}


# ── Constantes glossaire ────────────────────────────────────────────────────────

_GLOSSARY_VALID_LEVELS: frozenset[str] = frozenset({"fondamental", "intermédiaire", "avancé"})
_GLOSSARY_VALID_DOMAINS: frozenset[str] = frozenset(
    {"réseau", "sécurité", "waf", "outils", "métriques", "laboratoire"}
)
_GLOSSARY_VALID_LANGS: frozenset[str] = frozenset({"fr", "en"})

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


def _glossary_path() -> Path:
    """Résout le chemin de learning/glossary.yaml depuis la config ou depuis __file__.

    En production (conteneur), WAF_LEARNING_ROOT doit être positionné
    (ex. /data/learning via bind mount). Le fallback __file__ sert uniquement
    au développement local.
    """
    if settings.learning_root is not None:
        return settings.learning_root / "glossary.yaml"
    return Path(__file__).parent.parent.parent.parent.parent / "learning" / "glossary.yaml"


def _parse_frontmatter(text: str) -> tuple[dict, int]:
    """Extrait le frontmatter entre les premiers --- markers.

    Retourne (mapping clé→valeur, indice de fin du bloc frontmatter).
    Les listes YAML inline ([a, b]) sont parsées en list[str].
    """
    m = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n", text, re.DOTALL)
    if not m:
        return {}, 0
    fm: dict = {}
    for line in m.group(1).splitlines():
        if ":" not in line or line.startswith(" "):
            continue
        key, _, val = line.partition(":")
        val = val.strip()
        # Listes YAML inline [a, b, c] ou []
        if val.startswith("[") and val.endswith("]"):
            inner = val[1:-1].strip()
            fm[key.strip()] = [item.strip() for item in inner.split(",") if item.strip()] if inner else []
        else:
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

    # level : niveau X/5 → libellé
    niv_m = re.search(r"(\d+)", fm.get("niveau", "1"))
    niv = int(niv_m.group(1)) if niv_m else 1
    level = _NIVEAU_LABELS.get(niv, "débutant")

    # duration_min : premier entier de duree
    dur_m = re.search(r"(\d+)", fm.get("duree", "0"))
    duration_min = int(dur_m.group(1)) if dur_m else 0

    raw_status = fm.get("status", "PLANNED")
    status = _STATUS_NORM.get(raw_status, "PLANNED")

    # required_capabilities : liste YAML
    req_caps_raw = fm.get("required_capabilities", [])
    required_capabilities = req_caps_raw if isinstance(req_caps_raw, list) else []

    # requires_checkpoint : bool
    req_cp_raw = fm.get("requires_checkpoint", "false")
    requires_checkpoint = str(req_cp_raw).lower() in ("true", "1", "yes")

    # workspace : experimentation (défaut) | administration
    workspace = str(fm.get("workspace", "experimentation")).strip()

    # ── F62 : champs Journey Declarative ─────────────────────────────────────
    metadata_warnings: list[str] = []

    raw_nature = str(fm.get("nature", "")).strip()
    nature: str | None = raw_nature if raw_nature in _NATURE_VALUES else None
    if raw_nature and nature is None:
        metadata_warnings.append(f"nature invalide : {raw_nature!r}")

    raw_dest_path = str(fm.get("destination_path", "")).strip()
    destination_path: str | None = None
    if raw_dest_path:
        if raw_dest_path in _ALLOWED_DESTINATION_PATHS:
            destination_path = raw_dest_path
        else:
            metadata_warnings.append(f"destination_path invalide : {raw_dest_path!r}")

    raw_dest_tab = str(fm.get("destination_tab", "")).strip()
    destination_tab: str | None = None
    if raw_dest_tab:
        if destination_path is not None:
            allowed_tabs = _ALLOWED_DESTINATION_TABS.get(destination_path, frozenset())
            if raw_dest_tab in allowed_tabs:
                destination_tab = raw_dest_tab
            else:
                metadata_warnings.append(
                    f"destination_tab {raw_dest_tab!r} invalide pour destination_path {destination_path!r}"
                )
        else:
            metadata_warnings.append(
                f"destination_tab {raw_dest_tab!r} déclaré sans destination_path valide"
            )

    raw_dest_label = str(fm.get("destination_label", "")).strip()
    destination_label: str | None = raw_dest_label or None

    return {
        "id": workshop_id,
        "title": title,
        "status": status,
        "level": level,
        "duration_min": duration_min,
        "prerequisites": [],
        "required_capabilities": required_capabilities,
        "requires_checkpoint": requires_checkpoint,
        "workspace": workspace,
        "nature": nature,
        "destination_path": destination_path,
        "destination_tab": destination_tab,
        "destination_label": destination_label,
        "metadata_warnings": metadata_warnings,
    }


# ── Endpoints GET ───────────────────────────────────────────────────────────────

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


@router.get("/learning/workshops/{workshop_id}")
async def get_workshop(workshop_id: str) -> dict:
    """Retourne les métadonnées et le contenu markdown d'un atelier.

    Toujours accessible quel que soit le statut (consultation indépendante du lab).
    """
    result = _find_workshop(workshop_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"Atelier '{workshop_id}' introuvable")
    workshop, workshop_path = result
    content_md = _extract_body(workshop_path)
    return {**workshop, "content_md": content_md}


@router.get("/learning/glossary")
async def get_glossary(
    request: Request,
    response: Response,
    lang: str = Query("fr"),
) -> dict:
    """Retourne le glossaire bilingue trié alphabétiquement.

    - Glossaire absent → 200 + liste vide (warning loggué)
    - YAML non parseable → 200 + liste vide (erreur loggée)
    - Entrées invalides → exclues individuellement (anomalie loggée)
    - Entrées valides toujours retournées même si d'autres sont invalides
    """
    if lang not in _GLOSSARY_VALID_LANGS:
        lang = "fr"

    gpath = _glossary_path()

    if not gpath.exists():
        _log.warning("Glossaire absent : %s", gpath)
        return {"items": []}

    try:
        raw = gpath.read_text(encoding="utf-8")
    except OSError as exc:
        _log.error("Glossaire illisible : %s", exc)
        return {"items": []}

    try:
        entries = yaml.safe_load(raw)
        if not isinstance(entries, list):
            raise ValueError("Le glossaire doit être une liste YAML de niveau racine")
    except Exception as exc:  # noqa: BLE001
        _log.error("Glossaire invalide (YAML non parseable) : %s", exc)
        return {"items": []}

    seen_ids: set[str] = set()
    items: list[dict] = []

    for idx, entry in enumerate(entries):
        if not isinstance(entry, dict):
            _log.warning("Entrée [%d] ignorée : pas un dict", idx)
            continue

        entry_id = entry.get("id", "")
        if not entry_id or not isinstance(entry_id, str):
            _log.warning("Entrée [%d] ignorée : id manquant ou invalide", idx)
            continue

        if entry_id in seen_ids:
            _log.warning("Entrée '%s' ignorée : id dupliqué", entry_id)
            continue
        seen_ids.add(entry_id)

        level = str(entry.get("level", "")).strip()
        if level not in _GLOSSARY_VALID_LEVELS:
            _log.warning("Entrée '%s' ignorée : level invalide (%r)", entry_id, level)
            continue

        domain = str(entry.get("domain", "")).strip()
        if domain not in _GLOSSARY_VALID_DOMAINS:
            _log.warning("Entrée '%s' ignorée : domain invalide (%r)", entry_id, domain)
            continue

        # Contenu dans la langue demandée, avec repli sur fr
        lang_data = entry.get(lang) or entry.get("fr") or {}
        if not isinstance(lang_data, dict):
            _log.warning("Entrée '%s' ignorée : bloc langue invalide", entry_id)
            continue

        term = str(lang_data.get("term", "")).strip()
        definition = str(lang_data.get("definition", "")).strip()
        aliases_raw = lang_data.get("aliases") or []
        aliases = [a for a in aliases_raw if isinstance(a, str)]

        if not term or not definition:
            _log.warning("Entrée '%s' ignorée : term ou definition manquant", entry_id)
            continue

        items.append({
            "id": entry_id,
            "level": level,
            "domain": domain,
            "term": term,
            "definition": definition,
            "aliases": aliases,
        })

    items.sort(key=lambda x: x["term"].lower())

    body = {"items": items}
    body_bytes = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode()
    etag = f'"{hashlib.md5(body_bytes).hexdigest()}"'
    response.headers["ETag"] = etag

    if_none_match = request.headers.get("if-none-match", "")
    if if_none_match == etag:
        return Response(status_code=304)  # type: ignore[return-value]

    return body


# ── FAQ : constantes ────────────────────────────────────────────────────────────

_FAQ_VALID_STATUSES: frozenset[str] = frozenset({"DRAFT", "QUALIFIED"})
_FAQ_VALID_LANGS: frozenset[str] = frozenset({"fr", "en"})
_FAQ_VALID_AUDIENCES: frozenset[str] = frozenset({"learner", "admin", "both"})


# ── FAQ : helpers ───────────────────────────────────────────────────────────────

def _faq_root() -> Path:
    """Résout le répertoire learning/faq/ depuis la config ou depuis __file__.

    En production (conteneur), WAF_LEARNING_ROOT doit être positionné.
    Le fallback __file__ sert uniquement au développement local.
    """
    if settings.learning_root is not None:
        return settings.learning_root / "faq"
    return Path(__file__).parent.parent.parent.parent.parent / "learning" / "faq"


def _faq_lang_from_stem(stem: str) -> str | None:
    """Extrait la langue depuis le stem d'un fichier FAQ.

    'FAQ-DEPLOY-01.fr' → 'fr', 'FAQ-DEPLOY-01.en' → 'en', autre → None.
    """
    parts = stem.rsplit(".", 1)
    if len(parts) == 2 and parts[1] in _FAQ_VALID_LANGS:
        return parts[1]
    return None


def _faq_id_from_stem(stem: str) -> str | None:
    """Extrait l'ID depuis le stem d'un fichier FAQ.

    'FAQ-DEPLOY-01.fr' → 'FAQ-DEPLOY-01', autre → None.
    """
    parts = stem.rsplit(".", 1)
    if len(parts) == 2 and parts[1] in _FAQ_VALID_LANGS:
        return parts[0]
    return None


def _build_faq_article(md_path: Path) -> dict | None:
    """Construit le dict FAQ depuis un fichier {id}.{lang}.md.

    Retourne None si :
    - fichier illisible
    - suffixe de langue absent ou invalide
    - frontmatter absent
    - title manquant

    Les champs optionnels absents reçoivent une valeur par défaut (summary="", etc.).
    Les erreurs sont loguées sans lever d'exception.
    """
    try:
        text = md_path.read_text(encoding="utf-8")
    except OSError as exc:
        _log.warning("FAQ : impossible de lire %s : %s", md_path.name, exc)
        return None

    stem = md_path.stem  # ex. "FAQ-DEPLOY-01.fr"
    lang = _faq_lang_from_stem(stem)
    article_id = _faq_id_from_stem(stem)
    if lang is None or article_id is None:
        return None

    # Utiliser yaml.safe_load pour supporter les listes YAML bloc (- item)
    # et les scalaires de bloc (summary: >) que _parse_frontmatter ne gère pas.
    fm_match = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n", text, re.DOTALL)
    if not fm_match:
        _log.warning("FAQ : frontmatter absent dans %s — article ignoré", md_path.name)
        return None
    try:
        fm: dict = yaml.safe_load(fm_match.group(1)) or {}
    except yaml.YAMLError as exc:
        _log.warning("FAQ : YAML invalide dans %s : %s — article ignoré", md_path.name, exc)
        return None

    faq_id = str(fm.get("id", article_id)).strip() or article_id
    title = str(fm.get("title", "")).strip()
    if not title:
        _log.warning("FAQ : title manquant dans %s — article ignoré", md_path.name)
        return None

    summary = str(fm.get("summary", "")).strip()
    if not summary:
        _log.warning("FAQ : summary manquant dans %s (requis pour la recherche)", md_path.name)

    audience_raw = fm.get("audience", [])
    if isinstance(audience_raw, list):
        audience: list[str] = audience_raw
    elif isinstance(audience_raw, str) and audience_raw:
        audience = [audience_raw]
    else:
        audience = []
    audience = [a for a in audience if a in _FAQ_VALID_AUDIENCES]

    domain = str(fm.get("domain", "")).strip()
    if not domain:
        _log.warning("FAQ : domain manquant dans %s — article ignoré", md_path.name)
        return None

    topics_raw = fm.get("topics", [])
    topics: list[str] = topics_raw if isinstance(topics_raw, list) else []
    if not topics:
        _log.warning("FAQ : topics vide dans %s — article ignoré", md_path.name)
        return None

    raw_status = str(fm.get("status", "DRAFT")).strip().upper()
    status = raw_status if raw_status in _FAQ_VALID_STATUSES else "DRAFT"

    qualified_ref = str(fm.get("qualified_ref", "")).strip() or None

    return {
        "id": faq_id,
        "lang": lang,
        "title": title,
        "summary": summary,
        "audience": audience,
        "domain": domain,
        "topics": topics,
        "status": status,
        "qualified_ref": qualified_ref,
    }


def _find_faq_article(article_id: str, lang: str) -> tuple[dict, Path, str] | None:
    """Recherche un article FAQ par id et langue, avec fallback FR.

    Retourne (article_dict, path, lang_actual) ou None si introuvable.
    lang_actual indique la langue effectivement servie (peut différer si fallback).
    Protection path traversal : recherche par glob, jamais par construction de chemin.
    """
    root = _faq_root()
    if not root.is_dir():
        return None

    langs_to_try = [lang, "fr"] if lang != "fr" else ["fr"]
    for try_lang in langs_to_try:
        for md_file in sorted(root.glob(f"*.{try_lang}.md")):
            stem = md_file.stem
            file_id = _faq_id_from_stem(stem)
            if file_id == article_id:
                article = _build_faq_article(md_file)
                if article is not None:
                    return article, md_file, try_lang
    return None


# ── FAQ : endpoints ─────────────────────────────────────────────────────────────

@router.get("/learning/faq")
async def list_faq_articles(
    request: Request,
    response: Response,
    lang: str = Query("fr"),
) -> dict:
    """Liste les articles FAQ depuis learning/faq/*.{lang}.md.

    - lang non reconnu → repli sur fr
    - Répertoire absent ou vide → 200 + liste vide (pas d'erreur fatale)
    - Fichier non parseable → article ignoré (log), autres retournés normalement
    - lang=en + .en.md absent → article FR retourné avec lang_actual="fr"
    - ETag + Last-Modified : identiques à /api/learning/workshops
    """
    if lang not in _FAQ_VALID_LANGS:
        lang = "fr"

    root = _faq_root()
    items: list[dict] = []
    latest_mtime: float = 0.0

    if root.is_dir():
        # Recenser tous les IDs disponibles (FR et EN)
        all_ids: set[str] = set()
        for lang_suffix in ("fr", "en"):
            for md_file in root.glob(f"*.{lang_suffix}.md"):
                aid = _faq_id_from_stem(md_file.stem)
                if aid is not None:
                    all_ids.add(aid)

        for article_id in sorted(all_ids):
            result = _find_faq_article(article_id, lang)
            if result is None:
                continue
            article, md_file, lang_actual = result
            items.append({**article, "lang_actual": lang_actual})
            try:
                mtime = md_file.stat().st_mtime
                if mtime > latest_mtime:
                    latest_mtime = mtime
            except OSError:
                pass

    body = {"items": items}
    body_bytes = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode()
    etag = f'"{hashlib.md5(body_bytes).hexdigest()}"'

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


@router.get("/learning/faq/{article_id}")
async def get_faq_article(
    article_id: str,
    lang: str = Query("fr"),
) -> dict:
    """Retourne les métadonnées et le corps Markdown d'un article FAQ.

    - Fallback FR si lang=en et fichier .en.md absent.
    - 404 si aucun fichier pour cet id (ni EN ni FR).
    - lang_actual dans la réponse indique la langue effectivement servie.
    """
    if lang not in _FAQ_VALID_LANGS:
        lang = "fr"

    result = _find_faq_article(article_id, lang)
    if result is None:
        raise HTTPException(status_code=404, detail=f"Article FAQ '{article_id}' introuvable")

    article, md_path, lang_actual = result
    content_md = _extract_body(md_path)
    return {**article, "lang_actual": lang_actual, "content_md": content_md}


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
    """Démarre un atelier.

    Préconditions :
    1. Atelier trouvé et status READY.
    2. required_capabilities satisfaites (adaptateur actif en DB).
    3. Si requires_checkpoint=false : retour immédiat.
    4. Si requires_checkpoint=true :
       - Watchdog HEALTHY.
       - 0 run actif (RUNNING ou ADAPTER_READY).
       - Checkpoint factory ou instructor disponible.
       - Cohérence SCENARIO_CORPUS_HASH et WAF_IMAGE_DIGEST (D-36/D-38).
    """
    # 1. Trouver l'atelier
    result = _find_workshop(workshop_id)
    if result is None:
        return _problem_start(404, f"Atelier '{workshop_id}' introuvable")
    workshop, _workshop_path = result

    # 2. Status READY
    if workshop["status"] != "READY":
        return _problem_start(422, (
            f"Atelier '{workshop_id}' non disponible : status={workshop['status']}. "
            "Seuls les ateliers READY peuvent être démarrés."
        ))

    # 3. Vérification des capacités requises
    required_capabilities: list[str] = workshop.get("required_capabilities", [])
    if required_capabilities:
        rows = (
            db.query(CapabilityModel.capability_name, AdapterModel.adapter_type)
            .join(WafInstanceModel, CapabilityModel.waf_instance_id == WafInstanceModel.id)
            .join(AdapterModel, WafInstanceModel.adapter_id == AdapterModel.id)
            .filter(AdapterModel.is_active.is_(True), CapabilityModel.supported.is_(True))
            .all()
        )
        available = {r.capability_name for r in rows}
        adapter_type = rows[0].adapter_type if rows else None
        missing = [c for c in required_capabilities if c not in available]
        if missing:
            caps_str = ", ".join(f"`{c}`" for c in missing)
            adapter_msg = f" Adaptateur actif : {adapter_type}." if adapter_type else ""
            return _problem_start(422, (
                f"Capacité(s) WAF requise(s) non disponible(s) : {caps_str}.{adapter_msg}"
            ))

    # 4. Fast path : pas de restauration de checkpoint requise
    if not workshop.get("requires_checkpoint", False):
        return {
            "ok": True,
            "checkpoint_restored": False,
            "nature": workshop.get("nature"),
            "destination_path": workshop.get("destination_path"),
            "destination_tab": workshop.get("destination_tab"),
            "destination_label": workshop.get("destination_label"),
        }

    # 5. Checkpoint requis : contrôles lab

    # 5a. Watchdog HEALTHY
    watchdog_status = os.environ.get("WATCHDOG_STATUS", "HEALTHY")
    if watchdog_status != "HEALTHY":
        return _problem_start(503, (
            f"Démarrage de l'atelier bloqué : Watchdog non HEALTHY (état={watchdog_status}). "
            "Résoudre l'état du Watchdog avant de démarrer un atelier."
        ))

    # 5b. 0 run actif
    repo = CheckpointRepository(db)
    if repo.has_running_runs():
        return _problem_start(409, (
            "Démarrage de l'atelier bloqué : un run est en cours (RUNNING ou ADAPTER_READY). "
            "Attendre la fin du run avant de démarrer un atelier."
        ))

    # 5c. Checkpoint factory ou instructor disponible
    instructor_cps = repo.list(role="instructor")
    factory_cps = repo.list(role="factory")
    all_cps = instructor_cps + factory_cps
    if not all_cps:
        return _problem_start(422, (
            f"Atelier '{workshop_id}' : aucun checkpoint factory ou instructor disponible. "
            "Créer un checkpoint de référence avant de démarrer un atelier."
        ))
    checkpoint = all_cps[0]

    # 5d. Restauration (D-36/D-38 vérifiés à l'exécution par LabResetService._pre_validate)
    try:
        _svc.restore_checkpoint(checkpoint.id, db)
        db.commit()
    except LabResetError as e:
        msg = str(e)
        if "scenario_corpus_hash" in msg or "corpus" in msg.lower():
            return _problem_start(422, (
                f"Démarrage bloqué (D-38) : {msg}. "
                "Le corpus de scénarios a changé depuis la création du checkpoint. "
                "Confirmer explicitement le recréation du checkpoint."
            ))
        return _problem_start(422, f"Restauration échouée : {msg}")

    return {
        "ok": True,
        "checkpoint_restored": True,
        "checkpoint_id": checkpoint.id,
        "nature": workshop.get("nature"),
        "destination_path": workshop.get("destination_path"),
        "destination_tab": workshop.get("destination_tab"),
        "destination_label": workshop.get("destination_label"),
    }
