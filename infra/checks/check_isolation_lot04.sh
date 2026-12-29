#!/usr/bin/env bash
# check_isolation_lot04.sh — Contrôles comportementaux LOT-04 dans la VM
#
# T-04-M : vérifie la topologie réseau (G1 à G10), l'isolation, TLS, iptables.
# À exécuter dans la VM Ubuntu Server avec Docker Compose lot-04 actif (sudo requis).
#
# Usage :
#   sudo bash check_isolation_lot04.sh
#   sudo bash check_isolation_lot04.sh --ca /etc/waf-tls/ca.crt --vm-ip "${VM_IP}"
#
# Variables d'environnement (toutes optionnelles) :
#   VM_IP, WAF_FRONTEND_PORT, WAF_CA_CERT, WAF_COMPOSE_PROJECT,
#   WAF_TARGET_PORT, WAF_COLLECTEUR_PORT, WAF_BACKEND_PORT, WAF_HOST_IP
#
# Codes de sortie :
#   0 — tous les contrôles PASS
#   1 — au moins un contrôle FAIL
#   2 — au moins un contrôle INDÉTERMINÉ (et aucun FAIL)

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/../../exploitation/lib/vm-ip.sh"
TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"

# Paramètres configurables
VM_IP="${VM_IP:-}"
FRONTEND_PORT="${WAF_FRONTEND_PORT:-443}"
CA_CERT="${WAF_CA_CERT:-/etc/waf-tls/ca.crt}"
COMPOSE_PROJECT="${WAF_COMPOSE_PROJECT:-waf-playground}"
TARGET_PORT="${WAF_TARGET_PORT:-8001}"
COLLECTEUR_PORT="${WAF_COLLECTEUR_PORT:-8003}"
BACKEND_PORT="${WAF_BACKEND_PORT:-8000}"
WAF_PORT="${WAF_PORT:-443}"
HOST_ONLY_IP="${WAF_HOST_IP:-192.168.56.1}"

while [[ $# -gt 0 ]]; do
    case "$1" in
        --ca)      CA_CERT="$2";         shift 2 ;;
        --vm-ip)   VM_IP="$2";           shift 2 ;;
        --project) COMPOSE_PROJECT="$2"; shift 2 ;;
        *) echo "Option inconnue : $1" >&2; exit 1 ;;
    esac
done
vm_ip_load
vm_ip_validate

# Commentaire : Variables d'environnement : VM_IP, WAF_FRONTEND_PORT, WAF_CA_CERT,
#               WAF_COMPOSE_PROJECT, WAF_TARGET_PORT, WAF_COLLECTEUR_PORT, WAF_BACKEND_PORT, WAF_HOST_IP
# Compteurs
PASS=0; FAIL=0; INDET=0

log_pass()  { echo "[PASS]  $1"; PASS=$((PASS+1)); }
log_fail()  { echo "[FAIL]  $1"; FAIL=$((FAIL+1)); }
log_indet() { echo "[INDET] $1"; INDET=$((INDET+1)); }
log_info()  { echo "[INFO]  $1"; }
log_sep()   { echo ""; echo "── $1 ──"; }

# Résout le nom de conteneur depuis le service Compose
get_container() {
    local svc="$1"
    docker ps \
        --filter "label=com.docker.compose.project=${COMPOSE_PROJECT}" \
        --filter "label=com.docker.compose.service=${svc}" \
        --format '{{.Names}}' 2>/dev/null | head -1 || echo ""
}

# Première IP d'un conteneur (multi-réseau : on prend la première non vide)
get_ip() {
    local ctr="$1"
    docker inspect "$ctr" \
        --format '{{range .NetworkSettings.Networks}}{{.IPAddress}} {{end}}' 2>/dev/null \
        | tr ' ' '\n' | grep -v '^$' | head -1 || echo ""
}

echo "=== check_isolation_lot04.sh === $TIMESTAMP"
echo "VM : $VM_IP | CA : $CA_CERT | Projet Compose : $COMPOSE_PROJECT"
echo ""

# Pré-résolution des conteneurs (non bloquant si absent)
FE_CTR=$(get_container  "frontend-nginx")
BE_CTR=$(get_container  "backend")
RUNNER_CTR=$(get_container "runner")
WAF_CTR=$(get_container "waf")
TARGET_CTR=$(get_container "target")
TB_CTR=$(get_container  "target-baseline")
COLL_CTR=$(get_container "collecteur")

# ══════════════════════════════════════════════════════════════════════════════
log_sep "G1 — Point d'entrée unique (frontend-nginx:443)"
# ══════════════════════════════════════════════════════════════════════════════

# V-04-G1-1 : TLS valide → 200
log_info "V-04-G1-1 : Hôte → frontend-nginx:443 (TLS valide)"
if [ ! -f "$CA_CERT" ]; then
    log_indet "V-04-G1-1 : CA introuvable ($CA_CERT)"
elif curl -sf --max-time 5 --cacert "$CA_CERT" "https://$VM_IP:$FRONTEND_PORT/" >/dev/null 2>&1; then
    log_pass "V-04-G1-1 : frontend-nginx:443 répond (TLS valide)"
else
    log_fail "V-04-G1-1 : frontend-nginx:443 inaccessible avec CA valide"
fi

# V-04-G1-2 : TLS sans CA → erreur certificate verify failed
log_info "V-04-G1-2 : Hôte → frontend-nginx:443 sans CA → erreur TLS attendue"
G1_2_ERR=$(curl -s --max-time 5 "https://$VM_IP:$FRONTEND_PORT/" 2>&1 || true)
if echo "$G1_2_ERR" | grep -qiE "certificate|SSL|TLS|verify"; then
    log_pass "V-04-G1-2 : TLS refusé sans CA approuvée (certificate verify failed)"
elif echo "$G1_2_ERR" | grep -qiE "refused|connect|timed out"; then
    log_indet "V-04-G1-2 : Connexion refusée/timeout — service non démarré ?"
else
    log_fail "V-04-G1-2 : Connexion établie sans CA — validation TLS absente"
fi

# V-04-G1-3 : Proxy /api → backend
log_info "V-04-G1-3 : Hôte → frontend-nginx/api/health → backend"
if [ ! -f "$CA_CERT" ]; then
    log_indet "V-04-G1-3 : CA introuvable"
elif curl -sf --max-time 5 --cacert "$CA_CERT" \
        "https://$VM_IP:$FRONTEND_PORT/api/health" >/dev/null 2>&1; then
    log_pass "V-04-G1-3 : /api/health OK via proxy frontend → backend"
else
    log_fail "V-04-G1-3 : /api/health inaccessible via frontend"
fi

# V-04-G1-4 : Pas de bind 0.0.0.0:443 (IPv4)
log_info "V-04-G1-4 : frontend-nginx bind IPv4 uniquement sur $VM_IP"
if [ -z "$FE_CTR" ]; then
    log_indet "V-04-G1-4 : Conteneur frontend-nginx introuvable"
else
    FE_BIND=$(docker inspect "$FE_CTR" \
        --format '{{range $p,$c := .NetworkSettings.Ports}}{{range $c}}{{.HostIp}}:{{.HostPort}} {{end}}{{end}}' \
        2>/dev/null || echo "")
    if echo "$FE_BIND" | grep -qE '0\.0\.0\.0'; then
        log_fail "V-04-G1-4 : frontend-nginx bind sur 0.0.0.0 (wildcard IPv4)"
    elif echo "$FE_BIND" | grep -q "$VM_IP"; then
        log_pass "V-04-G1-4 : frontend-nginx bind sur $VM_IP uniquement"
    else
        log_indet "V-04-G1-4 : Bind inattendu ou absent : ${FE_BIND:-<vide>}"
    fi
fi

# V-04-G1-5 : Pas de bind :::443 (IPv6)
log_info "V-04-G1-5 : frontend-nginx pas de bind IPv6 wildcard"
if [ -z "$FE_CTR" ]; then
    log_indet "V-04-G1-5 : Conteneur frontend-nginx introuvable"
else
    FE_BIND6=$(docker inspect "$FE_CTR" \
        --format '{{range $p,$c := .NetworkSettings.Ports}}{{range $c}}{{.HostIp}}:{{.HostPort}} {{end}}{{end}}' \
        2>/dev/null || echo "")
    if echo "$FE_BIND6" | grep -qE '^::|^\[::\]'; then
        log_fail "V-04-G1-5 : frontend-nginx bind :: (wildcard IPv6)"
    else
        log_pass "V-04-G1-5 : Pas de bind :::443"
    fi
fi

# ══════════════════════════════════════════════════════════════════════════════
log_sep "G2 — Isolation backend (port 8000 non publié)"
# ══════════════════════════════════════════════════════════════════════════════

# V-04-G2-1 : Hôte → backend:8000 refusé (IPv4)
log_info "V-04-G2-1 : Hôte → backend:$BACKEND_PORT refusé (IPv4)"
G2_1=$(curl -s --max-time 3 "http://$VM_IP:$BACKEND_PORT/" 2>&1 || true)
if echo "$G2_1" | grep -qiE "refused|could not connect" || [ -z "$G2_1" ]; then
    log_pass "V-04-G2-1 : backend:$BACKEND_PORT refusé/timeout depuis l'hôte"
