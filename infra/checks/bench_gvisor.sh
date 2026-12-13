#!/usr/bin/env bash
# bench_gvisor.sh — Mesures comparatives runc vs runsc (gVisor Systrap) — T-04-L
#
# Lance playground-target successivement sous runc (défaut) et runsc (gVisor Systrap),
# mesure 4 dimensions, produit un rapport comparatif.
# Périmètre : target uniquement. WAF jamais sous gVisor (§12.4 WATCHDOG-GUEST-DESIGN.md).
#
# Usage :
#   sudo bash bench_gvisor.sh
#   sudo bash bench_gvisor.sh --iterations 100 --image waf-playground-target:lot-04 --out /tmp/bench.txt
#
# Variables d'environnement (toutes optionnelles) :
#   BENCH_IMAGE, BENCH_ITER, BENCH_OUT, WAF_TARGET_PORT
#
# Codes de sortie :
#   0 — mesures complètes
#   1 — erreur bloquante (image absente, runsc absent)
#   2 — mesures partielles (runsc absent : seul runc mesuré)

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"

TARGET_IMAGE="${BENCH_IMAGE:-waf-playground-target:lot-04}"
ITERATIONS="${BENCH_ITER:-50}"
OUT_FILE="${BENCH_OUT:-${SCRIPT_DIR}/../../docs/preuves/bench-gvisor-${TIMESTAMP}.txt}"
TARGET_PORT="${WAF_TARGET_PORT:-8001}"
BENCH_NET="waf-bench-gvisor-$$"
CTR_RUNC="bench-target-runc-$$"
CTR_RUNSC="bench-target-runsc-$$"
RUNSC_AVAILABLE=0

while [[ $# -gt 0 ]]; do
    case "$1" in
        --iterations) ITERATIONS="$2"; shift 2 ;;
        --image)      TARGET_IMAGE="$2"; shift 2 ;;
        --out)        OUT_FILE="$2"; shift 2 ;;
        *) echo "Option inconnue : $1" >&2; exit 1 ;;
    esac
done

# ── Helpers ──────────────────────────────────────────────────────────────────

log()   { echo "[bench] $*"; }
fatal() { echo "[ERREUR] $*" >&2; exit 1; }

# Affiche et écrit dans le fichier de sortie
out() {
    echo "$*"
    echo "$*" >> "$OUT_FILE"
}

# Nettoyage garanti (même en cas d'erreur)
cleanup() {
    log "Nettoyage..."
    docker rm -f "$CTR_RUNC"  2>/dev/null || true
    docker rm -f "$CTR_RUNSC" 2>/dev/null || true
    docker network rm "$BENCH_NET" 2>/dev/null || true
}
trap cleanup EXIT

# Attend que le conteneur soit healthy (healthcheck Docker)
wait_healthy() {
    local ctr="$1" max_wait="${2:-30}"
    local elapsed=0
    while [ "$elapsed" -lt "$max_wait" ]; do
        STATUS=$(docker inspect "$ctr" --format '{{.State.Health.Status}}' 2>/dev/null || echo "absent")
        [ "$STATUS" = "healthy" ] && return 0
        sleep 2
        elapsed=$((elapsed + 2))
    done
    echo "TIMEOUT"
    return 1
}

# Mesure de latence (N requêtes HTTP GET /health depuis l'intérieur du conteneur)
# Retourne : min_ms median_ms p95_ms max_ms avg_ms
measure_latency() {
    local ctr="$1" n="$2" port="$3"
    docker exec "$ctr" python3 - "$n" "$port" <<'EOF'
import sys, time, statistics, urllib.request

n = int(sys.argv[1])
port = int(sys.argv[2])
url = f"http://localhost:{port}/health"
times = []
# Warmup 5 requêtes non comptées
for _ in range(5):
    try:
        urllib.request.urlopen(url, timeout=5)
    except Exception:
        pass

for _ in range(n):
    t0 = time.perf_counter()
    try:
        urllib.request.urlopen(url, timeout=5)
        times.append((time.perf_counter() - t0) * 1000)
    except Exception as e:
        times.append(9999.0)  # erreur comptée comme latence max

times.sort()
p95 = times[int(len(times) * 0.95)]
print(f"{min(times):.2f} {statistics.median(times):.2f} {p95:.2f} {max(times):.2f} {statistics.mean(times):.2f}")
EOF
}

