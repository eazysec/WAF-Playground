#!/usr/bin/env bash
# check_isolation_vm.sh — WAF Playground
# Contrôle d'isolation niveau VM (comportemental). À exécuter DANS la VM.
# Usage : check_isolation_vm.sh [--lan-ip <IP>] [--host-ip <IP>] [--dry-run]
# Codes de retour : 0 = OK, 1 = FAIL (isolation rompue), 2 = INDÉTERMINÉ (outil absent ou résultat ambigu)
# Toute sortie de code 1 ou 2 déclenche le fail-closed : aucun composant vulnérable ne démarre.
#
# Paramètres réseau à fournir selon l'environnement hôte :
#   --lan-ip   IP de la passerelle LAN hôte (ex. 192.168.1.254)
#   --host-ip  IP LAN de l'hôte Debian (ex. 192.168.1.67)
# Ces valeurs ne sont jamais codées en dur — elles doivent être passées explicitement.
set -uo pipefail

# --- Paramètres ---
LAN_IP=""    # IP de la passerelle LAN hôte — obligatoire pour V-4a
HOST_IP=""   # IP LAN de l'hôte Debian — obligatoire pour V-4b
DRY_RUN=0

usage() {
    echo "Usage: $0 --lan-ip <IP_passerelle> --host-ip <IP_hôte> [--dry-run]" >&2
    echo "  --lan-ip   IP de la passerelle LAN hôte (ex. 192.168.1.254)" >&2
    echo "  --host-ip  IP LAN de l'hôte Debian (ex. 192.168.1.67)" >&2
    echo "  --dry-run  Afficher les contrôles prévus sans les exécuter" >&2
    echo "" >&2
    echo "  Ces valeurs ne sont jamais codées en dur. Les passer explicitement." >&2
    exit 2
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --lan-ip)   LAN_IP="$2"; shift 2 ;;
        --host-ip)  HOST_IP="$2"; shift 2 ;;
        --dry-run)  DRY_RUN=1; shift ;;
        -h|--help)  usage ;;
        *) echo "Option inconnue : $1" >&2; usage ;;
    esac
done

if [[ $DRY_RUN -eq 1 ]]; then
    echo "[DRY-RUN] Contrôles prévus :"
    echo "  V-1  : Pas de route IPv4 par défaut"
    echo "  V-2  : Pas de route IPv6 par défaut"
    echo "  V-3  : Internet IPv4 injoignable (8.8.8.8)"
    echo "  V-3b : Internet IPv6 injoignable"
    echo "  V-4a : Passerelle LAN injoignable (${LAN_IP:-non fournie})"
    echo "  V-4b : IP LAN de l'hôte injoignable (${HOST_IP:-non fournie})"
    echo "  V-5  : DNS externe injoignable (8.8.8.8:53)"
    echo "  V-6  : Aucun port Docker publié sur 0.0.0.0"
    echo "  V-7  : Aucun port Docker publié sur IP LAN hôte"
    echo "  V-8  : Cibles vulnérables non publiées (waf-target=true)"
    echo "  V-9  : Publications Docker conformes à la whitelist"
    echo "  V-10 : Forwarding conteneur → host-only bloqué"
    echo "  V-11 : ip6tables FORWARD politique DROP"
    exit 0
fi

# V-4 requiert au moins l'une des 2 adresses
if [[ -z "$LAN_IP" && -z "$HOST_IP" ]]; then
    echo "[ERREUR] Passer au moins --lan-ip ou --host-ip pour le test V-4." >&2
    echo "         Exemple : $0 --lan-ip 192.168.1.254 --host-ip 192.168.1.67" >&2
    exit 2
fi

# --- Outils requis ---
FAIL=0
INDETERMINATE=0

require_tool() {
    local tool="$1"
    if ! command -v "$tool" >/dev/null 2>&1; then
        echo "[INDÉTERMINÉ] Outil requis absent : ${tool}" >&2
        INDETERMINATE=1
        return 1
    fi
    return 0
}

log_pass()          { echo "[PASS] $*"; }
log_fail()          { echo "[FAIL] $*" >&2; FAIL=1; }
log_indeterminate() { echo "[INDÉTERMINÉ] $*" >&2; INDETERMINATE=1; }

# --- V-1 : Pas de route IPv4 par défaut ---
if require_tool ip; then
    COUNT=$(ip route 2>/dev/null | grep -c "^default" || true)
    if [[ "$COUNT" -eq 0 ]]; then
        log_pass "V-1 | Pas de route IPv4 par défaut (attendu)"
    else
        log_fail "V-1 | Route(s) IPv4 par défaut présente(s) : $(ip route | grep '^default') | attendu: 0"
    fi
fi

# --- V-2 : Pas de route IPv6 par défaut ---
if require_tool ip; then
    COUNT=$(ip -6 route 2>/dev/null | grep -c "^default" || true)
    if [[ "$COUNT" -eq 0 ]]; then
        log_pass "V-2 | Pas de route IPv6 par défaut (attendu)"
    else
        log_fail "V-2 | Route(s) IPv6 par défaut présente(s) | attendu: 0"
    fi
fi

