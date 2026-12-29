#!/usr/bin/env python3
"""
add-target.py — Ajoute une nouvelle application cible au WAF Playground.

Réalise les 4 opérations nécessaires en 1 seule commande :
  1. Ajoute l'entrée dans targets.yml
  2. Crée docker-compose.target-{id}.yml
  3. Insère le bloc if dans start-v1.sh
  4. Régénère les vhosts nginx (via generate-waf-configs.py)

Usage :
    python3 scripts/add-target.py \\
        --id dvwa \\
        --name "DVWA (Damn Vulnerable Web Application)" \\
        --image vulnerables/web-dvwa \\
        --port 80

Options :
    --id            Identifiant unique [a-z0-9-]+ (ex: dvwa)
    --name          Nom affiché dans l'UI (ex: "DVWA (Damn Vulnerable Web Application)")
    --image         Image Docker (ex: vulnerables/web-dvwa)
    --port          Port d'écoute de l'application à l'intérieur du conteneur (ex: 80)
    --version       Tag de l'image Docker (défaut : latest)
    --healthcheck   Commande healthcheck complète (défaut : curl -sf http://127.0.0.1:{port}/)
    --tls-backend   L'application backend écoute en HTTPS (flag booléen, défaut : false)
    --dry-run       Affiche ce qui serait fait sans toucher aucun fichier

Prérequis :
    pip install pyyaml
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    print("ERREUR : PyYAML absent. Installez-le : pip install pyyaml", file=sys.stderr)
    sys.exit(1)

# ── Chemins ───────────────────────────────────────────────────────────────────

ROOT = Path(__file__).resolve().parent.parent
TARGETS_YML = ROOT / "targets.yml"
START_SH = ROOT / "start-v1.sh"
GENERATE_SCRIPT = ROOT / "scripts" / "generate-waf-configs.py"
COMPOSE_VHOSTS_DIR = ROOT / "waf" / "conf.d" / "vhosts"

# Marqueur dans start-v1.sh (inséré par ce script lors de sa 1ère exécution)
_START_SH_MARKER = "# [add-target:end]"

# ── Patterns de validation (identiques à generate-waf-configs.py) ─────────────

_VALID_ID = re.compile(r"^[a-z0-9-]+$")
_SHELL_META = re.compile(r'[`$;|&<>()\n\\]')

# Pattern pour extraire les subnets 172.31.X.0/24 de tous les fichiers Compose
_SUBNET_RE = re.compile(r"subnet:\s*172\.31\.(\d+)\.0/24")

# ── Réseau : détection des subnets libres ─────────────────────────────────────

def _find_next_subnets() -> tuple[str, str]:
    """
    Scanne tous les docker-compose*.yml de la racine et retourne les 2 prochains
    subnets libres dans la plage 172.31.0.0/16 (séquence /24 non encore utilisée).

    Retourne (subnet_backend, subnet_baseline) sous forme de chaînes CIDR.
    """
    used: set[int] = set()
    for f in sorted(ROOT.glob("docker-compose*.yml")):
        for m in _SUBNET_RE.finditer(f.read_text(encoding="utf-8")):
            used.add(int(m.group(1)))

    # Chercher 2 valeurs consécutives libres à partir de 2 (0 et 1 réservés)
    candidate = 2
    while True:
        if candidate not in used and candidate + 1 not in used:
            return f"172.31.{candidate}.0/24", f"172.31.{candidate + 1}.0/24"
        candidate += 1
        if candidate > 250:
            raise RuntimeError("Plus de subnets disponibles dans 172.31.0.0/16")


# ── Validation des arguments ──────────────────────────────────────────────────

def _validate_args(args: argparse.Namespace) -> None:
    errors: list[str] = []

    if not _VALID_ID.match(args.id):
        errors.append(
            f"--id {args.id!r} invalide : seuls [a-z0-9-] sont acceptés "
            f"(pas de majuscules, pas d'espace, pas de point)"
        )

    if args.id == "default":
        errors.append("--id 'default' est réservé à la target principale")

    if _SHELL_META.search(args.name):
        errors.append(f"--name contient un caractère interdit : {args.name!r}")

    if _SHELL_META.search(args.image):
        errors.append(f"--image contient un caractère interdit : {args.image!r}")

    if _SHELL_META.search(args.version):
        errors.append(f"--version contient un caractère interdit : {args.version!r}")

    if args.port < 1 or args.port > 65535:
        errors.append(f"--port {args.port} hors plage (1-65535)")

    if not args.default_path.startswith("/"):
        errors.append(f"--default-path doit commencer par '/' (reçu : {args.default_path!r})")
    elif _SHELL_META.search(args.default_path):
        errors.append(f"--default-path contient un caractère interdit : {args.default_path!r}")

    if errors:
        for e in errors:
            print(f"ERREUR : {e}", file=sys.stderr)
        sys.exit(1)


# ── Vérification des doublons dans targets.yml ────────────────────────────────

def _check_not_duplicate(target_id: str) -> None:
    if not TARGETS_YML.exists():
        return
    data = yaml.safe_load(TARGETS_YML.read_text(encoding="utf-8"))
    existing_ids = {t.get("id") for t in (data.get("targets") or [])}
    if target_id in existing_ids:
        print(
            f"ERREUR : la target '{target_id}' existe déjà dans targets.yml. "
            f"Modifier l'entrée existante ou choisir un autre --id.",
            file=sys.stderr,
        )
        sys.exit(1)


# ── Étape 1 : targets.yml ─────────────────────────────────────────────────────

def _add_to_targets_yml(args: argparse.Namespace, dry_run: bool) -> None:
    proto = "https" if args.tls_backend else "http"
    entry_lines = (
        f"\n"
        f"  - id: {args.id}\n"
        f'    name: "{args.name}"\n'
        f"    waf_vhost: \"{args.id}\"\n"
        f'    waf_backend_url: "{proto}://{args.id}-protected:{args.port}"\n'
        f'    baseline_url: "http://{args.id}-baseline:{args.port}"\n'
        f"    tls_backend: {'true' if args.tls_backend else 'false'}\n"
        f'    image: "{args.image}"\n'
        f'    version: "{args.version}"\n'
        f'    default_path: "{args.default_path}"\n'
        f"    enabled: true\n"
    )

    print(f"[1/4] targets.yml  →  ajout de la target '{args.id}'")
    if dry_run:
        print("      (dry-run) ajouterait :")
        for line in entry_lines.splitlines():
            print(f"      {line}")
        return

    with TARGETS_YML.open("a", encoding="utf-8") as f:
        f.write(entry_lines)
    print(f"      OK : {TARGETS_YML}")


# ── Étape 2 : docker-compose.target-{id}.yml ─────────────────────────────────

_COMPOSE_TEMPLATE = """\
# docker-compose.target-TARGET_ID.yml
# Override à ajouter à la stack principale pour activer TARGET_NAME.
# Usage :
#   ./start-v1.sh --targets TARGET_ID
#
# 2 instances distinctes (D-comparabilité) :
#   - TARGET_ID-protected : derrière le WAF (waf-lab-backend-TARGET_ID)
#   - TARGET_ID-baseline  : accès direct runner (waf-lab-baseline-TARGET_ID)
#
# Prérequis : exécuter scripts/generate-waf-configs.py avant de démarrer la stack.

