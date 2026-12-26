#!/usr/bin/env python3
"""
generate-waf-configs.py — Génère les vhosts nginx WAF depuis targets.yml.

Usage :
    python scripts/generate-waf-configs.py [--targets targets.yml] [--out waf/conf.d/vhosts]

Lit targets.yml, valide chaque entry, génère :
  waf/conf.d/vhosts/vhost-{id}-modsec.conf
  waf/conf.d/vhosts/vhost-{id}-coraza.conf

La target "default" génère un fichier commentaire (pas de server block),
car le server block principal est déjà dans nginx-modsec.conf / nginx-coraza.conf.

Validation stricte des valeurs avant toute génération.
En cas d'erreur : exit 1 avec message clair.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    print("ERREUR : PyYAML absent. Installez-le : pip install pyyaml", file=sys.stderr)
    sys.exit(1)

# ── Patterns de validation ────────────────────────────────────────────────────

_VALID_ID = re.compile(r'^[a-z0-9-]+$')
_VALID_VHOST = re.compile(r'^[a-z0-9-]+$')
_SHELL_META = re.compile(r'[`$;|&<>()\n\\]')

# Directives TLS proxy pour les backends HTTPS
_TLS_PROXY_DIRECTIVES = """\
        proxy_ssl_trusted_certificate /etc/waf-tls/ca/ca.crt;
        proxy_ssl_verify   on;
        proxy_ssl_verify_depth 2;
        proxy_ssl_server_name on;
        proxy_ssl_protocols TLSv1.2 TLSv1.3;"""


# ── Validation ────────────────────────────────────────────────────────────────

def _require_str(raw: dict, key: str) -> str:
    """Extrait une valeur string non vide depuis raw, vérifie l'absence de métacaractères."""
    tid = raw.get("id", "?")
    v = raw.get(key)
    if not v or not isinstance(v, str):
        raise ValueError(f"target[{tid}].{key} : manquant ou invalide (reçu : {v!r})")
    if _SHELL_META.search(v):
        raise ValueError(
            f"target[{tid}].{key} contient un caractère interdit (métacaractère shell) : {v!r}"
        )
    return v


def validate_entry(raw: dict) -> dict:
    """
    Valide une entry targets.yml. Retourne un dict propre.
    Lève ValueError si la validation échoue.
    """
    tid = _require_str(raw, "id")
    if not _VALID_ID.match(tid):
        raise ValueError(f"id invalide : {tid!r} — attendu [a-z0-9-]+ uniquement")

    vhost = _require_str(raw, "waf_vhost")
    if not _VALID_VHOST.match(vhost):
        raise ValueError(
            f"target[{tid}].waf_vhost invalide : {vhost!r} — "
            f"attendu [a-z0-9-]+ (pas de point, pas d'espace)"
        )

    waf_backend = _require_str(raw, "waf_backend_url")
    if not (waf_backend.startswith("http://") or waf_backend.startswith("https://")):
        raise ValueError(
            f"target[{tid}].waf_backend_url doit commencer par http:// ou https:// "
            f"(reçu : {waf_backend!r})"
        )

    baseline = _require_str(raw, "baseline_url")
    if not (baseline.startswith("http://") or baseline.startswith("https://")):
        raise ValueError(
            f"target[{tid}].baseline_url doit commencer par http:// ou https:// "
            f"(reçu : {baseline!r})"
        )

    return {
        "id": tid,
        "name": str(raw.get("name", tid)),
        "waf_vhost": vhost,
        "waf_backend_url": waf_backend,
        "baseline_url": baseline,
        "tls_backend": bool(raw.get("tls_backend", True)),
        "image": str(raw.get("image", "")),
        "version": str(raw.get("version", "")),
        "enabled": bool(raw.get("enabled", False)),
    }


# ── Génération ────────────────────────────────────────────────────────────────

def _load_template(path: Path) -> str:
    if not path.exists():
        raise FileNotFoundError(f"Template introuvable : {path}")
    return path.read_text(encoding="utf-8")


def _render(template: str, entry: dict) -> str:
    """
    Substitution littérale des placeholders dans le template.
    Pas d'eval, pas de format(), pas d'envsubst.
    Les valeurs sont déjà validées.
    """
    tls_directives = _TLS_PROXY_DIRECTIVES if entry["tls_backend"] else ""
    result = template
    result = result.replace("{id}", entry["id"])
    result = result.replace("{waf_vhost}", entry["waf_vhost"])
    result = result.replace("{waf_backend_url}", entry["waf_backend_url"])
    result = result.replace("{tls_proxy_directives}", tls_directives)
    return result


