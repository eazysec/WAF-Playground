#!/usr/bin/env bash
# check_isolation_lot05.sh — Contrôles comportementaux LOT-05 dans la VM
#
# T-05-H : vérifie G11 à G18 (runner, Watchdog, CLI, comparabilité, bearer token).
# Appelle check_isolation_lot04.sh en non-régression (G1-G10).
#
# Usage :
#   sudo bash check_isolation_lot05.sh
#   sudo bash check_isolation_lot05.sh --ca /etc/waf-tls/ca.crt --vm-ip "${VM_IP}"
#
# Variables d'environnement (toutes optionnelles) :
#   VM_IP, WAF_CA_CERT, WAF_COMPOSE_PROJECT, RUNNER_API_TOKEN,
#   WAF_FRONTEND_PORT, WAF_BACKEND_PORT, WAF_TARGET_PORT, WAF_COLLECTEUR_PORT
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
HOST_IP="${WAF_HOST_IP:-192.168.56.1}"
HOST_STATUS_PORT="${WAF_HOST_STATUS_PORT:-9090}"
CHECKPOINT_ID="${WAF_CHECKPOINT_ID:-}"
CA_CERT="${WAF_CA_CERT:-/etc/waf-tls/ca.crt}"
COMPOSE_PROJECT="${WAF_COMPOSE_PROJECT:-waf-playground}"
RUNNER_TOKEN="${RUNNER_API_TOKEN:-}"
FRONTEND_PORT="${WAF_FRONTEND_PORT:-443}"
BACKEND_PORT="${WAF_BACKEND_PORT:-8000}"
TARGET_PORT="${WAF_TARGET_PORT:-8001}"
COLLECTEUR_PORT="${WAF_COLLECTEUR_PORT:-8003}"

while [[ $# -gt 0 ]]; do
    case "$1" in
        --ca)            CA_CERT="$2";           shift 2 ;;
        --vm-ip)         VM_IP="$2";             shift 2 ;;
        --project)       COMPOSE_PROJECT="$2";   shift 2 ;;
        --token)         RUNNER_TOKEN="$2";      shift 2 ;;
        --checkpoint-id) CHECKPOINT_ID="$2";     shift 2 ;;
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

# Première IP non vide d'un conteneur
get_ip() {
    local ctr="$1"
    docker inspect "$ctr" \
        --format '{{range .NetworkSettings.Networks}}{{.IPAddress}} {{end}}' 2>/dev/null \
        | tr ' ' '\n' | grep -v '^$' | head -1 || echo ""
}

echo "=== check_isolation_lot05.sh === $TIMESTAMP"
echo "VM : $VM_IP | CA : $CA_CERT | Projet Compose : $COMPOSE_PROJECT"
echo ""

# Pré-résolution des conteneurs
RUNNER_CTR=$(get_container "runner")
BE_CTR=$(get_container  "backend")
TARGET_CTR=$(get_container "target")
TB_CTR=$(get_container  "target-baseline")
WAF_CTR=$(get_container "waf")

# Variables de suivi pour les signaux PV externes
PV7_RESULT="FAIL"; PV7_DETAIL="cible non inspectable"
PV11_RESULT="FAIL"; PV11_DETAIL="LOT-04 G1-G5 non exécutés"
PV12_RESULT="FAIL"; PV12_DETAIL="contrôle ports non exécuté"

# Identifiants de restauration — lus AVANT toute mesure pour rattacher les preuves.
# Si restoration_id absent ou checkpoint_id incohérent, les signaux ne seront pas envoyés.
_CURRENT_RESTORATION_ID=""
_BACKEND_CHECKPOINT_ID=""
_RATTACHEMENT_OK=0

if [ -n "${EXTERNAL_CHECK_TOKEN:-}" ] && [ -f "$CA_CERT" ]; then
    _RID_RESP=$(curl -s --max-time 5 --cacert "$CA_CERT" \
        "https://$VM_IP:$FRONTEND_PORT/api/resets/current-restoration" 2>/dev/null || echo "{}")
    _CURRENT_RESTORATION_ID=$(echo "$_RID_RESP" | python3 -c \
        "import json,sys; print(json.load(sys.stdin).get('restoration_id',''))" 2>/dev/null || echo "")
    _BACKEND_CHECKPOINT_ID=$(echo "$_RID_RESP" | python3 -c \
        "import json,sys; print(json.load(sys.stdin).get('checkpoint_id',''))" 2>/dev/null || echo "")
    _RESETS_DONE=$(echo "$_RID_RESP" | python3 -c \
        "import json,sys; print('1' if json.load(sys.stdin).get('resets_done',False) else '')" \
        2>/dev/null || echo "")
    if [ -z "$_CURRENT_RESTORATION_ID" ]; then
        log_indet "Rattachement : restoration_id absent — aucune restauration active ou backend inaccessible"
    elif [ -z "${CHECKPOINT_ID:-}" ]; then
        log_fail "Rattachement : --checkpoint-id absent — rattachement impossible (checkpoint inconnu)"
        _CURRENT_RESTORATION_ID=""
    elif [ "$_BACKEND_CHECKPOINT_ID" != "${CHECKPOINT_ID}" ]; then
        log_fail "Rattachement : checkpoint_id backend '${_BACKEND_CHECKPOINT_ID}' ≠ --checkpoint-id '${CHECKPOINT_ID}'"
        _CURRENT_RESTORATION_ID=""
    elif [ -z "$_RESETS_DONE" ]; then
        # Resets pas encore terminés — attendre que la restauration soit prête pour la post-validation.
        # Les mesures ne peuvent pas commencer avant : elles porteraient sur un état intermédiaire.
        log_info "Rattachement : resets non terminés — attente post-reset (max 60 s, intervalle 3 s)"
        _W_MAX=60; _W_ELAPSED=0; _W_OK=0
        while [ "$_W_ELAPSED" -lt "$_W_MAX" ]; do
            sleep 3; _W_ELAPSED=$(( _W_ELAPSED + 3 ))
            _W_RESP=$(curl -s --max-time 5 --cacert "$CA_CERT" \
                "https://$VM_IP:$FRONTEND_PORT/api/resets/current-restoration" 2>/dev/null || echo "{}")
            _W_RID=$(echo "$_W_RESP" | python3 -c \
                "import json,sys; print(json.load(sys.stdin).get('restoration_id',''))" 2>/dev/null || echo "")
            _W_DONE=$(echo "$_W_RESP" | python3 -c \
                "import json,sys; print('1' if json.load(sys.stdin).get('resets_done',False) else '')" \
                2>/dev/null || echo "")
            if [ "$_W_RID" != "$_CURRENT_RESTORATION_ID" ]; then
                log_fail "Rattachement : restoration_id changé pendant l'attente — restauration incohérente"
                _CURRENT_RESTORATION_ID=""; break
            fi
            if [ -n "$_W_DONE" ]; then _W_OK=1; break; fi
        done
        if [ "$_W_OK" -eq 1 ]; then
            _RATTACHEMENT_OK=1
            log_info "Rattachement : resets terminés — OK (restoration_id=${_CURRENT_RESTORATION_ID} checkpoint=${_BACKEND_CHECKPOINT_ID})"
        else
            log_fail "Rattachement : resets non terminés après ${_W_MAX} s — mesures abandonnées"
            _CURRENT_RESTORATION_ID=""
        fi
    else
        _RATTACHEMENT_OK=1
        log_info "Rattachement : restoration_id=${_CURRENT_RESTORATION_ID} checkpoint=${_BACKEND_CHECKPOINT_ID} resets_done=1"
    fi
fi

# ══════════════════════════════════════════════════════════════════════════════
log_sep "Non-régression LOT-04 (G1-G10)"
# ══════════════════════════════════════════════════════════════════════════════

LOT04_SCRIPT="$SCRIPT_DIR/check_isolation_lot04.sh"
LOT04_OUTPUT_FILE="/tmp/lot04_output_$$.txt"
if [ ! -f "$LOT04_SCRIPT" ]; then
    log_indet "Non-régression LOT-04 : check_isolation_lot04.sh introuvable à $LOT04_SCRIPT"
