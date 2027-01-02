#!/usr/bin/env python3
"""
scripts/validate_faq.py — Validateur standalone des articles FAQ.

Usage :
    python3 scripts/validate_faq.py [--faq-dir learning/faq]

Contrôles effectués :
    - Convention de nommage : {id}.{lang}.md (lang = fr | en)
    - Frontmatter présent et parseable (yaml.safe_load)
    - Champs obligatoires : id, title, summary, domain, topics (liste non vide)
    - id cohérent avec le nom de fichier
    - lang cohérent avec le suffixe du fichier
    - status dans DRAFT | QUALIFIED
    - Si status = QUALIFIED : qualified_ref présent
    - IDs uniques par langue
    - Pour chaque article EN, un article FR existe

Codes de retour :
    0 — Aucune erreur (avertissements possibles)
    1 — Au moins une erreur
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

try:
    import yaml
    _YAML_AVAILABLE = True
except ImportError:
    _YAML_AVAILABLE = False

_VALID_LANGS = frozenset({"fr", "en"})
_VALID_STATUSES = frozenset({"DRAFT", "QUALIFIED"})


def _parse_frontmatter(text: str) -> dict | None:
    """Extrait le frontmatter YAML entre les premiers --- markers.

    Utilise yaml.safe_load si disponible, sinon un parseur minimal.
    Retourne le dict ou None si absent/invalide.
    """
    m = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n", text, re.DOTALL)
    if not m:
        return None
    raw = m.group(1)
    if _YAML_AVAILABLE:
        try:
            return yaml.safe_load(raw) or {}
        except yaml.YAMLError:
            return None
    # Parseur minimal de secours (scalaires uniquement)
    fm: dict[str, object] = {}
    for line in raw.splitlines():
        if ":" not in line or line.startswith(" "):
            continue
        key, _, val = line.partition(":")
        fm[key.strip()] = val.strip()
    return fm


def validate(faq_dir: Path) -> tuple[list[str], list[str]]:
    """Valide les articles du répertoire faq_dir.

    Retourne (errors, warnings).
    """
    errors: list[str] = []
    warnings: list[str] = []

    if not faq_dir.is_dir():
        warnings.append(f"Répertoire {faq_dir} absent — aucun article à valider")
        return errors, warnings

    md_files = sorted(faq_dir.glob("*.md"))
    md_files = [f for f in md_files if f.name != ".gitkeep"]

    seen_ids: dict[str, list[str]] = {}  # lang → [ids]
    fr_ids: set[str] = set()

    for md_path in md_files:
        name = md_path.name
        stem = md_path.stem  # ex. "FAQ-DEPLOY-01.fr"

        # Convention de nommage
        parts = stem.rsplit(".", 1)
        if len(parts) != 2 or parts[1] not in _VALID_LANGS:
            errors.append(f"{name} : nom invalide, attendu {{id}}.{{fr|en}}.md")
            continue

        article_id, lang = parts[0], parts[1]

        if lang == "fr":
            fr_ids.add(article_id)
        seen_ids.setdefault(lang, []).append(article_id)

        # Lecture
        try:
            text = md_path.read_text(encoding="utf-8")
        except OSError as exc:
            errors.append(f"{name} : illisible — {exc}")
            continue

        # Frontmatter
        fm = _parse_frontmatter(text)
        if fm is None:
            errors.append(f"{name} : frontmatter absent ou malformé")
            continue

        # Champs obligatoires
        fm_id = str(fm.get("id", "")).strip()
        fm_title = str(fm.get("title", "")).strip()
        fm_summary = str(fm.get("summary", "")).strip()
        fm_lang = str(fm.get("lang", "")).strip()
        fm_status = str(fm.get("status", "DRAFT")).strip().upper()
        fm_qref = str(fm.get("qualified_ref", "")).strip()
        fm_domain = str(fm.get("domain", "")).strip()
        fm_topics_raw = fm.get("topics", [])
        fm_topics: list[str] = fm_topics_raw if isinstance(fm_topics_raw, list) else []

        if not fm_id:
            errors.append(f"{name} : champ 'id' manquant")
        elif fm_id != article_id:
            errors.append(f"{name} : id frontmatter '{fm_id}' ≠ id fichier '{article_id}'")

        if not fm_title:
            errors.append(f"{name} : champ 'title' manquant")

        if not fm_summary:
            errors.append(f"{name} : champ 'summary' manquant (requis pour la recherche)")

        if not fm_domain:
            errors.append(f"{name} : champ 'domain' manquant (domaine de navigation obligatoire)")

        if not fm_topics:
            errors.append(f"{name} : champ 'topics' manquant ou vide (au moins 1 sujet requis)")

        if fm_lang and fm_lang != lang:
            errors.append(f"{name} : lang frontmatter '{fm_lang}' ≠ suffixe fichier '{lang}'")
        elif not fm_lang:
            warnings.append(f"{name} : champ 'lang' absent du frontmatter (recommandé)")

        if fm_status not in _VALID_STATUSES:
            errors.append(f"{name} : status '{fm_status}' invalide (attendu DRAFT ou QUALIFIED)")

        if fm_status == "QUALIFIED" and not fm_qref:
            errors.append(f"{name} : status QUALIFIED mais qualified_ref absent")

    # IDs dupliqués par langue
    for lang, ids in seen_ids.items():
        seen: set[str] = set()
        for aid in ids:
            if aid in seen:
                errors.append(f"ID '{aid}.{lang}' dupliqué dans {faq_dir}")
            seen.add(aid)

    # Chaque EN doit avoir un FR
    en_ids = set(seen_ids.get("en", []))
    missing_fr = en_ids - fr_ids
    for aid in sorted(missing_fr):
        errors.append(f"Article EN '{aid}.en.md' sans pendant FR '{aid}.fr.md'")

    return errors, warnings


def main() -> int:
    parser = argparse.ArgumentParser(description="Validateur articles FAQ WAF Playground")
    parser.add_argument(
        "--faq-dir",
        default="learning/faq",
        help="Répertoire des articles FAQ (défaut : learning/faq)",
    )
    args = parser.parse_args()

    faq_dir = Path(args.faq_dir)
    errors, warnings = validate(faq_dir)

    for w in warnings:
        print(f"  AVERT  {w}", file=sys.stderr)

    for e in errors:
        print(f"  ERREUR {e}", file=sys.stderr)

    total = len(errors) + len(warnings)
    ok = len(errors) == 0

    print(
        f"\n{'OK' if ok else 'ERREUR'} — {len(errors)} erreur(s), {len(warnings)} avertissement(s)"
        f" sur {sum(len(v) for v in {}.values()) if not faq_dir.is_dir() else len(list(faq_dir.glob('*.md')))} fichier(s)"
    )
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
