#!/usr/bin/env bash
# setup.sh — WAF Playground, hôte Debian Linux — Phase DEPLOY (D-19)
# Crée et configure la VM VirtualBox avec isolation stricte.
# Prérequis : bundle offline préparé (phase BUILD — voir offline/README.md).
# Usage : setup.sh [--vm <nom>] [--profile <minimal|recommande|confort>] [--dry-run]
# Codes de retour : 0 = succès, 1 = échec + message, 2 = environnement incompatible
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INFRA_DIR="$(cd "${SCRIPT_DIR}/../.." && pwd)"
LOG_DIR="${INFRA_DIR}/../docs/preuves"
LOG_FILE="${LOG_DIR}/setup-$(date +%Y%m%d-%H%M%S).log"

VM_NAME="waf-playground"
PROFILE="recommande"
DRY_RUN=0

# Profils de ressources (D-13)
declare -A PROFILE_CPUS=( [minimal]=2 [recommande]=4 [confort]=8 )
declare -A PROFILE_RAM=( [minimal]=4096 [recommande]=8192 [confort]=16384 )
declare -A PROFILE_DISK=( [minimal]=40960 [recommande]=61440 [confort]=102400 )

usage() {
    echo "Usage: $0 [--vm <nom>] [--profile minimal|recommande|confort] [--dry-run]" >&2
    echo "  --vm       Nom de la VM VirtualBox (défaut: waf-playground)" >&2
    echo "  --profile  Profil de ressources : minimal / recommande (défaut) / confort" >&2
    echo "  --dry-run  Afficher les actions prévues sans les exécuter" >&2
    exit 2
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --vm)       VM_NAME="$2"; shift 2 ;;
        --profile)  PROFILE="$2"; shift 2 ;;
        --dry-run)  DRY_RUN=1; shift ;;
        -h|--help)  usage ;;
        *) echo "Option inconnue : $1" >&2; usage ;;
    esac
done

if [[ ! "${PROFILE_CPUS[$PROFILE]+x}" ]]; then
    echo "[ERREUR] Profil inconnu : ${PROFILE}. Valeurs : minimal, recommande, confort" >&2
    exit 2
fi

CPUS="${PROFILE_CPUS[$PROFILE]}"
RAM_MB="${PROFILE_RAM[$PROFILE]}"
DISK_MB="${PROFILE_DISK[$PROFILE]}"

mkdir -p "$LOG_DIR"

log() {
    local level="$1"; shift
    local msg="$*"
    local ts; ts=$(date --iso-8601=seconds)
    echo "${ts} [${level}] ${msg}" | tee -a "$LOG_FILE"
}

confirm_action() {
    local question="$1"
    if [[ $DRY_RUN -eq 1 ]]; then
        log "DRY-RUN" "${question} → non exécuté"
        return 1
    fi
    echo ""
    echo "⚠️  Action réseau : ${question}"
    read -r -p "Confirmer ? [o/N] " resp
    if [[ ! "$resp" =~ ^[oO]$ ]]; then
        log "INFO" "Action annulée par l'utilisateur : ${question}"
        return 1
    fi
    return 0
}

# --- Vérifications préalables ---
log "INFO" "État de l'environnement avant configuration"
log "INFO" "  Profil       : ${PROFILE} (${CPUS} vCPU, ${RAM_MB} Mo RAM, ${DISK_MB} Mo disque)"
log "INFO" "  Nom VM       : ${VM_NAME}"

# VirtualBox
if ! command -v vboxmanage >/dev/null 2>&1; then
    log "ERROR" "vboxmanage introuvable. Installez VirtualBox 7.x avant d'exécuter ce script."
    exit 2
fi
VBOX_VERSION=$(vboxmanage --version)
log "INFO" "  VirtualBox   : ${VBOX_VERSION}"

# Groupe vboxusers
if ! groups "$USER" | grep -q vboxusers; then
    log "WARN" "L'utilisateur ${USER} n'est pas dans le groupe vboxusers."
    log "WARN" "Exécutez : sudo usermod -aG vboxusers ${USER} && se reconnecter"
    exit 2
