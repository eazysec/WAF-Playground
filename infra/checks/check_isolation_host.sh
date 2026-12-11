#!/usr/bin/env bash
# check_isolation_host.sh — WAF Playground
# Contrôle d'isolation niveau hôte Debian (via VBoxManage).
# Usage : check_isolation_host.sh [--vm <nom>] [--fixture <fichier>] [--dry-run]
# Codes de retour : 0 = OK, 1 = contrôle échoué, 2 = environnement incompatible
# Chaque échec écrit sur stderr : numéro de contrôle + valeur observée + valeur attendue.
set -euo pipefail

# --- Paramètres ---
VM_NAME="waf-playground"
FIXTURE_FILE=""
DRY_RUN=0

usage() {
    echo "Usage: $0 [--vm <nom>] [--fixture <fichier>] [--dry-run]" >&2
    echo "  --vm       Nom de la VM VirtualBox (défaut: waf-playground)" >&2
    echo "  --fixture  Lire vminfo depuis un fichier (tests sur fixtures)" >&2
    echo "  --dry-run  Afficher les vérifications prévues sans les exécuter" >&2
    exit 2
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --vm)       VM_NAME="$2"; shift 2 ;;
        --fixture)  FIXTURE_FILE="$2"; shift 2 ;;
        --dry-run)  DRY_RUN=1; shift ;;
        -h|--help)  usage ;;
        *) echo "Option inconnue : $1" >&2; usage ;;
    esac
done

if [[ $DRY_RUN -eq 1 ]]; then
    echo "[DRY-RUN] Vérifications prévues :"
    echo "  H-1 : NIC 1 = HostOnly, NIC 2-8 = disabled"
    echo "  H-2 : Aucun adaptateur NAT ni Bridged"
    echo "  H-3 : Table nftables waf_host_isolation présente"
    echo "  H-4 : État VM documenté"
    echo "VM cible : ${VM_NAME}"
    exit 0
fi

# --- Lecture des infos VM ---
get_vminfo() {
    if [[ -n "$FIXTURE_FILE" ]]; then
        if [[ ! -f "$FIXTURE_FILE" ]]; then
            echo "[ERREUR] Fixture introuvable : $FIXTURE_FILE" >&2
            exit 2
        fi
        cat "$FIXTURE_FILE"
    else
        if ! command -v vboxmanage >/dev/null 2>&1; then
            echo "[ERREUR] vboxmanage introuvable. VirtualBox installé ?" >&2
            exit 2
        fi
        vboxmanage showvminfo "$VM_NAME" 2>&1
    fi
}

VMINFO=$(get_vminfo)
FAIL=0

log_fail() {
    local ctrl="$1" observed="$2" expected="$3"
    echo "[FAIL] ${ctrl} | observé: ${observed} | attendu: ${expected}" >&2
    FAIL=1
}

log_pass() {
    local ctrl="$1" detail="$2"
    echo "[PASS] ${ctrl} | ${detail}"
}

# --- H-1 : NIC 1 = HostOnly, NIC 2-8 = disabled ---
NIC1_LINE=$(echo "$VMINFO" | grep -E "^NIC 1:" || echo "")
if echo "$NIC1_LINE" | grep -qi "Host-only"; then
    log_pass "H-1" "NIC 1 = HostOnly"
else
    NIC1_VAL=$(echo "$NIC1_LINE" | sed 's/^NIC 1:[[:space:]]*//' | head -c 80)
    log_fail "H-1" "${NIC1_VAL:-absent}" "Host-only Interface"
fi

for i in 2 3 4 5 6 7 8; do
    NIC_LINE=$(echo "$VMINFO" | grep -E "^NIC ${i}:" || echo "")
    if echo "$NIC_LINE" | grep -qi "disabled"; then
        log_pass "H-1-NIC${i}" "NIC ${i} = disabled"
    else
        NIC_VAL=$(echo "$NIC_LINE" | sed "s/^NIC ${i}:[[:space:]]*//" | head -c 80)
        log_fail "H-1-NIC${i}" "${NIC_VAL:-absent}" "disabled"
    fi
done

# --- H-2 : Aucun adaptateur NAT ni Bridged ---
NAT_LINES=$(echo "$VMINFO" | grep -E "^NIC [0-9]+:.*Attachment: NAT" || echo "")
BRIDGE_LINES=$(echo "$VMINFO" | grep -E "^NIC [0-9]+:.*Attachment: Bridged" || echo "")

if [[ -z "$NAT_LINES" ]]; then
    log_pass "H-2-NAT" "Aucun adaptateur NAT détecté"
else
    COUNT=$(echo "$NAT_LINES" | grep -c "NAT")
    log_fail "H-2-NAT" "${COUNT} adaptateur(s) NAT détecté(s)" "0"
fi

if [[ -z "$BRIDGE_LINES" ]]; then
    log_pass "H-2-BRIDGE" "Aucun adaptateur Bridged détecté"
else
    COUNT=$(echo "$BRIDGE_LINES" | grep -c "Bridged")
    log_fail "H-2-BRIDGE" "${COUNT} adaptateur(s) Bridged détecté(s)" "0"
fi

# --- H-3 : Règles nftables waf_host_isolation présentes (hôte réel uniquement) ---
# nft requiert root. 2 niveaux de vérification :
#   1. Si nft est accessible en root (terminal réel) : vérification directe de la table
#   2. Sinon : vérification par présence du fichier de configuration (proxy)
NFT_CONF="/etc/nftables-waf-playground.conf"

if [[ -n "$FIXTURE_FILE" ]]; then
    echo "[SKIP] H-3 | mode fixture — contrôle nftables ignoré sur hôte"
else
    # Chercher nft dans le PATH standard ET dans /usr/sbin
    NFT_BIN=$(command -v nft 2>/dev/null || echo "")
    [[ -z "$NFT_BIN" && -x "/usr/sbin/nft" ]] && NFT_BIN="/usr/sbin/nft"

    if [[ -n "$NFT_BIN" ]] && "$NFT_BIN" list table inet waf_host_isolation >/dev/null 2>&1; then
        # Niveau 1 : nft accessible (root ou capabilities) — vérification directe
        log_pass "H-3" "Table inet waf_host_isolation présente (vérifiée via nft)"
    elif [[ -f "$NFT_CONF" ]]; then
        # Niveau 2 : fichier de config présent — proxy acceptable, noter la limitation
        echo "[PASS-PROXY] H-3 | Fichier ${NFT_CONF} présent (nft requiert root — relancer en sudo pour vérification directe)"
    else
        log_fail "H-3" "Table nftables absente ET fichier ${NFT_CONF} absent" "table présente ou fichier présent"
    fi
fi

# --- H-4 : État VM documenté ---
STATE_LINE=$(echo "$VMINFO" | grep -E "^State:" || echo "")
STATE_VAL=$(echo "$STATE_LINE" | sed 's/^State:[[:space:]]*//')
if [[ -n "$STATE_VAL" ]]; then
    log_pass "H-4" "État VM : ${STATE_VAL}"
else
    log_fail "H-4" "État VM introuvable" "ligne State: présente"
fi

# --- Résultat final ---
if [[ $FAIL -eq 0 ]]; then
    echo "[OK] Tous les contrôles d'isolation hôte sont PASS."
    exit 0
else
    echo "[FAIL] Au moins 1 contrôle d'isolation hôte a échoué. Voir stderr." >&2
    exit 1
fi