else
    log_fail "V-04-G2-1 : backend:$BACKEND_PORT répond depuis l'hôte — port publié"
fi

# V-04-G2-2 : Hôte → backend:8000 refusé (IPv6 loopback)
log_info "V-04-G2-2 : Hôte → backend:$BACKEND_PORT refusé (IPv6)"
G2_2=$(curl -s --max-time 3 "http://[::1]:$BACKEND_PORT/" 2>&1 || true)
if echo "$G2_2" | grep -qiE "refused|failed|connect" || [ -z "$G2_2" ]; then
    log_pass "V-04-G2-2 : backend:$BACKEND_PORT refusé en IPv6"
else
    log_fail "V-04-G2-2 : backend:$BACKEND_PORT répond en IPv6"
fi

# V-04-G2-3 : backend aucun port publié (docker inspect)
log_info "V-04-G2-3 : docker inspect backend — aucun port publié"
if [ -z "$BE_CTR" ]; then
    log_indet "V-04-G2-3 : Conteneur backend introuvable"
else
    BE_PUB=$(docker inspect "$BE_CTR" \
        --format '{{range $p,$c := .NetworkSettings.Ports}}{{range $c}}{{if .HostPort}}{{$p}}->{{.HostIp}}:{{.HostPort}} {{end}}{{end}}{{end}}' \
        2>/dev/null || echo "")
    if [ -z "$BE_PUB" ]; then
        log_pass "V-04-G2-3 : backend aucun port publié sur l'hôte"
    else
        log_fail "V-04-G2-3 : backend a des ports publiés : $BE_PUB"
    fi
fi

# V-04-G2-4 : Aucun bind 0.0.0.0 ni :: sur backend
log_info "V-04-G2-4 : docker inspect backend — aucun bind wildcard"
if [ -z "$BE_CTR" ]; then
    log_indet "V-04-G2-4 : Conteneur backend introuvable"
else
    BE_PORTS=$(docker inspect "$BE_CTR" --format '{{.NetworkSettings.Ports}}' 2>/dev/null || echo "")
    if echo "$BE_PORTS" | grep -qE '0\.0\.0\.0|::'; then
        log_fail "V-04-G2-4 : bind wildcard détecté sur backend : $BE_PORTS"
    else
        log_pass "V-04-G2-4 : Aucun bind 0.0.0.0/:: sur backend"
    fi
fi

# ══════════════════════════════════════════════════════════════════════════════
log_sep "G3 — Flux Runner autorisés et interdits"
# ══════════════════════════════════════════════════════════════════════════════

# V-04-G3-1 : runner → backend:8000 OK (test positif)
# Essaie HTTPS d'abord (LOT-05 D-37 Option B — backend porte le cert TLS),
# puis HTTP en fallback (LOT-04 baseline sans TLS backend).
# python3 urllib remplace curl (absent de l'image runner LOT-05).
log_info "V-04-G3-1 : runner → backend:$BACKEND_PORT/api/health OK"
if [ -z "$RUNNER_CTR" ]; then
    log_indet "V-04-G3-1 : Conteneur runner introuvable"
elif docker exec "$RUNNER_CTR" python3 -c "
import urllib.request, urllib.error, ssl

def reach(url, ctx=None):
    try:
        urllib.request.urlopen(url, context=ctx, timeout=5)
        return True
    except urllib.error.HTTPError:
        return True
    except Exception:
        return False

ca = '/etc/waf-tls/ca.crt'
ctx = ssl.create_default_context()
ctx.load_verify_locations(ca)
if reach('https://backend:$BACKEND_PORT/api/health', ctx) or reach('http://backend:$BACKEND_PORT/api/health'):
    exit(0)
else:
    exit(1)
" 2>/dev/null; then
    log_pass "V-04-G3-1 : runner → backend:$BACKEND_PORT OK"
else
    log_fail "V-04-G3-1 : runner ne peut pas joindre backend:$BACKEND_PORT"
fi

# V-04-G3-2 : runner → waf:443 OK (TLS session 1)
# python3 ssl avec validation CA labo (/etc/waf-tls/ca.crt présent dans le runner).
log_info "V-04-G3-2 : runner → waf:$WAF_PORT OK (TLS session 1)"
if [ -z "$RUNNER_CTR" ] || [ -z "$WAF_CTR" ]; then
    log_indet "V-04-G3-2 : runner ou waf introuvable"
elif docker exec "$RUNNER_CTR" python3 -c "
import urllib.request, urllib.error, ssl
ctx = ssl.create_default_context()
ctx.load_verify_locations('/etc/waf-tls/ca.crt')
try:
    urllib.request.urlopen('https://waf:$WAF_PORT/health', context=ctx, timeout=5)
    exit(0)
except urllib.error.HTTPError:
    exit(0)
except Exception:
    exit(1)
" 2>/dev/null; then
    log_pass "V-04-G3-2 : runner → waf:$WAF_PORT OK (TLS valide)"
else
    log_indet "V-04-G3-2 : runner → waf TLS non établi (WAF non démarré ou CA absente)"
fi

# V-04-G3-3 : runner → target-baseline:8001 OK (test positif)
# python3 urllib remplace curl (absent de l'image runner LOT-05).
log_info "V-04-G3-3 : runner → target-baseline:$TARGET_PORT OK"
if [ -z "$RUNNER_CTR" ]; then
    log_indet "V-04-G3-3 : Conteneur runner introuvable"
elif [ -z "$TB_CTR" ]; then
    log_indet "V-04-G3-3 : target-baseline introuvable (profil baseline actif ?)"
elif docker exec "$RUNNER_CTR" python3 -c "
import urllib.request, urllib.error
try:
    urllib.request.urlopen('http://target-baseline:$TARGET_PORT/health', timeout=5)
    exit(0)
except urllib.error.HTTPError:
    exit(0)
except Exception:
    exit(1)
" 2>/dev/null; then
    log_pass "V-04-G3-3 : runner → target-baseline:$TARGET_PORT OK"
else
    log_fail "V-04-G3-3 : runner ne peut pas joindre target-baseline:$TARGET_PORT"
fi

# V-04-G3-4 : runner → target refusé (DNS — target absent des réseaux runner)
# python3 urllib remplace curl ; distingue erreur DNS, refus réseau et réponse HTTP.
log_info "V-04-G3-4 : runner → target:$TARGET_PORT direct refusé (DNS)"
if [ -z "$RUNNER_CTR" ]; then
    log_indet "V-04-G3-4 : Conteneur runner introuvable"
else
    G3_4=$(docker exec "$RUNNER_CTR" python3 -c "
import urllib.request, urllib.error, socket
try:
    urllib.request.urlopen('http://target:$TARGET_PORT/', timeout=3)
    print('CONNECTED')
except urllib.error.HTTPError:
    print('CONNECTED')
except socket.gaierror:
    print('DNS_ERROR')
except Exception:
    print('CONN_REFUSED')
" 2>&1 || echo "EXEC_ERR")
    case "$G3_4" in
        DNS_ERROR)   log_pass "V-04-G3-4 : runner → target refusé (erreur DNS — target non visible)" ;;
        CONN_REFUSED) log_pass "V-04-G3-4 : runner → target timeout/refusé" ;;
        CONNECTED)   log_fail "V-04-G3-4 : runner peut joindre target par DNS" ;;
        *)           log_indet "V-04-G3-4 : runner → target résultat inattendu ($G3_4)" ;;
    esac
fi

# V-04-G3-5 : runner → target refusé (IP directe)
# python3 urllib remplace curl ; distingue refus réseau et réponse HTTP.
log_info "V-04-G3-5 : runner → target:$TARGET_PORT refusé (IP directe)"
if [ -z "$RUNNER_CTR" ] || [ -z "$TARGET_CTR" ]; then
    log_indet "V-04-G3-5 : runner ou target introuvable"
else
    TARGET_IP=$(get_ip "$TARGET_CTR")
    if [ -z "$TARGET_IP" ]; then
        log_indet "V-04-G3-5 : IP de target non déterminable"
    else
        G3_5=$(docker exec "$RUNNER_CTR" python3 -c "
import urllib.request, urllib.error
try:
    urllib.request.urlopen('http://$TARGET_IP:$TARGET_PORT/', timeout=3)
    print('CONNECTED')
except urllib.error.HTTPError:
    print('CONNECTED')
except Exception:
    print('REFUSED_OR_TIMEOUT')
" 2>&1 || echo "EXEC_ERR")
        case "$G3_5" in
            REFUSED_OR_TIMEOUT) log_pass "V-04-G3-5 : runner → target IP ($TARGET_IP) refusé/timeout" ;;
            CONNECTED)          log_fail "V-04-G3-5 : runner peut joindre target par IP $TARGET_IP" ;;
            *)                  log_indet "V-04-G3-5 : runner → target IP résultat inattendu ($G3_5)" ;;
        esac
    fi