# Mesure de débit SQLite (écritures via appel direct sqlite3 dans le conteneur)
# Retourne : durée_ms_total opérations_par_seconde
measure_sqlite() {
    local ctr="$1" port="$2"
    docker exec "$ctr" python3 - "$port" <<'EOF'
import sys, time, sqlite3, tempfile, os

port = int(sys.argv[1])
# Crée une base temporaire dans /tmp (toujours inscriptible même en gVisor)
db_path = "/tmp/bench_sqlite_test.db"
n_ops = 500

try:
    conn = sqlite3.connect(db_path)
    conn.execute("CREATE TABLE IF NOT EXISTS bench (id INTEGER PRIMARY KEY, val TEXT)")
    conn.commit()

    t0 = time.perf_counter()
    for i in range(n_ops):
        conn.execute("INSERT INTO bench (val) VALUES (?)", (f"row-{i}",))
    conn.commit()
    t_write = time.perf_counter() - t0

    t0 = time.perf_counter()
    list(conn.execute("SELECT * FROM bench"))
    t_read = time.perf_counter() - t0

    conn.close()
    os.unlink(db_path)

    write_ops = n_ops / t_write
    read_ops  = n_ops / t_read
    print(f"{t_write*1000:.1f} {write_ops:.0f} {t_read*1000:.1f} {read_ops:.0f}")
except Exception as e:
    print(f"ERROR: {e}")
EOF
}

# CPU et RAM via docker stats --no-stream
measure_resources() {
    local ctr="$1"
    docker stats --no-stream --format "{{.CPUPerc}} {{.MemUsage}}" "$ctr" 2>/dev/null \
        | head -1 || echo "N/A N/A"
}

# Temps de démarrage jusqu'à healthy
measure_startup() {
    local ctr="$1"
    docker inspect "$ctr" \
        --format '{{.State.StartedAt}} {{range .State.Health.Log}}{{.End}}{{end}}' \
        2>/dev/null | awk '{print NF}' || echo "N/A"
}

# ── Vérifications préalables ──────────────────────────────────────────────────

log "=== bench_gvisor.sh === $TIMESTAMP"
log "Image : $TARGET_IMAGE | Itérations : $ITERATIONS | Sortie : $OUT_FILE"

# Image présente ?
if ! docker image inspect "$TARGET_IMAGE" >/dev/null 2>&1; then
    fatal "Image $TARGET_IMAGE introuvable. Builder d'abord : docker compose -f docker-compose.lot-04.yml build target"
fi

# runsc disponible ?
if docker info 2>/dev/null | grep -q "runsc"; then
    RUNSC_AVAILABLE=1
    log "Runtime runsc détecté."
else
    log "AVERTISSEMENT : runtime runsc non détecté dans Docker. Seul runc sera mesuré."
    log "Pour installer gVisor Systrap : https://gvisor.dev/docs/user_guide/install/"
fi

# Répertoire de sortie
mkdir -p "$(dirname "$OUT_FILE")"
> "$OUT_FILE"

# ── Réseau de bench isolé ─────────────────────────────────────────────────────

log "Création réseau bench isolé ($BENCH_NET)..."
docker network create --internal "$BENCH_NET" >/dev/null

# ── Mesures runc (runtime par défaut) ────────────────────────────────────────

log "Démarrage target sous runc..."
T_START_RUNC=$(date +%s%3N)
docker run -d \
    --name "$CTR_RUNC" \
    --runtime runc \
    --network "$BENCH_NET" \
    --env WAF_TARGET_MODE=simulate \
    --env WAF_TARGET_PORT="$TARGET_PORT" \
    --env WAF_TARGET_DATA_DIR=/tmp/target-data \
    --health-cmd "python3 -c \"import urllib.request; urllib.request.urlopen('http://localhost:${TARGET_PORT}/health')\"" \
    --health-interval 2s \
    --health-timeout 5s \
    --health-retries 15 \
    --health-start-period 5s \
    "$TARGET_IMAGE" >/dev/null

if ! wait_healthy "$CTR_RUNC" 60; then
    fatal "target (runc) n'a pas atteint l'état healthy en 60 s"
fi
T_HEALTHY_RUNC=$(date +%s%3N)
STARTUP_RUNC=$((T_HEALTHY_RUNC - T_START_RUNC))