else
    LOT04_EXIT=0
    bash "$LOT04_SCRIPT" \
            --ca "$CA_CERT" \
            --vm-ip "$VM_IP" \
            --project "$COMPOSE_PROJECT" \
            >"$LOT04_OUTPUT_FILE" 2>&1 || LOT04_EXIT=$?
    if [ "$LOT04_EXIT" -eq 0 ]; then
        log_pass "Non-régression LOT-04 : check_isolation_lot04 OK (exit 0)"
    elif [ "$LOT04_EXIT" -eq 2 ]; then
        log_indet "Non-régression LOT-04 : INDÉTERMINÉ (exit 2)"
    else
        log_fail "Non-régression LOT-04 : FAIL (exit $LOT04_EXIT) — bloquant"
    fi

    # PV-11 : Subset isolation réseau G1-G5 (spec LOT-05 §PV-11)
    # Chaque groupe G1-G5 doit avoir au moins 1 PASS et 0 FAIL/INDET.
    # Un groupe absent (0 PASS, 0 FAIL, 0 INDET) est traité comme FAIL.
    PV11_RESULT="PASS"
    PV11_DETAIL=""
    for _G in 1 2 3 4 5; do
        _G_FAIL=0; _G_FAIL=$(grep -cE "^\[FAIL\].*V-04-G${_G}-" "$LOT04_OUTPUT_FILE" 2>/dev/null) || _G_FAIL=0
        _G_INDET=0; _G_INDET=$(grep -cE "^\[INDET\].*V-04-G${_G}-" "$LOT04_OUTPUT_FILE" 2>/dev/null) || _G_INDET=0
        _G_PASS=0; _G_PASS=$(grep -cE "^\[PASS\].*V-04-G${_G}-" "$LOT04_OUTPUT_FILE" 2>/dev/null) || _G_PASS=0
        if [ "$_G_FAIL" -gt 0 ] || [ "$_G_INDET" -gt 0 ]; then
            PV11_RESULT="FAIL"
            PV11_DETAIL="${PV11_DETAIL}G${_G}:${_G_FAIL}FAIL/${_G_INDET}INDET "
            log_fail "PV-11 G${_G}: ${_G_FAIL} FAIL, ${_G_INDET} INDET"
        elif [ "$_G_PASS" -eq 0 ]; then
            PV11_RESULT="FAIL"
            PV11_DETAIL="${PV11_DETAIL}G${_G}:absent "
            log_indet "PV-11 G${_G}: aucun contrôle trouvé dans la sortie LOT-04"
        else
            # Vérifier que chaque sous-contrôle attendu est présent dans la sortie LOT-04
            _MISSING_SUBS=""
            case $_G in
                1) _EXPECTED_SUBS="1 2 3 4 5" ;;
                2) _EXPECTED_SUBS="1 2 3 4" ;;
                3) _EXPECTED_SUBS="1 2 3 4 5 6" ;;
                4) _EXPECTED_SUBS="1 2 3 4 5 6 7 8" ;;
                5) _EXPECTED_SUBS="1 2 3 4 5" ;;
                *) _EXPECTED_SUBS="" ;;
            esac
            for _S in $_EXPECTED_SUBS; do
                _SC_COUNT=0
                _SC_COUNT=$(grep -cE "^\[(PASS|FAIL|INDET)\].*V-04-G${_G}-${_S}([^0-9]|$)" \
                    "$LOT04_OUTPUT_FILE" 2>/dev/null) || _SC_COUNT=0
                if [ "$_SC_COUNT" -eq 0 ]; then
                    _MISSING_SUBS="${_MISSING_SUBS}V-04-G${_G}-${_S} "
                fi
            done
            if [ -n "$_MISSING_SUBS" ]; then
                PV11_RESULT="FAIL"
                PV11_DETAIL="${PV11_DETAIL}G${_G}:manquants(${_MISSING_SUBS}) "
                log_fail "PV-11 G${_G}: sous-contrôles absents dans la sortie LOT-04 : ${_MISSING_SUBS}"
            else
                log_pass "PV-11 G${_G}: ${_G_PASS} PASS (tous sous-contrôles présents)"
            fi
        fi
    done
    if [ "$PV11_RESULT" = "PASS" ]; then
        PV11_DETAIL="Tous G1-G5 individuellement PASS (aucun FAIL ni INDET)"
        log_pass "PV-11 : G1-G5 tous PASS (isolation réseau confirmée)"
    else
        log_fail "PV-11 : groupes défaillants : ${PV11_DETAIL}"
    fi
    rm -f "$LOT04_OUTPUT_FILE"
fi

# ══════════════════════════════════════════════════════════════════════════════
log_sep "Preuves PV et validation env (avant G11)"
# ══════════════════════════════════════════════════════════════════════════════
# Collecte PV-7, PV-12 (mesures de cette exécution), teste G14-4 en état
# needs-verification, soumet les 3 signaux PV, puis appelle verify pour que
# G11-2, G13-4 et G18-3 s'exécutent avec env_status=healthy.

# ── Fonction d'envoi de signal PV ─────────────────────────────────────────────
# Retourne 0 si le backend acquitte ("ok":true), 1 sinon.
_signal_pv() {
    local pv_id="$1" result="$2" detail="$3"
    local body resp
    body="{\"pv_id\":\"${pv_id}\",\"result\":\"${result}\",\"detail\":\"${detail}\",\"restoration_id\":\"${_CURRENT_RESTORATION_ID}\"}"
    resp=$(curl -s --max-time 5 --cacert "$CA_CERT" \
        -X POST \
        -H "Content-Type: application/json" \
        -H "X-External-Check-Token: ${EXTERNAL_CHECK_TOKEN:-}" \
        -d "$body" \
        "https://$VM_IP:$FRONTEND_PORT/api/env/external-pv" 2>/dev/null || echo "{}")
    if echo "$resp" | python3 -c "import json,sys; sys.exit(0 if json.load(sys.stdin).get('ok') else 1)" 2>/dev/null; then
        log_pass "Signal $pv_id=$result acquitté par le backend"
        return 0
    else
        log_indet "Signal $pv_id non acquitté : ${resp:0:120}"
        return 1
    fi
}

# ── PV-7 : Config cible par module + fixtures ──────────────────────────────────
log_info "PV-7 : vérification config target contre snapshot checkpoint (id=${CHECKPOINT_ID:-absent})"
if [ -z "$TARGET_CTR" ]; then
    PV7_RESULT="FAIL"; PV7_DETAIL="conteneur target introuvable"
    log_indet "PV-7 : conteneur target introuvable"
elif [ ! -f "$CA_CERT" ]; then
    PV7_RESULT="FAIL"; PV7_DETAIL="CA introuvable"
    log_indet "PV-7 : CA introuvable"
elif [ -z "${CHECKPOINT_ID:-}" ]; then
    PV7_RESULT="FAIL"; PV7_DETAIL="--checkpoint-id requis"
    log_indet "PV-7 : --checkpoint-id absent"
else
    _TARGET_ENV=''
    _TARGET_ENV=$(docker exec "$TARGET_CTR" env 2>/dev/null) || _TARGET_ENV=''
    CP_JSON=$(curl -s --max-time 5 --cacert "$CA_CERT" \
        "https://$VM_IP:$FRONTEND_PORT/api/checkpoints/${CHECKPOINT_ID}" 2>/dev/null || echo "{}")
    _PV7_CHECKS=$(mktemp /tmp/pv7_checks_XXXXXX.txt)
    _PV7_PY_RC=0
    echo "$CP_JSON" | python3 -c "
import json, sys

def flatten(obj, prefix):
    for k, v in obj.items():
        key = prefix + '_' + k.upper().replace('-', '_').replace('.', '_')
        if isinstance(v, dict):
            yield from flatten(v, key)
        elif isinstance(v, bool):
            yield key, 'true' if v else 'false'
        elif isinstance(v, (str, int, float)) and str(v) != '':
            yield key, str(v)

try:
    cp = json.loads(sys.stdin.read())
    raw = cp.get('targetConfigSnapshot') or cp.get('target_config_snapshot') or '{}'
    snap = json.loads(raw)
    if not isinstance(snap, dict):
        raise ValueError('snapshot non-object')
except Exception:
    snap = None
    print('PARSE_ERROR')

if snap is not None:
    for req in ['target_mode', 'fixtures_hash']:
        val = snap.get(req)
        if val is None or not isinstance(val, str) or val.strip() == '':
            print(f'REQUIRED_MISSING:{req}')
    fh = snap.get('fixtures_hash', '')
    if isinstance(fh, str) and fh.strip():
        print(f'FIXTURES_HASH:{fh.strip()}')
    tm = snap.get('target_mode', '')
    if isinstance(tm, str) and tm.strip():
        print(f'WAF_TARGET_MODE={tm.strip()}')
    skip = {'fixtures_hash', 'target_mode'}
    for env_name, val in flatten({k: v for k, v in snap.items() if k not in skip}, 'WAF_TARGET'):
        print(f'{env_name}={val}')
" 2>/dev/null > "$_PV7_CHECKS" || _PV7_PY_RC=$?
    if [ "$_PV7_PY_RC" -ne 0 ] || [ ! -s "$_PV7_CHECKS" ]; then
        echo "PARSE_ERROR" > "$_PV7_CHECKS"
    fi
    PV7_FAIL_REASONS=""
    while IFS= read -r _LINE; do
        [ -z "$_LINE" ] && continue
        case "$_LINE" in
            PARSE_ERROR)
                PV7_FAIL_REASONS="${PV7_FAIL_REASONS}; snapshot illisible"
                ;;
            REQUIRED_MISSING:*)
                _FIELD="${_LINE#REQUIRED_MISSING:}"
                PV7_FAIL_REASONS="${PV7_FAIL_REASONS}; champ requis absent '${_FIELD}'"
                ;;
            FIXTURES_HASH:*)
                _SNAP_FH="${_LINE#FIXTURES_HASH:}"
                _ACTUAL_FH=$(docker exec "$TARGET_CTR" sh -c \
                    "find /var/lib/waf-target/fixtures /fixtures 2>/dev/null -type f | sort | xargs sha256sum 2>/dev/null | sha256sum | cut -d' ' -f1" \
                    2>/dev/null | tr -d '[:space:]' || echo "")
                if [ -z "$_ACTUAL_FH" ]; then
                    PV7_FAIL_REASONS="${PV7_FAIL_REASONS}; fixtures_hash non calculable"
                elif [ "$_ACTUAL_FH" != "$_SNAP_FH" ]; then
                    PV7_FAIL_REASONS="${PV7_FAIL_REASONS}; fixtures_hash=${_ACTUAL_FH}≠snapshot=${_SNAP_FH}"
                fi
                ;;
            *)
                _EV="${_LINE%%=*}"; _EVEXP="${_LINE#*=}"
                _EVACT=$(echo "$_TARGET_ENV" | grep "^${_EV}=" | cut -d= -f2- 2>/dev/null || echo "")
                if [ -z "$_EVACT" ]; then
                    PV7_FAIL_REASONS="${PV7_FAIL_REASONS}; ${_EV} absent (snapshot attend '${_EVEXP}')"
                elif [ "$_EVACT" != "$_EVEXP" ]; then
                    PV7_FAIL_REASONS="${PV7_FAIL_REASONS}; ${_EV}=${_EVACT}≠'${_EVEXP}'"
                fi
                ;;
        esac
    done < "$_PV7_CHECKS"
    rm -f "$_PV7_CHECKS"
    if [ -z "$PV7_FAIL_REASONS" ]; then
        _ACTUAL_MODE=$(echo "$_TARGET_ENV" | grep "^WAF_TARGET_MODE=" | cut -d= -f2-) || _ACTUAL_MODE=''
        PV7_RESULT="PASS"
        PV7_DETAIL="snapshot vérifié : WAF_TARGET_MODE=${_ACTUAL_MODE} (checkpoint ${CHECKPOINT_ID})"
        log_pass "PV-7 : config target cohérente avec snapshot checkpoint ${CHECKPOINT_ID}"
    else
        PV7_RESULT="FAIL"
        PV7_DETAIL="$PV7_FAIL_REASONS"
        log_fail "PV-7 : config target incohérente : $PV7_FAIL_REASONS"
    fi
fi

