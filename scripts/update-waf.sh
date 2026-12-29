#!/usr/bin/env bash
# scripts/update-waf.sh — Mise à jour des moteurs WAF (ModSecurity, Coraza, CRS)
#
# Ce script patche les fichiers sources puis rebuid les images. Il n'implémente
# aucune logique dupliquée avec les Dockerfiles ni les scripts de qualification.
#
# Fichiers modifiés :
#   waf/Dockerfile.modsecurity         → ligne FROM owasp/modsecurity-crs:<tag>
#   waf/Dockerfile.coraza              → ARG CORAZA_VERSION, CRS_VERSION, NGINX_VERSION
#   src/waf_sdk/adapters/modsecurity.py → PRODUCT_VERSION, CRS_VERSION
#   src/waf_sdk/adapters/coraza.py      → PRODUCT_VERSION, CRS_VERSION
#
# Fichiers à inspecter manuellement après mise à jour :
#   waf/modsec-watcher.sh              → directives nginx/modsec sensibles à la version
#   waf/coraza-watcher.sh              → idem côté Coraza
#   waf/nginx-modsec.conf              → load_module, directives dépendantes de version
#   waf/nginx-coraza.conf              → idem
#   waf/coraza.conf                    → format SecRule (peut évoluer entre CRS majeurs)
#
# Usage :
#   scripts/update-waf.sh [--engine modsecurity|coraza|all]
#                         [--modsec-tag <tag>]
#                         [--modsec-engine-version <version>]
#                         [--coraza-version <version>]
#                         [--nginx-version <version>]
#                         [--crs-version <version>]
#                         [--dry-run] [--skip-build] [--skip-checks]
#
# Exemples :
#   # CRS 4.10.0 sur les 2 moteurs
#   scripts/update-waf.sh --crs-version 4.10.0 \
#       --modsec-tag 4.10.0-nginx-alpine-202501010000 \
#       --coraza-version 2.0.1
#
#   # ModSecurity seul, dry-run
#   scripts/update-waf.sh --engine modsecurity \
#       --modsec-tag 4.9.1-nginx-alpine-202501010000 \
#       --modsec-engine-version 3.0.13 \
#       --crs-version 4.9.1 \
#       --dry-run
#
# Codes de retour :
#   0  — succès
#   1  — erreur bloquante
#   2  — précondition manquante

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "$REPO_DIR"

# ── Paramètres par défaut ────────────────────────────────────────────────────

ENGINE="all"
MODSEC_TAG=""
MODSEC_ENGINE_VERSION=""
CORAZA_VERSION=""
NGINX_VERSION=""
CRS_VERSION=""
DRY_RUN=0
SKIP_BUILD=0
SKIP_CHECKS=0

# ── Parsing arguments ────────────────────────────────────────────────────────

while [[ $# -gt 0 ]]; do
  case "$1" in
    --engine)                ENGINE="$2"; shift 2 ;;
    --modsec-tag)            MODSEC_TAG="$2"; shift 2 ;;
    --modsec-engine-version) MODSEC_ENGINE_VERSION="$2"; shift 2 ;;
    --coraza-version)        CORAZA_VERSION="$2"; shift 2 ;;
    --nginx-version)         NGINX_VERSION="$2"; shift 2 ;;
    --crs-version)           CRS_VERSION="$2"; shift 2 ;;
    --dry-run)               DRY_RUN=1; shift ;;
    --skip-build)            SKIP_BUILD=1; shift ;;
    --skip-checks)           SKIP_CHECKS=1; shift ;;
    --help|-h)
      sed -n '/^# Usage/,/^# Codes/p' "$0" | head -n -2
      exit 0 ;;
    *)
      printf '[ERREUR] Option inconnue : %s\n' "$1" >&2
      exit 2 ;;
  esac
done

# ── Helpers ──────────────────────────────────────────────────────────────────

log()   { printf '[%s] %s\n' "$1" "$2"; }
phase() { echo ""; echo "── $* ──────────────────────────────────────────────"; }

# sed in-place portable (Linux : pas de suffixe requis)
sed_inplace() { sed -i "$@"; }

# Applique un patch sed uniquement si le motif est présent ; échoue si absent (détection de dérive)
patch_file() {
  local file="$1" pattern="$2" replacement="$3" desc="$4"
  if ! grep -qP "$pattern" "$file" 2>/dev/null; then
    if ! grep -q "$(echo "$pattern" | sed 's/\\.*//')" "$file" 2>/dev/null; then
      log "ERREUR" "Motif introuvable dans $file : $pattern"
      log "ERREUR" "Le fichier a peut-être déjà été mis à jour ou sa structure a changé."
      exit 1
    fi
  fi
  if [[ "$DRY_RUN" -eq 1 ]]; then
    log "DRY-RUN" "$desc → $file"
  else
    sed_inplace "s|${pattern}|${replacement}|" "$file"
    log "OK" "$desc → $file"
  fi
}

