#!/usr/bin/env bash
# start.sh — WAF Playground, hôte Debian Linux
# Démarre la VM et vérifie l'isolation avant tout démarrage de composant vulnérable.
# Usage : start.sh [--vm <nom>] [--dry-run]
# Codes de retour : 0 = succès, 1 = échec, 2 = environnement incompatible
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INFRA_DIR="$(cd "${SCRIPT_DIR}/../.." && pwd)"
LOG_DIR="${INFRA_DIR}/../docs/preuves"
LOG_FILE="${LOG_DIR}/start-$(date +%Y%m%d-%H%M%S).log"

VM_NAME="waf-playground"
DRY_RUN=0

usage() {
    echo "Usage: $0 [--vm <nom>] [--dry-run]" >&2
    exit 2
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --vm)       VM_NAME="$2"; shift 2 ;;
        --dry-run)  DRY_RUN=1; shift ;;
        -h|--help)  usage ;;
        *) echo "Option inconnue : $1" >&2; usage ;;
    esac
done

mkdir -p "$LOG_DIR"

log() {
    local level="$1"; shift
    local ts; ts=$(date --iso-8601=seconds)
    echo "${ts} [${level}] $*" | tee -a "$LOG_FILE"
}

if [[ $DRY_RUN -eq 1 ]]; then
    log "DRY-RUN" "Actions prévues :"
    log "DRY-RUN" "  1. Vérifier check_isolation_host.sh → 0"
    log "DRY-RUN" "  2. Démarrer VM ${VM_NAME} en mode headless"
    log "DRY-RUN" "  3. Démarrer watchdog en arrière-plan"
    exit 0
fi

if ! command -v vboxmanage >/dev/null 2>&1; then
    log "ERROR" "vboxmanage introuvable."
    exit 2
fi

# --- Contrôle d'isolation avant démarrage ---
CHECK_SCRIPT="${INFRA_DIR}/checks/check_isolation_host.sh"
if [[ ! -x "$CHECK_SCRIPT" ]]; then
    log "ERROR" "check_isolation_host.sh introuvable : ${CHECK_SCRIPT}"
    exit 1
fi

log "INFO" "Contrôle d'isolation avant démarrage"
if ! "$CHECK_SCRIPT" --vm "$VM_NAME" 2>&1 | tee -a "$LOG_FILE"; then
    log "FAIL" "Isolation non confirmée — démarrage annulé (fail-closed)"
    exit 1
fi
log "PASS" "Isolation confirmée"

# --- État actuel de la VM ---
STATE=$(vboxmanage showvminfo "$VM_NAME" 2>/dev/null | grep "^State:" | sed 's/^State:[[:space:]]*//')
log "INFO" "État VM : ${STATE}"

if echo "$STATE" | grep -qi "running"; then
    log "INFO" "VM déjà en cours d'exécution"
    exit 0
fi

# --- Démarrage VM ---
log "INFO" "Démarrage VM '${VM_NAME}' en mode headless"
vboxmanage startvm "$VM_NAME" --type headless 2>&1 | tee -a "$LOG_FILE"
log "INFO" "VM démarrée"

# --- Démarrage watchdog ---
WATCHDOG="${INFRA_DIR}/checks/check_watchdog.sh"
if [[ -x "$WATCHDOG" ]]; then
    log "INFO" "Démarrage watchdog en arrière-plan (interval: 30s)"
    nohup "$WATCHDOG" --vm "$VM_NAME" >> "$LOG_DIR/watchdog-$(date +%Y%m%d).log" 2>&1 &
    WATCHDOG_PID=$!
    log "INFO" "Watchdog PID : ${WATCHDOG_PID}"
else
    log "WARN" "Watchdog introuvable : ${WATCHDOG}"
fi

log "INFO" "VM '${VM_NAME}' démarrée. Accès depuis le navigateur hôte : http://192.168.56.x (port host-only défini dans la configuration VM)"
exit 0
