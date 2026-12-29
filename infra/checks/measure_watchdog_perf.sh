#!/usr/bin/env bash
# measure_watchdog_perf.sh — Mesure cgroup complète du watchdog guest (LOT-15).
#
# Métriques collectées :
#   - CPU cgroup (cpu.stat) : usage_usec, throttled_usec, nr_throttled
#   - Mémoire cgroup : memory.current
#   - Tâches cgroup : pids.current (threads + processus enfants)
#   - Charge indirecte dockerd : delta CPU ticks depuis /proc/PID/stat
#   - Latence HTTP (optionnel) : temps de réponse curl
#
# Usage : ./measure_watchdog_perf.sh [OPTIONS]
#   --duration  SECONDES   Durée totale de mesure (défaut : 120)
#   --interval  SECONDES   Période d'échantillonnage (défaut : 2)
#   --run-id    LABEL      Identifiant de la mesure (défaut : timestamp)
#   --http-url  URL        URL à tester pour la latence HTTP (optionnel)
#
# Prérequis : cgroup v2, service waf-watchdog-guest.service actif.
# Le watchdog NE DOIT PAS être arrêté pendant la mesure.

set -euo pipefail

DURATION=120
INTERVAL=2
RUN_ID="$(date +%Y%m%dT%H%M%S)"
HTTP_URL=""

while [[ $# -gt 0 ]]; do
    case "$1" in
        --duration) DURATION="$2";  shift 2 ;;
        --interval) INTERVAL="$2";  shift 2 ;;
        --run-id)   RUN_ID="$2";    shift 2 ;;
        --http-url) HTTP_URL="$2";  shift 2 ;;
        *) echo "Option inconnue : $1" >&2; exit 1 ;;
    esac
done

# ── Trouver le cgroup v2 du service ──────────────────────────────────────────

CGROUP_PATH=""
for candidate in \
    "/sys/fs/cgroup/system.slice/waf-watchdog-guest.service" \
    "/sys/fs/cgroup/waf-watchdog-guest.service"
do
    if [[ -d "$candidate" ]]; then
        CGROUP_PATH="$candidate"
        break
    fi
done

if [[ -z "$CGROUP_PATH" ]]; then
    CGROUP_PATH=$(find /sys/fs/cgroup -name "waf-watchdog-guest.service" \
                  -type d 2>/dev/null | head -1 || true)
fi

if [[ -z "$CGROUP_PATH" ]]; then
    echo "ERREUR : cgroup waf-watchdog-guest.service introuvable." \
         "Service actif ?" >&2
    exit 2
fi

# ── Helpers ───────────────────────────────────────────────────────────────────

DOCKERD_PID=$(pgrep -x dockerd 2>/dev/null | head -1 || true)
CLKTCK=$(getconf CLK_TCK 2>/dev/null || echo 100)

_read_cpu_stat() {
    local f="$CGROUP_PATH/cpu.stat"
    [[ -f "$f" ]] || { echo "0 0 0"; return; }
    local usage=0 throttled=0 nr=0
    while IFS=' ' read -r key val; do
        case "$key" in
            usage_usec)     usage="$val" ;;
            throttled_usec) throttled="$val" ;;
            nr_throttled)   nr="$val" ;;
        esac
    done < "$f"
    printf "%d %d %d\n" "$usage" "$throttled" "$nr"
}

_read_memory() {
    local f="$CGROUP_PATH/memory.current"
    [[ -f "$f" ]] && cat "$f" || echo "0"
}

_read_pids() {
    local f="$CGROUP_PATH/pids.current"
    [[ -f "$f" ]] && cat "$f" || echo "0"
}

_read_dockerd_cpu() {
    [[ -n "$DOCKERD_PID" ]] || { echo "0"; return; }
    local f="/proc/$DOCKERD_PID/stat"
    [[ -f "$f" ]] || { echo "0"; return; }
    awk '{print $14+$15}' "$f" 2>/dev/null || echo "0"
}

_measure_http() {
    [[ -n "$HTTP_URL" ]] || { echo "null"; return; }
    curl -o /dev/null -s -w "%{time_total}" --max-time 5 "$HTTP_URL" 2>/dev/null \
        || echo "null"
}

# ── Collecte des valeurs initiales ───────────────────────────────────────────

read -r CPU_USAGE_0 CPU_THROTTLED_0 CPU_NR_0 <<< "$(_read_cpu_stat)"
DOCKERD_CPU_0=$(_read_dockerd_cpu)
STARTED_AT=$(date -u +%Y-%m-%dT%H:%M:%SZ)
DEADLINE=$(( $(date +%s) + DURATION ))

# ── Sortie JSON ───────────────────────────────────────────────────────────────

printf '{\n'
printf '  "schema_version": 1,\n'
printf '  "run_id": "%s",\n' "$RUN_ID"
printf '  "cgroup_path": "%s",\n' "$CGROUP_PATH"
printf '  "dockerd_pid": "%s",\n' "${DOCKERD_PID:-none}"
printf '  "duration_s": %d,\n' "$DURATION"
printf '  "interval_s": %s,\n' "$INTERVAL"
printf '  "started_at": "%s",\n' "$STARTED_AT"
printf '  "samples": [\n'

FIRST=1
while [[ $(date +%s) -lt $DEADLINE ]]; do
    sleep "$INTERVAL"

    TS=$(date -u +%Y-%m-%dT%H:%M:%SZ)
    read -r CPU_USAGE CPU_THROTTLED CPU_NR <<< "$(_read_cpu_stat)"
    MEM=$(_read_memory)
    PIDS=$(_read_pids)
    DOCKERD_CPU=$(_read_dockerd_cpu)
    HTTP_S=$(_measure_http)

    [[ $FIRST -eq 1 ]] || printf '    ,\n'
    FIRST=0

    printf '    {\n'
    printf '      "ts": "%s",\n' "$TS"
    printf '      "cpu_usage_usec_delta": %d,\n' "$(( CPU_USAGE - CPU_USAGE_0 ))"
    printf '      "throttled_usec_delta": %d,\n' "$(( CPU_THROTTLED - CPU_THROTTLED_0 ))"
    printf '      "nr_throttled_delta": %d,\n'   "$(( CPU_NR - CPU_NR_0 ))"
    printf '      "memory_current_bytes": %s,\n' "$MEM"
    printf '      "pids_current": %s,\n' "$PIDS"
    printf '      "dockerd_cpu_ticks_delta": %d,\n' "$(( DOCKERD_CPU - DOCKERD_CPU_0 ))"
    printf '      "http_time_total_s": %s\n' "$HTTP_S"
    printf '    }\n'
done

printf '  ],\n'
printf '  "finished_at": "%s"\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
printf '}\n'
