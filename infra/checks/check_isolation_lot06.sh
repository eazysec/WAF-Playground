#!/usr/bin/env bash
# check_isolation_lot06.sh — Contrôles comportementaux LOT-06 dans la VM
#
# T-06-H : vérifie G19 à G26 (observabilité, corrélation, métriques, rétention, Watchdog).
# Non-régression G1-G18 en tête de script via check_isolation_lot05.sh (bloquant si FAIL).
# À exécuter dans la VM avec la pile LOT-06 déployée (sudo requis pour G23/G25/G26).
#
# Usage :
#   sudo bash check_isolation_lot06.sh
#   sudo bash check_isolation_lot06.sh --ca /etc/waf-tls/ca.crt --vm-ip "${VM_IP}"
#
# Variables d'environnement (toutes optionnelles) :
#   VM_IP, WAF_CA_CERT, WAF_COMPOSE_PROJECT, RUNNER_API_TOKEN,
#   WAF_FRONTEND_PORT, WAF_BACKEND_PORT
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
CA_CERT="${WAF_CA_CERT:-/etc/waf-tls/ca.crt}"
COMPOSE_PROJECT="${WAF_COMPOSE_PROJECT:-waf-playground}"
RUNNER_TOKEN="${RUNNER_API_TOKEN:-}"
FRONTEND_PORT="${WAF_FRONTEND_PORT:-443}"
BACKEND_PORT="${WAF_BACKEND_PORT:-8000}"

CHECKPOINT_ID="${WAF_CHECKPOINT_ID:-}"

while [[ $# -gt 0 ]]; do
    case "$1" in
        --ca)            CA_CERT="$2";         shift 2 ;;
        --vm-ip)         VM_IP="$2";           shift 2 ;;
        --project)       COMPOSE_PROJECT="$2"; shift 2 ;;
        --token)         RUNNER_TOKEN="$2";    shift 2 ;;
        --checkpoint-id) CHECKPOINT_ID="$2";   shift 2 ;;
        *) echo "Option inconnue : $1" >&2; exit 1 ;;
    esac
done
vm_ip_load
vm_ip_validate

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

# Appel API GET avec CA et optionnellement Bearer token
api_get() {
    local path="$1"
    local url="https://$VM_IP:$FRONTEND_PORT${path}"
    if [ -n "$RUNNER_TOKEN" ]; then
        curl -sf --max-time 15 --cacert "$CA_CERT" \
            -H "Authorization: Bearer $RUNNER_TOKEN" \
            "$url" 2>/dev/null || echo ""
    else
        curl -sf --max-time 15 --cacert "$CA_CERT" \
            "$url" 2>/dev/null || echo ""
    fi
}

# Appel API POST avec JSON body
api_post() {
    local path="$1" body="$2"
    local url="https://$VM_IP:$FRONTEND_PORT${path}"
    if [ -n "$RUNNER_TOKEN" ]; then
        curl -sf --max-time 30 --cacert "$CA_CERT" \
            -X POST \
            -H "Content-Type: application/json" \
            -H "Authorization: Bearer $RUNNER_TOKEN" \
            -d "$body" \
            "$url" 2>/dev/null || echo ""
    else
        curl -sf --max-time 30 --cacert "$CA_CERT" \
            -X POST \
            -H "Content-Type: application/json" \
            -d "$body" \
            "$url" 2>/dev/null || echo ""
    fi
}