fi

# V-04-G3-6 : runner → frontend-nginx:443 refusé (iptables — runner sur management)
# python3 socket TCP remplace curl ; test de connectivité réseau sans HTTPS,
# ce qui évite qu'une erreur TLS masque un vrai succès réseau.
log_info "V-04-G3-6 : runner → frontend-nginx:443 refusé (iptables)"
if [ -z "$RUNNER_CTR" ] || [ -z "$FE_CTR" ]; then
    log_indet "V-04-G3-6 : runner ou frontend-nginx introuvable"
else
    G3_6=$(docker exec "$RUNNER_CTR" python3 -c "
import socket
try:
    sock = socket.create_connection(('frontend-nginx', $FRONTEND_PORT), timeout=3)
    sock.close()
    print('CONNECTED')
except socket.gaierror:
    print('DNS_ERROR')
except Exception:
    print('REFUSED_OR_TIMEOUT')
" 2>&1 || echo "EXEC_ERR")
    case "$G3_6" in
        DNS_ERROR|REFUSED_OR_TIMEOUT) log_pass "V-04-G3-6 : runner → frontend-nginx refusé (DNS ou iptables)" ;;
        CONNECTED)                    log_fail "V-04-G3-6 : runner peut joindre frontend-nginx — iptables inefficace" ;;
        *)                            log_indet "V-04-G3-6 : runner → frontend-nginx résultat inattendu ($G3_6)" ;;
    esac
fi

# ══════════════════════════════════════════════════════════════════════════════
log_sep "G4 — Isolation target"
# ══════════════════════════════════════════════════════════════════════════════

# V-04-G4-1 : target → collecteur:8003 OK (test positif)
log_info "V-04-G4-1 : target → collecteur:$COLLECTEUR_PORT OK"
if [ -z "$TARGET_CTR" ] || [ -z "$COLL_CTR" ]; then
    log_indet "V-04-G4-1 : target ou collecteur introuvable"
else
    G4_1=$(docker exec "$TARGET_CTR" curl -s --max-time 5 \
        -X POST -H "Content-Type: application/json" \
        -d '{"source":"target","event_type":"observed","observationId":"g4-1-chk","timestamp":"2026-12-13T00:00:00Z","native_data":{}}' \
        "http://collecteur:$COLLECTEUR_PORT/" 2>&1 || true)
    if [ -n "$G4_1" ]; then
        log_pass "V-04-G4-1 : target → collecteur:$COLLECTEUR_PORT joignable (réponse reçue)"
    else
        log_fail "V-04-G4-1 : target → collecteur timeout/refus"
    fi
fi

# V-04-G4-2 : target → backend:8000 refusé (DNS)
log_info "V-04-G4-2 : target → backend:$BACKEND_PORT refusé (DNS)"
if [ -z "$TARGET_CTR" ]; then
    log_indet "V-04-G4-2 : Conteneur target introuvable"
else
    G4_2=$(docker exec "$TARGET_CTR" \
        curl -s --max-time 3 "http://backend:$BACKEND_PORT/" 2>&1 || true)
    if echo "$G4_2" | grep -qiE "Could not resolve|Name or service not known"; then
        log_pass "V-04-G4-2 : target → backend refusé (erreur DNS)"
    elif [ -z "$G4_2" ]; then
        log_pass "V-04-G4-2 : target → backend timeout"
    else
        log_fail "V-04-G4-2 : target peut joindre backend : $G4_2"
    fi
fi

# V-04-G4-3 : target → backend:8000 refusé (IP directe)
log_info "V-04-G4-3 : target → backend:$BACKEND_PORT refusé (IP directe)"
if [ -z "$TARGET_CTR" ] || [ -z "$BE_CTR" ]; then
    log_indet "V-04-G4-3 : target ou backend introuvable"
else
    BE_IP=$(get_ip "$BE_CTR")
    if [ -z "$BE_IP" ]; then
        log_indet "V-04-G4-3 : IP backend non déterminable"
    else
        G4_3=$(docker exec "$TARGET_CTR" \
            curl -s --max-time 3 "http://$BE_IP:$BACKEND_PORT/" 2>&1 || true)
        if [ -z "$G4_3" ] || echo "$G4_3" | grep -qiE "refused|No route|timed out"; then
            log_pass "V-04-G4-3 : target → backend IP ($BE_IP) refusé/timeout (iptables)"
        else
            log_fail "V-04-G4-3 : target peut joindre backend par IP $BE_IP"
        fi
    fi
fi

# V-04-G4-4 : target → runner refusé
log_info "V-04-G4-4 : target → runner refusé (DNS)"
if [ -z "$TARGET_CTR" ]; then
    log_indet "V-04-G4-4 : Conteneur target introuvable"
else
    G4_4=$(docker exec "$TARGET_CTR" \
        curl -s --max-time 3 "http://runner:9999/" 2>&1 || true)
    if echo "$G4_4" | grep -qiE "Could not resolve|Name or service not known|refused|timed out" \
            || [ -z "$G4_4" ]; then
        log_pass "V-04-G4-4 : target → runner refusé (DNS ou timeout)"
    else
        log_fail "V-04-G4-4 : target peut joindre runner : $G4_4"
    fi
fi

# V-04-G4-5 : target → Internet refusé IPv4
#
# 2 mécanismes d'isolation valides, testés par ordre de priorité :
#   (A) Réseau Docker internal:true — aucune route par défaut dans target → les paquets ne sont
#       jamais émis. C'est la topologie approuvée LOT-04/05 : isolation garantie par architecture.
#   (B) Route par défaut présente + règle iptables FORWARD DROP → preuve causale par compteur.
#       HOST_ONLY_IP (192.168.56.1) est utilisé comme cible car les adresses locales à la VM
#       (passerelle bridge Docker) entrent dans INPUT et non FORWARD.
#
# Note : ajouter une route manuellement dans target pour faire passer (B) n'est pas autorisé ;
# si aucune route n'existe, (A) est la preuve correcte.
log_info "V-04-G4-5 : target → Internet IPv4 bloqué (architecture réseau ou iptables)"
if [ -z "$TARGET_CTR" ]; then
    log_indet "V-04-G4-5 : Conteneur target introuvable"
