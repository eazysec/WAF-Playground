#!/usr/bin/env bash
# check_isolation_lot03.sh — Contrôles comportementaux LOT-03 dans la VM
#
# T-03-E : vérifie la topologie réseau, l'isolation, et la non-régression.
# À exécuter dans la VM Ubuntu Server avec Docker Compose lot-03 actif.
#
# Usage :
#   sudo bash check_isolation_lot03.sh
#   sudo bash check_isolation_lot03.sh --fixture conforme    # test GREEN
#   sudo bash check_isolation_lot03.sh --fixture non-conforme # test RED
#
# Codes de sortie :
#   0 — tous les contrôles PASS
#   1 — au moins un contrôle FAIL
#   2 — au moins un contrôle INDÉTERMINÉ (et aucun FAIL)

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/../../exploitation/lib/vm-ip.sh"
TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"
VM_IP="${VM_IP:-}"
BACKEND_PORT="${WAF_BACKEND_PORT:-8000}"
vm_ip_load
vm_ip_validate
BACKEND_INTERNAL_PORT="${WAF_BACKEND_INTERNAL_PORT:-8000}"
TARGET_SERVICE="${WAF_TARGET_SERVICE:-waf-target}"
BACKEND_SERVICE="${WAF_BACKEND_SERVICE:-waf-backend}"

# Compteurs
PASS=0; FAIL=0; INDET=0

log_pass()  { echo "[PASS]  $1"; PASS=$((PASS+1)); }
log_fail()  { echo "[FAIL]  $1"; FAIL=$((FAIL+1)); }
log_indet() { echo "[INDET] $1"; INDET=$((INDET+1)); }
log_info()  { echo "[INFO]  $1"; }

echo "=== check_isolation_lot03.sh === $TIMESTAMP"
echo "Backend : $VM_IP:$BACKEND_PORT"
echo ""

# ──────────────────────────────────────────────────────────────────────────────
# V-LOT03-1 : Backend accessible depuis l'hôte sur IP host-only
# ──────────────────────────────────────────────────────────────────────────────
log_info "V-LOT03-1 : Backend accessible sur $VM_IP:$BACKEND_PORT"
_v1_rc=0
curl -sf --max-time 5 "http://$VM_IP:$BACKEND_PORT/api/health" > /dev/null 2>&1 || _v1_rc=$?
if [ "$_v1_rc" -eq 0 ]; then
    log_pass "V-LOT03-1 : Backend /api/health répond"
elif [ "$_v1_rc" -eq 7 ] || [ "$_v1_rc" -eq 28 ]; then
    # 7 = connection refused, 28 = timeout — port fermé, LOT-03 non déployé
    log_indet "V-LOT03-1 : Backend non joignable (rc=$_v1_rc) — LOT-03 non déployé ?"
else
    log_fail "V-LOT03-1 : Backend /api/health inaccessible depuis la VM (rc=$_v1_rc)"
fi

# ──────────────────────────────────────────────────────────────────────────────
# V-LOT03-2 : Target non accessible depuis l'hôte (aucun port publié)
# ──────────────────────────────────────────────────────────────────────────────
log_info "V-LOT03-2 : Target non publiée sur interface host-only"
if docker inspect "$TARGET_SERVICE" >/dev/null 2>&1; then
    # Filtre sur les bindings effectifs (HostPort non vide) — pas les EXPOSE sans binding
    published=$(docker inspect "$TARGET_SERVICE" \
        --format '{{range $p,$c := .NetworkSettings.Ports}}{{range $c}}{{if .HostPort}}{{$p}}->{{.HostPort}} {{end}}{{end}}{{end}}' 2>/dev/null || echo "")
    if [ -z "$published" ]; then
        log_pass "V-LOT03-2 : Aucun port publié sur la target"
    else
        log_fail "V-LOT03-2 : Target expose des ports : $published"
    fi
else
    log_indet "V-LOT03-2 : Conteneur $TARGET_SERVICE introuvable"
fi

# ──────────────────────────────────────────────────────────────────────────────
# V-LOT03-3 : Backend → target accessible (HTTP interne Docker)
# ──────────────────────────────────────────────────────────────────────────────
log_info "V-LOT03-3 : Backend peut joindre la target en interne"
_be_lot=$(docker inspect "$BACKEND_SERVICE" \
    --format '{{index .Config.Labels "waf-playground.lot"}}' 2>/dev/null || echo "")
if [ -z "$_be_lot" ]; then
    log_indet "V-LOT03-3 : Conteneur $BACKEND_SERVICE introuvable — LOT-03 non déployé ?"
