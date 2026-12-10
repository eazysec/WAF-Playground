#!/usr/bin/env bash
# uninstall.sh — WAF Playground, hôte Debian Linux
# Supprime la VM et nettoie les règles nftables.
# Usage : uninstall.sh [--vm <nom>] [--dry-run]
# Codes de retour : 0 = succès (ou déjà absent — idempotent), 1 = échec, 2 = environnement incompatible
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INFRA_DIR="$(cd "${SCRIPT_DIR}/../.." && pwd)"
LOG_DIR="${INFRA_DIR}/../docs/preuves"
LOG_FILE="${LOG_DIR}/uninstall-$(date +%Y%m%d-%H%M%S).log"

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
    log "DRY-RUN" "  1. Arrêter la VM '${VM_NAME}' si en cours d'exécution"
    log "DRY-RUN" "  2. Supprimer la VM et ses fichiers associés"
    log "DRY-RUN" "  3. Supprimer la table nftables waf_host_isolation"
    log "DRY-RUN" "  4. Supprimer /etc/nftables-waf-playground.conf"
    exit 0
fi

if ! command -v vboxmanage >/dev/null 2>&1; then
    log "ERROR" "vboxmanage introuvable."
    exit 2
fi

# --- Confirmation obligatoire ---
VM_INFO=$(vboxmanage showvminfo "$VM_NAME" 2>/dev/null || echo "")
if [[ -z "$VM_INFO" ]]; then
    log "INFO" "VM '${VM_NAME}' introuvable — rien à désinstaller (idempotent)"
else
    echo ""
    echo "⚠️  DÉSINSTALLATION : suppression définitive de la VM '${VM_NAME}' et de ses fichiers."
    echo "   Cette action est irréversible."
    read -r -p "Tapez le nom de la VM pour confirmer ('${VM_NAME}') : " resp
    if [[ "$resp" != "$VM_NAME" ]]; then
        log "INFO" "Désinstallation annulée par l'utilisateur"
        exit 0
    fi
fi

# --- Arrêt watchdog ---
WATCHDOG_PID_FILE="/tmp/waf-watchdog.pid"
if [[ -f "$WATCHDOG_PID_FILE" ]]; then
    WATCHDOG_PID=$(cat "$WATCHDOG_PID_FILE")
    kill "$WATCHDOG_PID" 2>/dev/null && log "INFO" "Watchdog arrêté"
    rm -f "$WATCHDOG_PID_FILE"
fi

# --- Arrêt VM si en cours ---
if vboxmanage showvminfo "$VM_NAME" >/dev/null 2>&1; then
    STATE=$(vboxmanage showvminfo "$VM_NAME" | grep "^State:" | sed 's/^State:[[:space:]]*//')
    log "INFO" "État VM : ${STATE}"
    if ! echo "$STATE" | grep -qi "powered off\|aborted\|saved"; then
        log "INFO" "Arrêt forcé de la VM"
        vboxmanage controlvm "$VM_NAME" poweroff 2>&1 | tee -a "$LOG_FILE" || true
        sleep 3
    fi

    # Suppression VM et fichiers
    log "INFO" "Suppression de la VM '${VM_NAME}' et de ses fichiers"
    vboxmanage unregistervm "$VM_NAME" --delete 2>&1 | tee -a "$LOG_FILE"
    log "INFO" "VM supprimée"
else
    log "INFO" "VM '${VM_NAME}' absente — déjà supprimée"
fi

# --- Nettoyage nftables ---
NFT_CONF="/etc/nftables-waf-playground.conf"

if nft list table inet waf_host_isolation >/dev/null 2>&1; then
    sudo nft delete table inet waf_host_isolation
    nft list tables | grep waf_host_isolation && {
        log "ERROR" "Table nftables toujours présente après suppression"
        exit 1
    } || log "INFO" "Table nftables waf_host_isolation supprimée"
else
    log "INFO" "Table nftables waf_host_isolation absente — rien à nettoyer"
fi

if [[ -f "$NFT_CONF" ]]; then
    sudo rm -f "$NFT_CONF"
    log "INFO" "Fichier nftables supprimé : ${NFT_CONF}"
fi

# Retirer l'include de /etc/nftables.conf
if [[ -f /etc/nftables.conf ]] && grep -q "waf-playground" /etc/nftables.conf; then
    sudo sed -i '/waf-playground/d' /etc/nftables.conf
    log "INFO" "Include waf-playground retiré de /etc/nftables.conf"
fi

log "INFO" "Désinstallation terminée."
exit 0