fi
log "INFO" "  Groupe vboxusers : OK"

# RAM disponible (vérification grossière)
AVAILABLE_MB=$(($(grep MemAvailable /proc/meminfo | awk '{print $2}') / 1024))
log "INFO" "  RAM disponible : ${AVAILABLE_MB} Mo | RAM VM : ${RAM_MB} Mo"
if [[ $AVAILABLE_MB -lt $RAM_MB ]]; then
    log "ERROR" "RAM disponible (${AVAILABLE_MB} Mo) < RAM VM requise (${RAM_MB} Mo) pour le profil ${PROFILE}"
    exit 2
fi

# VM déjà existante
if vboxmanage showvminfo "$VM_NAME" >/dev/null 2>&1; then
    log "WARN" "La VM '${VM_NAME}' existe déjà."
    log "WARN" "Pour réinstaller proprement : exécutez uninstall.sh puis relancez setup.sh"
    exit 1
fi

if [[ $DRY_RUN -eq 1 ]]; then
    log "DRY-RUN" "Actions prévues :"
    log "DRY-RUN" "  1. Créer réseau host-only vboxnet0 si absent"
    log "DRY-RUN" "  2. Créer VM ${VM_NAME} (${CPUS} vCPU, ${RAM_MB} Mo, ${DISK_MB} Mo)"
    log "DRY-RUN" "  3. Attacher 1 seul adaptateur HostOnly (vboxnet0)"
    log "DRY-RUN" "  4. Désactiver USB, clipboard, dossiers partagés"
    log "DRY-RUN" "  5. Ajouter règles nftables waf_host_isolation"
    log "DRY-RUN" "  6. Exécuter check_isolation_host.sh → 0"
    exit 0
fi

# --- Réseau host-only ---
HOSTONLY_EXISTS=$(vboxmanage list hostonlyifs 2>/dev/null | grep -c "vboxnet0" || true)
if [[ "$HOSTONLY_EXISTS" -eq 0 ]]; then
    log "INFO" "Interface vboxnet0 absente — État: à créer → Cible: 192.168.56.0/24"
    if confirm_action "Créer l'interface host-only vboxnet0 (192.168.56.0/24)"; then
        vboxmanage hostonlyif create 2>&1 | tee -a "$LOG_FILE"
        vboxmanage hostonlyif ipconfig vboxnet0 --ip 192.168.56.1 --netmask 255.255.255.0 2>&1 | tee -a "$LOG_FILE"
        log "INFO" "Interface vboxnet0 créée : 192.168.56.1/24"
    fi
else
    log "INFO" "Interface vboxnet0 déjà présente"
fi

# --- Création VM ---
log "INFO" "Création VM '${VM_NAME}'"
vboxmanage createvm \
    --name "$VM_NAME" \
    --ostype "Ubuntu_64" \
    --register \
    2>&1 | tee -a "$LOG_FILE"

# Ressources
vboxmanage modifyvm "$VM_NAME" \
    --cpus "$CPUS" \
    --memory "$RAM_MB" \
    --vram 16 \
    --acpi on \
    --ioapic on \
    --hwvirtex on \
    --nested-hw-virt off \
    --audio-driver none \
    --clipboard-mode disabled \
    --draganddrop disabled \
    --usb off \
    --rtcuseutc on \
    2>&1 | tee -a "$LOG_FILE"
log "INFO" "Ressources configurées : ${CPUS} vCPU, ${RAM_MB} Mo, VRAM 16 Mo"

# Réseau : 1 seul adaptateur HostOnly, NICs 2-8 désactivés
vboxmanage modifyvm "$VM_NAME" \
    --nic1 hostonly \
    --hostonlyadapter1 vboxnet0 \
    --nic2 none \
    --nic3 none \
    --nic4 none \
    2>&1 | tee -a "$LOG_FILE"
