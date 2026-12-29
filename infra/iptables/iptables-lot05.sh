#!/usr/bin/env bash
# iptables-lot05.sh — Règles de filtrage réseau pour la qualification LOT-05
#
# Applique les règles nécessaires aux contrôles G4-5 (FORWARD container → Internet)
# et V-LOT03-5 (INPUT SSH container → hôte VM). Idempotent : chaque règle n'est
# insérée que si elle n'est pas déjà présente.
#
# Usage (sur la VM, avec sudo) :
#   sudo bash infra/iptables/iptables-lot05.sh
#
# Prérequis : connaître le nom du réseau Docker (variable DOCKER_BRIDGE ou
# détecté automatiquement depuis le projet Compose).
#
# Codes de sortie :
#   0 — règles en place (nouvellement insérées ou déjà présentes)
#   1 — erreur

set -euo pipefail

COMPOSE_PROJECT="${WAF_COMPOSE_PROJECT:-waf}"

# ---------------------------------------------------------------------------
# Prérequis : module br_netfilter + bridge-nf-call-iptables
#
# Sans br_netfilter, le trafic entre conteneurs sur le même bridge Linux est
# commuté en L2 et ne traverse pas la chaîne FORWARD de netfilter. Les règles
# iptables (DOCKER-USER, FORWARD) ne s'appliquent donc pas au trafic
# intra-bridge, ce qui rend impossible le blocage target → waf (G4-8).
# ---------------------------------------------------------------------------
if ! lsmod | grep -q "^br_netfilter"; then
    modprobe br_netfilter
    echo "[INFO] Module br_netfilter chargé"
else
    echo "[INFO] Module br_netfilter déjà présent"
fi

BNF_VAL=$(sysctl -n net.bridge.bridge-nf-call-iptables 2>/dev/null || echo "0")
if [ "$BNF_VAL" != "1" ]; then
    sysctl -w net.bridge.bridge-nf-call-iptables=1 >/dev/null
    echo "[INFO] net.bridge.bridge-nf-call-iptables=1 activé"
else
    echo "[INFO] net.bridge.bridge-nf-call-iptables déjà à 1"
fi

# ---------------------------------------------------------------------------
# Détection du bridge Docker associé au projet Compose
# ---------------------------------------------------------------------------
DOCKER_BRIDGE=""
NETWORK_NAME="${COMPOSE_PROJECT}_default"

if docker network inspect "$NETWORK_NAME" >/dev/null 2>&1; then
    DOCKER_BRIDGE=$(docker network inspect "$NETWORK_NAME" \
        --format '{{range .Options}}{{if eq (index . "com.docker.network.bridge.name") ""}}{{end}}{{end}}' 2>/dev/null || echo "")
    if [ -z "$DOCKER_BRIDGE" ]; then
        DOCKER_BRIDGE=$(docker network inspect "$NETWORK_NAME" \
            --format '{{index .Options "com.docker.network.bridge.name"}}' 2>/dev/null || echo "")
    fi
fi

if [ -z "$DOCKER_BRIDGE" ]; then
    # Fallback : construire le nom du bridge depuis l'ID réseau (toujours br-{12chars}).
    # N'utilise pas ip link show pour éviter de capturer les veth qui mentionnent le bridge
    # dans leur description (mauvais grep → variable multi-lignes → ip addr show échoue).
    DOCKER_BRIDGE=$(docker network ls --filter "name=${COMPOSE_PROJECT}" --format '{{.ID}}' \
        | head -1 | xargs -I{} sh -c 'echo "br-$(echo {} | cut -c1-12)"' 2>/dev/null || echo "")
fi

if [ -z "$DOCKER_BRIDGE" ]; then
    # Dernier recours : prendre le premier bridge br-* trouvé
    DOCKER_BRIDGE=$(ip link show 2>/dev/null | awk '/br-[0-9a-f]{12}/{gsub(/:$/,"",$2); print $2; exit}' || echo "")
fi

if [ -z "$DOCKER_BRIDGE" ]; then
    echo "[ERREUR] Impossible de trouver le bridge Docker pour le projet '${COMPOSE_PROJECT}'" >&2
    exit 1
fi