log "Mesure latence runc (${ITERATIONS} requêtes)..."
LAT_RUNC=$(measure_latency "$CTR_RUNC" "$ITERATIONS" "$TARGET_PORT")
LAT_RUNC_MIN=$(echo "$LAT_RUNC" | awk '{print $1}')
LAT_RUNC_MED=$(echo "$LAT_RUNC" | awk '{print $2}')
LAT_RUNC_P95=$(echo "$LAT_RUNC" | awk '{print $3}')
LAT_RUNC_MAX=$(echo "$LAT_RUNC" | awk '{print $4}')
LAT_RUNC_AVG=$(echo "$LAT_RUNC" | awk '{print $5}')

log "Mesure SQLite runc (500 ops)..."
SQLITE_RUNC=$(measure_sqlite "$CTR_RUNC" "$TARGET_PORT")
SQLITE_RUNC_W_MS=$(echo "$SQLITE_RUNC"  | awk '{print $1}')
SQLITE_RUNC_W_OPS=$(echo "$SQLITE_RUNC" | awk '{print $2}')
SQLITE_RUNC_R_MS=$(echo "$SQLITE_RUNC"  | awk '{print $3}')
SQLITE_RUNC_R_OPS=$(echo "$SQLITE_RUNC" | awk '{print $4}')

log "Mesure ressources runc (CPU / RAM idle)..."
sleep 2  # laisse le conteneur se stabiliser
RES_RUNC=$(measure_resources "$CTR_RUNC")
CPU_RUNC=$(echo "$RES_RUNC" | awk '{print $1}')
RAM_RUNC=$(echo "$RES_RUNC" | awk '{print $2, $3, $4}')

docker rm -f "$CTR_RUNC" >/dev/null
log "target runc arrêté."

# ── Mesures runsc (gVisor Systrap) ────────────────────────────────────────────

STARTUP_RUNSC="N/A"
LAT_RUNSC_MIN="N/A"; LAT_RUNSC_MED="N/A"; LAT_RUNSC_P95="N/A"
LAT_RUNSC_MAX="N/A"; LAT_RUNSC_AVG="N/A"
SQLITE_RUNSC_W_MS="N/A"; SQLITE_RUNSC_W_OPS="N/A"
SQLITE_RUNSC_R_MS="N/A"; SQLITE_RUNSC_R_OPS="N/A"
CPU_RUNSC="N/A"; RAM_RUNSC="N/A"

if [ "$RUNSC_AVAILABLE" -eq 1 ]; then
    log "Démarrage target sous runsc (gVisor Systrap)..."
    T_START_RUNSC=$(date +%s%3N)
    docker run -d \
        --name "$CTR_RUNSC" \
        --runtime runsc \
        --network "$BENCH_NET" \
        --env WAF_TARGET_MODE=simulate \
        --env WAF_TARGET_PORT="$TARGET_PORT" \
        --env WAF_TARGET_DATA_DIR=/tmp/target-data \
        --health-cmd "python3 -c \"import urllib.request; urllib.request.urlopen('http://localhost:${TARGET_PORT}/health')\"" \
        --health-interval 2s \
        --health-timeout 5s \
        --health-retries 15 \
        --health-start-period 10s \
        "$TARGET_IMAGE" >/dev/null

    if ! wait_healthy "$CTR_RUNSC" 90; then
        log "AVERTISSEMENT : target (runsc) n'a pas atteint healthy en 90 s — mesures partielles"
        docker rm -f "$CTR_RUNSC" 2>/dev/null || true
        RUNSC_AVAILABLE=0
    else
        T_HEALTHY_RUNSC=$(date +%s%3N)
        STARTUP_RUNSC=$((T_HEALTHY_RUNSC - T_START_RUNSC))

        log "Mesure latence runsc (${ITERATIONS} requêtes)..."
        LAT_RUNSC=$(measure_latency "$CTR_RUNSC" "$ITERATIONS" "$TARGET_PORT")
        LAT_RUNSC_MIN=$(echo "$LAT_RUNSC" | awk '{print $1}')
        LAT_RUNSC_MED=$(echo "$LAT_RUNSC" | awk '{print $2}')
        LAT_RUNSC_P95=$(echo "$LAT_RUNSC" | awk '{print $3}')
        LAT_RUNSC_MAX=$(echo "$LAT_RUNSC" | awk '{print $4}')
        LAT_RUNSC_AVG=$(echo "$LAT_RUNSC" | awk '{print $5}')

        log "Mesure SQLite runsc (500 ops)..."
        SQLITE_RUNSC=$(measure_sqlite "$CTR_RUNSC" "$TARGET_PORT")
        SQLITE_RUNSC_W_MS=$(echo "$SQLITE_RUNSC"  | awk '{print $1}')
        SQLITE_RUNSC_W_OPS=$(echo "$SQLITE_RUNSC" | awk '{print $2}')
        SQLITE_RUNSC_R_MS=$(echo "$SQLITE_RUNSC"  | awk '{print $3}')
        SQLITE_RUNSC_R_OPS=$(echo "$SQLITE_RUNSC" | awk '{print $4}')

        log "Mesure ressources runsc (CPU / RAM idle)..."
        sleep 2
        RES_RUNSC=$(measure_resources "$CTR_RUNSC")
        CPU_RUNSC=$(echo "$RES_RUNSC" | awk '{print $1}')
        RAM_RUNSC=$(echo "$RES_RUNSC" | awk '{print $2, $3, $4}')

        docker rm -f "$CTR_RUNSC" >/dev/null
        log "target runsc arrêté."
    fi