log "INFO" "Réseau : NIC 1 = HostOnly (vboxnet0), NIC 2-4 = none"

# Disque
VM_BASEFOLDER=$(vboxmanage list systemproperties 2>/dev/null | grep "Default machine folder" | sed 's/.*: *//')
DISK_PATH="${VM_BASEFOLDER}/${VM_NAME}/${VM_NAME}.vdi"
vboxmanage createmedium disk \
    --filename "$DISK_PATH" \
    --size "$DISK_MB" \
    --format VDI \
    --variant Standard \
    2>&1 | tee -a "$LOG_FILE"

vboxmanage storagectl "$VM_NAME" --name "SATA" --add sata --bootable on 2>&1 | tee -a "$LOG_FILE"
vboxmanage storageattach "$VM_NAME" \
    --storagectl "SATA" --port 0 --device 0 \
    --type hdd --medium "$DISK_PATH" \
    2>&1 | tee -a "$LOG_FILE"

vboxmanage storagectl "$VM_NAME" --name "IDE Controller" --add ide 2>&1 | tee -a "$LOG_FILE"
log "INFO" "Disque créé : ${DISK_PATH} (${DISK_MB} Mo, allocation dynamique)"

# Boot
vboxmanage modifyvm "$VM_NAME" --boot1 dvd --boot2 disk --boot3 none 2>&1 | tee -a "$LOG_FILE"

# Dossiers partagés : aucun
log "INFO" "Dossiers partagés : aucun (désactivés)"

# --- Règles nftables hôte ---
log "INFO" "État nftables avant ajout — table waf_host_isolation :"
nft list tables 2>/dev/null | grep waf_host_isolation || log "INFO" "  (absente)"

NFT_CONF="/etc/nftables-waf-playground.conf"
NFT_CONTENT='table inet waf_host_isolation {
  chain forward_vboxnet {
    type filter hook forward priority filter + 10;
    iifname "vboxnet0" oifname != "vboxnet0" drop comment "WAF-Playground: no relay from host-only outward"
    iifname != "vboxnet0" oifname "vboxnet0" drop comment "WAF-Playground: no relay into host-only from outside"
  }
}'

if confirm_action "Ajouter les règles nftables waf_host_isolation (fichier : ${NFT_CONF})"; then
    echo "$NFT_CONTENT" | sudo tee "$NFT_CONF" >/dev/null
    sudo nft -f "$NFT_CONF"
    log "INFO" "Règles nftables appliquées"

    # Persistance via /etc/nftables.conf
    if [[ -f /etc/nftables.conf ]] && ! grep -q "waf-playground" /etc/nftables.conf; then
        echo "include \"${NFT_CONF}\"" | sudo tee -a /etc/nftables.conf >/dev/null
        log "INFO" "Persistance nftables ajoutée dans /etc/nftables.conf"
    fi

    # Vérification
    log "INFO" "État nftables après ajout :"
    nft list table inet waf_host_isolation | tee -a "$LOG_FILE"
fi

# --- Contrôle d'isolation ---
CHECK_SCRIPT="${INFRA_DIR}/checks/check_isolation_host.sh"
if [[ -x "$CHECK_SCRIPT" ]]; then
    log "INFO" "Exécution check_isolation_host.sh --vm ${VM_NAME}"
    if "$CHECK_SCRIPT" --vm "$VM_NAME" 2>&1 | tee -a "$LOG_FILE"; then
        log "PASS" "check_isolation_host retourne 0 — isolation confirmée"
    else
        log "FAIL" "check_isolation_host retourne non-0 — vérifier la configuration"
        exit 1
    fi
else
    log "WARN" "check_isolation_host.sh non trouvé ou non exécutable : ${CHECK_SCRIPT}"
fi

log "INFO" "Setup terminé. VM '${VM_NAME}' créée et isolée."
log "INFO" "Prochaine étape : monter l'ISO Ubuntu Server LTS (T-00-J) et installer l'OS."
log "INFO" "Log complet : ${LOG_FILE}"
exit 0