services:
  TARGET_ID-protected:
    image: TARGET_IMAGE:TARGET_VERSION
    profiles: ["TARGET_ID"]
    container_name: waf-TARGET_ID-protected
    networks:
      - waf-lab-backend-TARGET_ID
    restart: unless-stopped
    healthcheck:
      test: ["CMD-SHELL", "TARGET_HEALTHCHECK"]
      interval: 15s
      timeout: 5s
      start_period: 60s
      retries: 5
    labels:
      waf-playground.lot: "12"
      waf-playground.service: "TARGET_ID-protected"
      waf-playground.target: "TARGET_ID"

  TARGET_ID-baseline:
    image: TARGET_IMAGE:TARGET_VERSION
    profiles: ["TARGET_ID"]
    container_name: waf-TARGET_ID-baseline
    networks:
      - waf-lab-baseline-TARGET_ID
    restart: unless-stopped
    healthcheck:
      test: ["CMD-SHELL", "TARGET_HEALTHCHECK"]
      interval: 15s
      timeout: 5s
      start_period: 60s
      retries: 5
    labels:
      waf-playground.lot: "12"
      waf-playground.service: "TARGET_ID-baseline"
      waf-playground.target: "TARGET_ID"

  waf:
    networks:
      - waf-lab-backend-TARGET_ID

  runner:
    networks:
      - waf-lab-baseline-TARGET_ID

networks:
  waf-lab-backend-TARGET_ID:
    driver: bridge
    internal: true
    ipam:
      config:
        - subnet: TARGET_SUBNET_BACKEND

  waf-lab-baseline-TARGET_ID:
    driver: bridge
    internal: true
    ipam:
      config:
        - subnet: TARGET_SUBNET_BASELINE