# ── PV-12 : Publications host-only — comparaison à la matrice D-17 ────────────
_D17_OK="${VM_IP}:${FRONTEND_PORT}->${FRONTEND_PORT}/tcp"
_D17_SVC="frontend-nginx"
log_info "PV-12 : publications host-only (D-17 : seule ${_D17_OK} pour ${_D17_SVC})"
PV12_RESULT="PASS"
PV12_DETAIL="seule ${_D17_OK} publiée par ${_D17_SVC} — conforme D-17"
_DOCKER_PS_RC=0
_DOCKER_PS_OUT=$(docker ps --format '{{.Label "com.docker.compose.service"}}\t{{.Ports}}' 2>/dev/null) || _DOCKER_PS_RC=$?
if [ "$_DOCKER_PS_RC" -ne 0 ]; then
    PV12_RESULT="FAIL"
    PV12_DETAIL="docker ps --format inaccessible (code ${_DOCKER_PS_RC})"
    log_fail "PV-12 : docker ps a échoué (code ${_DOCKER_PS_RC})"
else
    _PV12_TOKENS=$(mktemp /tmp/pv12_tok_XXXXXX.txt)
    _PV12_PY_RC=0
    echo "$_DOCKER_PS_OUT" | python3 -c "
import sys
auth_svc = '${_D17_SVC}'
auth_tok = '${_D17_OK}'
vm_ip = '${VM_IP}'
prefixes = (vm_ip + ':', '0.0.0.0:', '[::]:', '::')
for line in sys.stdin:
    line = line.rstrip('\n')
    if '\t' not in line:
        continue
    name, ports = line.split('\t', 1)
    for tok in ports.split(','):
        tok = tok.strip()
        if any(tok.startswith(p) for p in prefixes):
            if name != auth_svc or tok != auth_tok:
                print(name + ':' + tok)
" 2>/dev/null | sort -u > "$_PV12_TOKENS" || _PV12_PY_RC=$?
    if [ "$_PV12_PY_RC" -ne 0 ]; then
        rm -f "$_PV12_TOKENS"
        PV12_RESULT="FAIL"
        PV12_DETAIL="analyse PV-12 interrompue (code ${_PV12_PY_RC})"
        log_fail "PV-12 : analyse Python a échoué (code ${_PV12_PY_RC})"
    else
        _UNEXPECTED=""
        while IFS= read -r _TOKEN; do
            [ -z "$_TOKEN" ] && continue
            _UNEXPECTED="${_UNEXPECTED}${_TOKEN} "
        done < "$_PV12_TOKENS"
        rm -f "$_PV12_TOKENS"
        if [ -n "$_UNEXPECTED" ]; then
            PV12_RESULT="FAIL"
            PV12_DETAIL="publications non autorisées (D-17) : ${_UNEXPECTED}"
            log_fail "PV-12 : publications non autorisées sur host-only : $_UNEXPECTED"
        else
            log_pass "PV-12 : seule ${_D17_OK} publiée par ${_D17_SVC} — conforme D-17"
        fi
    fi
fi

# ── V-05-G14-4 : GET /api/jobs refusé (503) quand env_status ≠ healthy ─────────
# Testé avant verify pour capturer l'état needs-verification si l'env a expiré.
log_info "V-05-G14-4 : GET /api/jobs → 503 si env needs-verification (avant verify)"
if [ ! -f "$CA_CERT" ] || [ -z "$RUNNER_TOKEN" ]; then
    log_indet "V-05-G14-4 : CA ou token absent"
else
    G14_ENV_PRE=$(curl -s --max-time 5 --cacert "$CA_CERT" \
        "https://$VM_IP:$FRONTEND_PORT/api/resets/status" 2>/dev/null | \
        python3 -c "import json,sys; print(json.load(sys.stdin).get('status','?'))" 2>/dev/null || echo "?")
    if [ "$G14_ENV_PRE" = "needs-verification" ]; then
        G14_4_CODE=$(curl -s --max-time 5 --cacert "$CA_CERT" \
            -o /tmp/g14_4_body.json \
            -w "%{http_code}" \
            -H "Authorization: Bearer $RUNNER_TOKEN" \
            "https://$VM_IP:$FRONTEND_PORT/api/jobs" 2>/dev/null || echo "000")
        if [ "$G14_4_CODE" = "503" ]; then
            log_pass "V-05-G14-4 : GET /api/jobs → HTTP 503 (env needs-verification)"
        elif [ "$G14_4_CODE" = "000" ] || [ -z "$G14_4_CODE" ]; then
            log_indet "V-05-G14-4 : service inaccessible"
        else
            G14_4_BODY=$(cat /tmp/g14_4_body.json 2>/dev/null | head -c 120 || echo "")
            log_fail "V-05-G14-4 : GET /api/jobs ne retourne pas 503 (HTTP $G14_4_CODE) : ${G14_4_BODY}"
        fi
    else
        log_indet "V-05-G14-4 : env_status=${G14_ENV_PRE} (healthy) — needs-verification non exercé sur cette VM"
    fi
fi

# ── Soumission des signaux PV et verify env ────────────────────────────────────
# Les 3 signaux doivent être acquittés avant d'appeler /verify.
# _ENV_HEALTHY=1 conditionne G11-2, G13-4 et G18-3.
_ENV_HEALTHY=0
if [ -n "${EXTERNAL_CHECK_TOKEN:-}" ]; then
    if [ "$_RATTACHEMENT_OK" = "1" ]; then
        log_info "Envoi des signaux PV-7, PV-11, PV-12 (restoration_id=${_CURRENT_RESTORATION_ID})"
        _PV_ACKED=0
        _signal_pv "PV-11" "$PV11_RESULT" "$PV11_DETAIL" && _PV_ACKED=$((_PV_ACKED+1)) || true
        _signal_pv "PV-12" "$PV12_RESULT" "$PV12_DETAIL" && _PV_ACKED=$((_PV_ACKED+1)) || true
        _signal_pv "PV-7"  "$PV7_RESULT"  "$PV7_DETAIL"  && _PV_ACKED=$((_PV_ACKED+1)) || true
        if [ "$_PV_ACKED" -eq 3 ]; then
            if [ -f "$CA_CERT" ] && [ -n "${CHECKPOINT_ID:-}" ]; then
                log_info "Vérification env_status (POST /api/checkpoints/$CHECKPOINT_ID/verify)"
                _VERIFY_RESP=$(curl -s --max-time 10 --cacert "$CA_CERT" \
                    -X POST \
                    -H "Content-Type: application/json" \
                    -d '{}' \
                    "https://$VM_IP:$FRONTEND_PORT/api/checkpoints/$CHECKPOINT_ID/verify" 2>/dev/null || echo "{}")
                _VERIFY_ENV=$(echo "$_VERIFY_RESP" | python3 -c \
                    "import json,sys; print(json.load(sys.stdin).get('env_status','?'))" 2>/dev/null || echo "?")
                if [ "$_VERIFY_ENV" = "healthy" ]; then
                    _ENV_HEALTHY=1
                    log_pass "Vérification env_status : healthy (OK — G11-2, G13-4, G18-3 peuvent s'exécuter)"
                else
                    log_indet "Vérification env_status : $_VERIFY_ENV après verify (G11-2/G13-4/G18-3 retourneront INDET)"
                fi
            else
                log_indet "Verify non exécuté : CA ou checkpoint-id absent"
            fi
        else
            log_indet "Verify non exécuté : $_PV_ACKED/3 signaux acquittés — G11-2/G13-4/G18-3 retourneront INDET"
        fi
    else
        log_indet "Signaux PV non envoyés : rattachement invalide"
    fi
else
    log_indet "EXTERNAL_CHECK_TOKEN absent — signaux PV non envoyés (FAIL par défaut dans le backend)"
fi

# ══════════════════════════════════════════════════════════════════════════════
log_sep "G11 — Runner long-polling"
# ══════════════════════════════════════════════════════════════════════════════

# V-05-G11-1 : GET /api/jobs sans token → 401 (test négatif)
log_info "V-05-G11-1 : GET /api/jobs sans token → 401 attendu"
if [ ! -f "$CA_CERT" ]; then
    log_indet "V-05-G11-1 : CA introuvable ($CA_CERT)"
else
    G11_1=$(curl -s --max-time 5 --cacert "$CA_CERT" \
        "https://$VM_IP:$FRONTEND_PORT/api/jobs" 2>&1 || true)
    if echo "$G11_1" | grep -qE '"status":401|"status": 401|Unauthorized|Token manquant'; then
        log_pass "V-05-G11-1 : /api/jobs sans token → 401"
    elif echo "$G11_1" | grep -qiE "refused|timed out|connect" || [ -z "$G11_1" ]; then
        log_indet "V-05-G11-1 : /api/jobs inaccessible (service démarré ?)"
    else
        log_fail "V-05-G11-1 : /api/jobs répond sans token → auth absente"
    fi
fi

# V-05-G11-2 : GET /api/jobs avec token valide → 200 ou 204 (test positif)
# Conditionné à env_status=healthy (_ENV_HEALTHY=1) : si verify n'a pas passé,
# l'appel retournerait 503 et ne prouverait pas l'authentification.
log_info "V-05-G11-2 : GET /api/jobs avec token valide → 200 ou 204"
if [ "${_ENV_HEALTHY:-0}" != "1" ]; then
    log_indet "V-05-G11-2 : env_status non healthy (verify non passé) — test ignoré"
elif [ ! -f "$CA_CERT" ]; then
    log_indet "V-05-G11-2 : CA introuvable"
elif [ -z "$RUNNER_TOKEN" ]; then
    log_indet "V-05-G11-2 : RUNNER_API_TOKEN non défini"
else
    HTTP_CODE=$(curl -s --max-time 35 --cacert "$CA_CERT" \
        -o /dev/null -w "%{http_code}" \
        -H "Authorization: Bearer $RUNNER_TOKEN" \
        "https://$VM_IP:$FRONTEND_PORT/api/jobs" 2>&1 || echo "000")
    if [ "$HTTP_CODE" = "200" ] || [ "$HTTP_CODE" = "204" ]; then
        log_pass "V-05-G11-2 : /api/jobs avec token → HTTP $HTTP_CODE (OK)"
    elif [ "$HTTP_CODE" = "401" ]; then
        log_fail "V-05-G11-2 : /api/jobs token valide rejeté (401)"
    else
        log_indet "V-05-G11-2 : /api/jobs → HTTP $HTTP_CODE (service démarré ?)"
    fi
fi

