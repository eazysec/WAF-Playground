#!/usr/bin/env bash
# measure_lot03.sh — T-03-G : mesures CPU, RAM, disque, I/O sous charge
#
# Exécuter dans la VM Ubuntu Server avec le profil lot-03 actif.
# Produit les preuves dans docs/preuves/mesures-lot03-<timestamp>.txt
#
# Usage :
#   sudo bash measure_lot03.sh [--output /path/to/output.txt]

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/../../exploitation/lib/vm-ip.sh"
TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"
PROJECT_DIR="${WAF_PROJECT_DIR:-$(cd "${SCRIPT_DIR}/../.." && pwd)}"
OUTPUT="${1:-$PROJECT_DIR/docs/preuves/mesures-lot03-$TIMESTAMP.txt}"
VM_IP="${VM_IP:-}"
BACKEND_PORT="${WAF_BACKEND_PORT:-8000}"
vm_ip_load
vm_ip_validate
BACKEND_SERVICE="${WAF_BACKEND_SERVICE:-waf-backend}"
TARGET_SERVICE="${WAF_TARGET_SERVICE:-waf-target}"
LOAD_REQUESTS="${WAF_LOAD_REQUESTS:-50}"

mkdir -p "$(dirname "$OUTPUT")"
exec > >(tee "$OUTPUT") 2>&1

echo "=== Mesures LOT-03 — Profil Minimal ==="
echo "Date     : $TIMESTAMP"
echo "Hôte VM  : $(hostname)"
echo "Kernel   : $(uname -r)"
echo ""

# ── Ressources système VM ─────────────────────────────────────────────────────
echo "--- Ressources système VM ---"
echo "CPU :"
nproc && grep "model name" /proc/cpuinfo | head -1
echo ""
echo "RAM :"
free -h
echo ""
echo "Disque :"
df -h /
echo ""

# ── État des conteneurs ───────────────────────────────────────────────────────
echo "--- État Docker Compose lot-03 ---"
docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
echo ""

# ── Baseline sans charge ──────────────────────────────────────────────────────
echo "--- Baseline (repos, sans charge) ---"
docker stats --no-stream --format \
    "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}\t{{.BlockIO}}\t{{.NetIO}}"
echo ""

# ── Génération de charge ──────────────────────────────────────────────────────
echo "--- Génération de charge ($LOAD_REQUESTS requêtes) ---"
for i in $(seq 1 "$LOAD_REQUESTS"); do
    curl -sf --max-time 5 "http://$VM_IP:$BACKEND_PORT/api/health" > /dev/null &
    curl -sf --max-time 5 "http://$VM_IP:$BACKEND_PORT/api/campaigns" > /dev/null &
done
wait
echo "Charge envoyée : $((LOAD_REQUESTS * 2)) requêtes"
echo ""

# ── Mesures sous charge ───────────────────────────────────────────────────────
echo "--- Mesures sous charge ---"
docker stats --no-stream --format \
    "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}\t{{.BlockIO}}\t{{.NetIO}}"
echo ""

# ── I/O disque (iostat) ───────────────────────────────────────────────────────
echo "--- I/O disque (iostat, 5 secondes) ---"
if command -v iostat >/dev/null 2>&1; then
    iostat -x 1 5 2>/dev/null || echo "iostat non disponible"
else
    echo "iostat absent (paquet sysstat requis)"
fi
echo ""

# ── Volumes SQLite ───────────────────────────────────────────────────────────
echo "--- Volumes Docker (utilisation disque) ---"
docker system df -v 2>/dev/null || echo "docker system df indisponible"
echo ""

# ── Crête CPU (mpstat) ───────────────────────────────────────────────────────
echo "--- Crête CPU (mpstat, 5 secondes) ---"
if command -v mpstat >/dev/null 2>&1; then
    mpstat 1 5 2>/dev/null || echo "mpstat non disponible"
else
    echo "mpstat absent (paquet sysstat requis)"
fi
echo ""

echo "=== Fin des mesures ==="
echo "Fichier de preuve : $OUTPUT"