else
    log "runsc absent — rapport partiel (runc uniquement)."
fi

# ── Rapport ───────────────────────────────────────────────────────────────────

out ""
out "============================================================"
out " bench_gvisor.sh — Rapport comparatif runc vs runsc"
out " Date     : $TIMESTAMP"
out " Image    : $TARGET_IMAGE"
out " Profil VM: Minimal (2 vCPU / 3,8 Go — ST-05 T-03-G)"
out " Itér.    : $ITERATIONS requêtes latence | 500 ops SQLite"
out "============================================================"
out ""
out "1. Temps de démarrage jusqu'à healthy"
out "   runc  : ${STARTUP_RUNC} ms"
out "   runsc : ${STARTUP_RUNSC} ms"
out ""
out "2. Latence HTTP GET /health (ms) — mesurée depuis l'intérieur du conteneur"
out "   Métrique   | runc          | runsc"
out "   -----------|---------------|---------------"
out "   min        | ${LAT_RUNC_MIN}      | ${LAT_RUNSC_MIN}"
out "   médiane    | ${LAT_RUNC_MED}      | ${LAT_RUNSC_MED}"
out "   p95        | ${LAT_RUNC_P95}      | ${LAT_RUNSC_P95}"
out "   max        | ${LAT_RUNC_MAX}      | ${LAT_RUNSC_MAX}"
out "   moyenne    | ${LAT_RUNC_AVG}      | ${LAT_RUNSC_AVG}"
out ""
out "3. Débit SQLite — 500 INSERT puis 500 SELECT en mémoire (/tmp)"
out "   Opération  | runc                   | runsc"
out "   -----------|------------------------|------------------------"
out "   Écriture   | ${SQLITE_RUNC_W_MS} ms / ${SQLITE_RUNC_W_OPS} ops/s   | ${SQLITE_RUNSC_W_MS} ms / ${SQLITE_RUNSC_W_OPS} ops/s"
out "   Lecture    | ${SQLITE_RUNC_R_MS} ms / ${SQLITE_RUNC_R_OPS} ops/s   | ${SQLITE_RUNSC_R_MS} ms / ${SQLITE_RUNSC_R_OPS} ops/s"
out ""
out "4. Ressources conteneur (idle, docker stats --no-stream)"
out "   runc  CPU : ${CPU_RUNC}  RAM : ${RAM_RUNC}"
out "   runsc CPU : ${CPU_RUNSC}  RAM : ${RAM_RUNSC}"
out ""
out "Statut runsc disponible : $([ "$RUNSC_AVAILABLE" -eq 1 ] && echo 'OUI' || echo 'NON — rapport partiel')"
out ""
out "Prochaine étape : soumettre ce rapport à validation humaine avant toute adoption."
out "Référence : WATCHDOG-GUEST-DESIGN.md §12.6 — Adoption conditionnée aux mesures."
out "============================================================"

echo ""
log "Rapport enregistré : $OUT_FILE"

if [ "$RUNSC_AVAILABLE" -eq 0 ]; then
    exit 2
fi
exit 0