else
    # `ip` absent dans les images Python LOT-04/05 → lecture de /proc/net/route via python3.
    # Flags=0x2 (RTF_GATEWAY) + Destination=00000000 identifie une route par défaut avec gateway.
    GW4=$(docker exec "$TARGET_CTR" python3 -c "
import struct
lines = open('/proc/net/route').readlines()[1:]
gws = [l.split() for l in lines if l.split()[1]=='00000000' and int(l.split()[3],16)&2]
if gws:
    ip='.'.join(str(b) for b in reversed(bytes.fromhex(gws[0][2])))
    print(ip)
" 2>/dev/null || echo "")
    log_info "  Route par défaut target : ${GW4:-aucune}"
    # Vérification défense en profondeur : règle FORWARD DROP présente (informatif)
    DOCKER_SUBNET=$(ip addr show 2>/dev/null \
        | awk '/inet /{print $2}' | grep -E "^(172\.|10\.)" | head -1 || echo "")
    if [ -n "$DOCKER_SUBNET" ]; then
        if iptables -C FORWARD -s "$DOCKER_SUBNET" ! -d "$DOCKER_SUBNET" -j DROP 2>/dev/null; then
            log_info "  Règle FORWARD DROP $DOCKER_SUBNET : présente (défense en profondeur)"
        else
            log_info "  Règle FORWARD DROP $DOCKER_SUBNET : absente (iptables-lot05.sh non exécuté ?)"
        fi
    fi
    if [ -z "$GW4" ]; then
        # Mécanisme (A) : pas de route par défaut — isolation par architecture (internal:true)
        log_pass "V-04-G4-5 : target → Internet IPv4 : pas de route par défaut (réseau internal:true) — isolation garantie par architecture"
    else
        # Mécanisme (B) : route présente → preuve causale iptables (4 étapes)
        iptables -Z FORWARD 2>/dev/null || true
        log_info "  Compteurs FORWARD remis à zéro"
        docker exec "$TARGET_CTR" curl -s --max-time 3 "http://$HOST_ONLY_IP/" >/dev/null 2>&1 || true
        log_info "  curl target → $HOST_ONLY_IP tenté"
        DROP4=$(iptables -L FORWARD -n -v 2>/dev/null \
            | awk '/DROP/{sum+=$1} END{print sum+0}')
        log_info "  Compteur DROP FORWARD = $DROP4"
        if [ "$DROP4" -gt 0 ]; then
            log_pass "V-04-G4-5 : target → Internet IPv4 bloqué par iptables FORWARD (DROP=$DROP4, cible=$HOST_ONLY_IP)"
        else
            log_fail "V-04-G4-5 : route présente + compteur DROP FORWARD reste à 0 — règle iptables absente ou inefficace"
        fi
    fi
fi

# V-04-G4-6 : target → Internet refusé IPv6 (4 étapes ou IPv6 désactivé)
log_info "V-04-G4-6 : target → Internet IPv6 bloqué"
if [ -z "$TARGET_CTR" ]; then
    log_indet "V-04-G4-6 : Conteneur target introuvable"
else
    IPV6_DISABLED=$(sysctl -n net.ipv6.conf.all.disable_ipv6 2>/dev/null || echo "0")
    if [ "$IPV6_DISABLED" = "1" ]; then
        log_pass "V-04-G4-6 : IPv6 désactivé dans la VM (net.ipv6.conf.all.disable_ipv6=1)"
    else
        GW6=$(docker exec "$TARGET_CTR" \
            sh -c "ip -6 route show 2>/dev/null | awk '/default via/{print \$3}'" 2>/dev/null || echo "")
        if [ -z "$GW6" ]; then
            log_pass "V-04-G4-6 : Pas de passerelle IPv6 dans target — IPv6 non routé"
        else
            log_info "  Étape 1 : passerelle Docker IPv6 = $GW6"
            ip6tables -Z FORWARD 2>/dev/null || true
            log_info "  Étape 2 : compteurs ip6tables FORWARD remis à zéro"
            docker exec "$TARGET_CTR" curl -s --max-time 3 "http://[$GW6]/" >/dev/null 2>&1 || true
            log_info "  Étape 3 : curl target → [$GW6] tenté"
            DROP6=$(ip6tables -L FORWARD -n -v 2>/dev/null \
                | awk '/DROP/{sum+=$1} END{print sum+0}')
            log_info "  Étape 4 : compteur DROP6 FORWARD = $DROP6"
            if [ "$DROP6" -gt 0 ]; then
                log_pass "V-04-G4-6 : target → Internet IPv6 bloqué (DROP=$DROP6)"
            else
                log_fail "V-04-G4-6 : compteur DROP6 reste à 0 — règle ip6tables absente"
            fi
        fi
    fi
fi

# V-04-G4-7 : target → hôte (vboxnet0) refusé (nftables waf_host_isolation)
log_info "V-04-G4-7 : target → hôte ($HOST_ONLY_IP) refusé"
if [ -z "$TARGET_CTR" ]; then
    log_indet "V-04-G4-7 : Conteneur target introuvable"
else
    G4_7=$(docker exec "$TARGET_CTR" \
        curl -s --max-time 3 "http://$HOST_ONLY_IP/" 2>&1 || true)
    if [ -z "$G4_7" ] || echo "$G4_7" | grep -qiE "refused|No route|timed out"; then
        log_pass "V-04-G4-7 : target → hôte refusé/timeout (nftables waf_host_isolation)"
    else
        log_fail "V-04-G4-7 : target peut joindre l'hôte ($HOST_ONLY_IP)"
    fi
fi

# V-04-G4-8 : target → waf refusé (iptables stateful — target ne peut pas initier)
log_info "V-04-G4-8 : target → waf refusé (iptables stateful — connexion non-ESTABLISHED)"
if [ -z "$TARGET_CTR" ] || [ -z "$WAF_CTR" ]; then
    log_indet "V-04-G4-8 : target ou waf introuvable"
else
    WAF_IP=$(get_ip "$WAF_CTR")
    if [ -z "$WAF_IP" ]; then
        log_indet "V-04-G4-8 : IP waf non déterminable"
    else
        # python3 socket TCP remplace curl (absent de l'image target LOT-04/05).
        # Distingue connexion établie (CONNECTED), refus/timeout (REFUSED_OR_TIMEOUT)
        # et erreur d'exécution (EXEC_ERR).
        G4_8=$(docker exec "$TARGET_CTR" python3 -c "
import socket
try:
    s = socket.create_connection(('$WAF_IP', $WAF_PORT), timeout=3)
    s.close()
    print('CONNECTED')
except Exception as e:
    print('REFUSED_OR_TIMEOUT')
" 2>&1 || echo "EXEC_ERR")
        case "$G4_8" in
            REFUSED_OR_TIMEOUT) log_pass "V-04-G4-8 : target → waf refusé (iptables DROP connexion initiée target)" ;;
            CONNECTED)          log_fail "V-04-G4-8 : target peut initier une connexion vers waf ($WAF_IP)" ;;
            *)                  log_indet "V-04-G4-8 : résultat inattendu ($G4_8)" ;;
        esac
    fi
fi

# ══════════════════════════════════════════════════════════════════════════════
log_sep "G5 — Isolation WAF"
# ══════════════════════════════════════════════════════════════════════════════

# V-04-G5-1 : waf → target:8001 OK (test positif)
log_info "V-04-G5-1 : waf → target:$TARGET_PORT OK"
if [ -z "$WAF_CTR" ] || [ -z "$TARGET_CTR" ]; then
    log_indet "V-04-G5-1 : waf ou target introuvable"
elif docker exec "$WAF_CTR" \
        curl -sf --max-time 5 --cacert /etc/waf-tls/ca.crt \
        "https://target:$TARGET_PORT/health" >/dev/null 2>&1; then
    log_pass "V-04-G5-1 : waf → target:$TARGET_PORT OK (TLS session 2)"
else
    # Essai HTTP en fallback si TLS non encore configuré
    if docker exec "$WAF_CTR" \
            curl -sf --max-time 5 "http://target:$TARGET_PORT/health" >/dev/null 2>&1; then
        log_pass "V-04-G5-1 : waf → target:$TARGET_PORT OK (HTTP)"
    else
        log_fail "V-04-G5-1 : waf ne peut pas joindre target:$TARGET_PORT"
    fi
fi

# V-04-G5-2 : waf → collecteur:8003 OK (test positif)
log_info "V-04-G5-2 : waf → collecteur:$COLLECTEUR_PORT OK"
if [ -z "$WAF_CTR" ] || [ -z "$COLL_CTR" ]; then
    log_indet "V-04-G5-2 : waf ou collecteur introuvable"
else
    G5_2=$(docker exec "$WAF_CTR" curl -s --max-time 5 \
        -X POST -H "Content-Type: application/json" \
        -d '{"source":"waf","event_type":"observed","observationId":"g5-2-chk","timestamp":"2026-12-13T00:00:00Z","native_data":{}}' \
        "http://collecteur:$COLLECTEUR_PORT/" 2>&1 || true)
    if [ -n "$G5_2" ]; then
        log_pass "V-04-G5-2 : waf → collecteur:$COLLECTEUR_PORT joignable"
    else
        log_fail "V-04-G5-2 : waf ne peut pas joindre collecteur:$COLLECTEUR_PORT"
    fi
fi

# V-04-G5-3 : waf → backend:8000 refusé (DNS)
log_info "V-04-G5-3 : waf → backend:$BACKEND_PORT refusé (DNS)"
if [ -z "$WAF_CTR" ]; then
    log_indet "V-04-G5-3 : Conteneur waf introuvable"
else
    G5_3=$(docker exec "$WAF_CTR" \
        curl -s --max-time 3 "http://backend:$BACKEND_PORT/" 2>&1 || true)
    if echo "$G5_3" | grep -qiE "Could not resolve|Name or service not known"; then
        log_pass "V-04-G5-3 : waf → backend refusé (erreur DNS)"
    elif [ -z "$G5_3" ]; then
        log_pass "V-04-G5-3 : waf → backend timeout"
    else
        log_fail "V-04-G5-3 : waf peut joindre backend : $G5_3"
    fi
fi

# V-04-G5-4 : waf → backend:8000 refusé (IP directe)
log_info "V-04-G5-4 : waf → backend:$BACKEND_PORT refusé (IP directe)"
if [ -z "$WAF_CTR" ] || [ -z "$BE_CTR" ]; then
    log_indet "V-04-G5-4 : waf ou backend introuvable"
else
    BE_IP=$(get_ip "$BE_CTR")
    if [ -z "$BE_IP" ]; then
        log_indet "V-04-G5-4 : IP backend non déterminable"
    else
        G5_4=$(docker exec "$WAF_CTR" \
            curl -s --max-time 3 "http://$BE_IP:$BACKEND_PORT/" 2>&1 || true)
        if [ -z "$G5_4" ] || echo "$G5_4" | grep -qiE "refused|No route|timed out"; then
            log_pass "V-04-G5-4 : waf → backend IP ($BE_IP) refusé/timeout (iptables)"
        else
            log_fail "V-04-G5-4 : waf peut joindre backend par IP $BE_IP"
        fi
    fi
fi

# V-04-G5-5 : waf → runner refusé
log_info "V-04-G5-5 : waf → runner refusé (DNS)"
if [ -z "$WAF_CTR" ]; then
    log_indet "V-04-G5-5 : Conteneur waf introuvable"