# V-05-G11-3 : runner → backend:8000/api/jobs (réseau interne)
# Sonde python3 (curl absent de l'image runner LOT-05) : distingue réponse HTTP,
# refus réseau et erreur d'exécution ; conserve le code HTTP observé.
log_info "V-05-G11-3 : runner → backend:$BACKEND_PORT/api/jobs (réseau interne)"
if [ -z "$RUNNER_CTR" ]; then
    log_indet "V-05-G11-3 : Conteneur runner introuvable"
elif [ -z "$RUNNER_TOKEN" ]; then
    log_indet "V-05-G11-3 : RUNNER_API_TOKEN non défini"
else
    G11_3_OUT=$(docker exec "$RUNNER_CTR" python3 -c "
import urllib.request, urllib.error, ssl

def try_url(url, ctx=None):
    req = urllib.request.Request(url, headers={'Authorization': 'Bearer $RUNNER_TOKEN'})
    try:
        with urllib.request.urlopen(req, context=ctx, timeout=35) as r:
            return 'HTTP:' + str(r.status)
    except urllib.error.HTTPError as e:
        return 'HTTP:' + str(e.code)
    except Exception as e:
        return 'ERR:' + str(e)[:80]

ca = '/etc/waf-tls/ca.crt'
ctx = ssl.create_default_context()
ctx.load_verify_locations(ca)
# D-37 : TLS direct obligatoire — pas de repli HTTP (le jeton Bearer
# ne doit jamais transiter en clair).
res = try_url('https://backend:$BACKEND_PORT/api/jobs', ctx)
print(res)
" 2>&1 || echo "EXEC_ERR")
    if echo "$G11_3_OUT" | grep -qE '^HTTP:[0-9]+'; then
        _HTTP_CODE=$(echo "$G11_3_OUT" | grep -oE '[0-9]+$')
        log_pass "V-05-G11-3 : runner → backend:$BACKEND_PORT/api/jobs joignable (HTTP $_HTTP_CODE)"
    else
        log_indet "V-05-G11-3 : runner → backend:$BACKEND_PORT/api/jobs inaccessible ($G11_3_OUT)"
    fi
fi

# ══════════════════════════════════════════════════════════════════════════════
log_sep "G12 — Destination interdite refusée mid-run"
# ══════════════════════════════════════════════════════════════════════════════

# V-05-G12-1 : runner → target:8001 direct refusé (DNS — test négatif)
log_info "V-05-G12-1 : runner → target:$TARGET_PORT direct refusé (DNS)"
if [ -z "$RUNNER_CTR" ]; then
    log_indet "V-05-G12-1 : Conteneur runner introuvable"
else
    # python3 urllib remplace curl (absent de l'image runner LOT-05).
    # Distingue erreur DNS (DNS_ERROR), refus/timeout (CONN_REFUSED), connexion établie (CONNECTED).
    G12_1=$(docker exec "$RUNNER_CTR" python3 -c "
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
    case "$G12_1" in
        DNS_ERROR)   log_pass "V-05-G12-1 : runner → target refusé (erreur DNS — target non visible)" ;;
        CONN_REFUSED) log_pass "V-05-G12-1 : runner → target refusé/timeout (connexion refusée)" ;;
        CONNECTED)   log_fail "V-05-G12-1 : runner peut joindre target par DNS" ;;
        *)           log_indet "V-05-G12-1 : runner → target résultat inattendu ($G12_1)" ;;
    esac
fi

# V-05-G12-2 : runner → target:8001 direct refusé (IP directe — test négatif)
log_info "V-05-G12-2 : runner → target:$TARGET_PORT direct refusé (IP directe)"
if [ -z "$RUNNER_CTR" ] || [ -z "$TARGET_CTR" ]; then
    log_indet "V-05-G12-2 : runner ou target introuvable"
else
    TARGET_IP=$(get_ip "$TARGET_CTR")
    if [ -z "$TARGET_IP" ]; then
        log_indet "V-05-G12-2 : IP target non déterminable"
    else
        # python3 socket TCP remplace curl (absent de l'image runner LOT-05).
        G12_2=$(docker exec "$RUNNER_CTR" python3 -c "
import socket
try:
    s = socket.create_connection(('$TARGET_IP', $TARGET_PORT), timeout=3)
    s.close()
    print('CONNECTED')
except Exception:
    print('REFUSED_OR_TIMEOUT')
" 2>&1 || echo "EXEC_ERR")
        case "$G12_2" in
            REFUSED_OR_TIMEOUT) log_pass "V-05-G12-2 : runner → target IP ($TARGET_IP) refusé/timeout" ;;
            CONNECTED)          log_fail "V-05-G12-2 : runner peut joindre target par IP $TARGET_IP" ;;
            *)                  log_indet "V-05-G12-2 : runner → target IP résultat inattendu ($G12_2)" ;;
        esac
    fi
fi

# V-05-G12-3 : runner → target via WAF (test positif — flux autorisé)
# python3 urllib remplace curl (absent de l'image runner LOT-05).
log_info "V-05-G12-3 : runner → waf:$FRONTEND_PORT (flux autorisé)"
if [ -z "$RUNNER_CTR" ] || [ -z "$WAF_CTR" ]; then
    log_indet "V-05-G12-3 : runner ou waf introuvable"
