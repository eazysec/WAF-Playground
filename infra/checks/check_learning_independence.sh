#!/usr/bin/env bash
# Vérifie que le moteur technique ne dépend pas du patrimoine pédagogique (learning/).
# Principe : learning/ est un consommateur des capacités du moteur, le moteur l'ignore.
# Ce contrôle peut être exécuté depuis la VM ou depuis l'hôte.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
SRC="$REPO_ROOT/src"
EXIT_CODE=0

echo "=== check_learning_independence.sh ==="
echo "Dépôt : $REPO_ROOT"
echo ""

# G-LEARN-1 : aucun fichier de src/ ne référence le répertoire learning/
echo "--- G-LEARN-1 : src/ ne référence pas learning/ ---"
if find "$SRC" -type f \( -name "*.py" -o -name "*.ts" -o -name "*.tsx" -o -name "*.js" \) \
     -exec grep -l "learning/" {} + 2>/dev/null | grep -q .; then
  echo "FAIL : des fichiers de src/ référencent learning/"
  find "$SRC" -type f \( -name "*.py" -o -name "*.ts" -o -name "*.tsx" -o -name "*.js" \) \
       -exec grep -l "learning/" {} +
  EXIT_CODE=1
else
  echo "PASS"
fi

# G-LEARN-2 : aucun Dockerfile ne COPYe depuis learning/
echo ""
echo "--- G-LEARN-2 : Dockerfiles ne copient pas depuis learning/ ---"
if find "$REPO_ROOT" -name "Dockerfile*" -not -path "*/learning/*" \
     -exec grep -l "COPY.*learning/" {} + 2>/dev/null | grep -q .; then
  echo "FAIL : des Dockerfiles copient depuis learning/"
  find "$REPO_ROOT" -name "Dockerfile*" -not -path "*/learning/*" \
       -exec grep -l "COPY.*learning/" {} +
  EXIT_CODE=1
else
  echo "PASS"
fi

# G-LEARN-3 : learning/ n'est pas monté dans les fichiers Compose actifs
echo ""
echo "--- G-LEARN-3 : Compose ne monte pas learning/ ---"
if find "$REPO_ROOT" -maxdepth 2 -name "docker-compose*.yml" \
     -exec grep -l "learning/" {} + 2>/dev/null | grep -q .; then
  echo "FAIL : des fichiers Compose montent learning/"
  find "$REPO_ROOT" -maxdepth 2 -name "docker-compose*.yml" \
       -exec grep -l "learning/" {} +
  EXIT_CODE=1
else
  echo "PASS"
fi

echo ""
if [ "$EXIT_CODE" -eq 0 ]; then
  echo "=== PASS — le moteur technique est indépendant de learning/ ==="
else
  echo "=== FAIL — dépendances détectées, corriger avant clôture du lot ==="
fi

exit "$EXIT_CODE"