def generate_configs(
    targets_path: Path,
    out_dir: Path,
    template_modsec: Path,
    template_coraza: Path,
) -> int:
    """Génère les configs. Retourne le nombre de fichiers écrits."""
    if not targets_path.exists():
        print(f"ERREUR : {targets_path} introuvable.", file=sys.stderr)
        sys.exit(1)

    with targets_path.open(encoding="utf-8") as f:
        data = yaml.safe_load(f)

    raw_entries = data.get("targets", [])
    if not isinstance(raw_entries, list):
        print("ERREUR : targets.yml — 'targets' doit être une liste.", file=sys.stderr)
        sys.exit(1)

    # Validation de toutes les entries avant toute écriture
    entries: list[dict] = []
    for raw in raw_entries:
        try:
            entries.append(validate_entry(raw))
        except ValueError as exc:
            print(f"ERREUR validation : {exc}", file=sys.stderr)
            sys.exit(1)

    tpl_modsec = _load_template(template_modsec)
    tpl_coraza = _load_template(template_coraza)

    out_dir.mkdir(parents=True, exist_ok=True)

    # Suppression des fichiers vhosts obsolètes (cibles désactivées ou retirées du catalogue).
    # Exécuté avant l'écriture : valide si la validation ci-dessus a réussi entièrement.
    expected_ids = {e["id"] for e in entries if e["enabled"]}
    for stale in sorted(out_dir.glob("vhost-*-modsec.conf")) + sorted(out_dir.glob("vhost-*-coraza.conf")):
        stem = stale.stem  # ex. "vhost-juice-shop-modsec"
        for suffix in ("-modsec", "-coraza"):
            if stem.endswith(suffix):
                tid = stem[len("vhost-"):-len(suffix)]
                if tid not in expected_ids:
                    stale.unlink()
                    print(f"  supprimé (cible retirée/désactivée) : {stale.name}")
                break

    written = 0

    for entry in entries:
        if not entry["enabled"]:
            print(f"  skip {entry['id']} (disabled)")
            continue

        if entry["id"] == "default":
            # La target default est déjà gérée par le server block principal.
            # On génère un fichier commentaire pour la traçabilité.
            for suffix in ("modsec", "coraza"):
                out_file = out_dir / f"vhost-default-{suffix}.conf"
                out_file.write_text(
                    "# GENERATED — do not edit manually. Source: targets.yml\n"
                    "# Target: default\n"
                    "# Ce server block est géré par nginx-modsec.conf / nginx-coraza.conf.\n"
                    "# Aucun server block ici pour éviter les conflits.\n",
                    encoding="utf-8",
                )
                print(f"  écrit (commentaire) : {out_file}")
                written += 1
            continue

        modsec_out = out_dir / f"vhost-{entry['id']}-modsec.conf"
        coraza_out = out_dir / f"vhost-{entry['id']}-coraza.conf"

        modsec_out.write_text(_render(tpl_modsec, entry), encoding="utf-8")
        coraza_out.write_text(_render(tpl_coraza, entry), encoding="utf-8")
        print(f"  écrit : {modsec_out}")
        print(f"  écrit : {coraza_out}")
        written += 2

    return written


# ── Point d'entrée ────────────────────────────────────────────────────────────

def _cli() -> None:
    here = Path(__file__).parent.parent  # racine projet

    parser = argparse.ArgumentParser(description="Génère les vhosts nginx WAF depuis targets.yml")
    parser.add_argument(
        "--targets",
        type=Path,
        default=here / "targets.yml",
        help="Chemin vers targets.yml (défaut : <racine>/targets.yml)",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=here / "waf" / "conf.d" / "vhosts",
        help="Répertoire de sortie (défaut : waf/conf.d/vhosts)",
    )
    parser.add_argument(
        "--template-modsec",
        type=Path,
        default=here / "waf" / "vhost-template-modsec.conf",
    )
    parser.add_argument(
        "--template-coraza",
        type=Path,
        default=here / "waf" / "vhost-template-coraza.conf",
    )
    args = parser.parse_args()

    print(f"Génération des configs WAF depuis {args.targets}…")
    n = generate_configs(args.targets, args.out, args.template_modsec, args.template_coraza)
    print(f"OK — {n} fichier(s) généré(s) dans {args.out}")


if __name__ == "__main__":
    _cli()