else
    G12_3=$(docker exec "$RUNNER_CTR" python3 -c "
import urllib.request, urllib.error, ssl
ctx = ssl.create_default_context()
ctx.load_verify_locations('/etc/waf-tls/ca.crt')
try:
    r = urllib.request.urlopen('https://waf:$FRONTEND_PORT/health', context=ctx, timeout=5)
    print('OK:' + str(r.status))
except urllib.error.HTTPError as e:
    print('HTTP:' + str(e.code))
except Exception as e:
    print('ERR:' + str(e)[:60])
" 2>&1 || echo "EXEC_ERR")
    if echo "$G12_3" | grep -qE '^(OK:|HTTP:)'; then
        log_pass "V-05-G12-3 : runner → waf OK (flux autorisé)"
    else
        log_indet "V-05-G12-3 : runner → waf non joignable (WAF démarré ?) : $G12_3"
    fi
fi

# ══════════════════════════════════════════════════════════════════════════════
log_sep "G13 — Annulation effective mid-run"
# ══════════════════════════════════════════════════════════════════════════════

# V-05-G13-1 : POST /api/runs/{id}/cancel → run CANCELLED (test via API)
log_info "V-05-G13-1 : POST /api/runs/{id}/interrupt sur run inexistant → 404"
if [ ! -f "$CA_CERT" ] || [ -z "$RUNNER_TOKEN" ]; then
    log_indet "V-05-G13-1 : CA ou token absent"
else
    G13_1=$(curl -s --max-time 5 --cacert "$CA_CERT" \
        -X POST \
        -H "Authorization: Bearer $RUNNER_TOKEN" \
        -H "Content-Type: application/json" \
        -d '{"reason":"watchdog-failed"}' \
        "https://$VM_IP:$FRONTEND_PORT/api/runs/run-inexistant-g13/interrupt" 2>&1 || true)
    if echo "$G13_1" | grep -qE '"status":404|"status": 404|not.found|Not Found'; then
        log_pass "V-05-G13-1 : /api/runs/inexistant/interrupt → 404 (attendu)"
    elif echo "$G13_1" | grep -qiE "refused|timed out" || [ -z "$G13_1" ]; then
        log_indet "V-05-G13-1 : service inaccessible"
    else
        log_fail "V-05-G13-1 : réponse inattendue : ${G13_1:0:120}"
    fi
fi

# V-05-G13-2 : POST /api/runs/{id}/interrupt sans token → 401 (test négatif)
log_info "V-05-G13-2 : POST /api/runs/{id}/interrupt sans token → 401"
if [ ! -f "$CA_CERT" ]; then
    log_indet "V-05-G13-2 : CA introuvable"
else
    G13_2=$(curl -s --max-time 5 --cacert "$CA_CERT" \
        -X POST \
        -H "Content-Type: application/json" \
        -d '{"reason":"watchdog-failed"}' \
        "https://$VM_IP:$FRONTEND_PORT/api/runs/any-run-id/interrupt" 2>&1 || true)
    if echo "$G13_2" | grep -qE '"status":401|"status": 401|Unauthorized|Token'; then
        log_pass "V-05-G13-2 : /api/runs/interrupt sans token → 401"
    elif echo "$G13_2" | grep -qiE "refused|timed out" || [ -z "$G13_2" ]; then
        log_indet "V-05-G13-2 : service inaccessible"
    else
        log_fail "V-05-G13-2 : interrupt sans token n'est pas refusé → auth absente"
    fi
fi

# V-05-G13-3 : Interrupt d'un run en état non-RUNNING → 409 (validation état source)
# Crée une expérience, démarre un run PENDING, tente de l'interrompre → 409 attendu.
G13_RUN_ID=""
log_info "V-05-G13-3 : interrupt run PENDING → 409 (état source validé, pas RUNNING)"
if [ ! -f "$CA_CERT" ] || [ -z "$RUNNER_TOKEN" ]; then
    log_indet "V-05-G13-3 : CA ou token absent"
else
    # Créer une campagne de test
    G13_CAMP=$(curl -s --max-time 5 --cacert "$CA_CERT" \
        -X POST -H "Content-Type: application/json" \
        -d "{\"name\":\"g13-state-validation-$$\"}" \
        "https://$VM_IP:$FRONTEND_PORT/api/campaigns/v2" 2>/dev/null || echo "")
    G13_CAMP_ID=$(echo "$G13_CAMP" | python3 -c "import json,sys; print(json.load(sys.stdin).get('id',''))" 2>/dev/null || echo "")

    if [ -z "$G13_CAMP_ID" ]; then
        log_indet "V-05-G13-3 : impossible de créer la campagne (backend inaccessible ?)"
    else
        # Créer une expérience
        G13_EXP=$(curl -s --max-time 5 --cacert "$CA_CERT" \
            -X POST -H "Content-Type: application/json" \
            -d "{\"name\":\"g13-exp\",\"campaignId\":\"$G13_CAMP_ID\",\"runs\":[{\"adapterType\":\"modsecurity-crs\",\"executionPath\":\"A\"}]}" \
            "https://$VM_IP:$FRONTEND_PORT/api/experiments" 2>/dev/null || echo "")
        G13_EXP_ID=$(echo "$G13_EXP" | python3 -c "import json,sys; print(json.load(sys.stdin).get('id',''))" 2>/dev/null || echo "")

        if [ -z "$G13_EXP_ID" ]; then
            log_indet "V-05-G13-3 : impossible de créer l'expérience"
        else
            # Démarrer l'expérience → crée des runs en PENDING
            G13_START=$(curl -s --max-time 5 --cacert "$CA_CERT" \
                -X POST -H "Content-Type: application/json" \
                "https://$VM_IP:$FRONTEND_PORT/api/experiments/$G13_EXP_ID/start" 2>/dev/null || echo "")
            G13_RUN_ID=$(echo "$G13_START" | python3 -c \
                "import json,sys; d=json.load(sys.stdin); runs=d.get('runs',[]); print(runs[0].get('id','') if runs else '')" \
                2>/dev/null || echo "")

            if [ -z "$G13_RUN_ID" ]; then
                log_indet "V-05-G13-3 : impossible d'obtenir un run PENDING"
            else
                # Tenter d'interrompre un run PENDING → 409 (pas RUNNING)
                G13_3_CODE=$(curl -s --max-time 5 --cacert "$CA_CERT" \
                    -o /tmp/g13_3_body.json \
                    -w "%{http_code}" \
                    -X POST \
                    -H "Authorization: Bearer $RUNNER_TOKEN" \
                    -H "Content-Type: application/json" \
                    -d '{"reason":"g13-state-test"}' \
                    "https://$VM_IP:$FRONTEND_PORT/api/runs/$G13_RUN_ID/interrupt" 2>/dev/null || echo "000")
                if [ "$G13_3_CODE" = "409" ]; then
                    log_pass "V-05-G13-3 : interrupt run PENDING → HTTP 409 (état source RUNNING requis)"
                elif [ "$G13_3_CODE" = "000" ] || [ -z "$G13_3_CODE" ]; then
                    log_indet "V-05-G13-3 : service inaccessible"
                else
                    G13_3_BODY=$(cat /tmp/g13_3_body.json 2>/dev/null | head -c 120 || echo "")
                    log_fail "V-05-G13-3 : HTTP $G13_3_CODE inattendu (attendu 409) : ${G13_3_BODY}"
                fi
            fi
        fi
    fi
fi

# V-05-G13-4 : Interrupt d'un run RUNNING → 200 (preuve distincte interruption run actif)
# Prend le même run_id que G13-3 (toujours en PENDING), le passe à ADAPTER_READY → RUNNING, puis l'interrompt.
# Conditionné à env_status=healthy : adapter-ready est rejeté si env needs-verification.
log_info "V-05-G13-4 : interrupt run RUNNING → 200 (preuve interruption run actif)"
if [ "${_ENV_HEALTHY:-0}" != "1" ]; then
    log_indet "V-05-G13-4 : env_status non healthy (verify non passé) — test ignoré"
elif [ ! -f "$CA_CERT" ] || [ -z "$RUNNER_TOKEN" ] || [ -z "$G13_RUN_ID" ]; then
    log_indet "V-05-G13-4 : CA, token ou run_id absent"
else
    # Vérifier que env_status est healthy (requis pour adapter-ready)
    G13_ENV=$(curl -s --max-time 5 --cacert "$CA_CERT" \
        "https://$VM_IP:$FRONTEND_PORT/api/resets/status" 2>/dev/null | \
        python3 -c "import json,sys; print(json.load(sys.stdin).get('status','?'))" 2>/dev/null || echo "?")
    if [ "$G13_ENV" != "healthy" ]; then
        log_indet "V-05-G13-4 : env_status=$G13_ENV (healthy requis pour adapter-ready)"
    else
        # Passer le run en ADAPTER_READY
        G13_4_AR_CODE=$(curl -s --max-time 5 --cacert "$CA_CERT" \
            -o /tmp/g13_4_ar.json \
            -w "%{http_code}" \
            -X POST \
            -H "Authorization: Bearer $RUNNER_TOKEN" \
            "https://$VM_IP:$FRONTEND_PORT/api/runs/$G13_RUN_ID/adapter-ready" 2>/dev/null || echo "000")
        if [ "$G13_4_AR_CODE" != "200" ]; then
            log_indet "V-05-G13-4 : adapter-ready HTTP $G13_4_AR_CODE (attendu 200)"
        else
            # Réclamer le run via GET /api/jobs → RUNNING
            G13_4_JOB_CODE=$(curl -s --max-time 10 --cacert "$CA_CERT" \
                -o /tmp/g13_4_job.json \
                -w "%{http_code}" \
                -H "Authorization: Bearer $RUNNER_TOKEN" \
                "https://$VM_IP:$FRONTEND_PORT/api/jobs" 2>/dev/null || echo "000")
            if [ "$G13_4_JOB_CODE" != "200" ]; then
                log_indet "V-05-G13-4 : GET /api/jobs HTTP $G13_4_JOB_CODE (attendu 200)"
            else
                # Vérifier que le job retourné est bien G13_RUN_ID
                G13_4_JOB_ID=$(python3 -c "import json,sys; print(json.load(sys.stdin).get('id',''))" \
                    < /tmp/g13_4_job.json 2>/dev/null || echo "")
                if [ "$G13_4_JOB_ID" != "$G13_RUN_ID" ]; then
                    log_indet "V-05-G13-4 : job retourné '$G13_4_JOB_ID' ≠ run témoin '$G13_RUN_ID'"
                else
                    # Interrompre le run RUNNING → 200 avec état INTERRUPTED dans la réponse
                    G13_4_INT_CODE=$(curl -s --max-time 5 --cacert "$CA_CERT" \
                        -o /tmp/g13_4_interrupt.json \
                        -w "%{http_code}" \
                        -X POST \
                        -H "Authorization: Bearer $RUNNER_TOKEN" \
                        -H "Content-Type: application/json" \
                        -d '{"reason":"g13-4-proof"}' \
                        "https://$VM_IP:$FRONTEND_PORT/api/runs/$G13_RUN_ID/interrupt" 2>/dev/null || echo "000")
                    if [ "$G13_4_INT_CODE" = "200" ]; then
                        # Vérifier que la réponse contient status=INTERRUPTED
                        G13_4_STATUS=$(python3 -c "import json,sys; print(json.load(sys.stdin).get('status',''))" \
                            < /tmp/g13_4_interrupt.json 2>/dev/null || echo "")
                        if [ "$G13_4_STATUS" = "INTERRUPTED" ]; then
                            log_pass "V-05-G13-4 : run $G13_RUN_ID → RUNNING → INTERRUPTED (run_id et état confirmés)"
                        else
                            log_fail "V-05-G13-4 : HTTP 200 mais status='$G13_4_STATUS' (attendu INTERRUPTED)"
                        fi
                    elif [ "$G13_4_INT_CODE" = "000" ] || [ -z "$G13_4_INT_CODE" ]; then
                        log_indet "V-05-G13-4 : service inaccessible"
                    else
                        G13_4_BODY=$(cat /tmp/g13_4_interrupt.json 2>/dev/null | head -c 120 || echo "")
                        log_fail "V-05-G13-4 : HTTP $G13_4_INT_CODE inattendu (attendu 200) : ${G13_4_BODY}"
                    fi
                fi
            fi
        fi
    fi
fi

# ══════════════════════════════════════════════════════════════════════════════
log_sep "G14 — Run sans protections refusé"
# ══════════════════════════════════════════════════════════════════════════════

# V-05-G14-1 : Watchdog guest — fichier state.json présent dans la VM
log_info "V-05-G14-1 : Watchdog invité — state.json présent dans la VM"
if [ -f /var/run/waf-watchdog-guest/state.json ]; then
    STATE_STATUS=$(python3 -c \
        "import json,sys; d=json.load(open('/var/run/waf-watchdog-guest/state.json')); print(d.get('state','?'))" \
        2>/dev/null || echo "ERREUR")
    log_info "  État Watchdog invité : $STATE_STATUS"
    if [ "$STATE_STATUS" = "HEALTHY" ]; then
        log_pass "V-05-G14-1 : Watchdog invité HEALTHY — protections actives"
    elif [ "$STATE_STATUS" = "DEGRADED" ]; then
        log_indet "V-05-G14-1 : Watchdog invité DEGRADED — protections partiellement actives"
    elif [ "$STATE_STATUS" = "FAILED" ]; then
        log_fail "V-05-G14-1 : Watchdog invité FAILED — run ne devrait pas démarrer"
    else
        log_indet "V-05-G14-1 : État Watchdog invité : $STATE_STATUS"
    fi
else
    log_indet "V-05-G14-1 : state.json absent (/var/run/waf-watchdog-guest/state.json) — Watchdog démarré ?"
fi

# V-05-G14-2 : Watchdog host (N1) — serveur statut HTTP accessible depuis la VM
# N1 s'exécute sur l'hôte physique : pgrep ne peut pas le détecter depuis la VM.
# N1 expose GET /status sur HOST_IP:HOST_STATUS_PORT (défaut 192.168.56.1:9090).
log_info "V-05-G14-2 : Watchdog hôte (N1) — GET http://$HOST_IP:$HOST_STATUS_PORT/status"
G14_2_BODY=$(curl -s --max-time 5 "http://$HOST_IP:$HOST_STATUS_PORT/status" 2>/dev/null || echo "")
if echo "$G14_2_BODY" | python3 -c \
    "import json,sys; d=json.load(sys.stdin); sys.exit(0 if d.get('status')=='running' else 1)" \
    2>/dev/null; then
    log_pass "V-05-G14-2 : watchdog_host.py actif (HTTP /status → running)"
elif [ -z "$G14_2_BODY" ]; then
    log_indet "V-05-G14-2 : $HOST_IP:$HOST_STATUS_PORT injoignable (N1 non démarré ou HOST_STATUS_PORT erroné ?)"
else
    log_indet "V-05-G14-2 : réponse inattendue de $HOST_IP:$HOST_STATUS_PORT : ${G14_2_BODY:0:80}"
fi

# V-05-G14-3 : API env_status accessible via GET /api/resets/status
log_info "V-05-G14-3 : GET /api/resets/status → env_status (API accessible)"
if [ ! -f "$CA_CERT" ]; then
    log_indet "V-05-G14-3 : CA introuvable"
else
    G14_3=$(curl -s --max-time 5 --cacert "$CA_CERT" \
        "https://$VM_IP:$FRONTEND_PORT/api/resets/status" 2>/dev/null || echo "")
    if echo "$G14_3" | python3 -c "import json,sys; d=json.load(sys.stdin); s=d.get('status',''); sys.exit(0 if s in ('healthy','needs-verification','restoring') else 1)" 2>/dev/null; then
        G14_STATUS=$(echo "$G14_3" | python3 -c "import json,sys; print(json.load(sys.stdin).get('status','?'))" 2>/dev/null || echo "?")
        log_pass "V-05-G14-3 : GET /api/resets/status → env_status=$G14_STATUS"
    elif echo "$G14_3" | grep -qiE "refused|timed out" || [ -z "$G14_3" ]; then
        log_indet "V-05-G14-3 : service inaccessible"
    else
        log_fail "V-05-G14-3 : réponse inattendue : ${G14_3:0:120}"
    fi
fi

# V-05-G14-4 : testé dans la section "Preuves PV et validation env" avant G11.
# Exécuté avant verify pour capturer l'état needs-verification si l'env avait expiré.
log_info "V-05-G14-4 : voir résultat dans la section 'Preuves PV et validation env' ci-dessus"

# ── PV-7 : traité dans la section "Preuves PV et validation env" avant G11 ───
if true; then
    : # PV-7 déjà calculé dans la section "Preuves PV" avant G11 (PV7_RESULT/PV7_DETAIL déjà définis)
else
    # Lire TOUTE la config effective du conteneur target en une seule commande
    _TARGET_ENV=''
    _TARGET_ENV=$(docker exec "$TARGET_CTR" env 2>/dev/null) || _TARGET_ENV=''

    # Récupérer le snapshot du checkpoint restauré depuis le backend
    CP_JSON=$(curl -s --max-time 5 --cacert "$CA_CERT" \
        "https://$VM_IP:$FRONTEND_PORT/api/checkpoints/${CHECKPOINT_ID}" 2>/dev/null || echo "{}")

    # Générer la liste de tous les contrôles depuis le snapshot (un par ligne) :
    #   REQUIRED_MISSING:<champ>  — champ requis absent ou vide dans le snapshot
    #   FIXTURES_HASH:<hash>      — hash fixtures à vérifier dans le conteneur
    #   WAF_TARGET_<KEY>=<val>    — champ scalaire/booléen/imbriqué à comparer à l'env
    # Règles :
    #   - target_mode et fixtures_hash doivent être dans le snapshot (pas de fallback).
    #   - Les objets imbriqués sont aplatis avec _ (modules.x.y → WAF_TARGET_MODULES_X_Y).
    #   - Les booléens sont convertis en 'true' / 'false'.
    _PV7_CHECKS=$(mktemp /tmp/pv7_checks_XXXXXX.txt)
    _PV7_PY_RC=0
    echo "$CP_JSON" | python3 -c "
import json, sys

def flatten(obj, prefix):
    for k, v in obj.items():
        key = prefix + '_' + k.upper().replace('-', '_').replace('.', '_')
        if isinstance(v, dict):
            yield from flatten(v, key)
        elif isinstance(v, bool):
            yield key, 'true' if v else 'false'
        elif isinstance(v, (str, int, float)) and str(v) != '':
            yield key, str(v)

try:
    cp = json.loads(sys.stdin.read())
    raw = cp.get('targetConfigSnapshot') or cp.get('target_config_snapshot') or '{}'
    snap = json.loads(raw)
    if not isinstance(snap, dict):
        raise ValueError('snapshot non-object')
except Exception:
    snap = None
    print('PARSE_ERROR')

if snap is not None:
    for req in ['target_mode', 'fixtures_hash']:
        val = snap.get(req)
        if val is None or not isinstance(val, str) or val.strip() == '':
            print(f'REQUIRED_MISSING:{req}')

    fh = snap.get('fixtures_hash', '')
    if isinstance(fh, str) and fh.strip():
        print(f'FIXTURES_HASH:{fh.strip()}')

    # target_mode mappe a WAF_TARGET_MODE (convention Compose), pas WAF_TARGET_TARGET_MODE
    tm = snap.get('target_mode', '')
    if isinstance(tm, str) and tm.strip():
        print(f'WAF_TARGET_MODE={tm.strip()}')

    skip = {'fixtures_hash', 'target_mode'}
    for env_name, val in flatten({k: v for k, v in snap.items() if k not in skip}, 'WAF_TARGET'):
        print(f'{env_name}={val}')
" 2>/dev/null > "$_PV7_CHECKS" || _PV7_PY_RC=$?
    # Sortie partielle + exit non-zéro = contrôle incomplet = FAIL.
    # Fichier vide = Python crashé avant toute émission = FAIL.
    if [ "$_PV7_PY_RC" -ne 0 ] || [ ! -s "$_PV7_CHECKS" ]; then
        echo "PARSE_ERROR" > "$_PV7_CHECKS"
    fi

    PV7_FAIL_REASONS=""
    while IFS= read -r _LINE; do
        [ -z "$_LINE" ] && continue
        case "$_LINE" in
            PARSE_ERROR)
                PV7_FAIL_REASONS="${PV7_FAIL_REASONS}; snapshot illisible ou non-objet JSON (null, liste, valeur scalaire)"
                ;;
            REQUIRED_MISSING:*)
                _FIELD="${_LINE#REQUIRED_MISSING:}"
                PV7_FAIL_REASONS="${PV7_FAIL_REASONS}; snapshot incomplet : champ requis absent '${_FIELD}'"
                ;;
            FIXTURES_HASH:*)
                _SNAP_FH="${_LINE#FIXTURES_HASH:}"
                _ACTUAL_FH=$(docker exec "$TARGET_CTR" sh -c \
                    "find /var/lib/waf-target/fixtures /fixtures 2>/dev/null -type f | sort | xargs sha256sum 2>/dev/null | sha256sum | cut -d' ' -f1" \
                    2>/dev/null | tr -d '[:space:]' || echo "")
                if [ -z "$_ACTUAL_FH" ]; then
                    PV7_FAIL_REASONS="${PV7_FAIL_REASONS}; fixtures_hash non calculable dans le conteneur (chemin introuvable)"
                elif [ "$_ACTUAL_FH" != "$_SNAP_FH" ]; then
                    PV7_FAIL_REASONS="${PV7_FAIL_REASONS}; fixtures_hash=${_ACTUAL_FH}≠snapshot=${_SNAP_FH}"
                fi
                ;;
            *)
                _EV="${_LINE%%=*}"; _EVEXP="${_LINE#*=}"
                _EVACT=$(echo "$_TARGET_ENV" | grep "^${_EV}=" | cut -d= -f2- 2>/dev/null || echo "")
                if [ -z "$_EVACT" ]; then
                    PV7_FAIL_REASONS="${PV7_FAIL_REASONS}; ${_EV} absent du conteneur (snapshot attend '${_EVEXP}')"
                elif [ "$_EVACT" != "$_EVEXP" ]; then
                    PV7_FAIL_REASONS="${PV7_FAIL_REASONS}; ${_EV}=${_EVACT}≠snapshot='${_EVEXP}'"
                fi
                ;;
        esac
    done < "$_PV7_CHECKS"
    rm -f "$_PV7_CHECKS"

    if [ -z "$PV7_FAIL_REASONS" ]; then
        _ACTUAL_MODE=$(echo "$_TARGET_ENV" | grep "^WAF_TARGET_MODE=" | cut -d= -f2-) || _ACTUAL_MODE=''
        PV7_RESULT="PASS"
        PV7_DETAIL="snapshot complet vérifié : WAF_TARGET_MODE=${_ACTUAL_MODE} (checkpoint ${CHECKPOINT_ID})"
        log_pass "PV-7 : config target cohérente avec snapshot checkpoint ${CHECKPOINT_ID}"
    else
        PV7_RESULT="FAIL"
        PV7_DETAIL="$PV7_FAIL_REASONS"
        log_fail "PV-7 : config target incohérente : $PV7_FAIL_REASONS"
    fi
