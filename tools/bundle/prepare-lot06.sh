#!/usr/bin/env bash
# tools/bundle/prepare-lot06.sh — Prépare le bundle de déploiement LOT-06
#
# Produit un archive tar.gz ciblée avec manifeste SHA-256 pour transfert
# hors ligne vers la VM (réseau host-only 192.168.56.x).
# Aucune reconstruction d'image ni accès git requis sur la VM.
#
# Usage :
#   ./tools/bundle/prepare-lot06.sh [--with-images] [--output DIR]
#
# Options :
#   --with-images   Inclure les images Docker sauvegardées (docker save).
#                   Peut ajouter plusieurs Go. Omis par défaut.
#   --output DIR    Répertoire de sortie (défaut : /tmp/waf-lot06-bundle).
#
# Prérequis :
#   - sha256sum disponible (coreutils).
#   - Docker accessible si --with-images.
#   - Exécuter depuis la racine du dépôt WAF-Playground.
#
# Sortie :
#   <output>/waf-lot06-YYYYMMDD.tar.gz
#   <output>/waf-lot06-YYYYMMDD.tar.gz.sha256
#   (et le répertoire de staging <output>/waf-lot06-YYYYMMDD/ pour inspection)

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/../../exploitation/lib/vm-ip.sh"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
TIMESTAMP="$(date -u +%Y%m%d)"
BUNDLE_NAME="waf-lot06-${TIMESTAMP}"

WITH_IMAGES=0
OUTPUT_DIR="/tmp/waf-lot06-bundle"
VM_IP="${VM_IP:-}"

while [[ $# -gt 0 ]]; do
    case "$1" in
        --with-images) WITH_IMAGES=1; shift ;;
        --output)      OUTPUT_DIR="$2"; shift 2 ;;
        *) echo "Option inconnue : $1" >&2; exit 1 ;;
    esac
done
vm_ip_load
vm_ip_validate

STAGING="${OUTPUT_DIR}/${BUNDLE_NAME}"

echo "=== prepare-lot06.sh === $(date -u +%Y%m%dT%H:%M:%SZ)"
echo "Dépôt    : $REPO_ROOT"
echo "Sortie   : ${OUTPUT_DIR}/${BUNDLE_NAME}.tar.gz"
echo "Images   : $([ $WITH_IMAGES -eq 1 ] && echo 'OUI' || echo 'non')"
echo ""

cd "$REPO_ROOT"

# Vérifier les prérequis
command -v sha256sum &>/dev/null || { echo "ERREUR: sha256sum requis" >&2; exit 1; }
if [ $WITH_IMAGES -eq 1 ]; then
    command -v docker &>/dev/null || { echo "ERREUR: docker requis pour --with-images" >&2; exit 1; }
fi

# Nettoyage préventif si staging existe déjà
rm -rf "$STAGING"
mkdir -p "$STAGING"

# ── 1. Fichiers source bind-montés dans docker-compose.lot-06.yml ────────────

echo "1/5  Copie des fichiers source (bind-mounts lot-06)..."

# Liste exhaustive des sources depuis docker-compose.lot-06.yml.
# Mise à jour si les bind-mounts changent.
SOURCE_FILES=(
    # Nouveaux modules LOT-06
    "src/backend/api/storage_guard.py"
    "src/backend/infrastructure/collector_worker.py"
    "src/backend/infrastructure/repositories/collector_poll.py"
    "src/backend/infrastructure/repositories/collector_recovery.py"
    "src/backend/infrastructure/repositories/observability_retention.py"
    "src/backend/infrastructure/repositories/storage_pressure.py"
    "src/backend/infrastructure/repositories/target_observations.py"
    "src/backend/infrastructure/repositories/telemetry_correlations.py"
    "src/backend/observability_import.py"
    "src/backend/observability_maintenance.py"
    # Nouvelles migrations Alembic LOT-06
    "src/backend/infrastructure/db/migrations/versions/1b2c3d4e5f60_link_test_executions_to_runs.py"
    "src/backend/infrastructure/db/migrations/versions/2c3d4e5f6071_run_backed_test_executions.py"
    "src/backend/infrastructure/db/migrations/versions/3d4e5f607182_freeze_orphaned_collection.py"
    # Fichiers backend modifiés LOT-06
    "src/backend/main.py"
    "src/backend/config/settings.py"
    "src/backend/api/middleware/audit.py"
    "src/backend/api/routers/campaigns.py"
    "src/backend/api/routers/checkpoints.py"
    "src/backend/api/routers/experiments.py"
    "src/backend/api/routers/health.py"
    "src/backend/api/routers/observability.py"
    "src/backend/api/routers/observations.py"
    "src/backend/api/schemas/checkpoints.py"
    "src/backend/infrastructure/db/models.py"
    "src/backend/infrastructure/db/session.py"
    "src/backend/infrastructure/repositories/collector_repository.py"
    "src/backend/infrastructure/repositories/run_repository.py"
    # Fichiers core modifiés LOT-06
    "src/core/services/metrics_engine.py"
    "src/core/services/report_generator.py"
    # SDK adaptateur modifié LOT-06
    "src/waf_sdk/adapter.py"
    "src/waf_sdk/adapters/coraza.py"
    "src/waf_sdk/adapters/generic_http.py"
    "src/waf_sdk/adapters/modsecurity.py"
    "src/waf_sdk/adapters/no_waf.py"
    "src/waf_sdk/errors.py"
    "src/waf_sdk/collector_events.py"
    # Script de démarrage
    "src/start-backend.sh"
    # Collecteur
    "collecteur/collecteur.py"
    # Target
    "targets/playground-target/src/target/app.py"
    "targets/playground-target/src/target/transmission.py"
    # LOT-05 : migration watchdog_incidents (déjà dans lot-05 compose, conservée)
    "src/backend/infrastructure/db/migrations/versions/f8b9c0d1e2f3_watchdog_incidents.py"
)