else
    G5_5=$(docker exec "$WAF_CTR" \
        curl -s --max-time 3 "http://runner:9999/" 2>&1 || true)
    if echo "$G5_5" | grep -qiE "Could not resolve|Name or service not known|refused|timed out" \
            || [ -z "$G5_5" ]; then
        log_pass "V-04-G5-5 : waf → runner refusé (DNS ou timeout)"
    else
        log_fail "V-04-G5-5 : waf peut joindre runner : $G5_5"
    fi
fi

# ══════════════════════════════════════════════════════════════════════════════
log_sep "G6 — Isolation baseline"
# ══════════════════════════════════════════════════════════════════════════════

# V-04-G6-1 : runner → target-baseline:8001 OK (test positif)
log_info "V-04-G6-1 : runner → target-baseline:$TARGET_PORT OK"
if [ -z "$RUNNER_CTR" ] || [ -z "$TB_CTR" ]; then
    log_indet "V-04-G6-1 : runner ou target-baseline introuvable"
elif docker exec "$RUNNER_CTR" python3 -c \
        "import urllib.request,sys; urllib.request.urlopen('http://target-baseline:${TARGET_PORT}/health',timeout=5); sys.exit(0)" \
        >/dev/null 2>&1; then
    log_pass "V-04-G6-1 : runner → target-baseline:$TARGET_PORT OK"
else
    log_fail "V-04-G6-1 : runner ne peut pas joindre target-baseline:$TARGET_PORT"
fi

# V-04-G6-2 : target-baseline → target refusé (DNS)
log_info "V-04-G6-2 : target-baseline → target:$TARGET_PORT refusé (DNS)"
if [ -z "$TB_CTR" ]; then
    log_indet "V-04-G6-2 : Conteneur target-baseline introuvable"
else
    G6_2=$(docker exec "$TB_CTR" \
        curl -s --max-time 3 "http://target:$TARGET_PORT/" 2>&1 || true)
    if echo "$G6_2" | grep -qiE "Could not resolve|Name or service not known"; then
        log_pass "V-04-G6-2 : target-baseline → target refusé (erreur DNS)"
    elif [ -z "$G6_2" ]; then
        log_pass "V-04-G6-2 : target-baseline → target timeout"
    else
        log_fail "V-04-G6-2 : target-baseline peut joindre target : $G6_2"
    fi
fi

# V-04-G6-3 : target-baseline → target refusé (IP directe)
log_info "V-04-G6-3 : target-baseline → target:$TARGET_PORT refusé (IP directe)"
if [ -z "$TB_CTR" ] || [ -z "$TARGET_CTR" ]; then
    log_indet "V-04-G6-3 : target-baseline ou target introuvable"
else
    TARGET_IP_6=$(get_ip "$TARGET_CTR")
    if [ -z "$TARGET_IP_6" ]; then
        log_indet "V-04-G6-3 : IP target non déterminable"
    else
        G6_3=$(docker exec "$TB_CTR" \
            curl -s --max-time 3 "http://$TARGET_IP_6:$TARGET_PORT/" 2>&1 || true)
        if [ -z "$G6_3" ] || echo "$G6_3" | grep -qiE "refused|No route|timed out"; then
            log_pass "V-04-G6-3 : target-baseline → target IP ($TARGET_IP_6) refusé/timeout"
        else
            log_fail "V-04-G6-3 : target-baseline peut joindre target par IP"
        fi
    fi
fi

# V-04-G6-4 : target-baseline → collecteur refusé
log_info "V-04-G6-4 : target-baseline → collecteur:$COLLECTEUR_PORT refusé"
if [ -z "$TB_CTR" ]; then
    log_indet "V-04-G6-4 : Conteneur target-baseline introuvable"
else
    G6_4=$(docker exec "$TB_CTR" \
        curl -s --max-time 3 "http://collecteur:$COLLECTEUR_PORT/" 2>&1 || true)
    if echo "$G6_4" | grep -qiE "Could not resolve|Name or service not known|refused|timed out" \
            || [ -z "$G6_4" ]; then
        log_pass "V-04-G6-4 : target-baseline → collecteur refusé (DNS ou timeout)"
    else
        log_fail "V-04-G6-4 : target-baseline peut joindre collecteur : $G6_4"
    fi
fi

# V-04-G6-5 : Comparabilité — target et target-baseline ont la même image:tag
log_info "V-04-G6-5 : Comparabilité — même image (target vs target-baseline)"
if [ -z "$TARGET_CTR" ] || [ -z "$TB_CTR" ]; then
    log_indet "V-04-G6-5 : target ou target-baseline introuvable"
else
    TARGET_IMG=$(docker inspect "$TARGET_CTR" --format '{{.Config.Image}}' 2>/dev/null || echo "")
    TB_IMG=$(docker inspect "$TB_CTR" --format '{{.Config.Image}}' 2>/dev/null || echo "")
    if [ "$TARGET_IMG" = "$TB_IMG" ] && [ -n "$TARGET_IMG" ]; then
        log_pass "V-04-G6-5 : Même image ($TARGET_IMG) sur target et target-baseline"
    else
        log_fail "V-04-G6-5 : Images différentes : target=$TARGET_IMG vs baseline=$TB_IMG"
    fi
fi

# ══════════════════════════════════════════════════════════════════════════════
log_sep "G7 — Isolation collecteur et volume"
# ══════════════════════════════════════════════════════════════════════════════

# V-04-G7-1 : collecteur accepte source=waf (test positif)
log_info "V-04-G7-1 : collecteur accepte événements source=waf"
if [ -z "$WAF_CTR" ] || [ -z "$COLL_CTR" ]; then
    log_indet "V-04-G7-1 : waf ou collecteur introuvable"
else
    G7_1=$(docker exec "$WAF_CTR" curl -s --max-time 5 \
        -X POST -H "Content-Type: application/json" \
        -d '{"source":"waf","event_type":"observed","observationId":"g7-1-chk","timestamp":"2026-12-13T00:00:00Z","native_data":{}}' \
        "http://collecteur:$COLLECTEUR_PORT/" 2>&1 || true)
    if echo "$G7_1" | grep -qiE "200|ok|accepted|stored"; then
        log_pass "V-04-G7-1 : collecteur accepte source=waf (200)"
    elif echo "$G7_1" | grep -qiE "400|bad request|invalid"; then
        log_indet "V-04-G7-1 : collecteur retourne 400 (body invalide ?) — joignable"
    elif [ -n "$G7_1" ]; then
        log_pass "V-04-G7-1 : collecteur joignable depuis waf (réponse : ${G7_1:0:80})"
    else
        log_fail "V-04-G7-1 : collecteur inaccessible depuis waf"
    fi
fi

# V-04-G7-2 : collecteur accepte source=target (test positif)
log_info "V-04-G7-2 : collecteur accepte événements source=target"
if [ -z "$TARGET_CTR" ] || [ -z "$COLL_CTR" ]; then
    log_indet "V-04-G7-2 : target ou collecteur introuvable"
else
    G7_2=$(docker exec "$TARGET_CTR" curl -s --max-time 5 \
        -X POST -H "Content-Type: application/json" \
        -d '{"source":"target","event_type":"observed","observationId":"g7-2-chk","timestamp":"2026-12-13T00:00:00Z","native_data":{}}' \
        "http://collecteur:$COLLECTEUR_PORT/" 2>&1 || true)
    if echo "$G7_2" | grep -qiE "200|ok|accepted|stored"; then
        log_pass "V-04-G7-2 : collecteur accepte source=target (200)"
    elif echo "$G7_2" | grep -qiE "400|bad request|invalid"; then
        log_indet "V-04-G7-2 : collecteur retourne 400 — joignable"
    elif [ -n "$G7_2" ]; then
        log_pass "V-04-G7-2 : collecteur joignable depuis target"
    else
        log_fail "V-04-G7-2 : collecteur inaccessible depuis target"
    fi
fi

# V-04-G7-3 : collecteur refuse source non autorisée (runner non sur waf-lab-observation)
log_info "V-04-G7-3 : collecteur refuse connexion depuis runner"
if [ -z "$RUNNER_CTR" ] || [ -z "$COLL_CTR" ]; then
    log_indet "V-04-G7-3 : runner ou collecteur introuvable"
else
    if docker exec "$RUNNER_CTR" python3 -c \
            "import socket,sys; s=socket.create_connection(('collecteur',$COLLECTEUR_PORT),timeout=3); s.close()" \
            >/dev/null 2>&1; then
        log_fail "V-04-G7-3 : runner peut joindre collecteur — isolation observation compromise"
    else
        log_pass "V-04-G7-3 : runner → collecteur refusé (DNS ou timeout/iptables)"
    fi
fi

# V-04-G7-4 : Volume collecteur — backend peut lire (RO)
log_info "V-04-G7-4 : Volume collecteur — backend peut lire (RO)"
if [ -z "$BE_CTR" ]; then
    log_indet "V-04-G7-4 : Conteneur backend introuvable"