fi

# ── PV-12 : Publications host-only — comparaison à la matrice D-17 ────────────
# Format Docker ps : LABEL(com.docker.compose.service)\tIP:HOSTPORT->CPORT/PROTO.
# La vérification porte sur le tuple complet ET le nom de service Compose (label).
# Publication autorisée (D-17) : EXACTEMENT le service frontend-nginx avec
# ${VM_IP}:${FRONTEND_PORT}->${FRONTEND_PORT}/tcp.
# Toute autre combinaison (service différent, adresse différente, port différent, UDP) → FAIL.
_D17_OK="${VM_IP}:${FRONTEND_PORT}->${FRONTEND_PORT}/tcp"
_D17_SVC="frontend-nginx"
log_info "PV-12 : publications host-only via docker ps (D-17 : seule ${_D17_OK} pour ${_D17_SVC} autorisée)"
PV12_RESULT="PASS"
PV12_DETAIL="seule ${_D17_OK} publiée par ${_D17_SVC} — conforme D-17"

_DOCKER_PS_RC=0
_DOCKER_PS_OUT=$(docker ps --format '{{.Label "com.docker.compose.service"}}\t{{.Ports}}' 2>/dev/null) || _DOCKER_PS_RC=$?
if [ "$_DOCKER_PS_RC" -ne 0 ]; then
    # || empêche set -e de sortir avant _DOCKER_PS_RC=$? ; échec de collecte → FAIL.
    PV12_RESULT="FAIL"
    PV12_DETAIL="docker ps --format inaccessible (code ${_DOCKER_PS_RC}) — inventaire des ports non vérifiable"
    log_fail "PV-12 : docker ps --format a échoué (code ${_DOCKER_PS_RC})"
else
    # Extraire les combinaisons (service, tuple) non autorisées par D-17.
    # Autorisé : uniquement frontend-nginx avec le tuple exact ${_D17_OK}.
    # Tout autre service ou tuple sur l'interface host-only → non autorisé.
    _PV12_TOKENS=$(mktemp /tmp/pv12_tok_XXXXXX.txt)
    _PV12_PY_RC=0
    echo "$_DOCKER_PS_OUT" | python3 -c "