MISSING=0
for FILE in "${SOURCE_FILES[@]}"; do
    if [ ! -f "$REPO_ROOT/$FILE" ]; then
        echo "  [MANQUANT] $FILE"
        MISSING=$((MISSING+1))
    else
        DEST="$STAGING/files/$FILE"
        mkdir -p "$(dirname "$DEST")"
        cp "$REPO_ROOT/$FILE" "$DEST"
    fi
done

if [ "$MISSING" -gt 0 ]; then
    echo ""
    echo "ERREUR: $MISSING fichier(s) manquant(s) — vérifier que le worktree est complet" >&2
    exit 1
fi
echo "  ${#SOURCE_FILES[@]} fichiers copiés."

# ── 2. Fichiers Compose ──────────────────────────────────────────────────────

echo "2/5  Copie des fichiers Compose..."

COMPOSE_FILES=(
    "docker-compose.lot-04.yml"
    "docker-compose.lot-04.modsecurity.yml"
    "docker-compose.lot-04.coraza.yml"
    "docker-compose.lot-05.yml"
    "docker-compose.lot-05-chemin-a.yml"
    "docker-compose.lot-06.yml"
)

mkdir -p "$STAGING/compose"
for CF in "${COMPOSE_FILES[@]}"; do
    if [ -f "$REPO_ROOT/$CF" ]; then
        cp "$REPO_ROOT/$CF" "$STAGING/compose/$CF"
        echo "  + $CF"
    else
        echo "  [absent, ignoré] $CF"
    fi
done

# ── 3. Scripts de qualification et d'infrastructure ─────────────────────────

echo "3/5  Copie des scripts de qualification..."

mkdir -p "$STAGING/checks"
for CHKSCRIPT in \
    "infra/checks/check_isolation_lot06.sh" \
    "infra/checks/check_isolation_lot05.sh" \
    "infra/checks/check_isolation_lot04.sh" \
    "infra/checks/measure_watchdog_lot06.py" \
    "infra/checks/check_watchdog.sh"; do
    if [ -f "$REPO_ROOT/$CHKSCRIPT" ]; then
        cp "$REPO_ROOT/$CHKSCRIPT" "$STAGING/checks/$(basename "$CHKSCRIPT")"
        echo "  + $(basename "$CHKSCRIPT")"
    else
        echo "  [absent, ignoré] $CHKSCRIPT"
    fi
done

# Script iptables LOT-05 (règles réseau inchangées en LOT-06)
mkdir -p "$STAGING/infra/iptables"
if [ -f "$REPO_ROOT/infra/iptables/iptables-lot05.sh" ]; then
    cp "$REPO_ROOT/infra/iptables/iptables-lot05.sh" "$STAGING/infra/iptables/"
    echo "  + iptables-lot05.sh"
fi

# ── 4. Script de déploiement VM ──────────────────────────────────────────────

echo "4/5  Génération du script de déploiement VM..."

cat > "$STAGING/deploy-lot06.sh" <<'DEPLOY_SCRIPT'
#!/usr/bin/env bash
# deploy-lot06.sh — Déploiement LOT-06 sur VM WAF Playground
#
# À exécuter dans la VM après extraction du bundle :
#   tar -xzf waf-lot06-YYYYMMDD.tar.gz
#   cd waf-lot06-YYYYMMDD
#   sudo bash deploy-lot06.sh [--compose-waf modsecurity|coraza] [--repo-dir DIR]
#
# Prérequis VM :
#   - Docker et docker compose installés (hors ligne, déjà en place).
#   - Volumes waf-tls-lot04, waf-backend-data-lot04, waf-observations-lot04 existants.
#   - Réseaux waf_waf-lab-management, waf_waf-lab-ingress, waf_waf-lab-baseline existants.
#   - Variables RUNNER_API_TOKEN, WATCHDOG_ALERT_TOKEN exportées dans l'environnement.