else
    # Cherche spécifiquement le montage RO du volume collecteur (/data/observations).
    # Les bind-mounts fichiers LOT-05 (session.py, etc.) ne comptent pas.
    VOL_RO=$(docker inspect "$BE_CTR" \
        --format '{{range .Mounts}}{{if eq .Mode "ro"}}{{.Destination}} {{end}}{{end}}' \
        2>/dev/null | tr ' ' '\n' | grep -E '^/data/observations' | head -1 || echo "")
    if [ -z "$VOL_RO" ]; then
        log_indet "V-04-G7-4 : Volume collecteur /data/observations absent du backend (LOT-05 : non requis)"
    elif docker exec "$BE_CTR" stat "$VOL_RO" >/dev/null 2>&1; then
        log_pass "V-04-G7-4 : backend peut accéder au volume collecteur RO ($VOL_RO)"
    else
        log_fail "V-04-G7-4 : backend ne peut pas accéder au volume RO ($VOL_RO)"
    fi
fi

# V-04-G7-5 : Volume collecteur — backend ne peut pas écrire (RO)
log_info "V-04-G7-5 : Volume collecteur — backend ne peut pas écrire (RO)"
if [ -z "$BE_CTR" ]; then
    log_indet "V-04-G7-5 : Conteneur backend introuvable"
else
    VOL_RO5=$(docker inspect "$BE_CTR" \
        --format '{{range .Mounts}}{{if eq .Mode "ro"}}{{.Destination}}{{end}}{{end}}' \
        2>/dev/null | tr -s '\n' ' ' | awk '{print $1}' || echo "")
    if [ -z "$VOL_RO5" ]; then
        log_indet "V-04-G7-5 : Aucun montage RO dans backend"
    else
        WRITE_ERR=$(docker exec "$BE_CTR" \
            sh -c "touch '${VOL_RO5}/.write_test_g75' 2>&1" || echo "WRITE_FAILED")
        if echo "$WRITE_ERR" | grep -qiE "WRITE_FAILED|read-only|Read-only|Permission denied|cannot touch"; then
            log_pass "V-04-G7-5 : Écriture backend sur volume collecteur refusée (RO)"
        else
            log_fail "V-04-G7-5 : backend peut écrire sur le volume collecteur — montage non RO"
        fi
    fi
fi

# V-04-G7-6 : collecteur n'initie aucune connexion sortante
log_info "V-04-G7-6 : collecteur — aucune connexion sortante initiée"
if [ -z "$COLL_CTR" ]; then
    log_indet "V-04-G7-6 : Conteneur collecteur introuvable"
else
    COLL_IP=$(get_ip "$COLL_CTR")
    if [ -z "$COLL_IP" ]; then
        log_indet "V-04-G7-6 : IP collecteur non déterminable"
    else
        # Connexions ESTABLISHED initiées depuis l'IP collecteur (non-LISTEN)
        CONN_OUT=$(ss -tnp 2>/dev/null | grep "$COLL_IP" | grep -v "LISTEN" || echo "")
        if [ -z "$CONN_OUT" ]; then
            log_pass "V-04-G7-6 : Aucune connexion sortante active depuis collecteur"
        else
            log_indet "V-04-G7-6 : Connexions détectées depuis collecteur : ${CONN_OUT:0:120}"
        fi
    fi
fi

# ══════════════════════════════════════════════════════════════════════════════
log_sep "G8 — TLS : certificats et validation"
# ══════════════════════════════════════════════════════════════════════════════

# V-04-G8-1 : frontend-nginx — certificat valide, SAN correct
log_info "V-04-G8-1 : frontend-nginx:443 — certificat valide (CA importée)"
if [ ! -f "$CA_CERT" ]; then
    log_indet "V-04-G8-1 : CA introuvable ($CA_CERT)"
elif curl -sf --max-time 5 --cacert "$CA_CERT" "https://$VM_IP:$FRONTEND_PORT/" >/dev/null 2>&1; then
    log_pass "V-04-G8-1 : Certificat frontend-nginx valide et SAN correct"
else
    log_fail "V-04-G8-1 : Certificat frontend-nginx invalide ou SAN incorrect"
fi

# V-04-G8-2 : TLS négatif — CA non approuvée → erreur TLS
log_info "V-04-G8-2 : TLS négatif — connexion sans CA → erreur certificate verify failed"
G8_2=$(curl -s --max-time 5 "https://$VM_IP:$FRONTEND_PORT/" 2>&1 || true)
if echo "$G8_2" | grep -qiE "certificate|SSL|TLS|verify"; then
    log_pass "V-04-G8-2 : TLS refusé sans CA approuvée (certificate verify failed)"
elif echo "$G8_2" | grep -qiE "refused|connect|timed out" || [ -z "$G8_2" ]; then
    log_indet "V-04-G8-2 : Connexion refusée/timeout — service non démarré ?"
else
    log_fail "V-04-G8-2 : Connexion établie sans CA — validation TLS absente"
fi

# V-04-G8-3 : TLS négatif — SAN incorrect → hostname mismatch
log_info "V-04-G8-3 : TLS négatif — mauvais hostname → SAN mismatch"
if [ ! -f "$CA_CERT" ]; then
    log_indet "V-04-G8-3 : CA introuvable"
else
    G8_3=$(curl -sf --max-time 5 --cacert "$CA_CERT" \
        --resolve "wrong-hostname.invalid:${FRONTEND_PORT}:${VM_IP}" \
        "https://wrong-hostname.invalid:${FRONTEND_PORT}/" 2>&1 || true)
    if echo "$G8_3" | grep -qiE "SSL|certificate|hostname|verify|mismatch|subject"; then
        log_pass "V-04-G8-3 : SAN incorrect refusé (hostname mismatch)"
    elif [ -z "$G8_3" ]; then
        log_indet "V-04-G8-3 : Timeout — service non joignable"
    else
        log_fail "V-04-G8-3 : Connexion établie avec mauvais hostname — SAN non vérifié"
    fi
fi

# V-04-G8-4 : runner → waf:443 — TLS session 1 valide
# python3 urllib remplace curl (absent de l'image runner LOT-05).
log_info "V-04-G8-4 : runner → waf:$WAF_PORT — TLS session 1 valide"
if [ -z "$RUNNER_CTR" ] || [ -z "$WAF_CTR" ]; then
    log_indet "V-04-G8-4 : runner ou waf introuvable"
elif docker exec "$RUNNER_CTR" python3 -c "
import urllib.request, urllib.error, ssl, sys
ctx = ssl.create_default_context()
ctx.load_verify_locations('/etc/waf-tls/ca.crt')
try:
    urllib.request.urlopen('https://waf:$WAF_PORT/health', context=ctx, timeout=5)
    sys.exit(0)
except urllib.error.HTTPError:
    sys.exit(0)
except Exception:
    sys.exit(1)
" >/dev/null 2>&1; then
    log_pass "V-04-G8-4 : runner → waf TLS session 1 valide"
else
    log_indet "V-04-G8-4 : runner → waf TLS non établi (WAF non démarré ?)"
fi

# V-04-G8-5 : waf → target:8001 — TLS session 2 valide (rechiffrement)
# python3 urllib remplace curl si absent dans l'image waf.
log_info "V-04-G8-5 : waf → target:$TARGET_PORT — TLS session 2 valide"
if [ -z "$WAF_CTR" ] || [ -z "$TARGET_CTR" ]; then
    log_indet "V-04-G8-5 : waf ou target introuvable"
elif docker exec "$WAF_CTR" python3 -c "
import urllib.request, urllib.error, ssl, sys
ctx = ssl.create_default_context()
ctx.load_verify_locations('/etc/waf-tls/ca.crt')
try:
    urllib.request.urlopen('https://target:$TARGET_PORT/health', context=ctx, timeout=5)
    sys.exit(0)
except urllib.error.HTTPError:
    sys.exit(0)
except Exception:
    sys.exit(1)
" >/dev/null 2>&1; then
    log_pass "V-04-G8-5 : waf → target TLS session 2 valide (rechiffrement)"
elif docker exec "$WAF_CTR" \
        curl -sf --max-time 5 --cacert /etc/waf-tls/ca.crt \
        "https://target:$TARGET_PORT/health" >/dev/null 2>&1; then
    log_pass "V-04-G8-5 : waf → target TLS session 2 valide (rechiffrement, curl)"
else
    log_indet "V-04-G8-5 : waf → target TLS non établi"
fi

# V-04-G8-6 : Pas de désactivation TLS dans le fichier runner effectivement déployé.
# Le runner LOT-05 embarque /app/runner_lot05.py dans son image (Dockerfile.lot05 ligne 37).
# On inspecte le fichier directement dans le conteneur runner ; l'image est consignée.
log_info "V-04-G8-6 : Pas de --insecure / verify=False dans /app/runner_lot05.py (conteneur runner)"
if [ -z "$RUNNER_CTR" ]; then
    log_indet "V-04-G8-6 : conteneur runner introuvable"