# Sous-réseau Docker associé au bridge
DOCKER_SUBNET=$(ip addr show "$DOCKER_BRIDGE" 2>/dev/null \
    | awk '/inet /{print $2; exit}' || echo "")

if [ -z "$DOCKER_SUBNET" ]; then
    echo "[ERREUR] Impossible de lire le sous-réseau du bridge $DOCKER_BRIDGE" >&2
    exit 1
fi

echo "[INFO] Bridge Docker détecté : $DOCKER_BRIDGE  (sous-réseau : $DOCKER_SUBNET)"

# ---------------------------------------------------------------------------
# Règle 1 — FORWARD : conteneur → Internet (nftables via iptables wrapper)
#
# Bloque tout trafic sortant depuis le sous-réseau Docker vers l'extérieur.
# Nécessaire pour que G4-5 (preuve causale FORWARD) soit mesurable.
#
# Vérifie d'abord si la règle est déjà présente (idempotence).
# ---------------------------------------------------------------------------
RULE1_CHECK=$(iptables -C FORWARD -s "$DOCKER_SUBNET" ! -d "$DOCKER_SUBNET" -j DROP 2>&1 || echo "ABSENT")
if echo "$RULE1_CHECK" | grep -q "ABSENT"; then
    iptables -I FORWARD 1 -s "$DOCKER_SUBNET" ! -d "$DOCKER_SUBNET" -j DROP
    echo "[AJOUT] FORWARD DROP : $DOCKER_SUBNET → hors-réseau Docker"
else
    echo "[DÉJÀ PRÉSENTE] FORWARD DROP : $DOCKER_SUBNET → hors-réseau Docker"
fi

# ---------------------------------------------------------------------------
# Règle 2 — INPUT SSH : conteneur → port 22 de l'hôte VM (iptables-legacy)
#
# Bloque l'accès SSH depuis les conteneurs Docker vers l'hôte de la VM.
# Nécessaire pour V-LOT03-5.
#
# Note : iptables (wrapper nftables) n'est pas efficace pour le trafic
# container→hôte sur INPUT dans certaines configurations kernel — utiliser
# iptables-legacy pour garantir l'effet.
# ---------------------------------------------------------------------------
LEGACY_CMD="iptables-legacy"
if ! command -v iptables-legacy >/dev/null 2>&1; then
    echo "[AVERT] iptables-legacy absent — tentative avec iptables pour la règle SSH INPUT"
    LEGACY_CMD="iptables"
fi

RULE2_CHECK=$($LEGACY_CMD -C INPUT -s "$DOCKER_SUBNET" -p tcp --dport 22 -j DROP 2>&1 || echo "ABSENT")
if echo "$RULE2_CHECK" | grep -q "ABSENT"; then
    $LEGACY_CMD -I INPUT 1 -s "$DOCKER_SUBNET" -p tcp --dport 22 -j DROP
    echo "[AJOUT] INPUT DROP SSH ($LEGACY_CMD) : $DOCKER_SUBNET → :22"
else
    echo "[DÉJÀ PRÉSENTE] INPUT DROP SSH ($LEGACY_CMD) : $DOCKER_SUBNET → :22"
fi

# ---------------------------------------------------------------------------
# Règle 3 — DOCKER-USER : target → waf NEW connexions bloquées (stateful)
#
# Target et WAF partagent waf-lab-backend (et d'autres réseaux). WAF doit
# pouvoir initier des connexions vers target (G5-1), mais target ne doit pas
# initier de connexions vers WAF (G4-8).
# La règle conntrack ctstate NEW bloque uniquement les connexions initiées par
# target, sans affecter le trafic ESTABLISHED/RELATED dans le sens WAF→target.
# Idempotent : une règle existante n'est pas insérée en double.
# ---------------------------------------------------------------------------
TARGET_CTR_G48=$(docker ps \
    --filter "name=${COMPOSE_PROJECT}-target" \
    --filter "status=running" \
    --format '{{.Names}}' | grep -v baseline | head -1)
WAF_CTR_G48=$(docker ps \
    --filter "name=${COMPOSE_PROJECT}-waf" \
    --filter "status=running" \
    --format '{{.Names}}' | grep -v runner | head -1)

