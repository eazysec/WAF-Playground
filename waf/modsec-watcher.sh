#!/bin/sh
# waf/modsec-watcher.sh — Watcher de configuration ModSecurity + CRS (LOT-08 / LOT-14).
#
# Surveille /var/waf-config/config-request.json (volume waf-config-rw, lecture seule).
# Applique les changements via des fichiers d'override CRS et nginx -s reload.
#
# Champs acceptés dans config-request.json (tous optionnels sauf op_id) :
#   op_id                     (string, requis)
#   paranoia_level            int 1-4  → z-99-tuning-paranoia.conf
#   rule_engine               "blocking"|"inspection"  → z-97-engine.conf
#   inbound_anomaly_threshold int 1-100 → z-96-threshold.conf
#   exclusions                list[string d'IDs CRS]  → z-98-tuning-exclusions.conf
#
# Chaque champ génère son propre fichier override uniquement s'il est présent.
# Si absent : fichier non modifié (idempotent, config précédente conservée).
#
# z-96 utilise l'ID SecAction 9900110 (hors plage CRS 900000-999999, non conflictuel).
# z-97 contient uniquement la directive SecRuleEngine (pas de SecAction).
#
# Confirmation : le backend vérifie via config_read() (saga étape 7).

set -e

VOLUME_DIR="${WAF_CONFIG_VOLUME:-/var/waf-config}"
REQUEST_FILE="${VOLUME_DIR}/config-request.json"
RULES_OVERRIDE_DIR="${WAF_RULES_OVERRIDE_DIR:-/etc/modsecurity.d/owasp-crs}"
PARANOIA_OVERRIDE="${RULES_OVERRIDE_DIR}/z-99-tuning-paranoia.conf"
EXCLUSIONS_OVERRIDE="${RULES_OVERRIDE_DIR}/z-98-tuning-exclusions.conf"
THRESHOLD_OVERRIDE="${RULES_OVERRIDE_DIR}/z-96-threshold.conf"
ENGINE_OVERRIDE="${RULES_OVERRIDE_DIR}/z-97-engine.conf"
POLL_INTERVAL="${WAF_WATCHER_POLL_INTERVAL:-2}"
ACK_DIR="${WAF_ACK_VOLUME:-/var/waf-ack}"

LAST_CHECKSUM=""

log() {
    echo "[modsec-watcher] $1" >&2
}

write_ack() {
    op_id="$1"
    success="$2"
    config_hash=$(sha256sum "$REQUEST_FILE" 2>/dev/null | awk '{print $1}')
    applied_at=$(date -u +"%Y-%m-%dT%H:%M:%SZ" 2>/dev/null)
    instance_id=$(hostname 2>/dev/null || echo "unknown")
    mkdir -p "$ACK_DIR" || return 0
    printf '{"op_id":"%s","config_hash":"%s","instance_id":"%s","applied_at":"%s","success":%s}\n' \
        "$op_id" "$config_hash" "$instance_id" "$applied_at" "$success" \
        > "${ACK_DIR}/config-ack.json.tmp" || return 0
    mv "${ACK_DIR}/config-ack.json.tmp" "${ACK_DIR}/config-ack.json" || true
    log "ACK écrit (op_id=${op_id}, success=${success})"
}

validate_paranoia_level() {
    pl="$1"
    case "$pl" in
        1|2|3|4) return 0 ;;
        *) return 1 ;;
    esac
}

validate_rule_id() {
    id="$1"
    case "$id" in
        ''|*[!0-9]*) return 1 ;;
    esac
    if [ "$id" -lt 1 ] || [ "$id" -gt 999999 ]; then
        return 1
    fi
    return 0
}

validate_rule_engine() {
    re="$1"
    case "$re" in
        blocking|inspection) return 0 ;;
        *) return 1 ;;
    esac
}

validate_threshold() {
    t="$1"
    case "$t" in
        ''|*[!0-9]*) return 1 ;;
    esac
    if [ "$t" -lt 1 ] || [ "$t" -gt 100 ]; then
        return 1
    fi
    return 0
}

