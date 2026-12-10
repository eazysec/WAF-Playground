#!/usr/bin/env bash
# diagnose.sh — WAF Playground, hôte Debian Linux
# Diagnostique l'environnement et identifie les problèmes courants.
# Usage : diagnose.sh [--vm <nom>]
# Codes de retour : 0 = pas de problème bloquant, 1 = au moins un problème bloquant détecté
set -uo pipefail

VM_NAME="waf-playground"

while [[ $# -gt 0 ]]; do
    case "$1" in
        --vm) VM_NAME="$2"; shift 2 ;;
        *) shift ;;
    esac
done

FAIL=0
WARN=0

check() {
    local label="$1"; shift
    local status="$1"; shift
    local detail="$*"
    if [[ "$status" == "PASS" ]]; then
        echo "[PASS] ${label} | ${detail}"
    elif [[ "$status" == "WARN" ]]; then
        echo "[WARN] ${label} | ${detail}"
        WARN=1
    else
        echo "[FAIL] ${label} | ${detail}"
        FAIL=1
    fi
}

echo "=== Diagnostic WAF Playground — $(date --iso-8601=seconds) ==="
echo ""

# --- VirtualBox ---
echo "--- VirtualBox ---"
if command -v vboxmanage >/dev/null 2>&1; then
    VER=$(vboxmanage --version)
    if [[ "${VER:0:1}" == "7" ]]; then
        check "VirtualBox version" "PASS" "${VER}"
    else
        check "VirtualBox version" "WARN" "${VER} (7.x recommandé)"
    fi
else
    check "VirtualBox installé" "FAIL" "vboxmanage introuvable. Installer VirtualBox 7.x."
fi

# --- Modules noyau ---
echo ""
echo "--- Modules noyau ---"
for mod in vboxdrv vboxnetflt vboxnetadp; do
    if lsmod | grep -q "^${mod}"; then
        check "Module ${mod}" "PASS" "chargé"
    else
        check "Module ${mod}" "FAIL" "non chargé. Vérifier : sudo modprobe ${mod} ou relancer VirtualBox"
    fi
done

# --- DKMS ---
echo ""
echo "--- DKMS ---"
if command -v dkms >/dev/null 2>&1; then
    DKMS_STATUS=$(dkms status 2>/dev/null | grep -i vbox || echo "(aucun module vbox)")
    if echo "$DKMS_STATUS" | grep -qi "installed"; then
        check "DKMS vbox" "PASS" "${DKMS_STATUS}"
    elif echo "$DKMS_STATUS" | grep -qi "aucun"; then
        check "DKMS vbox" "WARN" "Modules VirtualBox absents de DKMS — OK si installé hors DKMS"
    else
        check "DKMS vbox" "FAIL" "${DKMS_STATUS}"
    fi
else
    check "DKMS installé" "FAIL" "dkms introuvable. Installer : sudo apt install dkms"
fi

# --- Secure Boot ---
echo ""
echo "--- Secure Boot ---"
if command -v mokutil >/dev/null 2>&1; then
    SB_STATE=$(mokutil --sb-state 2>/dev/null)
    if echo "$SB_STATE" | grep -qi "enabled"; then
        check "Secure Boot" "WARN" "Actif — les modules VirtualBox doivent être signés via MOK. Voir infra/virtualbox/secure-boot.md"
    else
        check "Secure Boot" "PASS" "Inactif ou absent"
    fi
else
    check "mokutil" "WARN" "Absent — impossible de vérifier l'état Secure Boot"
fi

# --- Groupe vboxusers ---
echo ""
echo "--- Utilisateur ---"
if groups "$USER" | grep -q vboxusers; then
    check "Groupe vboxusers" "PASS" "Utilisateur ${USER} dans le groupe vboxusers"
else
    check "Groupe vboxusers" "FAIL" "Utilisateur ${USER} absent du groupe vboxusers. Exécuter : sudo usermod -aG vboxusers ${USER} && se reconnecter"
fi

# --- Réseau host-only ---
echo ""
echo "--- Réseau host-only ---"
if ip link show vboxnet0 >/dev/null 2>&1; then
    IP=$(ip addr show vboxnet0 | grep "inet " | awk '{print $2}' || echo "(pas d'IP)")
    check "Interface vboxnet0" "PASS" "Présente — IP : ${IP}"
else
    check "Interface vboxnet0" "FAIL" "Absente — exécuter setup.sh ou créer manuellement avec vboxmanage hostonlyif"
fi

# --- nftables ---
echo ""
echo "--- nftables ---"
if command -v nft >/dev/null 2>&1; then
    if nft list table inet waf_host_isolation >/dev/null 2>&1; then
        check "Table nftables waf_host_isolation" "PASS" "Présente"
    else
        check "Table nftables waf_host_isolation" "FAIL" "Absente — règles d'isolation non appliquées. Exécuter setup.sh"
    fi
else
    check "nft" "FAIL" "nftables introuvable"
fi

# --- VM ---
echo ""
echo "--- VM '${VM_NAME}' ---"
if command -v vboxmanage >/dev/null 2>&1; then
    if vboxmanage showvminfo "$VM_NAME" >/dev/null 2>&1; then
        STATE=$(vboxmanage showvminfo "$VM_NAME" | grep "^State:" | sed 's/^State:[[:space:]]*//')
        NIC1=$(vboxmanage showvminfo "$VM_NAME" | grep "^NIC 1:" | sed 's/^NIC 1:[[:space:]]*//')
        check "VM présente" "PASS" "État : ${STATE}"
        if echo "$NIC1" | grep -qi "Host-only"; then
            check "NIC 1" "PASS" "HostOnly (${NIC1})"
        else
            check "NIC 1" "FAIL" "${NIC1} — attendu: HostOnly"
        fi
    else
        check "VM '${VM_NAME}'" "WARN" "Introuvable — pas encore créée ou nom différent"
    fi
fi

# --- Docker (hôte) ---
echo ""
echo "--- Docker (hôte, si présent) ---"
if command -v docker >/dev/null 2>&1; then
    if docker info >/dev/null 2>&1; then
        check "Docker hôte" "PASS" "Daemon actif"
    else
        check "Docker hôte" "WARN" "Daemon inactif"
    fi
else
    check "Docker hôte" "PASS" "Absent de l'hôte (normal — Docker est dans la VM)"
fi

# --- Résultat ---
echo ""
echo "========================================"
if [[ $FAIL -eq 1 ]]; then
    echo "[FAIL] Des problèmes bloquants ont été détectés — voir ci-dessus."
    exit 1
elif [[ $WARN -eq 1 ]]; then
    echo "[WARN] Des avertissements ont été relevés — voir ci-dessus."
    exit 0
else
    echo "[OK] Aucun problème détecté."
    exit 0
fi