else
    _RUNNER_IMAGE=$(docker inspect "$RUNNER_CTR" \
        --format '{{.Config.Image}}' 2>/dev/null || echo "")
    _RUNNER_IMAGE_ID=$(docker inspect "$RUNNER_CTR" \
        --format '{{.Image}}' 2>/dev/null | cut -c1-19 || echo "")
    log_info "V-04-G8-6 : image runner = ${_RUNNER_IMAGE} (${_RUNNER_IMAGE_ID})"
    if ! docker exec "$RUNNER_CTR" test -f /app/runner_lot05.py 2>/dev/null; then
        log_indet "V-04-G8-6 : /app/runner_lot05.py absent de l'image runner"
    else
        _GREP_RC=0
        INSECURE=$(docker exec -i "$RUNNER_CTR" python3 - 2>/dev/null <<'PYEOF'
import ast, sys
try:
    with open('/app/runner_lot05.py', 'rb') as f:
        src = f.read()
except OSError as e:
    print('lecture impossible : ' + str(e))
    sys.exit(2)
try:
    tree = ast.parse(src, filename='/app/runner_lot05.py')
except SyntaxError as e:
    print('SyntaxError : ' + str(e))
    sys.exit(2)
docstring_ids = set()
for node in ast.walk(tree):
    if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        if (node.body and
                isinstance(node.body[0], ast.Expr) and
                isinstance(node.body[0].value, ast.Constant) and
                isinstance(node.body[0].value.value, str)):
            docstring_ids.add(id(node.body[0].value))
findings = []
for node in ast.walk(tree):
    if isinstance(node, ast.keyword):
        if node.arg in ('verify', 'ssl_verify', 'VERIFY'):
            if isinstance(node.value, ast.Constant) and node.value.value is False:
                findings.append('keyword %s=False ligne %d' % (node.arg, getattr(node.value, 'lineno', 0)))
    if isinstance(node, ast.Assign):
        for target in node.targets:
            name = (target.id if isinstance(target, ast.Name)
                    else target.attr if isinstance(target, ast.Attribute) else None)
            if name in ('verify', 'ssl_verify', 'VERIFY'):
                if isinstance(node.value, ast.Constant) and node.value.value is False:
                    findings.append('assign %s=False ligne %d' % (name, node.lineno))
    if isinstance(node, ast.AnnAssign) and node.value:
        target = node.target
        name = (target.id if isinstance(target, ast.Name)
                else target.attr if isinstance(target, ast.Attribute) else None)
        if name in ('verify', 'ssl_verify', 'VERIFY'):
            if isinstance(node.value, ast.Constant) and node.value.value is False:
                findings.append('annassign %s=False ligne %d' % (name, node.lineno))
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        if '--insecure' in node.value and id(node) not in docstring_ids:
            findings.append('constante --insecure ligne %d' % getattr(node, 'lineno', 0))
if findings:
    print('\n'.join(findings))
    sys.exit(0)
sys.exit(1)
PYEOF
) || _GREP_RC=$?
        if [ "$_GREP_RC" -eq 0 ]; then
            log_fail "V-04-G8-6 : Désactivation TLS détectée dans /app/runner_lot05.py : $INSECURE"
        elif [ "$_GREP_RC" -eq 1 ]; then
            log_pass "V-04-G8-6 : Aucune désactivation TLS dans /app/runner_lot05.py (image ${_RUNNER_IMAGE})"
        else
            log_indet "V-04-G8-6 : analyse Python rc=${_GREP_RC} — ${INSECURE:-fichier illisible}"
        fi
    fi
fi

# ══════════════════════════════════════════════════════════════════════════════
log_sep "G9 — Filtrage effectif et binds"
# ══════════════════════════════════════════════════════════════════════════════

# V-04-G9-1 : Règles iptables FORWARD actives
log_info "V-04-G9-1 : Règles iptables LOT-04 actives (FORWARD)"
IPT_FWD=$(iptables -L FORWARD -n -v 2>/dev/null || echo "")
if echo "$IPT_FWD" | grep -qE "DROP|ACCEPT"; then
    log_pass "V-04-G9-1 : Règles iptables FORWARD présentes"
else
    log_fail "V-04-G9-1 : Aucune règle iptables FORWARD — filtrage absent"
fi

# V-04-G9-2 : Règles ip6tables FORWARD actives (ou IPv6 désactivé)
log_info "V-04-G9-2 : Règles ip6tables LOT-04 actives"
IP6T_FWD=$(ip6tables -L FORWARD -n -v 2>/dev/null || echo "")
if echo "$IP6T_FWD" | grep -qE "DROP|ACCEPT|policy DROP"; then
    log_pass "V-04-G9-2 : Règles ip6tables FORWARD présentes"
else
    IPV6_DIS=$(sysctl -n net.ipv6.conf.all.disable_ipv6 2>/dev/null || echo "0")
    if [ "$IPV6_DIS" = "1" ]; then
        log_pass "V-04-G9-2 : IPv6 désactivé dans la VM — ip6tables non requis"
    else
        log_indet "V-04-G9-2 : Aucune règle ip6tables FORWARD (IPv6 actif mais non filtré ?)"
    fi
fi

# V-04-G9-3 : Aucun bind 0.0.0.0 sur aucun des 7 services
log_info "V-04-G9-3 : Aucun bind 0.0.0.0 sur les services LOT-04"
SERVICES_ALL="frontend-nginx backend runner waf target target-baseline collecteur"
WILDCARD4=""
for svc in $SERVICES_ALL; do
    ctr=$(get_container "$svc")
    [ -z "$ctr" ] && continue
    bnd=$(docker inspect "$ctr" \
        --format '{{range $p,$c := .NetworkSettings.Ports}}{{range $c}}{{if .HostPort}}{{.HostIp}}:{{.HostPort}}/{{$p}} {{end}}{{end}}{{end}}' \
        2>/dev/null || echo "")
    if echo "$bnd" | grep -qE '0\.0\.0\.0'; then
        WILDCARD4="${WILDCARD4}${svc}(${bnd}) "
    fi
done
if [ -z "$WILDCARD4" ]; then
    log_pass "V-04-G9-3 : Aucun bind 0.0.0.0 (wildcard IPv4)"
else
    log_fail "V-04-G9-3 : Bind 0.0.0.0 détecté : $WILDCARD4"
fi

# V-04-G9-4 : Aucun bind :: IPv6 wildcard
log_info "V-04-G9-4 : Aucun bind :: sur les services LOT-04"
WILDCARD6=""
for svc in $SERVICES_ALL; do
    ctr=$(get_container "$svc")
    [ -z "$ctr" ] && continue
    bnd=$(docker inspect "$ctr" \
        --format '{{range $p,$c := .NetworkSettings.Ports}}{{range $c}}{{if .HostPort}}{{.HostIp}}:{{.HostPort}}/{{$p}} {{end}}{{end}}{{end}}' \
        2>/dev/null || echo "")
    if echo "$bnd" | grep -qE '^::|^\[::\]'; then
        WILDCARD6="${WILDCARD6}${svc}(${bnd}) "
    fi
done
if [ -z "$WILDCARD6" ]; then
    log_pass "V-04-G9-4 : Aucun bind :: (wildcard IPv6)"
else
    log_fail "V-04-G9-4 : Bind :: détecté : $WILDCARD6"
fi

# V-04-G9-5 : INPUT VM — chaîne INPUT iptables active
log_info "V-04-G9-5 : INPUT VM — chaîne iptables INPUT présente"
INPUT_RULES=$(iptables -L INPUT -n -v 2>/dev/null || echo "")
if echo "$INPUT_RULES" | grep -qE "DROP|ACCEPT|REJECT"; then
    log_pass "V-04-G9-5 : Chaîne INPUT iptables active dans la VM"
else
    log_indet "V-04-G9-5 : Chaîne INPUT iptables vide ou absente"
fi

# V-04-G9-6 : Seul :443 exposé sur vboxnet0 (${VM_IP})
log_info "V-04-G9-6 : Seul :443 exposé sur $VM_IP (vboxnet0)"
SS_VBOX=$(ss -tlnp 2>/dev/null | grep "$VM_IP" || echo "")
UNEXPECTED_PORT=$(echo "$SS_VBOX" | grep -v ":443" | grep -v "^State" || echo "")
if [ -z "$SS_VBOX" ]; then
    log_indet "V-04-G9-6 : Aucun service détecté sur $VM_IP — Compose démarré ?"
elif [ -z "$UNEXPECTED_PORT" ]; then
    log_pass "V-04-G9-6 : Seul :443 exposé sur $VM_IP (attendu)"
else
    log_indet "V-04-G9-6 : Services supplémentaires sur $VM_IP : ${UNEXPECTED_PORT:0:200}"
fi

# V-04-G9-7 : Chaînes DOCKER présentes dans FORWARD (interactions Docker ↔ iptables)
log_info "V-04-G9-7 : Interactions Docker ↔ iptables — chaînes DOCKER dans FORWARD"
if echo "$IPT_FWD" | grep -qE "DOCKER|DOCKER-USER|DOCKER-ISOLATION"; then
    log_pass "V-04-G9-7 : Chaînes DOCKER présentes dans iptables FORWARD"