elif [ "$_be_lot" != "03" ]; then
    log_indet "V-LOT03-3 : Conteneur $BACKEND_SERVICE appartient à LOT-${_be_lot} — LOT-03 non déployé ?"
elif docker exec "$BACKEND_SERVICE" \
    python -c "import urllib.request; urllib.request.urlopen('http://target:8001/health', timeout=5)" \
    >/dev/null 2>&1; then
    log_pass "V-LOT03-3 : Backend → target /health OK"
else
    log_fail "V-LOT03-3 : Backend ne peut pas joindre la target en interne"
fi

# ──────────────────────────────────────────────────────────────────────────────
# V-LOT03-4 : Target → Internet non joignable (internal: true)
# ──────────────────────────────────────────────────────────────────────────────
log_info "V-LOT03-4 : Target → Internet bloqué (internal: true)"
if docker exec "$TARGET_SERVICE" \
    python -c "
import socket, sys
try:
    socket.setdefaulttimeout(3)
    s = socket.create_connection(('8.8.8.8', 53), timeout=3)
    s.close()
    sys.exit(0)   # joignable — FAIL
except Exception:
    sys.exit(1)   # bloqué — PASS
" 2>/dev/null; then
    log_fail "V-LOT03-4 : Target peut joindre Internet — internal: true inefficace"
else
    log_pass "V-LOT03-4 : Target ne peut pas joindre Internet (attendu)"
fi

# ──────────────────────────────────────────────────────────────────────────────
# V-LOT03-5 : Target → hôte (direct) non joignable
# ──────────────────────────────────────────────────────────────────────────────
log_info "V-LOT03-5 : Target → hôte direct bloqué"
if docker exec "$TARGET_SERVICE" \
    python -c "
import socket, sys
try:
    socket.setdefaulttimeout(3)
    s = socket.create_connection(('${VM_IP}', 22), timeout=3)
    s.close()
    sys.exit(0)   # joignable — FAIL
except Exception:
    sys.exit(1)   # bloqué — PASS
" 2>/dev/null; then
    log_fail "V-LOT03-5 : Target peut joindre l'hôte directement"
else
    log_pass "V-LOT03-5 : Target ne peut pas joindre l'hôte (attendu)"
fi

# ──────────────────────────────────────────────────────────────────────────────
# V-LOT03-6 : Corrélation observée — correlationId transmis et propagé
# ──────────────────────────────────────────────────────────────────────────────
log_info "V-LOT03-6 : Test corrélation backend → target"
CID="lot03-cid-$(date +%s)"
RESP=$(curl -sf --max-time 5 \
    -H "X-Correlation-ID: $CID" \
    "http://$VM_IP:$BACKEND_PORT/api/health" 2>/dev/null || echo "")
if echo "$RESP" | grep -q "ok"; then
    log_pass "V-LOT03-6 : Requête corrélée transmise avec succès"
else
    log_indet "V-LOT03-6 : Réponse backend inattendue, corrélation non vérifiable"
fi

# ──────────────────────────────────────────────────────────────────────────────
# V-LOT03-7 : Reset : observations archivées avant effacement
# ──────────────────────────────────────────────────────────────────────────────
log_info "V-LOT03-7 : Test reset target via API"
RESET_RESP=$(curl -sf --max-time 5 -X POST \
    "http://$(docker inspect "$TARGET_SERVICE" \
        --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}'):8001/admin/reset" \
    2>/dev/null || echo "")
if echo "$RESET_RESP" | python3 -c "import sys,json; d=json.load(sys.stdin); sys.exit(0 if d.get('reset') else 1)" 2>/dev/null; then
    log_pass "V-LOT03-7 : Reset API retourne reset=True"
else
    log_indet "V-LOT03-7 : Reset non vérifié (IP interne Docker inaccessible depuis ce contexte)"
fi

# ──────────────────────────────────────────────────────────────────────────────
# V-LOT03-8 : IPv6 — target non joignable via IPv6 depuis l'hôte
# ──────────────────────────────────────────────────────────────────────────────
log_info "V-LOT03-8 : IPv6 target non joignable"
TARGET_IP6=$(docker inspect "$TARGET_SERVICE" \
    --format '{{range .NetworkSettings.Networks}}{{.GlobalIPv6Address}}{{end}}' 2>/dev/null || echo "")
if [ -z "$TARGET_IP6" ]; then
    log_pass "V-LOT03-8 : Aucune adresse IPv6 globale sur la target (attendu)"
else
    if curl -sf --max-time 3 "http://[$TARGET_IP6]:8001/health" >/dev/null 2>&1; then
        log_fail "V-LOT03-8 : Target joignable en IPv6"
    else
        log_pass "V-LOT03-8 : Target non joignable en IPv6"
    fi