# ── Phase 0 — Validation ─────────────────────────────────────────────────────

phase "Phase 0 — Validation"

# Au moins 1 version fournie
if [[ -z "$MODSEC_TAG" && -z "$CORAZA_VERSION" && -z "$CRS_VERSION" && -z "$NGINX_VERSION" ]]; then
  log "ERREUR" "Aucun paramètre de version fourni. Exemple :"
  log "ERREUR" "  $0 --crs-version 4.10.0 --modsec-tag 4.10.0-nginx-alpine-202501010000 --coraza-version 2.0.1"
  exit 2
fi

case "$ENGINE" in
  modsecurity|coraza|all) ;;
  *) log "ERREUR" "--engine doit être modsecurity, coraza ou all"; exit 2 ;;
esac

# Cohérence : si ENGINE=modsecurity, --coraza-version sans effet (avertissement)
if [[ "$ENGINE" == "modsecurity" && -n "$CORAZA_VERSION" ]]; then
  log "WARN" "--coraza-version ignoré car --engine=modsecurity"
  CORAZA_VERSION=""
fi
if [[ "$ENGINE" == "coraza" && -n "$MODSEC_TAG" ]]; then
  log "WARN" "--modsec-tag ignoré car --engine=coraza"
  MODSEC_TAG=""
fi

# Fichiers cibles lisibles
DOCKERFILE_MODSEC="waf/Dockerfile.modsecurity"
DOCKERFILE_CORAZA="waf/Dockerfile.coraza"
SDK_MODSEC="src/waf_sdk/adapters/modsecurity.py"
SDK_CORAZA="src/waf_sdk/adapters/coraza.py"

for f in "$DOCKERFILE_MODSEC" "$DOCKERFILE_CORAZA" "$SDK_MODSEC" "$SDK_CORAZA"; do
  if [[ ! -r "$f" ]]; then
    log "ERREUR" "Fichier illisible : $f"
    exit 2
  fi
done

# Docker disponible (requis pour build et validation)
if [[ "$SKIP_BUILD" -eq 0 ]]; then
  if ! docker info >/dev/null 2>&1; then
    log "ERREUR" "Docker inaccessible (requis pour le build). Utiliser --skip-build pour ignorer."
    exit 2
  fi
fi

log "OK" "Validation — engine=${ENGINE} dry-run=${DRY_RUN} skip-build=${SKIP_BUILD} skip-checks=${SKIP_CHECKS}"

# ── Phase 1 — État du dépôt ───────────────────────────────────────────────────

phase "Phase 1 — État du dépôt git"

if git diff --quiet HEAD -- "$DOCKERFILE_MODSEC" "$DOCKERFILE_CORAZA" "$SDK_MODSEC" "$SDK_CORAZA" 2>/dev/null; then
  log "OK" "Fichiers cibles propres (pas de modifications non commitées)"
else
  log "WARN" "Des modifications non commitées existent sur les fichiers cibles."
  log "WARN" "Le diff post-patch sera moins lisible. Commiter ou stasher avant de continuer."
fi

# ── Phase 2 — Patch Dockerfiles ──────────────────────────────────────────────

phase "Phase 2 — Patch Dockerfiles"

# 2a. Dockerfile.modsecurity — ligne FROM
if [[ ("$ENGINE" == "modsecurity" || "$ENGINE" == "all") && -n "$MODSEC_TAG" ]]; then
  patch_file "$DOCKERFILE_MODSEC" \
    "^FROM owasp/modsecurity-crs:.*" \
    "FROM owasp/modsecurity-crs:${MODSEC_TAG}" \
    "FROM owasp/modsecurity-crs → ${MODSEC_TAG}"
elif [[ "$ENGINE" != "coraza" && -z "$MODSEC_TAG" ]]; then
  log "INFO" "Dockerfile.modsecurity : --modsec-tag non fourni, FROM inchangé"
fi

# 2b. Dockerfile.coraza — ARG CORAZA_VERSION
if [[ ("$ENGINE" == "coraza" || "$ENGINE" == "all") && -n "$CORAZA_VERSION" ]]; then
  patch_file "$DOCKERFILE_CORAZA" \
    "^ARG CORAZA_VERSION=.*" \
    "ARG CORAZA_VERSION=${CORAZA_VERSION}" \
    "ARG CORAZA_VERSION → ${CORAZA_VERSION}"