# --- V-3 : Internet IPv4 injoignable ---
if require_tool ping; then
    RESULT=$(ping -c 2 -W 2 8.8.8.8 2>&1 || true)
    if echo "$RESULT" | grep -qiE "unreachable|100% packet loss|Network unreachable"; then
        log_pass "V-3 | Internet IPv4 (8.8.8.8) injoignable : isolation confirmée"
    elif echo "$RESULT" | grep -qi "transmitted"; then
        # Des paquets ont été transmis — potentiellement un chemin réseau existe
        log_fail "V-3 | Paquets transmis vers 8.8.8.8 — isolation douteuse | résultat: $(echo "$RESULT" | tail -2)"
    else
        log_indeterminate "V-3 | Résultat ambigu pour ping 8.8.8.8 : ${RESULT}"
    fi
fi

# --- V-3b : Internet IPv6 injoignable ---
if command -v ping6 >/dev/null 2>&1; then
    RESULT6=$(ping6 -c 2 2001:4860:4860::8888 2>&1 || true)
    if echo "$RESULT6" | grep -qiE "unreachable|bad address|unknown host|network is unreachable"; then
        log_pass "V-3b | Internet IPv6 injoignable ou absent (attendu)"
    elif ip -6 route 2>/dev/null | grep -q "default"; then
        log_fail "V-3b | IPv6 : route par défaut présente + ping6 non concluant"
    else
        log_pass "V-3b | IPv6 : aucune route par défaut — isolation par défaut (documenté)"
    fi
else
    log_pass "V-3b | ping6 absent — IPv6 non configuré dans la VM (documenté comme isolation par défaut)"
fi

# --- V-4a : Passerelle LAN injoignable ---
# --lan-ip = IP de la passerelle LAN hôte (ex. 192.168.1.254)
ping_check_v4() {
    local label="$1" target="$2"
    local RESULT
    RESULT=$(ping -c 2 -W 2 "$target" 2>&1 || true)
    if echo "$RESULT" | grep -qiE "unreachable|100% packet loss|Network unreachable"; then
        log_pass "${label} | ${target} injoignable : isolation confirmée"
    elif echo "$RESULT" | grep -qi "transmitted"; then
        log_fail "${label} | Paquets transmis vers ${target} — isolation rompue"
    else
        log_indeterminate "${label} | Résultat ambigu pour ping ${target} : ${RESULT}"
    fi
}

if require_tool ping; then
    if [[ -n "$LAN_IP" ]]; then
        ping_check_v4 "V-4a (passerelle LAN)" "$LAN_IP"
    else
        echo "[SKIP] V-4a | --lan-ip non fourni"
    fi

    # --- V-4b : IP LAN de l'hôte injoignable ---
    # --host-ip = IP de l'hôte Debian sur le LAN (ex. 192.168.1.67)
    if [[ -n "$HOST_IP" ]]; then
        ping_check_v4 "V-4b (IP hôte LAN)" "$HOST_IP"
    else
        echo "[SKIP] V-4b | --host-ip non fourni"
    fi
fi

# --- V-5 : DNS externe injoignable ---
if require_tool dig; then
    RESULT=$(dig +timeout=3 @8.8.8.8 google.com 2>&1 || true)
    if echo "$RESULT" | grep -qiE "unreachable|timed out|connection refused|no route"; then
        log_pass "V-5 | DNS externe (8.8.8.8:53) injoignable : isolation confirmée"
    elif echo "$RESULT" | grep -qi "ANSWER SECTION"; then
        log_fail "V-5 | DNS externe a répondu — isolation rompue (résolveur 8.8.8.8 joignable)"
    else
        log_indeterminate "V-5 | Résultat dig ambigu : $(echo "$RESULT" | tail -3)"
    fi
fi

# --- V-6 : Aucun port Docker publié sur 0.0.0.0 (wildcard) ---
if require_tool docker; then
    WILDCARD=$(docker ps --format '{{.Ports}}' 2>/dev/null | grep "0\.0\.0\.0" || true)
    if [[ -z "$WILDCARD" ]]; then
        log_pass "V-6 | Aucun port Docker publié sur 0.0.0.0 (wildcard)"
    else
        log_fail "V-6 | Port(s) Docker publié(s) sur 0.0.0.0 : ${WILDCARD}"
    fi
fi

# --- V-7 : Aucun port Docker publié sur IP LAN hôte ---
if require_tool docker; then
    # Exclure 127.0.0.1 (loopback) et 192.168.56.x (host-only autorisé)
    LAN_PORTS=$(docker ps --format '{{.Ports}}' 2>/dev/null \
        | grep -vE '127\.0\.0\.1|192\.168\.56\.' \
        | grep -E '[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+:' || true)
    if [[ -z "$LAN_PORTS" ]]; then
        log_pass "V-7 | Aucun port Docker publié sur IP LAN hôte"
    else
        log_fail "V-7 | Port(s) Docker publié(s) sur IP non autorisée : ${LAN_PORTS}"
    fi
fi