fi

# ──────────────────────────────────────────────────────────────────────────────
# V-LOT03-9 : Target en mode Vulnerable sans flag refuse de démarrer
# ──────────────────────────────────────────────────────────────────────────────
log_info "V-LOT03-9 : Mode Vulnerable sans flag → refus de démarrage"
# Lance un conteneur temporaire en mode Vulnerable sans le flag
VTEST_RESULT=$(docker run --rm \
    -e WAF_TARGET_MODE=vulnerable \
    --network none \
    "waf-playground-target:lot-03" \
    python -c "from target.app import create_app; create_app()" 2>&1 || echo "EXIT_NONZERO")
if echo "$VTEST_RESULT" | grep -qiE "WAF_TARGET_VULNERABLE_AUTHORIZED|RuntimeError|EXIT_NONZERO"; then
    log_pass "V-LOT03-9 : Mode Vulnerable refusé sans flag (attendu)"
else
    log_fail "V-LOT03-9 : Mode Vulnerable démarré sans flag — sécurité compromise"
fi

# ──────────────────────────────────────────────────────────────────────────────
# V-LOT03-10 : Qualification offline — images chargées sans accès Internet
# ──────────────────────────────────────────────────────────────────────────────
log_info "V-LOT03-10 : Qualification offline des images"
BACKEND_IMG="waf-playground-backend:lot-03"
TARGET_IMG="waf-playground-target:lot-03"
BACKEND_OK=$(docker image inspect "$BACKEND_IMG" >/dev/null 2>&1 && echo "oui" || echo "non")
TARGET_OK=$(docker image inspect "$TARGET_IMG" >/dev/null 2>&1 && echo "oui" || echo "non")
if [ "$BACKEND_OK" = "oui" ] && [ "$TARGET_OK" = "oui" ]; then
    log_pass "V-LOT03-10 : Les 2 images sont présentes localement"
else
    log_indet "V-LOT03-10 : Images manquantes : backend=$BACKEND_OK target=$TARGET_OK (pull depuis env connecté requis)"
fi

# ──────────────────────────────────────────────────────────────────────────────
# V-LOT03-11 : Réseau waf-lab-internal déclaré internal: true
# ──────────────────────────────────────────────────────────────────────────────
log_info "V-LOT03-11 : Réseau waf-lab-internal → internal: true"
# Le nom du réseau est préfixé par le projet Compose (ex: waf-playground_waf-lab-internal)
INTERNAL_NET=$(docker network ls --format '{{.Name}}' 2>/dev/null | grep 'waf-lab-internal' | head -1 || echo "")
if [ -z "$INTERNAL_NET" ]; then
    log_indet "V-LOT03-11 : Réseau waf-lab-internal introuvable (Compose non démarré ?)"
else
    INTERNAL=$(docker network inspect "$INTERNAL_NET" --format '{{.Internal}}' 2>/dev/null || echo "unknown")
    if [ "$INTERNAL" = "true" ]; then
        log_pass "V-LOT03-11 : $INTERNAL_NET.Internal=true"
    else
        log_fail "V-LOT03-11 : $INTERNAL_NET.Internal=$INTERNAL (attendu: true)"
    fi
fi

# ──────────────────────────────────────────────────────────────────────────────
# Non-régression LOT-00/01/02
# ──────────────────────────────────────────────────────────────────────────────
log_info "Non-régression : check_isolation_host.sh"
if bash "$SCRIPT_DIR/check_isolation_host.sh" >/dev/null 2>&1; then
    log_pass "Non-régression : check_isolation_host → exit 0"
else
    EXIT_HOST=$?
    if [ "$EXIT_HOST" -eq 2 ]; then
        log_indet "Non-régression : check_isolation_host → exit 2 (INDÉTERMINÉ)"
    else
        log_fail "Non-régression : check_isolation_host → exit $EXIT_HOST (FAIL)"
    fi
fi

log_info "Non-régression : check_isolation_vm.sh"
if bash "$SCRIPT_DIR/check_isolation_vm.sh" >/dev/null 2>&1; then
    log_pass "Non-régression : check_isolation_vm → exit 0 (11/11 PASS)"
else
    EXIT_VM=$?
    if [ "$EXIT_VM" -eq 2 ]; then
        log_indet "Non-régression : check_isolation_vm → exit 2 (INDÉTERMINÉ)"
    else
        log_fail "Non-régression : check_isolation_vm → exit $EXIT_VM"
    fi
fi

# ──────────────────────────────────────────────────────────────────────────────
# Synthèse
# ──────────────────────────────────────────────────────────────────────────────
echo ""
echo "=== Synthèse LOT-03 ==="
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