if [ -z "$TARGET_CTR_G48" ] || [ -z "$WAF_CTR_G48" ]; then
    echo "[AVERT] target ou waf introuvable — règle target→waf (G4-8) non insérée"
else
    TARGET_IPS_G48=$(docker inspect "$TARGET_CTR_G48" \
        --format '{{range .NetworkSettings.Networks}}{{.IPAddress}} {{end}}' 2>/dev/null \
        | tr ' ' '\n' | grep -v '^$')
    WAF_IPS_G48=$(docker inspect "$WAF_CTR_G48" \
        --format '{{range .NetworkSettings.Networks}}{{.IPAddress}} {{end}}' 2>/dev/null \
        | tr ' ' '\n' | grep -v '^$')

    for T_IP in $TARGET_IPS_G48; do
        T_NET=$(echo "$T_IP" | awk -F. '{print $1"."$2"."$3}')
        for W_IP in $WAF_IPS_G48; do
            W_NET=$(echo "$W_IP" | awk -F. '{print $1"."$2"."$3}')
            if [ "$T_NET" = "$W_NET" ] && [ "$T_IP" != "$W_IP" ]; then
                RULE3_CHECK=$(iptables -C DOCKER-USER \
                    -s "$T_IP" -d "$W_IP" \
                    -m conntrack --ctstate NEW -j DROP 2>&1 || echo "ABSENT")
                if echo "$RULE3_CHECK" | grep -q "ABSENT"; then
                    iptables -I DOCKER-USER 1 \
                        -s "$T_IP" -d "$W_IP" \
                        -m conntrack --ctstate NEW -j DROP
                    echo "[AJOUT] DOCKER-USER DROP NEW : target($T_IP) → waf($W_IP)"
                else
                    echo "[DÉJÀ PRÉSENTE] DOCKER-USER DROP NEW : target($T_IP) → waf($W_IP)"
                fi
            fi
        done
    done
fi

# ---------------------------------------------------------------------------
# Règle 4 — DOCKER-USER : runner → frontend-nginx NEW connexions bloquées (G3-6)
#
# En LOT-05, le runner se connecte directement au backend via HTTPS:8000 (D-37
# Option B). Le chemin runner→frontend-nginx n'est pas utilisé et doit rester
# interdit. Runner et frontend-nginx partagent waf-lab-management.
# ---------------------------------------------------------------------------
RUNNER_CTR_G36=$(docker ps \
    --filter "name=${COMPOSE_PROJECT}-runner" \
    --filter "status=running" \
    --format '{{.Names}}' | head -1)
FE_CTR_G36=$(docker ps \
    --filter "name=${COMPOSE_PROJECT}-frontend" \
    --filter "status=running" \
    --format '{{.Names}}' | head -1)

if [ -z "$RUNNER_CTR_G36" ] || [ -z "$FE_CTR_G36" ]; then
    echo "[AVERT] runner ou frontend-nginx introuvable — règle runner→frontend-nginx (G3-6) non insérée"
else
    RUNNER_IPS_G36=$(docker inspect "$RUNNER_CTR_G36" \
        --format '{{range .NetworkSettings.Networks}}{{.IPAddress}} {{end}}' 2>/dev/null \
        | tr ' ' '\n' | grep -v '^$')
    FE_IPS_G36=$(docker inspect "$FE_CTR_G36" \
        --format '{{range .NetworkSettings.Networks}}{{.IPAddress}} {{end}}' 2>/dev/null \
        | tr ' ' '\n' | grep -v '^$')

    for R_IP in $RUNNER_IPS_G36; do
        R_NET=$(echo "$R_IP" | awk -F. '{print $1"."$2"."$3}')
        for F_IP in $FE_IPS_G36; do
            F_NET=$(echo "$F_IP" | awk -F. '{print $1"."$2"."$3}')
            if [ "$R_NET" = "$F_NET" ] && [ "$R_IP" != "$F_IP" ]; then
                RULE4_CHECK=$(iptables -C DOCKER-USER \
                    -s "$R_IP" -d "$F_IP" \
                    -m conntrack --ctstate NEW -j DROP 2>&1 || echo "ABSENT")
                if echo "$RULE4_CHECK" | grep -q "ABSENT"; then
                    iptables -I DOCKER-USER 1 \
                        -s "$R_IP" -d "$F_IP" \
                        -m conntrack --ctstate NEW -j DROP
                    echo "[AJOUT] DOCKER-USER DROP NEW : runner($R_IP) → frontend-nginx($F_IP)"
                else
                    echo "[DÉJÀ PRÉSENTE] DOCKER-USER DROP NEW : runner($R_IP) → frontend-nginx($F_IP)"
                fi
            fi
        done
    done