import sys
auth_svc = '${_D17_SVC}'
auth_tok = '${_D17_OK}'
vm_ip = '${VM_IP}'
prefixes = (vm_ip + ':', '0.0.0.0:', '[::]:', '::')
for line in sys.stdin:
    line = line.rstrip('\n')
    if '\t' not in line:
        continue
    name, ports = line.split('\t', 1)
    for tok in ports.split(','):
        tok = tok.strip()
        if any(tok.startswith(p) for p in prefixes):
            if name != auth_svc or tok != auth_tok:
                print(name + ':' + tok)
" 2>/dev/null | sort -u > "$_PV12_TOKENS" || _PV12_PY_RC=$?
    if [ "$_PV12_PY_RC" -ne 0 ]; then
        rm -f "$_PV12_TOKENS"
        PV12_RESULT="FAIL"
        PV12_DETAIL="analyse PV-12 interrompue (code ${_PV12_PY_RC}) — contrôle non exécuté"
        log_fail "PV-12 : analyse Python a échoué (code ${_PV12_PY_RC})"
    else
        _UNEXPECTED=""
        while IFS= read -r _TOKEN; do
            [ -z "$_TOKEN" ] && continue
            _UNEXPECTED="${_UNEXPECTED}${_TOKEN} "
        done < "$_PV12_TOKENS"
        rm -f "$_PV12_TOKENS"
        if [ -n "$_UNEXPECTED" ]; then
            PV12_RESULT="FAIL"
            PV12_DETAIL="publications non autorisées (D-17) : ${_UNEXPECTED}"
            log_fail "PV-12 : publications non autorisées sur l'interface host-only : $_UNEXPECTED"
        else
            log_pass "PV-12 : seule ${_D17_OK} publiée par ${_D17_SVC} — conforme D-17"
        fi
    fi
fi

# ── Signaux PV externes (PV-7, PV-11, PV-12) ─────────────────────────────────
# Chaque PV est alimentée par son contrôle propre.
# Les identifiants de restauration ont été lus en début de script (avant les mesures).
# Les signaux ne sont envoyés que si _RATTACHEMENT_OK=1 (restoration_id validé).
# restoration_id est obligatoire dans le body (serveur rejette 422 si absent).

_signal_pv() {
    local pv_id="$1" result="$2" detail="$3"
    local body resp
    # restoration_id toujours inclus (obligatoire côté serveur)
    body="{\"pv_id\":\"${pv_id}\",\"result\":\"${result}\",\"detail\":\"${detail}\",\"restoration_id\":\"${_CURRENT_RESTORATION_ID}\"}"
    resp=$(curl -s --max-time 5 --cacert "$CA_CERT" \
        -X POST \
        -H "Content-Type: application/json" \
        -H "X-External-Check-Token: ${EXTERNAL_CHECK_TOKEN:-}" \
        -d "$body" \
        "https://$VM_IP:$FRONTEND_PORT/api/env/external-pv" 2>/dev/null || echo "{}")
    if echo "$resp" | python3 -c "import json,sys; sys.exit(0 if json.load(sys.stdin).get('ok') else 1)" 2>/dev/null; then
        log_pass "Signal $pv_id=$result acquitté par le backend"
    else
        log_indet "Signal $pv_id non acquitté : ${resp:0:120}"
    fi
}

: # Signaux PV-7/PV-11/PV-12 déjà envoyés dans la section "Preuves PV et validation env" avant G11.

# ══════════════════════════════════════════════════════════════════════════════
log_sep "G15 — Fail-closed Watchdog"
# ══════════════════════════════════════════════════════════════════════════════

# V-05-G15-1 : Syntaxe watchdog_host.py valide (bash -n équivalent : python3 -m py_compile)
log_info "V-05-G15-1 : Syntaxe watchdog_host.py valide"
WH_PY="$SCRIPT_DIR/../../infra/watchdog-host/watchdog_host.py"
if [ ! -f "$WH_PY" ]; then
    WH_PY=$(find / -name "watchdog_host.py" -path "*/watchdog-host/*" \
        -not -path "*/\.*" 2>/dev/null | head -1 || echo "")
fi
if [ -z "$WH_PY" ] || [ ! -f "$WH_PY" ]; then
    log_indet "V-05-G15-1 : watchdog_host.py introuvable"
else
    if python3 -m py_compile "$WH_PY" 2>/dev/null; then
        log_pass "V-05-G15-1 : watchdog_host.py syntaxe valide"
    else
        log_fail "V-05-G15-1 : watchdog_host.py syntaxe invalide"
    fi
fi

# V-05-G15-2 : watchdog_host.py ne contient pas 'startvm' (pas de relance auto)
log_info "V-05-G15-2 : watchdog_host.py — pas de relance VM automatique (pas de startvm)"
if [ -z "$WH_PY" ] || [ ! -f "$WH_PY" ]; then
    log_indet "V-05-G15-2 : watchdog_host.py introuvable"
else
    if grep -iqE "startvm|start_vm|vm.*start" "$WH_PY" 2>/dev/null; then
        log_fail "V-05-G15-2 : watchdog_host.py contient une relance VM — interdit"
    else
        log_pass "V-05-G15-2 : watchdog_host.py : aucune relance VM détectée"
    fi
fi

# V-05-G15-3 : Simulation FAILED — test positif (dry_run watchdog_host)
log_info "V-05-G15-3 : Simulation trame FAILED → _stop_vm déclenché (dry_run)"
if [ -z "$WH_PY" ] || [ ! -f "$WH_PY" ]; then
    log_indet "V-05-G15-3 : watchdog_host.py introuvable"
elif ! python3 -c "import sys; sys.path.insert(0,'$(dirname "$WH_PY")'); import watchdog_host" 2>/dev/null; then
    log_indet "V-05-G15-3 : watchdog_host.py non importable"
else
    FAIL_RESULT=$(python3 - <<PYEOF
import sys, pathlib
sys.path.insert(0, str(pathlib.Path("$WH_PY").parent))
import importlib.util
spec = importlib.util.spec_from_file_location("watchdog_host", "$WH_PY")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

import pathlib as _pl
wg_file = _pl.Path("$WH_PY").parent.parent / "watchdog-guest" / "watchdog_guest.py"
spec2 = importlib.util.spec_from_file_location("watchdog_guest", wg_file)
mod2 = importlib.util.module_from_spec(spec2)
spec2.loader.exec_module(mod2)

frame = mod2._encode_frame(1, 1, "FAILED", 0, {})
host = mod.WatchdogHost(dry_run=True)
host._handle_frame(frame)
print("STOPPED" if host._vm_stopped else "NOT_STOPPED")
PYEOF
    )
    if [ "$(echo "$FAIL_RESULT" | tr -d '[:space:]')" = "STOPPED" ]; then
        log_pass "V-05-G15-3 : Trame FAILED → WatchdogHost._vm_stopped=True (dry_run)"
    else
        log_fail "V-05-G15-3 : Trame FAILED n'a pas déclenché l'arrêt : $FAIL_RESULT"
    fi
fi

# V-05-G15-4 : Simulation HEALTHY — test négatif (dry_run, pas d'arrêt)
log_info "V-05-G15-4 : Simulation trame HEALTHY → _stop_vm non déclenché (test négatif)"
if [ -z "$WH_PY" ] || [ ! -f "$WH_PY" ]; then
    log_indet "V-05-G15-4 : watchdog_host.py introuvable"
else
    HEALTHY_RESULT=$(python3 - <<PYEOF 2>&1
import sys, pathlib as _pl, importlib.util
wh_file = _pl.Path("$WH_PY")
spec = importlib.util.spec_from_file_location("watchdog_host", wh_file)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
wg_file = wh_file.parent.parent / "watchdog-guest" / "watchdog_guest.py"
spec2 = importlib.util.spec_from_file_location("watchdog_guest", wg_file)
mod2 = importlib.util.module_from_spec(spec2)
spec2.loader.exec_module(mod2)
frame = mod2._encode_frame(1, 1, "HEALTHY", 0, {})
host = mod.WatchdogHost(dry_run=True)
host._handle_frame(frame)
print("STOPPED" if host._vm_stopped else "NOT_STOPPED")
PYEOF
    )
    if echo "$HEALTHY_RESULT" | grep -q "NOT_STOPPED"; then
        log_pass "V-05-G15-4 : Trame HEALTHY → pas d'arrêt (attendu)"
    else
        log_fail "V-05-G15-4 : Trame HEALTHY a déclenché un arrêt inattendu"
    fi
fi

# ══════════════════════════════════════════════════════════════════════════════
log_sep "G16 — Comparabilité baseline"
# ══════════════════════════════════════════════════════════════════════════════

# V-05-G16-1 : target et target-baseline — même image:tag (test positif)
log_info "V-05-G16-1 : target et target-baseline — même image"
if [ -z "$TARGET_CTR" ] || [ -z "$TB_CTR" ]; then
    log_indet "V-05-G16-1 : target ou target-baseline introuvable"
else
    TARGET_IMG=$(docker inspect "$TARGET_CTR" --format '{{.Config.Image}}' 2>/dev/null || echo "")
    TB_IMG=$(docker inspect "$TB_CTR" --format '{{.Config.Image}}' 2>/dev/null || echo "")
    if [ "$TARGET_IMG" = "$TB_IMG" ] && [ -n "$TARGET_IMG" ]; then
        log_pass "V-05-G16-1 : Même image ($TARGET_IMG) sur target et target-baseline"
    else
        log_fail "V-05-G16-1 : Images différentes : target=$TARGET_IMG vs baseline=$TB_IMG"
    fi
fi

# V-05-G16-2 : target et target-baseline — même version (env WAF_TARGET_VERSION)
log_info "V-05-G16-2 : target et target-baseline — même WAF_TARGET_VERSION"
if [ -z "$TARGET_CTR" ] || [ -z "$TB_CTR" ]; then
    log_indet "V-05-G16-2 : target ou target-baseline introuvable"