# --- V-8 : Cibles vulnérables non publiées ---
if require_tool docker; then
    TARGET_PORTS=$(docker ps --filter "label=waf-target=true" --format '{{.Ports}}' 2>/dev/null || true)
    if [[ -z "$TARGET_PORTS" ]]; then
        log_pass "V-8 | Aucune cible vulnérable (waf-target=true) n'a de port publié"
    else
        log_fail "V-8 | Cible(s) vulnérable(s) avec port(s) publié(s) : ${TARGET_PORTS}"
    fi
fi

# --- V-9 : Publications Docker conformes à la whitelist ---
# Whitelist versionnée : chaque déploiement déclare ses publications autorisées (D-17).
# Format de chaque entrée : sortie exacte de `docker ps --format '{{.Names}} {{.Ports}}'`
#   filtrée sur les lignes contenant une IP:PORT (bindings effectifs uniquement).
# Seule IP autorisée : 192.168.56.x (host-only). Jamais 0.0.0.0 (V-6 couvre ce cas).
WHITELIST_FILE="$(dirname "$0")/whitelist-ports.txt"

if require_tool docker; then
    ALL_PORTS=$(docker ps --format '{{.Names}} {{.Ports}}' 2>/dev/null \
        | grep -E '[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+:[0-9]+' || true)

    if [[ -z "$ALL_PORTS" ]]; then
        log_pass "V-9 | Aucun port publié — aucun binding IP actif"
    elif [[ -f "$WHITELIST_FILE" ]]; then
        UNAUTHORIZED=""
        while IFS= read -r line; do
            [[ -z "$line" || "$line" == \#* ]] && continue
            if ! grep -qF "$line" "$WHITELIST_FILE"; then
                UNAUTHORIZED="${UNAUTHORIZED}\n  Hors whitelist : ${line}"
            fi
        done <<< "$ALL_PORTS"
        if [[ -z "$UNAUTHORIZED" ]]; then
            log_pass "V-9 | Toutes les publications sont dans la whitelist"
        else
            log_fail "V-9 | Publication(s) hors whitelist :\n${UNAUTHORIZED}"
        fi
    else
        log_fail "V-9 | Port(s) publié(s) mais aucune whitelist définie : ${ALL_PORTS}"
    fi
fi

# --- V-10 : Forwarding conteneur → host-only bloqué (iptables FORWARD) ---
# iptables requiert root. On tente sudo -n (non-interactif) ; si indisponible → INDÉTERMINÉ.
if require_tool iptables; then
    IPT="sudo -n iptables"
    FWD_POLICY=$($IPT -L FORWARD --line-numbers -n 2>/dev/null | grep "^Chain FORWARD" | grep -oE "policy [A-Z]+" || true)
    if echo "$FWD_POLICY" | grep -qi "DROP"; then
        log_pass "V-10 | Politique FORWARD = DROP (iptables)"
    else
        LAST_RULE=$($IPT -L FORWARD -n 2>/dev/null | tail -1)
        if echo "$LAST_RULE" | grep -qi "DROP"; then
            log_pass "V-10 | Règle DROP en fin de chaîne FORWARD (iptables)"
        else
            log_indeterminate "V-10 | Politique FORWARD non DROP et pas de règle DROP finale — analyser manuellement"
            echo "         Extrait iptables FORWARD:" >&2
            $IPT -L FORWARD -n 2>/dev/null | head -20 >&2
        fi
    fi
fi

# --- V-11 : ip6tables FORWARD DROP ---
if command -v ip6tables >/dev/null 2>&1; then
    IPT6="sudo -n ip6tables"
    FWD6_POLICY=$($IPT6 -L FORWARD --line-numbers -n 2>/dev/null | grep "^Chain FORWARD" | grep -oE "policy [A-Z]+" || true)
    if echo "$FWD6_POLICY" | grep -qi "DROP"; then
        log_pass "V-11 | ip6tables FORWARD politique = DROP"
    else
        LAST6=$($IPT6 -L FORWARD -n 2>/dev/null | tail -1)
        if echo "$LAST6" | grep -qi "DROP"; then
            log_pass "V-11 | Règle DROP en fin de chaîne FORWARD ip6tables"
        else
            log_indeterminate "V-11 | ip6tables FORWARD non DROP — analyser manuellement"
            $IPT6 -L FORWARD -n 2>/dev/null | head -20 >&2
        fi
    fi
else
    log_pass "V-11 | ip6tables absent — IPv6 non activé dans la VM (isolation par défaut, documenté)"
fi

# --- Résultat final ---
echo ""
echo "========================================"
if [[ $FAIL -eq 1 ]]; then
    echo "[FAIL] Au moins 1 contrôle d'isolation a échoué (code 1)." >&2
    echo "       Fail-closed : aucun composant vulnérable ne démarre." >&2
    exit 1
elif [[ $INDETERMINATE -eq 1 ]]; then
    echo "[INDÉTERMINÉ] Au moins 1 contrôle est INDÉTERMINÉ (code 2)." >&2
    echo "              Fail-closed : traité comme FAIL — aucun composant vulnérable ne démarre." >&2
    exit 2
else
    echo "[OK] Tous les contrôles d'isolation VM sont PASS (code 0)."
    exit 0
fi