set -euo pipefail

BUNDLE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="${WAF_REPO_DIR:-/home/waf-user/WAF-Playground}"
WAF_PROFILE="${WAF_COMPOSE_WAF:-modsecurity}"  # modsecurity | coraza

while [[ $# -gt 0 ]]; do
    case "$1" in
        --compose-waf) WAF_PROFILE="$2"; shift 2 ;;
        --repo-dir)    REPO_DIR="$2";    shift 2 ;;
        *) echo "Option inconnue : $1" >&2; exit 1 ;;
    esac
done

echo "=== deploy-lot06.sh === $(date -u +%Y%m%dT%H:%M:%SZ)"
echo "Bundle   : $BUNDLE_DIR"
echo "Repo VM  : $REPO_DIR"
echo "Profil   : $WAF_PROFILE"
echo ""

# ── Vérification du manifeste SHA-256 ────────────────────────────────────────

echo "1/5  Vérification du manifeste SHA-256..."
if [ -f "$BUNDLE_DIR/manifest.sha256" ]; then
    cd "$BUNDLE_DIR"
    if sha256sum --check manifest.sha256 --quiet 2>/dev/null; then
        echo "  Manifeste OK — toutes les sommes de contrôle concordent."
    else
        echo "ERREUR: le manifeste SHA-256 signale des divergences." >&2
        sha256sum --check manifest.sha256 2>&1 | grep FAILED || true
        exit 1
    fi
else
    echo "  [AVERTISSEMENT] manifest.sha256 absent — vérification ignorée"
fi

# ── Chargement des images Docker (si présentes dans le bundle) ───────────────

echo "2/5  Chargement des images Docker..."
if [ -d "$BUNDLE_DIR/images" ] && ls "$BUNDLE_DIR/images/"*.tar 2>/dev/null | head -1 >/dev/null; then
    for IMG_FILE in "$BUNDLE_DIR/images/"*.tar; do
        echo "  docker load < $(basename "$IMG_FILE")"
        docker load < "$IMG_FILE"
    done
else
    echo "  Aucune image dans le bundle — les images existantes seront utilisées."
    echo "  Vérifier que les images lot-04 sont présentes : docker images | grep lot-04"
fi

# ── Mise en place des fichiers source ────────────────────────────────────────

echo "3/5  Mise en place des fichiers source dans $REPO_DIR..."
if [ ! -d "$REPO_DIR" ]; then
    echo "ERREUR: répertoire dépôt absent : $REPO_DIR" >&2
    exit 1
fi

if [ -d "$BUNDLE_DIR/files" ]; then
    # Copie préservant les chemins relatifs depuis la racine du dépôt
    find "$BUNDLE_DIR/files" -type f | while read -r SRC; do
        REL="${SRC#"$BUNDLE_DIR/files/"}"
        DEST="$REPO_DIR/$REL"
        mkdir -p "$(dirname "$DEST")"
        cp "$SRC" "$DEST"
    done
    FILE_COUNT=$(find "$BUNDLE_DIR/files" -type f | wc -l)
    echo "  $FILE_COUNT fichiers placés."
else
    echo "  Aucun répertoire files/ dans le bundle."
fi

# Copier les fichiers Compose
if [ -d "$BUNDLE_DIR/compose" ]; then
    cp "$BUNDLE_DIR/compose/"*.yml "$REPO_DIR/" 2>/dev/null || true
    echo "  Fichiers Compose copiés."
fi

# Rendre les scripts exécutables
chmod +x "$REPO_DIR/infra/checks/"*.sh 2>/dev/null || true
chmod +x "$REPO_DIR/src/start-backend.sh" 2>/dev/null || true

# ── Déploiement Docker Compose ───────────────────────────────────────────────

echo "4/5  Déploiement Docker Compose LOT-06..."
cd "$REPO_DIR"

WAF_COMPOSE_FILE="docker-compose.lot-04.${WAF_PROFILE}.yml"
if [ ! -f "$WAF_COMPOSE_FILE" ]; then
    echo "ERREUR: fichier Compose WAF introuvable : $WAF_COMPOSE_FILE" >&2
    exit 1
fi

# --pull never --no-build : interdit le pull/rebuild en VM hors ligne (D-38)
docker compose \
    -f docker-compose.lot-04.yml \
    -f "$WAF_COMPOSE_FILE" \
    -f docker-compose.lot-05.yml \
    -f docker-compose.lot-06.yml \
    up -d \
    --pull never \
    --no-build \
    --remove-orphans