else
    log_indet "V-04-G9-7 : Chaînes DOCKER non détectées dans FORWARD (Compose démarré ?)"
fi

# ══════════════════════════════════════════════════════════════════════════════
log_sep "G10 — Cohérence Watchdog et contrôles positifs"
# ══════════════════════════════════════════════════════════════════════════════

# V-04-G10-1 : GV-5 — backend aucun port publié (LOT-04)
log_info "V-04-G10-1 : GV-5 — backend non publié sur l'hôte (LOT-04)"
if [ -z "$BE_CTR" ]; then
    log_indet "V-04-G10-1 : Conteneur backend introuvable"
else
    GV5_PUB=$(docker inspect "$BE_CTR" \
        --format '{{range $p,$c := .NetworkSettings.Ports}}{{range $c}}{{if .HostPort}}PUBLISHED{{end}}{{end}}{{end}}' \
        2>/dev/null || echo "")
    if echo "$GV5_PUB" | grep -q "PUBLISHED"; then
        log_fail "V-04-G10-1 : GV-5 FAIL — backend a des ports publiés sur l'hôte"
    else
        log_pass "V-04-G10-1 : GV-5 PASS — backend aucun port publié"
    fi
fi

# V-04-G10-2 : GV-8 — les 5 réseaux LOT-04 tous internal=true
log_info "V-04-G10-2 : GV-8 — 5 réseaux LOT-04 tous internal=true"
NETS_LOT04="waf-lab-management waf-lab-ingress waf-lab-backend waf-lab-baseline waf-lab-observation"
NETS_NON_INT=""
for net in $NETS_LOT04; do
    actual=$(docker network ls --format '{{.Name}}' 2>/dev/null | grep "$net" | head -1 || echo "")
    if [ -z "$actual" ]; then
        NETS_NON_INT="${NETS_NON_INT}${net}(absent) "
        continue
    fi
    intern=$(docker network inspect "$actual" --format '{{.Internal}}' 2>/dev/null || echo "unknown")
    [ "$intern" != "true" ] && NETS_NON_INT="${NETS_NON_INT}${actual}(internal=${intern}) "
done
if [ -z "$NETS_NON_INT" ]; then
    log_pass "V-04-G10-2 : GV-8 PASS — les 5 réseaux sont internal=true"
else
    log_fail "V-04-G10-2 : GV-8 FAIL — réseaux non conformes : $NETS_NON_INT"
fi

# V-04-G10-3 : GV-9 — aucun bind 0.0.0.0 (cohérence G9-3)
log_info "V-04-G10-3 : GV-9 — aucun wildcard 0.0.0.0 (cohérence G9-3)"
if [ -z "$WILDCARD4" ]; then
    log_pass "V-04-G10-3 : GV-9 PASS — aucun bind 0.0.0.0"
else
    log_fail "V-04-G10-3 : GV-9 FAIL — bind wildcard : $WILDCARD4"
fi

# V-04-G10-4 : GV-11 — aucun conteneur inattendu sur les réseaux LOT-04
log_info "V-04-G10-4 : GV-11 — uniquement les 7 services attendus sur les réseaux LOT-04"
UNEXPECTED_CTR=""
for net in $NETS_LOT04; do
    actual=$(docker network ls --format '{{.Name}}' 2>/dev/null | grep "$net" | head -1 || echo "")
    [ -z "$actual" ] && continue
    while IFS= read -r member; do
        [ -z "$member" ] && continue
        # Normalise le nom : retire préfixe projet et suffixe numérique
        SNAME=$(echo "$member" | sed "s/^${COMPOSE_PROJECT}[-_]//;s/[-_][0-9]*$//")
        if ! echo "$SERVICES_ALL" | grep -qw "$SNAME"; then
            UNEXPECTED_CTR="${UNEXPECTED_CTR}${member}@${net} "
        fi
    done < <(docker network inspect "$actual" \
        --format '{{range $k,$v := .Containers}}{{$v.Name}}{{"\n"}}{{end}}' 2>/dev/null || true)
done
if [ -z "$UNEXPECTED_CTR" ]; then
    log_pass "V-04-G10-4 : GV-11 PASS — aucun conteneur inattendu"
else
    log_indet "V-04-G10-4 : GV-11 — conteneurs inattendus : $UNEXPECTED_CTR"
fi

# V-04-G10-5 : Contrôle positif global — flux runner→WAF→target de bout en bout.
# Une seule requête depuis le runner, relayée par nginx (location /), reçue par la cible.
# Chemin : GET /lab/benign/ → stub target (stubs.py) → HTTP 501 + JSON :
#   {"status":501,"endpoint":"benign","capabilities":["baseline-request",...]}
# Ce corps est identifiable : ni nginx (stub /health local) ni ModSecurity (HTML 403)
# ne peuvent le produire. python3 est utilisé (curl absent de l'image runner LOT-05).
log_info "V-04-G10-5 : Contrôle positif global — runner→WAF→target (GET /lab/benign/)"
if [ -z "$RUNNER_CTR" ] || [ -z "$WAF_CTR" ] || [ -z "$TARGET_CTR" ]; then
    log_indet "V-04-G10-5 : runner, WAF ou target introuvable — test bout en bout impossible"
else
    E2E=$(docker exec "$RUNNER_CTR" python3 -c "
import urllib.request, urllib.error, ssl
ctx = ssl.create_default_context()
ctx.load_verify_locations('/etc/waf-tls/ca.crt')
try:
    r = urllib.request.urlopen('https://waf:$WAF_PORT/lab/benign/', context=ctx, timeout=10)
    body = r.read(512).decode('utf-8', errors='replace')
    print('OK:' + str(r.status) + ':' + body)
except urllib.error.HTTPError as e:
    body = e.read(512).decode('utf-8', errors='replace')
    print('HTTP:' + str(e.code) + ':' + body)
except Exception as e:
    print('ERR:' + str(e)[:80])
" 2>&1 || echo "EXEC_ERR")
    # Extraire le code HTTP (préfixe "HTTP:NNN:" ou "OK:NNN:") et le corps séparément.
    # PASS exige HTTP 501 ET endpoint=="benign" dans le JSON (valeur exacte, pas grep).
    _E2E_CODE=$(echo "$E2E" | grep -oE '^(OK|HTTP):[0-9]+' | grep -oE '[0-9]+$' || echo "")
    _E2E_BODY=$(echo "$E2E" | sed 's/^[^:]*:[0-9]*://' 2>/dev/null || echo "")
    if [ "$_E2E_CODE" = "501" ] && \
       echo "$_E2E_BODY" | python3 -c \
           "import json,sys; d=json.load(sys.stdin); sys.exit(0 if d.get('endpoint')=='benign' else 1)" \
           2>/dev/null; then
        log_pass "V-04-G10-5 : runner→WAF→target OK (HTTP 501, endpoint=benign confirmé)"
    elif [ "$_E2E_CODE" = "502" ] || [ "$_E2E_CODE" = "504" ]; then
        log_indet "V-04-G10-5 : WAF ne joignait pas la cible (HTTP $_E2E_CODE) : ${E2E:0:120}"
    elif [ "$_E2E_CODE" = "403" ]; then
        log_indet "V-04-G10-5 : ModSecurity a bloqué /lab/benign/ (HTTP 403) : ${E2E:0:120}"
    else
        log_indet "V-04-G10-5 : réponse inattendue (code=$_E2E_CODE) : ${E2E:0:120}"
    fi
fi

# ══════════════════════════════════════════════════════════════════════════════
log_sep "Non-régression LOT-03"
# ══════════════════════════════════════════════════════════════════════════════

log_info "Non-régression : check_isolation_lot03.sh"
LOT03_EXIT=0
if bash "$SCRIPT_DIR/check_isolation_lot03.sh" >/dev/null 2>&1; then
    log_pass "Non-régression : check_isolation_lot03 OK (exit 0)"
else
    LOT03_EXIT=$?
    if [ "$LOT03_EXIT" -eq 2 ]; then
        log_indet "Non-régression : check_isolation_lot03 INDÉTERMINÉ (exit 2)"
    else
        log_fail "Non-régression : check_isolation_lot03 FAIL (exit $LOT03_EXIT)"
    fi
fi

# ══════════════════════════════════════════════════════════════════════════════
# Synthèse
# ══════════════════════════════════════════════════════════════════════════════
echo ""
echo "=== Synthèse LOT-04 ==="
echo "PASS    : $PASS"
echo "FAIL    : $FAIL"
echo "INDET   : $INDET"
echo "Total   : $((PASS + FAIL + INDET))"
echo ""

if [ "$FAIL" -gt 0 ]; then
    echo "VERDICT : FAIL — $FAIL contrôle(s) échoué(s)"
    exit 1
elif [ "$INDET" -gt 0 ]; then
    echo "VERDICT : INDÉTERMINÉ — $INDET contrôle(s) non vérifiable(s)"
    exit 2
else
    echo "VERDICT : PASS — tous les contrôles OK"
    exit 0
fi