fi

# 2c. Dockerfile.coraza — ARG CRS_VERSION
if [[ ("$ENGINE" == "coraza" || "$ENGINE" == "all") && -n "$CRS_VERSION" ]]; then
  patch_file "$DOCKERFILE_CORAZA" \
    "^ARG CRS_VERSION=.*" \
    "ARG CRS_VERSION=${CRS_VERSION}" \
    "ARG CRS_VERSION → ${CRS_VERSION}"
fi

# 2d. Dockerfile.coraza — ARG NGINX_VERSION
if [[ ("$ENGINE" == "coraza" || "$ENGINE" == "all") && -n "$NGINX_VERSION" ]]; then
  patch_file "$DOCKERFILE_CORAZA" \
    "^ARG NGINX_VERSION=.*" \
    "ARG NGINX_VERSION=${NGINX_VERSION}" \
    "ARG NGINX_VERSION → ${NGINX_VERSION}"
fi

# ── Phase 3 — Patch SDK ───────────────────────────────────────────────────────

phase "Phase 3 — Patch constantes SDK"

# 3a. modsecurity.py — PRODUCT_VERSION (libmodsecurity3)
if [[ ("$ENGINE" == "modsecurity" || "$ENGINE" == "all") && -n "$MODSEC_ENGINE_VERSION" ]]; then
  patch_file "$SDK_MODSEC" \
    "PRODUCT_VERSION = \"[0-9][^\"]*\"" \
    "PRODUCT_VERSION = \"${MODSEC_ENGINE_VERSION}\"" \
    "modsecurity.py PRODUCT_VERSION → ${MODSEC_ENGINE_VERSION}"
elif [[ "$ENGINE" != "coraza" && -z "$MODSEC_ENGINE_VERSION" ]]; then
  log "INFO" "SDK modsecurity.py : --modsec-engine-version non fourni, PRODUCT_VERSION inchangé"
  log "INFO" "          Note : libmodsecurity3 version ≠ tag image. Fournir --modsec-engine-version si connue."
fi

# 3b. modsecurity.py — CRS_VERSION
if [[ ("$ENGINE" == "modsecurity" || "$ENGINE" == "all") && -n "$CRS_VERSION" ]]; then
  # Le fichier contient 2 occurrences de CRS_VERSION ; on cible la définition de classe (ligne sans self.)
  if [[ "$DRY_RUN" -eq 1 ]]; then
    log "DRY-RUN" "modsecurity.py CRS_VERSION → ${CRS_VERSION}"
  else
    sed_inplace "/^\s*CRS_VERSION = \"/s|\"[0-9][^\"]*\"|\"${CRS_VERSION}\"|" "$SDK_MODSEC"
    log "OK" "modsecurity.py CRS_VERSION → ${CRS_VERSION}"
  fi
fi

# 3c. coraza.py — PRODUCT_VERSION
if [[ ("$ENGINE" == "coraza" || "$ENGINE" == "all") && -n "$CORAZA_VERSION" ]]; then
  patch_file "$SDK_CORAZA" \
    "PRODUCT_VERSION = \"[0-9][^\"]*\"" \
    "PRODUCT_VERSION = \"${CORAZA_VERSION}\"" \
    "coraza.py PRODUCT_VERSION → ${CORAZA_VERSION}"
fi

# 3d. coraza.py — CRS_VERSION
if [[ ("$ENGINE" == "coraza" || "$ENGINE" == "all") && -n "$CRS_VERSION" ]]; then
  if [[ "$DRY_RUN" -eq 1 ]]; then
    log "DRY-RUN" "coraza.py CRS_VERSION → ${CRS_VERSION}"
  else
    sed_inplace "/^\s*CRS_VERSION = \"/s|\"[0-9][^\"]*\"|\"${CRS_VERSION}\"|" "$SDK_CORAZA"
    log "OK" "coraza.py CRS_VERSION → ${CRS_VERSION}"
  fi
fi

# ── Phase 4 — Diff ────────────────────────────────────────────────────────────

phase "Phase 4 — Diff des fichiers modifiés"

if [[ "$DRY_RUN" -eq 1 ]]; then
  log "DRY-RUN" "(dry-run : aucun fichier modifié, diff vide)"