apply_config() {
    op_id=$(perl -ne 'print $1 if /"op_id"\s*:\s*"([^"]+)"/' "$REQUEST_FILE" 2>/dev/null)

    if [ -z "$op_id" ]; then
        log "REFUSE: op_id absent"
        return 1
    fi

    pl=$(perl -ne 'print $1 if /"paranoia_level"\s*:\s*(\d+)/' "$REQUEST_FILE" 2>/dev/null)
    rule_engine=$(perl -ne 'print $1 if /"rule_engine"\s*:\s*"([^"]+)"/' "$REQUEST_FILE" 2>/dev/null)
    threshold=$(perl -ne 'print $1 if /"inbound_anomaly_threshold"\s*:\s*(\d+)/' "$REQUEST_FILE" 2>/dev/null)
    exclusion_ids=$(perl -ne 'if (/"exclusions"\s*:\s*\[([^\]]*)\]/) { my $e=$1; $e=~s/"//g; $e=~s/,/ /g; print "$e" }' "$REQUEST_FILE" 2>/dev/null)

    # Au moins un paramètre connu doit être présent
    if [ -z "$pl" ] && [ -z "$rule_engine" ] && [ -z "$threshold" ] && [ -z "$exclusion_ids" ]; then
        log "REFUSE: op_id=${op_id} — aucun paramètre de configuration reconnu"
        return 1
    fi

    mkdir -p "$RULES_OVERRIDE_DIR"

    log "APPLY: op_id=${op_id}"

    # ── paranoia_level → z-99 ─────────────────────────────────────────────────
    if [ -n "$pl" ]; then
        if ! validate_paranoia_level "$pl"; then
            log "REFUSE: paranoia_level=${pl} hors plage 1-4"
            return 1
        fi
        printf 'SecAction "id:900001,phase:1,nolog,pass,t:none,setvar:TX.paranoia_level=%s,setvar:TX.blocking_paranoia_level=%s,setvar:TX.detection_paranoia_level=%s"\n' \
            "$pl" "$pl" "$pl" > "${PARANOIA_OVERRIDE}.tmp"
        mv "${PARANOIA_OVERRIDE}.tmp" "$PARANOIA_OVERRIDE"
        log "paranoia_level=${pl} → ${PARANOIA_OVERRIDE}"
    fi

    # ── rule_engine → z-97 ───────────────────────────────────────────────────
    if [ -n "$rule_engine" ]; then
        if ! validate_rule_engine "$rule_engine"; then
            log "REFUSE: rule_engine=${rule_engine} invalide (attendu: blocking|inspection)"
            return 1
        fi
        case "$rule_engine" in
            blocking)    directive="On" ;;
            inspection)  directive="DetectionOnly" ;;
        esac
        printf 'SecRuleEngine %s\n' "$directive" > "${ENGINE_OVERRIDE}.tmp"
        mv "${ENGINE_OVERRIDE}.tmp" "$ENGINE_OVERRIDE"
        log "rule_engine=${rule_engine} → SecRuleEngine ${directive} → ${ENGINE_OVERRIDE}"
    fi

    # ── inbound_anomaly_threshold → z-96 ─────────────────────────────────────
    # ID 9900110 : hors plage CRS (900000-999999), sans conflit avec SecAction 900110
    # de crs-setup.conf. Chargé après 900110 (z-96 vient en fin d'alphabet) → last-write-wins.
    if [ -n "$threshold" ]; then
        if ! validate_threshold "$threshold"; then
            log "REFUSE: inbound_anomaly_threshold=${threshold} hors plage 1-100"
            return 1
        fi
        printf 'SecAction "id:9900110,phase:1,nolog,pass,t:none,setvar:tx.inbound_anomaly_score_threshold=%s"\n' \
            "$threshold" > "${THRESHOLD_OVERRIDE}.tmp"
        mv "${THRESHOLD_OVERRIDE}.tmp" "$THRESHOLD_OVERRIDE"
        log "inbound_anomaly_threshold=${threshold} → ${THRESHOLD_OVERRIDE}"
    fi

    # ── exclusions → z-98 ────────────────────────────────────────────────────
    if [ -n "$exclusion_ids" ] || grep -q '"exclusions"' "$REQUEST_FILE" 2>/dev/null; then
        > "${EXCLUSIONS_OVERRIDE}.tmp"
        for rule_id in $exclusion_ids; do
            if validate_rule_id "$rule_id"; then
                printf 'SecRuleRemoveById %s\n' "$rule_id" >> "${EXCLUSIONS_OVERRIDE}.tmp"
            else
                log "IGNORE: exclusion rule_id=${rule_id} invalide"
            fi
        done
        mv "${EXCLUSIONS_OVERRIDE}.tmp" "$EXCLUSIONS_OVERRIDE"
    fi

    if nginx -s reload 2>/dev/null; then
        log "OK: nginx rechargé (op_id=${op_id})"
        write_ack "$op_id" "true"
        return 0
    else
        log "ERREUR: nginx -s reload échoué (op_id=${op_id})"
        write_ack "$op_id" "false"
        return 1
    fi
}

log "Démarrage. Répertoire config: ${VOLUME_DIR}, rules override: ${RULES_OVERRIDE_DIR}"
if [ -f "$REQUEST_FILE" ]; then
    log "Config trouvée au démarrage — réconciliation"
    apply_config || log "Réconciliation échouée au démarrage"
    LAST_CHECKSUM=$(sha256sum "$REQUEST_FILE" 2>/dev/null | awk '{print $1}')
fi

while true; do
    sleep "$POLL_INTERVAL"

    if [ ! -f "$REQUEST_FILE" ]; then
        continue
    fi

    current_checksum=$(sha256sum "$REQUEST_FILE" 2>/dev/null | awk '{print $1}')

    if [ "$current_checksum" != "$LAST_CHECKSUM" ]; then
        log "Changement détecté"
        if apply_config; then
            LAST_CHECKSUM="$current_checksum"
        else
            log "Application échouée — TUNING_UNCERTAIN requis côté backend"
        fi
    fi
done