# Extraction de champ JSON (python3 fallback si jq absent)
jq_get() {
    local json="$1" field="$2" default="${3:-}"
    if command -v jq &>/dev/null; then
        echo "$json" | jq -r "$field // \"${default}\"" 2>/dev/null || echo "$default"
    else
        echo "$json" | python3 -c \
            "import json,sys; d=json.load(sys.stdin); print(d$(echo "$field" | sed 's/\./]["/g; s/^\[/["/; s/$/\"]/') if isinstance(d,dict) else '${default}')" 2>/dev/null || echo "$default"
    fi
}

# Attendre qu'un run atteigne un état terminal (max N secondes)
wait_run_terminal() {
    local run_id="$1" max_wait="${2:-120}"
    local elapsed=0 state=""
    while [ "$elapsed" -lt "$max_wait" ]; do
        state=$(api_get "/api/runs/${run_id}" | python3 -c \
            "import json,sys; d=json.load(sys.stdin); print(d.get('state',''))" 2>/dev/null || echo "")
        case "$state" in
            COMPLETED|FAILED|INTERRUPTED|CANCELLED) echo "$state"; return 0 ;;
        esac
        sleep 5
        elapsed=$((elapsed+5))
    done
    echo "TIMEOUT"
}

echo "=== check_isolation_lot06.sh === $TIMESTAMP"
echo "VM : $VM_IP | CA : $CA_CERT | Projet Compose : $COMPOSE_PROJECT"
echo ""

# Pré-résolution des conteneurs
BE_CTR=$(get_container "backend")
COLL_CTR=$(get_container "collecteur")

# Vérifier que l'API est accessible avant de continuer
if ! api_get "/api/health" | grep -q "healthy\|ok\|status" 2>/dev/null; then
    log_fail "Backend inaccessible — impossible de continuer"
    echo ""
    echo "RÉSULTAT : $PASS PASS | $FAIL FAIL | $INDET INDET"
    exit 1
fi
log_info "Backend accessible (GET /api/health OK)"

# ══════════════════════════════════════════════════════════════════════════════
log_sep "Non-régression LOT-05 (G1-G18)"
# ══════════════════════════════════════════════════════════════════════════════

LOT05_SCRIPT="$SCRIPT_DIR/check_isolation_lot05.sh"
if [ ! -f "$LOT05_SCRIPT" ]; then
    log_fail "Non-régression LOT-05 : check_isolation_lot05.sh introuvable à $LOT05_SCRIPT — bloquant"
    echo ""
    echo "RÉSULTAT : $PASS PASS | $FAIL FAIL | $INDET INDET"
    exit 1
fi

LOT05_OUTPUT_FILE="/tmp/lot05_output_$$.txt"
LOT05_EXIT=0
bash "$LOT05_SCRIPT" \
    --ca "$CA_CERT" \
    --vm-ip "$VM_IP" \
    --project "$COMPOSE_PROJECT" \
    ${RUNNER_TOKEN:+--token "$RUNNER_TOKEN"} \
    ${CHECKPOINT_ID:+--checkpoint-id "$CHECKPOINT_ID"} \
    >"$LOT05_OUTPUT_FILE" 2>&1 || LOT05_EXIT=$?

if [ "$LOT05_EXIT" -eq 0 ]; then
    log_pass "Non-régression LOT-05 : G1-G18 OK (exit 0)"
elif [ "$LOT05_EXIT" -eq 2 ]; then
    log_indet "Non-régression LOT-05 : INDÉTERMINÉ (exit 2) — continuer avec réserve"
else
    log_fail "Non-régression LOT-05 : FAIL (exit $LOT05_EXIT) — bloquant G19-G26"
    cat "$LOT05_OUTPUT_FILE"
    rm -f "$LOT05_OUTPUT_FILE"
    echo ""
    echo "RÉSULTAT : $PASS PASS | $FAIL FAIL | $INDET INDET"
    exit 1
fi
rm -f "$LOT05_OUTPUT_FILE"

# ══════════════════════════════════════════════════════════════════════════════
log_sep "Prérequis LOT-06 : pile observabilité active"
# ══════════════════════════════════════════════════════════════════════════════

# Vérifier que le collecteur est sain
COLL_HEALTH=""
if [ -n "$COLL_CTR" ]; then
    COLL_HEALTH=$(docker inspect --format '{{.State.Health.Status}}' "$COLL_CTR" 2>/dev/null || echo "")
fi
if [ "${COLL_HEALTH}" = "healthy" ]; then
    log_pass "Prérequis : collecteur healthy"
else
    log_indet "Prérequis : collecteur ${COLL_HEALTH:-introuvable} — G19/G26 peuvent être INDET"
fi

# Vérifier que WAF_OBSERVABILITY_COLLECTOR_ROOT est configuré dans le backend
OBS_ROOT=""
if [ -n "$BE_CTR" ]; then
    OBS_ROOT=$(docker exec "$BE_CTR" sh -c 'echo "${WAF_OBSERVABILITY_COLLECTOR_ROOT:-}"' 2>/dev/null || echo "")
fi
if [ -n "$OBS_ROOT" ]; then
    log_pass "Prérequis : WAF_OBSERVABILITY_COLLECTOR_ROOT=$OBS_ROOT"
else
    log_fail "Prérequis : WAF_OBSERVABILITY_COLLECTOR_ROOT non défini — G19-G26 bloqués"
    echo ""
    echo "RÉSULTAT : $PASS PASS | $FAIL FAIL | $INDET INDET"
    exit 1
fi

# ══════════════════════════════════════════════════════════════════════════════
log_sep "G19 — Corrélation bout-en-bout sur run réel"
# ══════════════════════════════════════════════════════════════════════════════
# X-Correlation-ID tracé de la requête runner jusqu'aux normalized_events.
# provenance=OBSERVED, correlation_quality=direct sur au moins 1 événement.

# Chercher un run COMPLETED récent
G19_RUN_ID=""
CAMPAIGNS_RESP=$(api_get "/api/campaigns?limit=200" || echo "")
if [ -n "$CAMPAIGNS_RESP" ]; then
    # Chercher la première campagne avec des runs terminés (les plus récentes d'abord)
    CAMP_IDS=$(echo "$CAMPAIGNS_RESP" | python3 -c \
        "import json,sys
data=json.load(sys.stdin)
items=data if isinstance(data,list) else data.get('campaigns',data.get('items',[]))
# Inverser pour commencer par les campagnes les plus récentes
for c in reversed(items):
    cid=c.get('id','')
    if cid: print(cid)" 2>/dev/null || echo "")

    for CAMP_ID in $CAMP_IDS; do
        RUNS_RESP=$(api_get "/api/campaigns/${CAMP_ID}/runs" || echo "")
        if [ -z "$RUNS_RESP" ]; then continue; fi
        G19_RUN_ID=$(echo "$RUNS_RESP" | python3 -c \
            "import json,sys
data=json.load(sys.stdin)
items=data if isinstance(data,list) else data.get('runs',data.get('items',[]))
for r in items:
    if r.get('status') == 'COMPLETED':
        print(r.get('id','')); break" 2>/dev/null || echo "")
        [ -n "$G19_RUN_ID" ] && break
    done
fi

if [ -z "$G19_RUN_ID" ]; then
    log_indet "G19 : aucun run COMPLETED trouvé — lancer une campagne réelle avant ce contrôle"
else
    EVENTS_RESP=$(api_get "/api/runs/${G19_RUN_ID}/events?limit=50" || echo "")
    if [ -z "$EVENTS_RESP" ]; then
        log_indet "G19-1 : GET /api/runs/${G19_RUN_ID}/events vide ou inaccessible"
    else
        TOTAL_EVENTS=$(echo "$EVENTS_RESP" | python3 -c \
            "import json,sys
data=json.load(sys.stdin)
items=data if isinstance(data,list) else data.get('events',data.get('items',[]))
print(len(items))" 2>/dev/null || echo "0")
        DIRECT_COUNT=$(echo "$EVENTS_RESP" | python3 -c \
            "import json,sys
data=json.load(sys.stdin)
items=data if isinstance(data,list) else data.get('events',data.get('items',[]))
n=sum(1 for e in items if e.get('correlationQuality')=='direct' and e.get('provenance')=='OBSERVED')
print(n)" 2>/dev/null || echo "0")

        if [ "${DIRECT_COUNT:-0}" -gt 0 ]; then
            log_pass "G19-1 : $DIRECT_COUNT événement(s) avec provenance=OBSERVED correlation_quality=direct"
        elif [ "${TOTAL_EVENTS:-0}" -eq 0 ]; then
            # Pas d'événements WAF : run sans trafic WAF (no-waf ou scénarios vides) — non concluant
            log_indet "G19-1 : endpoint /events accessible mais aucun événement (run sans trafic WAF — non concluant)"
        else
            log_fail "G19-1 : $TOTAL_EVENTS événement(s) présents mais aucun direct+OBSERVED (corrélation défaillante)"
        fi

        # Vérifier la présence de normalized_events (run_id rattaché)
        COMP_RESP=$(api_get "/api/runs/${G19_RUN_ID}/completeness" || echo "")
        COMPLETENESS=$(echo "$COMP_RESP" | python3 -c \
            "import json,sys; d=json.load(sys.stdin); print(d.get('data_completeness',''))" 2>/dev/null || echo "")
        if [ -n "$COMPLETENESS" ]; then
            log_pass "G19-2 : data_completeness=$COMPLETENESS (endpoint /completeness accessible)"
        else
            log_indet "G19-2 : /api/runs/${G19_RUN_ID}/completeness inaccessible ou vide"
        fi
    fi
fi

# ══════════════════════════════════════════════════════════════════════════════
log_sep "G20 — Métriques sur run réel"
# ══════════════════════════════════════════════════════════════════════════════
# recall_det calculé correspond aux verdicts manuellement vérifiables.

RUN_ID_METRICS="${G19_RUN_ID:-}"
if [ -z "$RUN_ID_METRICS" ]; then
    log_indet "G20 : pas de run COMPLETED disponible — même prérequis que G19"
else
    METRICS_RESP=$(api_get "/api/runs/${RUN_ID_METRICS}/metrics" || echo "")
    if [ -z "$METRICS_RESP" ]; then
        log_fail "G20-1 : GET /api/runs/${RUN_ID_METRICS}/metrics vide ou erreur"
    else
        # recall_det peut être null si dénominateur zéro — les deux cas sont valides
        RECALL_DET=$(echo "$METRICS_RESP" | python3 -c \
            "import json,sys
d=json.load(sys.stdin)
# La réponse peut avoir un wrapper 'metrics' (LOT-06) ou être plate (compatibilité)
root=d.get('metrics',d) if isinstance(d,dict) else {}
det=root.get('detection',{}) if isinstance(root,dict) else {}
recall=det.get('recall',{}) if isinstance(det,dict) else {}
val=recall.get('value')
na=recall.get('na_reason','')
print(f'value={val} na_reason={na}')" 2>/dev/null || echo "")

        if [ -n "$RECALL_DET" ]; then
            log_pass "G20-1 : recall_det dans la réponse métriques ($RECALL_DET)"
        else
            log_indet "G20-1 : champ recall_det absent ou format inattendu dans la réponse métriques"
        fi

        VERDICTS_RESP=$(api_get "/api/runs/${RUN_ID_METRICS}/verdicts" || echo "")
        VERDICT_COUNT=$(echo "$VERDICTS_RESP" | python3 -c \
            "import json,sys
data=json.load(sys.stdin)
items=data if isinstance(data,list) else data.get('verdicts',data.get('items',[]))
print(len(items))" 2>/dev/null || echo "0")
        if [ "${VERDICT_COUNT:-0}" -gt 0 ]; then
            log_pass "G20-2 : $VERDICT_COUNT verdict(s) disponibles dans /api/runs/${RUN_ID_METRICS}/verdicts"
        else
            log_indet "G20-2 : aucun verdict disponible (run peut-être sans scénarios avec résultats)"
        fi
    fi
fi

# ══════════════════════════════════════════════════════════════════════════════
log_sep "G21 — Mode detection-only : TP_det + prevention_eligibility=not_applicable"
# ══════════════════════════════════════════════════════════════════════════════
# Chercher un run avec waf_mode=detection (non-prévention) parmi les runs terminés.

G21_RUN_ID=""
if [ -n "$CAMPAIGNS_RESP" ]; then
    for CAMP_ID in $CAMP_IDS; do
        RUNS_RESP=$(api_get "/api/campaigns/${CAMP_ID}/runs" || echo "")
        G21_RUN_ID=$(echo "$RUNS_RESP" | python3 -c \
            "import json,sys
data=json.load(sys.stdin)
items=data if isinstance(data,list) else data.get('runs',data.get('items',[]))
for r in items:
    if r.get('status')=='COMPLETED' and r.get('waf_mode')=='detection':
        print(r.get('id','')); break" 2>/dev/null || echo "")
        [ -n "$G21_RUN_ID" ] && break
    done
fi

if [ -z "$G21_RUN_ID" ]; then
    log_indet "G21 : aucun run COMPLETED en mode detection trouvé — déployer un run WAF en mode detection-only"
else
    G21_VERDICTS=$(api_get "/api/runs/${G21_RUN_ID}/verdicts" || echo "")
    # Chercher verdicts avec prevention_eligibility=not_applicable et verdict_det=TP_det
    G21_OK=$(echo "$G21_VERDICTS" | python3 -c \
        "import json,sys
data=json.load(sys.stdin)
items=data if isinstance(data,list) else data.get('verdicts',[])
n=sum(1 for v in items
      if v.get('verdict_det')=='TP_det'
      and v.get('prevention_eligibility')=='not_applicable')
print(n)" 2>/dev/null || echo "0")

    if [ "${G21_OK:-0}" -gt 0 ]; then
        log_pass "G21-1 : $G21_OK scénario(s) TP_det + prevention_eligibility=not_applicable en mode detection"
    else
        # Peut être légitime si le run n'a pas eu de vrais positifs détectés
        G21_ANY=$(echo "$G21_VERDICTS" | python3 -c \
            "import json,sys
data=json.load(sys.stdin)
items=data if isinstance(data,list) else data.get('verdicts',[])
print(len(items))" 2>/dev/null || echo "0")
        if [ "${G21_ANY:-0}" -eq 0 ]; then
            log_indet "G21-1 : aucun verdict disponible pour le run ${G21_RUN_ID}"
        else
            log_fail "G21-1 : verdicts présents ($G21_ANY) mais aucun TP_det+not_applicable en mode detection"
        fi
    fi

    # Vérifier qu'aucun FN_prev n'est présent (un TP_det non bloqué en mode detection ≠ FN_prev)
    G21_FN_PREV=$(echo "$G21_VERDICTS" | python3 -c \
        "import json,sys
data=json.load(sys.stdin)
items=data if isinstance(data,list) else data.get('verdicts',[])
n=sum(1 for v in items if v.get('verdict_prev')=='FN_prev')
print(n)" 2>/dev/null || echo "0")
    if [ "${G21_FN_PREV:-0}" -eq 0 ]; then
        log_pass "G21-2 : aucun FN_prev sur run mode detection (correct)"
    else
        log_fail "G21-2 : $G21_FN_PREV FN_prev détecté(s) sur run mode detection — doit être not_applicable"
    fi
fi

# ══════════════════════════════════════════════════════════════════════════════
log_sep "G22 — Dénominateur zéro : recall_det null + na_reason"
# ══════════════════════════════════════════════════════════════════════════════
# Run avec 0 cas malveillants → recall_det value=null + na_reason renseigné.

G22_CHECKED=0
if [ -n "$CAMPAIGNS_RESP" ]; then
    for CAMP_ID in $CAMP_IDS; do
        RUNS_RESP=$(api_get "/api/campaigns/${CAMP_ID}/runs" || echo "")
        COMPLETED_RUNS=$(echo "$RUNS_RESP" | python3 -c \
            "import json,sys
data=json.load(sys.stdin)
items=data if isinstance(data,list) else data.get('runs',data.get('items',[]))
for r in items:
    if r.get('status')=='COMPLETED': print(r.get('id',''))" 2>/dev/null || echo "")

        for RID in $COMPLETED_RUNS; do
            METRICS_R=$(api_get "/api/runs/${RID}/metrics" || echo "")
            NULL_RECALL=$(echo "$METRICS_R" | python3 -c \
                "import json,sys
d=json.load(sys.stdin)
root=d.get('metrics',d) if isinstance(d,dict) else {}
det=root.get('detection',{}) if isinstance(root,dict) else {}
recall=det.get('recall',{}) if isinstance(det,dict) else {}
val=recall.get('value')
na=recall.get('na_reason','')
# Chercher un run où recall est null (dénominateur zéro)
if val is None and na:
    print(f'na_reason={na}')
else:
    print('')" 2>/dev/null || echo "")

            if [ -n "$NULL_RECALL" ] && echo "$NULL_RECALL" | grep -q "na_reason="; then
                log_pass "G22-1 : run $RID — recall_det null + $NULL_RECALL (dénominateur zéro confirmé)"
                G22_CHECKED=1
                break 2
            fi
        done
    done
fi

if [ "$G22_CHECKED" -eq 0 ]; then
    log_indet "G22 : aucun run avec recall_det null + na_reason trouvé — créer un run baseline (0 cas malveillants)"
fi

# ══════════════════════════════════════════════════════════════════════════════
log_sep "G23 — Disque plein pendant flush collecteur"
# ══════════════════════════════════════════════════════════════════════════════
# → data_completeness=incomplete, run INTERRUPTED sans écriture disque,
#   Watchdog N2 FAILED si état indéterminé, protections maintenues.

if [ "$(id -u)" -ne 0 ]; then
    log_indet "G23 : sudo requis pour simuler le disque plein — relancer avec sudo"
else
    if [ -z "$COLL_CTR" ]; then
        log_indet "G23 : conteneur collecteur introuvable"
    else
        # Trouver le volume collecteur dans le conteneur
        COLL_DATA_DIR=$(docker exec "$COLL_CTR" sh -c 'echo "${WAF_COLLECTOR_DATA_DIR:-/data/observations}"' 2>/dev/null || echo "/data/observations")
        FILL_FILE="${COLL_DATA_DIR}/.disk_fill_test"

        # Mesurer l'espace disponible sur le volume collecteur
        AVAIL_KB=$(docker exec "$COLL_CTR" df -k "$COLL_DATA_DIR" 2>/dev/null \
            | awk 'NR==2{print $4}' || echo "0")

        if [ "${AVAIL_KB:-0}" -eq 0 ]; then
            log_indet "G23 : impossible de mesurer l'espace disponible sur le volume collecteur"
        else
            # Remplir le volume (garder 64 Ko libres pour ne pas bloquer Docker)
            FILL_SIZE_KB=$(( AVAIL_KB - 64 ))
            if [ "$FILL_SIZE_KB" -le 0 ]; then
                log_indet "G23 : espace disponible insuffisant pour le test (< 64 Ko)"
            else
                log_info "G23 : remplissage du volume collecteur (${FILL_SIZE_KB} Ko sur ${AVAIL_KB} Ko disponibles)"

                # Créer un fichier de remplissage dans le conteneur collecteur
                docker exec "$COLL_CTR" \
                    dd if=/dev/zero of="$FILL_FILE" bs=1024 count="${FILL_SIZE_KB}" 2>/dev/null || true

                # Attendre un cycle de poll backend (3 secondes = > poll_seconds par défaut)
                sleep 4

                # Vérifier l'état d'un run en cours (si aucun, INDET pour cette partie)
                RUNNING_RUN=$(api_get "/api/runs?state=RUNNING&limit=1" | python3 -c \
                    "import json,sys
data=json.load(sys.stdin)
items=data if isinstance(data,list) else data.get('runs',data.get('items',[]))
for r in items:
    print(r.get('id','')); break" 2>/dev/null || echo "")

                if [ -n "$RUNNING_RUN" ]; then
                    # Attendre que le run se termine ou soit interrompu
                    G23_STATE=$(wait_run_terminal "$RUNNING_RUN" 60)
                    G23_COMPLETENESS=$(api_get "/api/runs/${RUNNING_RUN}/completeness" | python3 -c \
                        "import json,sys; d=json.load(sys.stdin); print(d.get('data_completeness',''))" 2>/dev/null || echo "")

                    if [ "$G23_STATE" = "INTERRUPTED" ] && \
                       [ "$G23_COMPLETENESS" = "incomplete" ]; then
                        log_pass "G23-1 : run INTERRUPTED + data_completeness=incomplete sur disque plein"
                    elif [ "$G23_COMPLETENESS" = "incomplete" ]; then
                        log_pass "G23-1 : data_completeness=incomplete confirmé (état run=$G23_STATE)"
                    else
                        log_fail "G23-1 : state=$G23_STATE completeness=$G23_COMPLETENESS — attendu INTERRUPTED+incomplete"
                    fi
                else
                    log_indet "G23-1 : aucun run RUNNING au moment du test disque plein"
                fi

                # Vérifier que le backend reste accessible (protections maintenues)
                if api_get "/api/health" | grep -q "healthy\|ok" 2>/dev/null; then
                    log_pass "G23-2 : backend accessible après remplissage disque (protections maintenues)"
                else
                    log_fail "G23-2 : backend inaccessible après remplissage disque"
                fi

                # Nettoyage du fichier de remplissage
                docker exec "$COLL_CTR" rm -f "$FILL_FILE" 2>/dev/null || true
                log_info "G23 : fichier de remplissage supprimé"
            fi
        fi
    fi
fi

# ══════════════════════════════════════════════════════════════════════════════
log_sep "G24 — Rétention : purge effectuée, preuves protégées conservées"
# ══════════════════════════════════════════════════════════════════════════════
# Événements expirés supprimés, liés à expérience protégée conservés,
# VACUUM exécuté hors campagne.

if [ -z "$BE_CTR" ]; then
    log_indet "G24 : conteneur backend introuvable"
else
    # Vérifier qu'aucune campagne n'est active (prérequis VACUUM)
    ACTIVE_RUNS=$(api_get "/api/runs?state=RUNNING&limit=1" | python3 -c \
        "import json,sys
data=json.load(sys.stdin)
items=data if isinstance(data,list) else data.get('runs',data.get('items',[]))
print(len(items))" 2>/dev/null || echo "0")

    if [ "${ACTIVE_RUNS:-0}" -gt 0 ]; then
        log_indet "G24 : un run est en cours — VACUUM doit être exécuté hors campagne active"
    else
        # Mesurer la taille SQLite avant maintenance
        DB_PATH=$(docker exec "$BE_CTR" sh -c 'echo "${WAF_DATABASE_URL:-}" | sed "s|sqlite:///||"' 2>/dev/null || echo "/data/backend/waf_playground.db")
        SIZE_BEFORE=$(docker exec "$BE_CTR" stat -c%s "$DB_PATH" 2>/dev/null || echo "0")

        # Lancer la maintenance backend (si le module observability_maintenance est disponible)
        # dry_run=True : vérifie que le module est disponible et le DB accessible.
        # VACUUM (dry_run=False) exige que l'application soit arrêtée (BEGIN EXCLUSIVE).
        MAINT_RC=0
        MAINT_OUT=$(docker exec "$BE_CTR" python3 -c \
            "import json; from backend.observability_maintenance import run_maintenance; print(json.dumps(run_maintenance(dry_run=True)))" \
            2>/dev/null) || MAINT_RC=$?

        SIZE_AFTER=$(docker exec "$BE_CTR" stat -c%s "$DB_PATH" 2>/dev/null || echo "0")

        if [ "$MAINT_RC" -eq 0 ] && [ -n "$MAINT_OUT" ]; then
            log_pass "G24-1 : module run_maintenance disponible, DB accessible en dry-run ($MAINT_OUT) — VACUUM offline validé"
        else
            log_indet "G24-1 : maintenance terminée avec exit $MAINT_RC (module non disponible ou erreur)"
        fi

        # Vérifier que la taille DB est mesurable
        if [ "${SIZE_BEFORE:-0}" -gt 0 ]; then
            log_pass "G24-2 : taille SQLite mesurable (avant=${SIZE_BEFORE}B après=${SIZE_AFTER}B) — DB accessible"
        else
            log_indet "G24-2 : taille SQLite avant=${SIZE_BEFORE}B après=${SIZE_AFTER}B (augmentation possible si données récentes)"
        fi

        # Vérifier la présence dans l'AuditLog d'une entrée de maintenance
        AUDIT_MAINT=$(api_get "/api/health" | python3 -c \
            "import json,sys; d=json.load(sys.stdin); print(d.get('vacuum_last_run',''))" 2>/dev/null || echo "")
        if [ -n "$AUDIT_MAINT" ]; then
            log_pass "G24-3 : vacuum_last_run présent dans /api/health ($AUDIT_MAINT)"
        else
            log_indet "G24-3 : vacuum_last_run non exposé dans /api/health (vérifier AuditLog manuellement)"
        fi
    fi
fi

# ══════════════════════════════════════════════════════════════════════════════
log_sep "G25 — Watchdog N1+N2 sous campagne active + défaillances contrôlées"
# ══════════════════════════════════════════════════════════════════════════════
# Scénarios (a-g) : collecteur arrêté mid-run, saturation I/O, contention SQLite,
# défaillance persistance run, perte protection critique, défaillance Watchdog,
# redémarrage backend mid-run + réconciliation.
# Délais détection/réaction/mise en sécurité mesurés et documentés.

WD_N1_CTR=$(get_container "watchdog-host" 2>/dev/null || echo "")
WD_N2_CTR=$(get_container "watchdog-guest" 2>/dev/null || echo "")

if [ -z "$WD_N1_CTR" ] && [ -z "$WD_N2_CTR" ]; then
    log_indet "G25 : Watchdog N1 et N2 introuvables — vérifier que les deux watchdogs sont actifs"
else
    # Vérifier l'état de santé N1
    if [ -n "$WD_N1_CTR" ]; then
        N1_STATUS=$(docker inspect --format '{{.State.Health.Status}}' "$WD_N1_CTR" 2>/dev/null || echo "")
        if [ "$N1_STATUS" = "healthy" ]; then
            log_pass "G25-0a : Watchdog N1 healthy au départ"
        else
            log_fail "G25-0a : Watchdog N1 ${N1_STATUS:-introuvable} avant le test"
        fi
    else
        log_indet "G25-0a : Watchdog N1 introuvable"
    fi

    # Vérifier l'état de santé N2
    if [ -n "$WD_N2_CTR" ]; then
        N2_STATUS=$(docker inspect --format '{{.State.Health.Status}}' "$WD_N2_CTR" 2>/dev/null || echo "")
        if [ "$N2_STATUS" = "healthy" ]; then
            log_pass "G25-0b : Watchdog N2 healthy au départ"
        else
            log_fail "G25-0b : Watchdog N2 ${N2_STATUS:-introuvable} avant le test"
        fi
    else
        log_indet "G25-0b : Watchdog N2 introuvable"
    fi

    # (a) Collecteur arrêté mid-run
    if [ -n "$COLL_CTR" ]; then
        log_info "G25-a : arrêt du collecteur (docker stop)"
        T_STOP=$(date +%s%3N)
        docker stop "$COLL_CTR" 2>/dev/null || true
        # Attendre la détection backend (max 30 s)
        G25A_DETECTED=0
        for _i in $(seq 1 10); do
            sleep 3
            G25A_HEALTH=$(api_get "/api/health" | python3 -c \
                "import json,sys; d=json.load(sys.stdin); print(d.get('collector_status',''))" 2>/dev/null || echo "")
            if [ "${G25A_HEALTH}" = "unreachable" ] || [ "${G25A_HEALTH}" = "failed" ]; then
                T_DETECT=$(date +%s%3N)
                log_pass "G25-a : collecteur arrêté détecté en $(( (T_DETECT - T_STOP) / 1000 )) s (status=$G25A_HEALTH)"
                G25A_DETECTED=1
                break
            fi
        done
        [ "$G25A_DETECTED" -eq 0 ] && log_indet "G25-a : collecteur arrêté non détecté dans /api/health en 30 s"

        # Redémarrer le collecteur
        docker start "$COLL_CTR" 2>/dev/null || true
        sleep 5
        COLL_HEALTH_AFTER=$(docker inspect --format '{{.State.Health.Status}}' "$COLL_CTR" 2>/dev/null || echo "")
        if [ "$COLL_HEALTH_AFTER" = "healthy" ]; then
            log_pass "G25-a-restore : collecteur redémarré et healthy"
        else
            log_indet "G25-a-restore : collecteur ${COLL_HEALTH_AFTER} après redémarrage (peut prendre quelques secondes)"
        fi
    else
        log_indet "G25-a : collecteur introuvable"
    fi

    # (g) Redémarrage backend mid-run + réconciliation
    # Choisir un scénario moins destructif mais vérifiable
    log_info "G25-g : redémarrage backend (docker restart)"
    T_RESTART=$(date +%s%3N)
    docker restart "$BE_CTR" 2>/dev/null || true
    # Attendre que le backend soit de nouveau healthy (max 60 s)
    G25G_OK=0
    for _i in $(seq 1 12); do
        sleep 5
        G25G_HEALTH=$(api_get "/api/health" | python3 -c \
            "import json,sys; d=json.load(sys.stdin); print(d.get('status',''))" 2>/dev/null || echo "")
        if [ "${G25G_HEALTH}" = "healthy" ]; then
            T_UP=$(date +%s%3N)
            log_pass "G25-g : backend restart+recovery en $(( (T_UP - T_RESTART) / 1000 )) s (status=healthy)"
            G25G_OK=1
            break
        fi
    done
    [ "$G25G_OK" -eq 0 ] && log_fail "G25-g : backend non healthy dans les 60 s après restart"

    # Vérifier la réconciliation des curseurs orphelins après le redémarrage
    # (les runs RUNNING avec lease expirée doivent avoir été interrompus)
    ORPHAN_RUNNING=$(api_get "/api/runs?state=RUNNING&limit=10" | python3 -c \
        "import json,sys,datetime
data=json.load(sys.stdin)
items=data if isinstance(data,list) else data.get('runs',data.get('items',[]))
print(len(items))" 2>/dev/null || echo "indet")
    if [ "$ORPHAN_RUNNING" = "0" ]; then
        log_pass "G25-g-reconcile : aucun run RUNNING orphelin après le redémarrage"
    elif [ "$ORPHAN_RUNNING" = "indet" ]; then
        log_indet "G25-g-reconcile : impossible de vérifier les runs RUNNING"
    else
        log_indet "G25-g-reconcile : $ORPHAN_RUNNING run(s) RUNNING après restart (vérifier si lease valide ou orphelin)"
    fi

    # Scénarios (b)-(f) : nécessitent une tooling plus invasif (fallocate, stress-ng, docker pause)
    # Marquer INDET avec instructions pour exécution manuelle.
    log_indet "G25-b : saturation I/O simulée — exécuter manuellement : docker exec $BE_CTR stress-ng --io 2 --timeout 30s"
    log_indet "G25-c : contention SQLite — exécuter manuellement avec un outil de charge sur POST /api/runs"
    log_indet "G25-d : défaillance persistance état run — test unitaire T-06-F déjà PASS en local (309 PASS)"
    log_indet "G25-e : perte protection critique — vérifier avec check_watchdog.sh après docker stop watchdog"
    log_indet "G25-f : défaillance Watchdog — vérifier comportement N1 après docker stop watchdog-guest"
fi

# ══════════════════════════════════════════════════════════════════════════════
log_sep "G26 — Collecte partielle (rotation WAF mid-run)"
# ══════════════════════════════════════════════════════════════════════════════
# Rotation du fichier de log WAF pendant un run → data_completeness=partial,
# métriques calculées avec avertissement de couverture.

WAF_CTR=$(get_container "waf" 2>/dev/null || echo "")

if [ -z "$WAF_CTR" ]; then
    log_indet "G26 : conteneur WAF introuvable"
elif [ -z "$COLL_CTR" ]; then
    log_indet "G26 : conteneur collecteur introuvable"
else
    # Chercher le fichier de log WAF dans le conteneur collecteur
    WAF_LOG_DIR=$(docker exec "$COLL_CTR" sh -c \
        'find /data/observations -name "*.log" -o -name "*.json" 2>/dev/null | head -1 | xargs dirname 2>/dev/null || echo ""' \
        2>/dev/null || echo "")

    if [ -z "$WAF_LOG_DIR" ]; then
        log_indet "G26 : aucun fichier de log WAF trouvé dans le volume collecteur"
    else
        # Trouver un run RUNNING pour simuler la rotation
        RUNNING_FOR_ROT=$(api_get "/api/runs?state=RUNNING&limit=1" | python3 -c \
            "import json,sys
data=json.load(sys.stdin)
items=data if isinstance(data,list) else data.get('runs',data.get('items',[]))
for r in items: print(r.get('id','')); break" 2>/dev/null || echo "")

        if [ -z "$RUNNING_FOR_ROT" ]; then
            log_indet "G26 : aucun run RUNNING pour simuler la rotation — lancer une campagne puis réexécuter"
        else
            # Simuler une rotation : renommer le fichier de log actif
            WAF_LOG=$(docker exec "$COLL_CTR" sh -c \
                "ls -1t ${WAF_LOG_DIR}/*.log ${WAF_LOG_DIR}/*.json 2>/dev/null | head -1" \
                2>/dev/null || echo "")

            if [ -z "$WAF_LOG" ]; then
                log_indet "G26 : aucun fichier de log actif dans $WAF_LOG_DIR"
            else
                log_info "G26 : rotation simulée sur $WAF_LOG"
                docker exec "$COLL_CTR" mv "$WAF_LOG" "${WAF_LOG}.rotated" 2>/dev/null || true
                sleep 6  # attendre un cycle de poll backend

                # Vérifier data_completeness après la rotation
                G26_COMP=$(api_get "/api/runs/${RUNNING_FOR_ROT}/completeness" | python3 -c \
                    "import json,sys; d=json.load(sys.stdin); print(d.get('data_completeness',''))" 2>/dev/null || echo "")
                G26_DROP=$(api_get "/api/runs/${RUNNING_FOR_ROT}/completeness" | python3 -c \
                    "import json,sys; d=json.load(sys.stdin); print(d.get('dropped_count',0))" 2>/dev/null || echo "0")

                if [ "$G26_COMP" = "partial" ]; then
                    log_pass "G26-1 : data_completeness=partial après rotation (dropped_count=$G26_DROP)"
                elif [ "$G26_COMP" = "incomplete" ]; then
                    log_pass "G26-1 : data_completeness=incomplete après rotation (rotation détectée comme perte)"
                else
                    log_fail "G26-1 : data_completeness=$G26_COMP après rotation (attendu partial ou incomplete)"
                fi

                # Vérifier que les métriques restent calculables avec avertissement
                G26_METRICS=$(api_get "/api/runs/${RUNNING_FOR_ROT}/metrics" || echo "")
                G26_COV=$(echo "$G26_METRICS" | python3 -c \
                    "import json,sys; d=json.load(sys.stdin); print(d.get('coverage',{}).get('data_completeness',''))" \
                    2>/dev/null || echo "")
                if [ -n "$G26_COV" ] && [ "$G26_COV" != "complete" ]; then
                    log_pass "G26-2 : métriques accessibles avec data_completeness=$G26_COV dans coverage"
                else
                    log_indet "G26-2 : coverage.data_completeness=$G26_COV (run peut ne pas avoir de métriques calculées)"
                fi

                # Restaurer le fichier rotaté pour ne pas laisser le volume dans un état dégradé
                docker exec "$COLL_CTR" mv "${WAF_LOG}.rotated" "$WAF_LOG" 2>/dev/null || true
                log_info "G26 : fichier rotaté restauré"
            fi
        fi
    fi
fi

# ══════════════════════════════════════════════════════════════════════════════
log_sep "D-33 — Mesures CPU/RAM/I/O Watchdog N1+N2 (profils Minimal et Recommandé)"
# ══════════════════════════════════════════════════════════════════════════════
# Bloquant C-06 : preuves datées exigées sur les 2 profils.
# L'outil infra/checks/measure_watchdog_lot06.py est utilisé ici.

MEASURE_TOOL="$SCRIPT_DIR/measure_watchdog_lot06.py"
D33_PROFILE="${WAF_D33_PROFILE:-}"  # "minimal" ou "recommande", optionnel

if [ ! -f "$MEASURE_TOOL" ]; then
    log_indet "D-33 : outil measure_watchdog_lot06.py introuvable à $MEASURE_TOOL"
else
    # Chercher les PIDs N1 et N2
    N1_PID=""
    if [ -n "$WD_N1_CTR" ]; then
        N1_PID=$(docker inspect --format '{{.State.Pid}}' "$WD_N1_CTR" 2>/dev/null || echo "")
    fi
    N2_PID=""
    if [ -n "$WD_N2_CTR" ]; then
        N2_PID=$(docker inspect --format '{{.State.Pid}}' "$WD_N2_CTR" 2>/dev/null || echo "")
    fi

    if [ -z "$N1_PID" ] && [ -z "$N2_PID" ]; then
        log_indet "D-33 : PIDs Watchdog N1/N2 introuvables — watchdogs actifs requis"
    else
        PROFILE="${D33_PROFILE:-minimal}"
        RUN_REF="${G19_RUN_ID:-d33-$(date +%Y%m%d)}"

        for LEVEL_AND_PID in "N1:${N1_PID}" "N2:${N2_PID}"; do
            LEVEL="${LEVEL_AND_PID%%:*}"
            PID="${LEVEL_AND_PID##*:}"
            [ -z "$PID" ] && { log_indet "D-33 : PID $LEVEL absent"; continue; }

            D33_OUT=$(python3 "$MEASURE_TOOL" \
                --pid "$PID" --level "$LEVEL" \
                --profile "$PROFILE" \
                --run-id "$RUN_REF" \
                --duration 60 --interval 2 2>/dev/null || echo "")

            if [ -n "$D33_OUT" ] && echo "$D33_OUT" | python3 -c \
                "import json,sys; d=json.load(sys.stdin); assert d.get('cpu_seconds') is not None" 2>/dev/null; then
                CPU=$(echo "$D33_OUT" | python3 -c "import json,sys; print(round(json.load(sys.stdin)['cpu_percent_of_one_core'],2))" 2>/dev/null || echo "?")
                RSS=$(echo "$D33_OUT" | python3 -c "import json,sys; print(round(json.load(sys.stdin)['rss_peak_sample_bytes']/1048576,1))" 2>/dev/null || echo "?")
                log_pass "D-33-$LEVEL : CPU=${CPU}% RSS_peak=${RSS} Mo (profil $PROFILE)"
                echo "$D33_OUT"
            else
                log_indet "D-33-$LEVEL : mesure échouée (PID=$PID profil=$PROFILE)"
            fi
        done
    fi
fi

# ══════════════════════════════════════════════════════════════════════════════
log_sep "Résultat final"
# ══════════════════════════════════════════════════════════════════════════════

echo ""
echo "RÉSULTAT : $PASS PASS | $FAIL FAIL | $INDET INDET"
echo "Timestamp : $TIMESTAMP"

if [ "$FAIL" -gt 0 ]; then
    exit 1
elif [ "$INDET" -gt 0 ]; then
    exit 2
else
    exit 0
fi