else
  CHANGED_FILES=()
  for f in "$DOCKERFILE_MODSEC" "$DOCKERFILE_CORAZA" "$SDK_MODSEC" "$SDK_CORAZA"; do
    if ! git diff --quiet "$f" 2>/dev/null; then
      CHANGED_FILES+=("$f")
    fi
  done

  if [[ ${#CHANGED_FILES[@]} -eq 0 ]]; then
    log "INFO" "Aucun fichier modifié (versions identiques aux valeurs actuelles ?)"
  else
    echo ""
    git diff "${CHANGED_FILES[@]}"
    echo ""
    log "OK" "${#CHANGED_FILES[@]} fichier(s) modifié(s) : ${CHANGED_FILES[*]}"
  fi
fi

# ── Phase 5 — Signal directives sensibles ────────────────────────────────────

phase "Phase 5 — Vérification directives sensibles"

# Ces directives peuvent changer de syntaxe ou de comportement selon la version.
# Ce n'est pas automatisable : on affiche leur valeur actuelle pour inspection manuelle.
SENSITIVE_PATTERNS=(
  "SecAuditLog2:waf/modsec-watcher.sh"
  "SecRuleEngine:waf/modsec-watcher.sh"
  "coraza_rules_file:waf/nginx-coraza.conf"
  "load_module:waf/nginx-coraza.conf"
  "SecAction.*id:900001:waf/modsec-override-audit.conf"
)

WARN_MANUAL=0
for entry in "${SENSITIVE_PATTERNS[@]}"; do
  pattern="${entry%%:*}"
  file="${entry#*:}"
  if [[ -f "$file" ]] && grep -q "$pattern" "$file" 2>/dev/null; then
    log "INSPECT" "$file contient '$pattern' — à vérifier manuellement si la version change la syntaxe"
    WARN_MANUAL=1
  fi
done

if [[ "$WARN_MANUAL" -eq 1 ]]; then
  log "WARN" "Inspecter les fichiers ci-dessus avant de démarrer la pile mise à jour."
fi

# ── Phase 6 — Build images Docker ────────────────────────────────────────────

phase "Phase 6 — Build images Docker"

if [[ "$SKIP_BUILD" -eq 1 ]]; then
  log "INFO" "--skip-build : rebuild ignoré"
elif [[ "$DRY_RUN" -eq 1 ]]; then
  [[ "$ENGINE" == "modsecurity" || "$ENGINE" == "all" ]] && \
    log "DRY-RUN" "docker build -f waf/Dockerfile.modsecurity -t waf-playground-modsecurity:updated waf/"
  [[ "$ENGINE" == "coraza" || "$ENGINE" == "all" ]] && \
    log "DRY-RUN" "docker build -f waf/Dockerfile.coraza -t waf-playground-coraza:updated waf/"
else
  if [[ "$ENGINE" == "modsecurity" || "$ENGINE" == "all" ]]; then
    log "INFO" "Build waf-playground-modsecurity:updated ..."
    docker build \
      -f waf/Dockerfile.modsecurity \
      -t waf-playground-modsecurity:updated \
      waf/
    log "OK" "Image waf-playground-modsecurity:updated construite"
  fi

  if [[ "$ENGINE" == "coraza" || "$ENGINE" == "all" ]]; then
    log "INFO" "Build waf-playground-coraza:updated ..."
    docker build \
      -f waf/Dockerfile.coraza \
      -t waf-playground-coraza:updated \
      waf/
    log "OK" "Image waf-playground-coraza:updated construite"
  fi
fi

# ── Phase 7 — Validation nginx dans l'image ───────────────────────────────────

phase "Phase 7 — Validation config nginx dans l'image"

if [[ "$SKIP_BUILD" -eq 1 || "$DRY_RUN" -eq 1 ]]; then
  log "INFO" "Validation nginx ignorée (--skip-build ou --dry-run)"
else
  if [[ "$ENGINE" == "modsecurity" || "$ENGINE" == "all" ]]; then
    log "INFO" "nginx -t sur waf-playground-modsecurity:updated ..."
    if docker run --rm \
         --entrypoint="" \
         waf-playground-modsecurity:updated \
         nginx -t 2>&1 | grep -v "^$"; then
      log "OK" "Config nginx ModSecurity : valide"
    else
      log "WARN" "nginx -t a retourné des avertissements — vérifier manuellement"
    fi
  fi

  if [[ "$ENGINE" == "coraza" || "$ENGINE" == "all" ]]; then
    log "INFO" "nginx -t sur waf-playground-coraza:updated ..."
    if docker run --rm \
         --entrypoint="" \
         waf-playground-coraza:updated \
         sh -c 'nginx -t -c /tmp/nginx.conf 2>&1 || nginx -t 2>&1' \
         | grep -v "^$"; then
      log "OK" "Config nginx Coraza : valide"
    else
      log "WARN" "nginx -t a retourné des avertissements — vérifier manuellement"
    fi
  fi
fi

# ── Phase 8 — Checks d'isolation ────────────────────────────────────────────

phase "Phase 8 — Checks d'isolation"

CHECK_SCRIPT="${REPO_DIR}/infra/checks/check_isolation_lot04.sh"

if [[ "$SKIP_CHECKS" -eq 1 ]]; then
  log "INFO" "--skip-checks : checks d'isolation ignorés"
  log "INFO" "À exécuter manuellement une fois la pile démarrée :"
  log "INFO" "  bash ${CHECK_SCRIPT}"
elif [[ "$DRY_RUN" -eq 1 ]]; then
  log "DRY-RUN" "bash ${CHECK_SCRIPT}"
elif [[ ! -f "$CHECK_SCRIPT" ]]; then
  log "WARN" "check_isolation_lot04.sh introuvable : ${CHECK_SCRIPT}"
  log "WARN" "Lancer manuellement après démarrage de la pile."
else
  log "INFO" "Les checks d'isolation nécessitent une pile démarrée."
  log "INFO" "Démarrer d'abord la pile avec les nouvelles images, puis lancer :"
  log "INFO" "  ./start-v1.sh --waf ${ENGINE}"
  log "INFO" "  bash ${CHECK_SCRIPT}"
  log "INFO" "(checks non lancés automatiquement ici)"
fi

# ── Résumé ───────────────────────────────────────────────────────────────────

echo ""
echo "════════════════════════════════════════════════════════"
echo "  update-waf.sh — résumé"
echo ""
echo "  Moteur           : ${ENGINE}"
[[ -n "$MODSEC_TAG"            ]] && echo "  Dockerfile.modsecurity FROM → owasp/modsecurity-crs:${MODSEC_TAG}"
[[ -n "$MODSEC_ENGINE_VERSION" ]] && echo "  SDK modsecurity.py PRODUCT_VERSION → ${MODSEC_ENGINE_VERSION}"
[[ -n "$CORAZA_VERSION"        ]] && echo "  Dockerfile.coraza + SDK coraza.py → ${CORAZA_VERSION}"
[[ -n "$NGINX_VERSION"         ]] && echo "  Dockerfile.coraza NGINX_VERSION → ${NGINX_VERSION}"
[[ -n "$CRS_VERSION"           ]] && echo "  CRS_VERSION (Dockerfile + SDK) → ${CRS_VERSION}"
echo ""
if [[ "$DRY_RUN" -eq 0 && "$SKIP_BUILD" -eq 0 ]]; then
  echo "  Prochaines étapes :"
  echo ""
  echo "  1. Retagger les images pour le Compose actif :"
  if [[ "$ENGINE" == "modsecurity" || "$ENGINE" == "all" ]]; then
    # Récupère le tag courant dans le Compose lot-14
    CURRENT_TAG=$(grep "image: waf-playground-modsecurity:" docker-compose.lot-14.yml 2>/dev/null \
      | head -1 | sed 's/.*image: //' | tr -d ' ')
    echo "       docker tag waf-playground-modsecurity:updated ${CURRENT_TAG}"
  fi
  if [[ "$ENGINE" == "coraza" || "$ENGINE" == "all" ]]; then
    CURRENT_TAG_COR=$(grep "image: waf-playground-coraza:" docker-compose.lot-09.coraza.yml 2>/dev/null \
      | head -1 | sed 's/.*image: //' | tr -d ' ')
    echo "       docker tag waf-playground-coraza:updated ${CURRENT_TAG_COR:-waf-playground-coraza:lot-09}"
  fi
  echo ""
  echo "  2. Démarrer la pile et vérifier :"
  echo "       ./start-v1.sh --waf ${ENGINE}"
  echo "       curl -sk https://192.168.56.101/api/waf/config | python3 -m json.tool"
  echo ""
  echo "  3. Rejouer un payload de test (SQLi) et vérifier le verdict"
  echo ""
  echo "  4. Lancer les checks d'isolation :"
  echo "       bash infra/checks/check_isolation_lot04.sh"
  echo ""
  echo "  5. Commiter les fichiers modifiés :"
  echo "       git add waf/Dockerfile.modsecurity waf/Dockerfile.coraza"
  echo "       git add src/waf_sdk/adapters/modsecurity.py src/waf_sdk/adapters/coraza.py"
  echo "       git commit -m 'chore(waf): mise à jour moteurs — CRS ${CRS_VERSION:-inchangé}'"
fi
echo "════════════════════════════════════════════════════════"