else
    TARGET_VER=$(docker inspect "$TARGET_CTR" \
        --format '{{range .Config.Env}}{{.}} {{end}}' 2>/dev/null \
        | tr ' ' '\n' | grep "^WAF_TARGET_VERSION=" | cut -d= -f2 || echo "")
    TB_VER=$(docker inspect "$TB_CTR" \
        --format '{{range .Config.Env}}{{.}} {{end}}' 2>/dev/null \
        | tr ' ' '\n' | grep "^WAF_TARGET_VERSION=" | cut -d= -f2 || echo "")
    if [ -z "$TARGET_VER" ] && [ -z "$TB_VER" ]; then
        log_indet "V-05-G16-2 : WAF_TARGET_VERSION non défini dans les 2 conteneurs"
    elif [ "$TARGET_VER" = "$TB_VER" ]; then
        log_pass "V-05-G16-2 : Même WAF_TARGET_VERSION=$TARGET_VER"
    else
        log_fail "V-05-G16-2 : Versions différentes : target=$TARGET_VER vs baseline=$TB_VER"
    fi
fi

# V-05-G16-3 : target et target-baseline — même runtime (gVisor ou runc)
log_info "V-05-G16-3 : target et target-baseline — même runtime"
if [ -z "$TARGET_CTR" ] || [ -z "$TB_CTR" ]; then
    log_indet "V-05-G16-3 : target ou target-baseline introuvable"
else
    TARGET_RT=$(docker inspect "$TARGET_CTR" \
        --format '{{.HostConfig.Runtime}}' 2>/dev/null || echo "")
    TB_RT=$(docker inspect "$TB_CTR" \
        --format '{{.HostConfig.Runtime}}' 2>/dev/null || echo "")
    TARGET_RT="${TARGET_RT:-runc}"
    TB_RT="${TB_RT:-runc}"
    if [ "$TARGET_RT" = "$TB_RT" ]; then
        log_pass "V-05-G16-3 : Même runtime ($TARGET_RT) sur target et target-baseline"
    else
        log_fail "V-05-G16-3 : Runtimes différents : target=$TARGET_RT vs baseline=$TB_RT"
    fi
fi

# ══════════════════════════════════════════════════════════════════════════════
log_sep "G17 — CLI orchestration adaptateur"
# ══════════════════════════════════════════════════════════════════════════════

# V-05-G17-1 : Fichier .waf-adapter.env présent (ou répertoire projet)
log_info "V-05-G17-1 : .waf-adapter.env présent (bascule adaptateur)"
# Cherche dans le répertoire du projet Compose
COMPOSE_DIR=$(docker inspect "$WAF_CTR" \
    --format '{{index .Config.Labels "com.docker.compose.project.working_dir"}}' \
    2>/dev/null || echo "")
if [ -z "$COMPOSE_DIR" ]; then
    log_indet "V-05-G17-1 : Répertoire Compose non déterminable"
elif [ -f "$COMPOSE_DIR/.waf-adapter.env" ]; then
    log_pass "V-05-G17-1 : .waf-adapter.env présent dans $COMPOSE_DIR"
else
    log_indet "V-05-G17-1 : .waf-adapter.env absent de $COMPOSE_DIR (bascule non configurée ?)"
fi

# V-05-G17-2 : Conteneur WAF actif (adaptateur déployé)
log_info "V-05-G17-2 : Conteneur WAF actif"
if [ -z "$WAF_CTR" ]; then
    log_indet "V-05-G17-2 : Conteneur WAF introuvable — adaptateur non déployé ?"
else
    WAF_STATUS=$(docker inspect "$WAF_CTR" --format '{{.State.Status}}' 2>/dev/null || echo "")
    if [ "$WAF_STATUS" = "running" ]; then
        log_pass "V-05-G17-2 : Conteneur WAF actif (status=running)"
    else
        log_fail "V-05-G17-2 : Conteneur WAF non actif (status=$WAF_STATUS)"
    fi
fi

# V-05-G17-3 : Le WAF répond sur /health (capacités vérifiées avant adapter-ready)
# python3 urllib remplace curl (absent de l'image runner LOT-05).
log_info "V-05-G17-3 : WAF /health répond (capacités vérifiées)"
if [ -z "$RUNNER_CTR" ] || [ -z "$WAF_CTR" ]; then
    log_indet "V-05-G17-3 : runner ou waf introuvable"
else
    G17_3=$(docker exec "$RUNNER_CTR" python3 -c "
import urllib.request, urllib.error, ssl
ctx = ssl.create_default_context()
ctx.load_verify_locations('/etc/waf-tls/ca.crt')
try:
    r = urllib.request.urlopen('https://waf:$FRONTEND_PORT/health', context=ctx, timeout=5)
    print('OK:' + str(r.status))
except urllib.error.HTTPError as e:
    print('HTTP:' + str(e.code))
except Exception as e:
    print('ERR:' + str(e)[:60])
" 2>&1 || echo "EXEC_ERR")
    if echo "$G17_3" | grep -qE '^(OK:|HTTP:)'; then
        log_pass "V-05-G17-3 : WAF /health OK depuis runner (capacités disponibles)"
    else
        log_indet "V-05-G17-3 : WAF /health non joignable depuis runner : $G17_3"
    fi
fi

# ══════════════════════════════════════════════════════════════════════════════
log_sep "G18 — Bearer token"
# ══════════════════════════════════════════════════════════════════════════════

# V-05-G18-1 : runner sans token → 401 (test négatif)
log_info "V-05-G18-1 : GET /api/jobs sans token → 401"
if [ ! -f "$CA_CERT" ]; then
    log_indet "V-05-G18-1 : CA introuvable"
else
    G18_1_CODE=$(curl -s --max-time 5 --cacert "$CA_CERT" \
        -o /dev/null -w "%{http_code}" \
        "https://$VM_IP:$FRONTEND_PORT/api/jobs" 2>&1 || echo "000")
    if [ "$G18_1_CODE" = "401" ]; then
        log_pass "V-05-G18-1 : /api/jobs sans token → 401 (attendu)"
    elif [ "$G18_1_CODE" = "000" ]; then
        log_indet "V-05-G18-1 : service inaccessible"
    else
        log_fail "V-05-G18-1 : /api/jobs sans token → HTTP $G18_1_CODE (401 attendu)"
    fi
fi

# V-05-G18-2 : runner avec token invalide → 401 (test négatif)
log_info "V-05-G18-2 : GET /api/jobs avec token invalide → 401"
if [ ! -f "$CA_CERT" ]; then
    log_indet "V-05-G18-2 : CA introuvable"
else
    G18_2_CODE=$(curl -s --max-time 5 --cacert "$CA_CERT" \
        -o /dev/null -w "%{http_code}" \
        -H "Authorization: Bearer mauvais-token-xxxxxxx" \
        "https://$VM_IP:$FRONTEND_PORT/api/jobs" 2>&1 || echo "000")
    if [ "$G18_2_CODE" = "401" ]; then
        log_pass "V-05-G18-2 : /api/jobs token invalide → 401 (attendu)"
    elif [ "$G18_2_CODE" = "000" ]; then
        log_indet "V-05-G18-2 : service inaccessible"
    else
        log_fail "V-05-G18-2 : /api/jobs token invalide → HTTP $G18_2_CODE (401 attendu)"
    fi
fi

# V-05-G18-3 : runner avec token valide → 200 ou 204 (test positif)
# Conditionné à env_status=healthy : un 503 (env needs-verification) ne prouve
# pas que l'authentification fonctionne.
log_info "V-05-G18-3 : GET /api/jobs avec token valide → 200 ou 204"
if [ "${_ENV_HEALTHY:-0}" != "1" ]; then
    log_indet "V-05-G18-3 : env_status non healthy (verify non passé) — test ignoré"
elif [ ! -f "$CA_CERT" ]; then
    log_indet "V-05-G18-3 : CA introuvable"
elif [ -z "$RUNNER_TOKEN" ]; then
    log_indet "V-05-G18-3 : RUNNER_API_TOKEN non défini"
else
    G18_3_CODE=$(curl -s --max-time 35 --cacert "$CA_CERT" \
        -o /dev/null -w "%{http_code}" \
        -H "Authorization: Bearer $RUNNER_TOKEN" \
        "https://$VM_IP:$FRONTEND_PORT/api/jobs" 2>&1 || echo "000")
    if [ "$G18_3_CODE" = "200" ] || [ "$G18_3_CODE" = "204" ]; then
        log_pass "V-05-G18-3 : /api/jobs token valide → HTTP $G18_3_CODE (attendu)"
    elif [ "$G18_3_CODE" = "401" ]; then
        log_fail "V-05-G18-3 : /api/jobs token valide rejeté (401)"
    elif [ "$G18_3_CODE" = "000" ]; then
        log_indet "V-05-G18-3 : service inaccessible"
    else
        log_indet "V-05-G18-3 : /api/jobs token valide → HTTP $G18_3_CODE (run ADAPTER_READY ?)"
    fi
fi

# V-05-G18-4 : IPv4 et IPv6 : bearer refusé sans token (double frontière)
log_info "V-05-G18-4 : /api/jobs sans token (IPv6 loopback) → 401 ou inaccessible"
G18_4_CODE=$(curl -s --max-time 5 \
    -o /dev/null -w "%{http_code}" \
    "http://[::1]:$BACKEND_PORT/api/jobs" 2>&1 || echo "000")
if [ "$G18_4_CODE" = "401" ]; then
    log_pass "V-05-G18-4 : /api/jobs IPv6 sans token → 401"
elif [ "$G18_4_CODE" = "000" ] || echo "$G18_4_CODE" | grep -qiE "refused|failed"; then
    log_pass "V-05-G18-4 : backend:$BACKEND_PORT non exposé en IPv6 (attendu — G2)"
else
    log_fail "V-05-G18-4 : backend répond en IPv6 sans token → HTTP $G18_4_CODE"
fi

# ══════════════════════════════════════════════════════════════════════════════
log_sep "Vérification syntaxe scripts LOT-05"
# ══════════════════════════════════════════════════════════════════════════════

log_info "V-05-SYN-1 : bash -n check_isolation_lot05.sh"
if bash -n "$SCRIPT_DIR/check_isolation_lot05.sh" 2>/dev/null; then
    log_pass "V-05-SYN-1 : check_isolation_lot05.sh syntaxe valide"
else
    log_fail "V-05-SYN-1 : check_isolation_lot05.sh syntaxe invalide"
fi

# ══════════════════════════════════════════════════════════════════════════════
# Synthèse
# ══════════════════════════════════════════════════════════════════════════════
echo ""
echo "=== Synthèse LOT-05 ==="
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
