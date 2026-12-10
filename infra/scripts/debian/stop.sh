#!/usr/bin/env bash
# stop.sh — WAF Playground, hôte Debian Linux
# Arrête proprement la VM (conteneurs d'abord, puis VM).
# Usage : stop.sh [--vm <nom>] [--force] [--dry-run]
# Codes de retour : 0 = succès, 1 = échec, 2 = environnement incompatible
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INFRA_DIR="$(cd "${SCRIPT_DIR}/../.." && pwd)"
LOG_DIR="${INFRA_DIR}/../docs/preuves"
LOG_FILE="${LOG_DIR}/stop-$(date +%Y%m%d-%H%M%S).log"

VM_NAME="waf-playground"
FORCE=0
DRY_RUN=0

usage() {
    echo "Usage: $0 [--vm <nom>] [--force] [--dry-run]" >&2
    echo "  --force   Arrêt forcé (poweroff) si l'arrêt propre échoue" >&2
    exit 2
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --vm)       VM_NAME="$2"; shift 2 ;;
        --force)    FORCE=1; shift ;;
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
    log "DRY-RUN" "  1. Arrêter le watchdog"
    log "DRY-RUN" "  2. Arrêter les conteneurs Docker waf-vulnerable=true"
    log "DRY-RUN" "  3. Arrêter la VM ${VM_NAME} (acpipowerbutton)"
    exit 0
fi

if ! command -v vboxmanage >/dev/null 2>&1; then
    log "ERROR" "vboxmanage introuvable."
    exit 2
fi

# --- Arrêt du watchdog ---
WATCHDOG_PID_FILE="/tmp/waf-watchdog.pid"
if [[ -f "$WATCHDOG_PID_FILE" ]]; then
    WATCHDOG_PID=$(cat "$WATCHDOG_PID_FILE")
    if kill -0 "$WATCHDOG_PID" 2>/dev/null; then
        kill "$WATCHDOG_PID" && log "INFO" "Watchdog (PID ${WATCHDOG_PID}) arrêté"
    fi
    rm -f "$WATCHDOG_PID_FILE"
fi

# --- Arrêt des conteneurs vulnérables ---
if command -v docker >/dev/null 2>&1; then
    CONTAINERS=$(docker ps --filter "label=waf-vulnerable=true" --format '{{.Names}}' 2>/dev/null || true)
    if [[ -n "$CONTAINERS" ]]; then
        log "INFO" "Arrêt des conteneurs waf-vulnerable=true"
        echo "$CONTAINERS" | xargs -r docker stop | tee -a "$LOG_FILE"
    fi
fi

# --- État VM ---
STATE=$(vboxmanage showvminfo "$VM_NAME" 2>/dev/null | grep "^State:" | sed 's/^State:[[:space:]]*//' || echo "introuvable")
log "INFO" "État VM avant arrêt : ${STATE}"

if echo "$STATE" | grep -qi "powered off\|aborted\|saved"; then
    log "INFO" "VM '${VM_NAME}' déjà à l'arrêt"
    exit 0
fi

# --- Arrêt propre ---
log "INFO" "Arrêt propre VM '${VM_NAME}' (acpipowerbutton)"
vboxmanage controlvm "$VM_NAME" acpipowerbutton 2>&1 | tee -a "$LOG_FILE" || true

# Attendre max 60 secondes
for i in $(seq 1 12); do
    sleep 5
    NEW_STATE=$(vboxmanage showvminfo "$VM_NAME" 2>/dev/null | grep "^State:" | sed 's/^State:[[:space:]]*//')
    if echo "$NEW_STATE" | grep -qi "powered off\|aborted"; then
        log "INFO" "VM arrêtée (état : ${NEW_STATE})"
        exit 0
    fi
    log "INFO" "Attente arrêt VM... (${i}/12 — état: ${NEW_STATE})"
done

# Arrêt forcé si demandé
if [[ $FORCE -eq 1 ]]; then
    log "WARN" "Arrêt propre échoué — arrêt forcé (poweroff)"
    vboxmanage controlvm "$VM_NAME" poweroff 2>&1 | tee -a "$LOG_FILE"
    log "INFO" "VM arrêtée de force"
    exit 0
fi

log "ERROR" "VM non arrêtée après 60s. Utilisez --force pour forcer l'arrêt."
exit 1