fi

# ---------------------------------------------------------------------------
# Règle 5 — DOCKER-USER : waf → backend NEW connexions bloquées (G5-3)
#
# En LOT-05, le backend rejoint waf-lab-ingress pour la sonde backend→WAF.
# Ce réseau est partagé avec le WAF, ce qui permettrait au WAF d'initier des
# connexions vers le backend. G5-3 : seule la direction backend→WAF est autorisée.
# ---------------------------------------------------------------------------
WAF_CTR_G53=$(docker ps \
    --filter "name=${COMPOSE_PROJECT}-waf" \
    --filter "status=running" \
    --format '{{.Names}}' | grep -v runner | head -1)
BE_CTR_G53=$(docker ps \
    --filter "name=${COMPOSE_PROJECT}-backend" \
    --filter "status=running" \
    --format '{{.Names}}' | head -1)

if [ -z "$WAF_CTR_G53" ] || [ -z "$BE_CTR_G53" ]; then
    echo "[AVERT] waf ou backend introuvable — règle waf→backend (G5-3) non insérée"
else
    WAF_IPS_G53=$(docker inspect "$WAF_CTR_G53" \
        --format '{{range .NetworkSettings.Networks}}{{.IPAddress}} {{end}}' 2>/dev/null \
        | tr ' ' '\n' | grep -v '^$')
    BE_IPS_G53=$(docker inspect "$BE_CTR_G53" \
        --format '{{range .NetworkSettings.Networks}}{{.IPAddress}} {{end}}' 2>/dev/null \
        | tr ' ' '\n' | grep -v '^$')

    for W_IP in $WAF_IPS_G53; do
        W_NET=$(echo "$W_IP" | awk -F. '{print $1"."$2"."$3}')
        for B_IP in $BE_IPS_G53; do
            B_NET=$(echo "$B_IP" | awk -F. '{print $1"."$2"."$3}')
            if [ "$W_NET" = "$B_NET" ] && [ "$W_IP" != "$B_IP" ]; then
                RULE5_CHECK=$(iptables -C DOCKER-USER \
                    -s "$W_IP" -d "$B_IP" \
                    -m conntrack --ctstate NEW -j DROP 2>&1 || echo "ABSENT")
                if echo "$RULE5_CHECK" | grep -q "ABSENT"; then
                    iptables -I DOCKER-USER 1 \
                        -s "$W_IP" -d "$B_IP" \
                        -m conntrack --ctstate NEW -j DROP
                    echo "[AJOUT] DOCKER-USER DROP NEW : waf($W_IP) → backend($B_IP)"
                else
                    echo "[DÉJÀ PRÉSENTE] DOCKER-USER DROP NEW : waf($W_IP) → backend($B_IP)"
                fi
            fi
        done
    done
fi

# ---------------------------------------------------------------------------
# Vérification finale
# ---------------------------------------------------------------------------
echo ""
echo "[INFO] État des règles FORWARD (extrait DROP) :"
iptables -L FORWARD -n -v 2>/dev/null | grep DROP || echo "  (aucun DROP)"

echo ""
echo "[INFO] État des règles INPUT SSH ($LEGACY_CMD, extrait DROP port 22) :"
$LEGACY_CMD -L INPUT -n -v 2>/dev/null | grep "dpt:22" | grep DROP || echo "  (aucun DROP port 22)"

echo ""
echo "[INFO] État des règles DOCKER-USER (extrait DROP NEW) :"
iptables -L DOCKER-USER -n -v 2>/dev/null | grep "DROP" || echo "  (aucun DROP)"

echo ""
echo "[OK] iptables-lot05.sh terminé."