echo "  Compose démarré."

# ── Vérification de santé post-déploiement ───────────────────────────────────

echo "5/5  Vérification de santé (max 90 s)..."
MAX_WAIT=90; ELAPSED=0
while [ "$ELAPSED" -lt "$MAX_WAIT" ]; do
    sleep 5; ELAPSED=$((ELAPSED+5))
    UNHEALTHY=$(docker compose \
        -f docker-compose.lot-04.yml \
        -f "$WAF_COMPOSE_FILE" \
        -f docker-compose.lot-05.yml \
        -f docker-compose.lot-06.yml \
        ps --format json 2>/dev/null \
        | python3 -c "
import json,sys
lines=[l for l in sys.stdin.read().strip().splitlines() if l.strip()]
bad=[json.loads(l)['Name'] for l in lines
     if json.loads(l).get('Health') in ('unhealthy','starting') or json.loads(l).get('State')=='exited']
print(len(bad))
print('\n'.join(bad))" 2>/dev/null | head -1 || echo "0")
    if [ "${UNHEALTHY:-1}" = "0" ]; then
        echo "  Tous les services healthy."
        break
    fi
    echo "  Attente... (${ELAPSED}s / ${MAX_WAIT}s — services en démarrage)"
done

if [ "${UNHEALTHY:-1}" != "0" ]; then
    echo ""
    echo "AVERTISSEMENT: certains services pas encore healthy après ${MAX_WAIT}s."
    echo "Vérifier avec : docker compose -f docker-compose.lot-04.yml -f $WAF_COMPOSE_FILE -f docker-compose.lot-05.yml -f docker-compose.lot-06.yml ps"
fi

echo ""
echo "=== Déploiement LOT-06 terminé ==="
echo "Lancer la qualification : sudo bash checks/check_isolation_lot06.sh --vm-ip ${VM_IP:?VM_IP non défini}"
DEPLOY_SCRIPT

chmod +x "$STAGING/deploy-lot06.sh"

# ── 5. Images Docker (optionnel) ─────────────────────────────────────────────

if [ $WITH_IMAGES -eq 1 ]; then
    echo "5/5  Sauvegarde des images Docker..."
    mkdir -p "$STAGING/images"

    IMAGES=(
        "waf-playground-backend:lot-04"
        "waf-playground-collecteur:lot-04"
        "waf-playground-runner:lot-04"
        "waf-playground-target:lot-04"
        "waf-playground-waf:lot-04"
        "waf-playground-frontend-nginx:lot-04"
    )

    for IMG in "${IMAGES[@]}"; do
        SAFE_NAME="${IMG//[:\/]/-}"
        OUT="$STAGING/images/${SAFE_NAME}.tar"
        if docker image inspect "$IMG" &>/dev/null 2>&1; then
            echo "  docker save $IMG → $(basename "$OUT")"
            docker save "$IMG" -o "$OUT"
        else
            echo "  [absent, ignoré] $IMG"
        fi
    done
else
    echo "5/5  Images Docker ignorées (ajouter --with-images pour les inclure)."
fi

# ── Manifeste SHA-256 ────────────────────────────────────────────────────────

echo ""
echo "Génération du manifeste SHA-256..."
cd "$STAGING"
find . -type f ! -name "manifest.sha256" | sort | xargs sha256sum > manifest.sha256
echo "  $(wc -l < manifest.sha256) entrée(s) dans le manifeste."

# ── Archive finale ────────────────────────────────────────────────────────────

ARCHIVE="${OUTPUT_DIR}/${BUNDLE_NAME}.tar.gz"
echo ""
echo "Création de l'archive..."
cd "$OUTPUT_DIR"
tar -czf "$ARCHIVE" "$BUNDLE_NAME/"
ARCHIVE_SHA="${ARCHIVE}.sha256"
sha256sum "$(basename "$ARCHIVE")" > "$ARCHIVE_SHA"

ARCHIVE_SIZE=$(du -sh "$ARCHIVE" | cut -f1)
echo ""
echo "══════════════════════════════════════════════════════"
echo "BUNDLE PRÊT"
echo "Archive : $ARCHIVE ($ARCHIVE_SIZE)"
echo "SHA-256 : $(cat "$ARCHIVE_SHA")"
echo ""
echo "Transfert vers la VM :"
echo "  scp $ARCHIVE waf-user@${VM_IP}:~/"
echo "  scp $ARCHIVE_SHA waf-user@${VM_IP}:~/"
echo ""
echo "Sur la VM :"
echo "  sha256sum --check $(basename "$ARCHIVE_SHA")"
echo "  tar -xzf $(basename "$ARCHIVE")"
echo "  cd $BUNDLE_NAME"
echo "  sudo bash deploy-lot06.sh"
echo "══════════════════════════════════════════════════════"
