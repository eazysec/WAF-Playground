#!/usr/bin/env bash
# scripts/deploy-frontend.sh — Compilation et déploiement du frontend en mode dev-frontend
#
# Usage :
#   scripts/deploy-frontend.sh [--build] [--reload-only]
#
#   --build        Compile le frontend avant de recharger nginx (défaut si dist/ absent ou invalide)
#   --reload-only  Recharge nginx sans recompiler (utile si dist/ a été mis à jour manuellement)
#
# Prérequis :
#   - node et npm disponibles sur la VM
#   - Le conteneur waf-frontend-nginx est démarré avec le bind mount (--dev-frontend)
#   - Le script est exécuté depuis le répertoire racine du dépôt, ou depuis n'importe où
#
# Garanties :
#   - dist/ n'est jamais modifié si la compilation échoue (swap atomique)
#   - Aucun fichier incohérent servi pendant la mise à jour (build dans dist.new/, puis mv)
#   - La dernière version fonctionnelle est conservée en cas d'échec
#
# Ce script NE gère PAS le démarrage du conteneur. Utiliser start-v1.sh --dev-frontend.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/../exploitation/lib/vm-ip.sh"
REPO_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
FRONTEND_DIR="${REPO_DIR}/src/frontend"
DIST_DIR="${FRONTEND_DIR}/dist"
DIST_NEW="${FRONTEND_DIR}/dist.new"
DIST_BAK="${FRONTEND_DIR}/dist.bak"

BUILD=0
RELOAD_ONLY=0
VM_IP="${VM_IP:-}"

# ── Parsing arguments ────────────────────────────────────────────────────────

while [[ $# -gt 0 ]]; do
  case "$1" in
    --build)       BUILD=1; shift ;;
    --reload-only) RELOAD_ONLY=1; shift ;;
    --help|-h)
      echo "Usage : $0 [--build] [--reload-only]"
      echo "  --build        Compile le frontend puis recharge nginx"
      echo "  --reload-only  Recharge nginx sans recompiler"
      exit 0 ;;
    *)
      echo "Option inconnue : $1" >&2
      echo "Usage : $0 [--build] [--reload-only]" >&2
      exit 1 ;;
  esac
done
vm_ip_load
vm_ip_validate

# Par défaut : build si dist/ absent ou invalide, reload-only si dist/ valide
if [[ "$RELOAD_ONLY" -eq 0 && "$BUILD" -eq 0 ]]; then
  if [[ ! -f "${DIST_DIR}/index.html" ]]; then
    echo "[deploy-frontend] dist/index.html absent — compilation forcée."
    BUILD=1
  else
    BUILD=1  # toujours compiler sauf --reload-only explicite
  fi
fi

# ── Vérification du conteneur ────────────────────────────────────────────────

if ! docker inspect waf-frontend-nginx >/dev/null 2>&1; then
  echo "ERREUR : le conteneur waf-frontend-nginx n'existe pas." >&2
  echo "         Démarrer la pile avec : ./start-v1.sh --dev-frontend" >&2
  exit 1
fi

CONTAINER_STATUS=$(docker inspect --format '{{.State.Status}}' waf-frontend-nginx 2>/dev/null || echo "absent")
if [[ "$CONTAINER_STATUS" != "running" ]]; then
  echo "ERREUR : le conteneur waf-frontend-nginx est dans l'état '${CONTAINER_STATUS}' (attendu : running)." >&2
  echo "         Démarrer la pile avec : ./start-v1.sh --dev-frontend" >&2
  exit 1
fi

# ── Compilation ───────────────────────────────────────────────────────────────

if [[ "$BUILD" -eq 1 ]]; then
  echo "[deploy-frontend] Compilation du frontend..."

  # Nettoyage d'un éventuel build partiel précédent
  rm -rf "${DIST_NEW}"

  cd "${FRONTEND_DIR}"

  # Compile dans dist.new/ — dist/ n'est pas touché tant que le build réussit
  if ! npm run build -- --outDir dist.new 2>&1; then
    rm -rf "${DIST_NEW}"
    echo "ERREUR : la compilation a échoué. dist/ inchangé — la version précédente reste active." >&2
    exit 1
  fi

  # Validation du résultat
  if [[ ! -f "${DIST_NEW}/index.html" ]]; then
    rm -rf "${DIST_NEW}"
    echo "ERREUR : dist.new/index.html absent après compilation. dist/ inchangé." >&2
    exit 1
  fi

  echo "[deploy-frontend] Compilation réussie ($(du -sh "${DIST_NEW}" | cut -f1))."

  # Swap atomique : dist.bak ← dist (si existe), dist ← dist.new
  if [[ -d "${DIST_DIR}" ]]; then
    mv "${DIST_DIR}" "${DIST_BAK}"
  fi
  mv "${DIST_NEW}" "${DIST_DIR}"

  echo "[deploy-frontend] dist/ mis à jour."
fi

# ── Rechargement nginx ────────────────────────────────────────────────────────

echo "[deploy-frontend] Rechargement nginx..."
if ! docker exec waf-frontend-nginx nginx -s reload 2>&1; then
  echo "ERREUR : nginx -s reload a échoué." >&2
  # Rollback si on vient de swapper
  if [[ "$BUILD" -eq 1 && -d "${DIST_BAK}" ]]; then
    mv "${DIST_DIR}" "${DIST_NEW}"
    mv "${DIST_BAK}" "${DIST_DIR}"
    echo "Rollback effectué : la version précédente a été restaurée dans dist/." >&2
    rm -rf "${DIST_NEW}"
  fi
  exit 1
fi

# Nettoyage du backup
rm -rf "${DIST_BAK}"

echo "[deploy-frontend] Déploiement terminé. Frontend disponible sur https://${VM_IP}"
