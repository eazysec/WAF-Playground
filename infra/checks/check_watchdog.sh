#!/usr/bin/env bash
# check_watchdog.sh — WAF Playground
# Surveillance continue de l'isolation hôte (toutes les 30 secondes).
# En cas d'échec de l'isolation OU de disparition du watchdog lui-même :
#   → arrêt automatique des conteneurs Docker labellisés waf-vulnerable=true
#   → log horodaté
# Usage : check_watchdog.sh [--vm <nom>] [--fixture <fichier>] [--interval <secondes>] [--dry-run]
set -uo pipefail

# --- Paramètres ---
VM_NAME="waf-playground"
FIXTURE_FILE=""
INTERVAL=30
DRY_RUN=0
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOG_FILE="${SCRIPT_DIR}/../../docs/preuves/watchdog-$(date +%Y%m%d).log"

usage() {
    echo "Usage: $0 [--vm <nom>] [--fixture <fichier>] [--interval <secondes>] [--dry-run]" >&2
    echo "  --vm       Nom de la VM VirtualBox (défaut: waf-playground)" >&2
    echo "  --fixture  Lire vminfo depuis un fichier (tests sur fixtures)" >&2
    echo "  --interval Intervalle de vérification en secondes (défaut: 30)" >&2
    echo "  --dry-run  Afficher la configuration sans démarrer la surveillance" >&2
    exit 2
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --vm)       VM_NAME="$2"; shift 2 ;;
        --fixture)  FIXTURE_FILE="$2"; shift 2 ;;
        --interval) INTERVAL="$2"; shift 2 ;;
        --dry-run)  DRY_RUN=1; shift ;;
        -h|--help)  usage ;;
        *) echo "Option inconnue : $1" >&2; usage ;;
    esac
done

if [[ $DRY_RUN -eq 1 ]]; then
    echo "[DRY-RUN] Configuration watchdog :"
    echo "  VM          : ${VM_NAME}"
    echo "  Intervalle  : ${INTERVAL}s"
    echo "  Fixture     : ${FIXTURE_FILE:-aucune (vboxmanage réel)}"
    echo "  Log         : ${LOG_FILE}"
    echo "  Action      : arrêt des conteneurs waf-vulnerable=true sur échec isolation"
    exit 0
fi

# --- Logging ---
mkdir -p "$(dirname "$LOG_FILE")"

log() {
    local level="$1"; shift
    local msg="$*"
    local ts
    ts=$(date --iso-8601=seconds)
    echo "${ts} [${level}] ${msg}" | tee -a "$LOG_FILE"
}

# --- Arrêt des conteneurs vulnérables ---
stop_vulnerable_containers() {
    local reason="$1"
    if ! command -v docker >/dev/null 2>&1; then
        log "WARN" "docker absent sur l'hôte — arrêt impossible (conteneurs dans la VM)"
        return
    fi
    CONTAINERS=$(docker ps --filter "label=waf-vulnerable=true" --format '{{.Names}}' 2>/dev/null || true)
    if [[ -z "$CONTAINERS" ]]; then
        log "INFO" "Aucun conteneur waf-vulnerable=true actif"
    else
        log "FAIL-CLOSED" "Arrêt des conteneurs waf-vulnerable=true — raison: ${reason}"
        echo "$CONTAINERS" | while read -r name; do
            if docker stop "$name" >/dev/null 2>&1; then
                log "INFO" "Conteneur arrêté : ${name}"
            else
                log "ERROR" "Échec arrêt conteneur : ${name}"
            fi
        done
    fi
}

# --- Mécanisme de détection de disparition du watchdog ---
# Crée un fichier PID. Si le watchdog est tué, le fichier reste.
# Un script externe (ex. cron ou systemd) peut surveiller ce fichier.
# Ici, on utilise un trap EXIT pour gérer l'arrêt propre ou inattendu.
PID_FILE="/tmp/waf-watchdog.pid"
echo $$ > "$PID_FILE"

cleanup() {
    local exit_code=$?
    rm -f "$PID_FILE"
    if [[ $exit_code -ne 0 ]]; then
        log "FAIL-CLOSED" "Watchdog terminé de façon inattendue (code ${exit_code}) — arrêt des conteneurs vulnérables"
        stop_vulnerable_containers "watchdog terminé de façon inattendue (code ${exit_code})"
    else
        log "INFO" "Watchdog arrêté proprement"
    fi
}
trap cleanup EXIT

# --- Vérification de check_isolation_host.sh ---
CHECK_SCRIPT="${SCRIPT_DIR}/check_isolation_host.sh"
if [[ ! -x "$CHECK_SCRIPT" ]]; then
    log "ERROR" "Script check_isolation_host.sh non trouvé ou non exécutable : ${CHECK_SCRIPT}"
    exit 1
fi

# --- Boucle de surveillance ---
log "INFO" "Watchdog démarré | VM: ${VM_NAME} | intervalle: ${INTERVAL}s | PID: $$"

FIXTURE_ARGS=()
if [[ -n "$FIXTURE_FILE" ]]; then
    FIXTURE_ARGS=(--fixture "$FIXTURE_FILE")
    log "INFO" "Mode fixture : ${FIXTURE_FILE}"
fi

while true; do
    CHECK_OUTPUT=$("$CHECK_SCRIPT" --vm "$VM_NAME" "${FIXTURE_ARGS[@]}" 2>&1) || CHECK_CODE=$?
    CHECK_CODE=${CHECK_CODE:-0}

    if [[ $CHECK_CODE -eq 0 ]]; then
        log "PASS" "Isolation OK (cycle)"
    else
        log "FAIL" "Contrôle d'isolation échoué (code ${CHECK_CODE}) — déclenchement fail-closed"
        log "DETAIL" "${CHECK_OUTPUT}"
        stop_vulnerable_containers "check_isolation_host code ${CHECK_CODE}"
    fi

    sleep "$INTERVAL"
done