"""


def _create_compose_file(
    args: argparse.Namespace,
    subnet_backend: str,
    subnet_baseline: str,
    dry_run: bool,
) -> None:
    dest = ROOT / f"docker-compose.target-{args.id}.yml"

    if dest.exists():
        print(
            f"ERREUR : {dest.name} existe déjà. "
            f"Supprimer le fichier ou choisir un autre --id.",
            file=sys.stderr,
        )
        sys.exit(1)

    content = (
        _COMPOSE_TEMPLATE
        .replace("TARGET_ID", args.id)
        .replace("TARGET_NAME", args.name)
        .replace("TARGET_IMAGE", args.image)
        .replace("TARGET_VERSION", args.version)
        .replace("TARGET_HEALTHCHECK", args.healthcheck)
        .replace("TARGET_SUBNET_BACKEND", subnet_backend)
        .replace("TARGET_SUBNET_BASELINE", subnet_baseline)
    )

    print(f"[2/4] docker-compose.target-{args.id}.yml  →  création")
    if dry_run:
        print(f"      (dry-run) créerait {dest}")
        return

    dest.write_text(content, encoding="utf-8")
    print(f"      OK : {dest}")


# ── Étape 3 : start-v1.sh ─────────────────────────────────────────────────────

def _patch_start_sh(args: argparse.Namespace, dry_run: bool) -> None:
    """
    Insère un bloc elif dans start-v1.sh avant le marqueur [add-target:end].

    Si le marqueur est absent (installation antérieure), le script échoue avec
    un message d'erreur clair plutôt que de corrompre le fichier.
    """
    text = START_SH.read_text(encoding="utf-8")

    # Vérification : la target n'est pas déjà dans le script
    if f'"$TARGETS" == "{args.id}"' in text:
        print(
            f"WARN[3/4] start-v1.sh contient déjà un bloc pour '{args.id}' — ignoré.",
        )
        return

    if _START_SH_MARKER not in text:
        print(
            f"ERREUR : marqueur '{_START_SH_MARKER}' introuvable dans start-v1.sh.\n"
            f"         Ce marqueur doit être présent sur la ligne `fi` qui ferme le\n"
            f"         bloc TARGETS. Ajoutez-le manuellement puis relancez.",
            file=sys.stderr,
        )
        sys.exit(1)

    new_if = (
        f"if [[ \"$TARGETS\" == *\"{args.id}\"* ]]; then\n"
        f"  COMPOSE_FILES+=(-f docker-compose.target-{args.id}.yml)\n"
        f"  PROFILE_ARGS+=(--profile {args.id})\n"
        f"fi\n"
    )

    patched = text.replace(
        _START_SH_MARKER,
        new_if + _START_SH_MARKER,
    )

    print(f"[3/4] start-v1.sh  →  insertion du bloc if pour '{args.id}'")
    if dry_run:
        print(f"      (dry-run) insérerait avant le marqueur :")
        for line in new_if.splitlines():
            print(f"      {line}")
        return

    START_SH.write_text(patched, encoding="utf-8")
    print(f"      OK : {START_SH}")


# ── Étape 4 : generate-waf-configs.py ─────────────────────────────────────────

def _run_generate_configs(dry_run: bool) -> None:
    print("[4/4] generate-waf-configs.py  →  régénération des vhosts nginx")
    if dry_run:
        print("      (dry-run) lancerait : python3 scripts/generate-waf-configs.py")
        return

    result = subprocess.run(
        [sys.executable, str(GENERATE_SCRIPT),
         "--targets", str(TARGETS_YML),
         "--out", str(COMPOSE_VHOSTS_DIR)],
        capture_output=True,
        text=True,
    )
    for line in result.stdout.splitlines():
        print(f"      {line}")
    if result.returncode != 0:
        print(result.stderr, file=sys.stderr)
        print(
            "ERREUR : generate-waf-configs.py a échoué. "
            "Les modifications dans targets.yml sont valides mais les vhosts "
            "n'ont pas été générés. Corrigez l'erreur et relancez :\n"
            "  python3 scripts/generate-waf-configs.py",
            file=sys.stderr,
        )
        sys.exit(1)
    print("      OK")


# ── Récapitulatif final ───────────────────────────────────────────────────────

def _print_summary(args: argparse.Namespace, subnet_backend: str, subnet_baseline: str) -> None:
    print()
    print("=" * 60)
    print(f"Target '{args.id}' ajoutée avec succès.")
    print("=" * 60)
    print()
    print("Fichiers créés / modifiés :")
    print(f"  targets.yml                           ← nouvelle entrée")
    print(f"  docker-compose.target-{args.id}.yml")
    print(f"  start-v1.sh                           ← bloc if ajouté")
    print(f"  waf/conf.d/vhosts/vhost-{args.id}-modsec.conf")
    print(f"  waf/conf.d/vhosts/vhost-{args.id}-coraza.conf")
    print()
    print("Sous-réseaux attribués :")
    print(f"  backend  : {subnet_backend}  (waf-lab-backend-{args.id})")
    print(f"  baseline : {subnet_baseline}  (waf-lab-baseline-{args.id})")
    print()
    print("Prochaines étapes (sur la VM) :")
    print(f"  1. Charger l'image Docker :")
    print(f"       docker pull {args.image}:{args.version}")
    print(f"     (ou docker load si hors ligne)")
    print(f"  2. [OBLIGATOIRE] Démarrer la stack avec la nouvelle cible :")
    print(f"       ./start-v1.sh --targets {args.id}")
    print(f"     → Recrée le runner, qui relit targets.yml et autorise")
    print(f"       http://{args.id}-baseline:{args.port} dans sa whitelist.")
    print(f"     → Sans ce redémarrage, le chemin C (baseline) est rejeté")
    print(f"       silencieusement et les shots échouent côté comparaison.")
    print(f"  3. Vérifier que les conteneurs sont healthy :")
    print(f"       ./start-v1.sh --action ps")
    print(f"  4. Vérifier le routage WAF :")
    print(f'       curl -sk -H "Host: {args.id}" https://192.168.56.101/ -o /dev/null -w "HTTP:%{{http_code}}\\n"')
    print(f"  5. Vérifier l'API backend :")
    print(f"       curl -sk https://192.168.56.101/api/playground/targets | python3 -m json.tool")


# ── Point d'entrée ────────────────────────────────────────────────────────────

def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Ajoute une nouvelle application cible au WAF Playground.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Exemple :\n"
            "  python3 scripts/add-target.py \\\n"
            "      --id dvwa \\\n"
            '      --name "DVWA (Damn Vulnerable Web Application)" \\\n'
            "      --image vulnerables/web-dvwa \\\n"
            "      --port 80\n"
            "\n"
            "Exemple avec toutes les options :\n"
            "  python3 scripts/add-target.py \\\n"
            "      --id webgoat \\\n"
            '      --name "WebGoat" \\\n'
            "      --image webgoat/goat-and-wolf \\\n"
            "      --port 8080 \\\n"
            "      --version latest \\\n"
            '      --healthcheck "curl -sf http://127.0.0.1:8080/WebGoat/" \\\n'
            "      --dry-run"
        ),
    )
    p.add_argument(
        "--id",
        required=True,
        metavar="ID",
        help="Identifiant unique [a-z0-9-]+ (ex: dvwa, webgoat, metasploitable)",
    )
    p.add_argument(
        "--name",
        required=True,
        metavar="NOM",
        help='Nom affiché dans l\'UI (ex: "DVWA (Damn Vulnerable Web Application)")',
    )
    p.add_argument(
        "--image",
        required=True,
        metavar="IMAGE",
        help="Image Docker complète (ex: vulnerables/web-dvwa, webgoat/goat-and-wolf)",
    )
    p.add_argument(
        "--port",
        required=True,
        type=int,
        metavar="PORT",
        help="Port d'écoute de l'application à l'intérieur du conteneur (ex: 80, 8080)",
    )
    p.add_argument(
        "--version",
        default="latest",
        metavar="TAG",
        help="Tag de l'image Docker (défaut : latest)",
    )
    p.add_argument(
        "--healthcheck",
        default=None,
        metavar="CMD",
        help=(
            "Commande healthcheck (défaut : 'curl -sf http://127.0.0.1:{port}/'). "
            "Doit retourner 0 si l'application répond."
        ),
    )
    p.add_argument(
        "--default-path",
        default="/",
        metavar="PATH",
        help=(
            "Chemin pré-rempli dans l'UI Playground quand cette cible est sélectionnée "
            "(ex: /login.php, /rest/products/search?q=). Doit commencer par '/'. Défaut : '/'."
        ),
    )
    p.add_argument(
        "--tls-backend",
        action="store_true",
        default=False,
        help="L'application backend écoute en HTTPS (défaut : false, HTTP)",
    )
    p.add_argument(
        "--dry-run",
        action="store_true",
        default=False,
        help="Affiche ce qui serait fait sans modifier aucun fichier",
    )
    return p


def main() -> None:
    parser = _build_parser()
    args = parser.parse_args()

    # Healthcheck par défaut si non fourni
    if args.healthcheck is None:
        args.healthcheck = f"curl -sf http://127.0.0.1:{args.port}/"

    if args.dry_run:
        print("=== DRY-RUN : aucun fichier ne sera modifié ===")

    # Validation
    _validate_args(args)
    _check_not_duplicate(args.id)

    # Subnets
    subnet_backend, subnet_baseline = _find_next_subnets()
    print(f"Subnets attribués : backend={subnet_backend}  baseline={subnet_baseline}")

    # Les 4 opérations
    _add_to_targets_yml(args, args.dry_run)
    _create_compose_file(args, subnet_backend, subnet_baseline, args.dry_run)
    _patch_start_sh(args, args.dry_run)
    _run_generate_configs(args.dry_run)

    if not args.dry_run:
        _print_summary(args, subnet_backend, subnet_baseline)


if __name__ == "__main__":
    main()
