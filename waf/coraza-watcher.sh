#!/bin/sh
# waf/coraza-watcher.sh — Watcher de configuration Coraza (LOT-08 / LOT-14).
#
# Surveille /var/waf-config/config-request.json (volume waf-config-rw, lecture seule).
# Applique les changements via modification des fichiers de règles Coraza et nginx -s reload.
#
# Champs acceptés dans config-request.json (tous optionnels sauf op_id) :
#   op_id                     (string, requis)
#   paranoia_level            int 1-4  → /etc/coraza/rules/99-paranoia.conf
#   rule_engine               "blocking"|"inspection"  → /etc/coraza/rules/97-engine.conf
#   inbound_anomaly_threshold int 1-100 → /etc/coraza/rules/96-threshold.conf
#   exclusions                list[string d'IDs CRS]  → /etc/coraza/rules/98-exclusions.conf
#
# Chaque champ génère son propre fichier override uniquement s'il est présent.
# Si absent : fichier non modifié (idempotent, config précédente conservée).
#
# 96-threshold.conf utilise l'ID SecAction 9900110 (hors plage CRS, non conflictuel).
# 97-engine.conf contient uniquement la directive SecRuleEngine.
#
# Validation stricte : seules les valeurs connues acceptées, aucune commande construite
# depuis l'entrée utilisateur.
#
# Prérequis : perl, nginx en cours d'exécution.

set -e

VOLUME_DIR="${WAF_CONFIG_VOLUME:-/var/waf-config}"
REQUEST_FILE="${VOLUME_DIR}/config-request.json"
PARANOIA_CONF="/etc/coraza/rules/99-paranoia.conf"
EXCLUSIONS_CONF="/etc/coraza/rules/98-exclusions.conf"
ENGINE_CONF="/etc/coraza/rules/97-engine.conf"
THRESHOLD_CONF="/etc/coraza/rules/96-threshold.conf"
CUSTOM_CONF="/etc/coraza/rules/93-custom.conf"
AUDIT_CONF="/etc/coraza/rules/95-audit.conf"
POLL_INTERVAL="${WAF_WATCHER_POLL_INTERVAL:-2}"
ACK_DIR="${WAF_ACK_VOLUME:-/var/waf-ack}"

LAST_CHECKSUM=""

log() {
    echo "[coraza-watcher] $1" >&2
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

validate_audit_engine() {
    ae="$1"
    case "$ae" in
        Off|RelevantOnly|On) return 0 ;;
        *) return 1 ;;
    esac
}

validate_custom_fragment() {
    fragment="$1"
    if printf '%s' "$fragment" | grep -qE 'SecAuditLog|exec:|@inspectFile|x-waf-|x-request-id'; then
        return 1
    fi
    if printf '%s' "$fragment" | grep -qE '(^|[[:space:]])Include[[:space:]]|(^|[[:space:]])IncludeOptional[[:space:]]'; then
        return 1
    fi
    if printf '%s' "$fragment" | grep -qE 'id:[[:space:]]*(9[0-9]{5}|[1-9][0-9]{6,})'; then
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
    has_custom_fragment=$(grep -c '"custom_fragment"' "$REQUEST_FILE" 2>/dev/null || echo 0)
    custom_fragment=""
    if [ "$has_custom_fragment" -gt 0 ]; then
        custom_fragment=$(perl -0777 -ne 'if (/"custom_fragment"\s*:\s*"((?:[^"\\]|\\.)*)"/) { my $v=$1; $v=~s/\\n/\n/g; $v=~s/\\t/\t/g; $v=~s/\\"/"/g; $v=~s/\\\\/\\/g; print $v }' "$REQUEST_FILE" 2>/dev/null)
    fi
    has_audit_engine=$(grep -c '"audit_engine"' "$REQUEST_FILE" 2>/dev/null || echo 0)
    audit_engine=""
    if [ "$has_audit_engine" -gt 0 ]; then
        audit_engine=$(perl -ne 'print $1 if /"audit_engine"\s*:\s*"([^"]+)"/' "$REQUEST_FILE" 2>/dev/null)
    fi

    # Au moins un paramètre connu doit être présent
    if [ -z "$pl" ] && [ -z "$rule_engine" ] && [ -z "$threshold" ] && [ -z "$exclusion_ids" ] \
            && [ "$has_custom_fragment" -eq 0 ] && [ "$has_audit_engine" -eq 0 ]; then
        log "REFUSE: op_id=${op_id} — aucun paramètre de configuration reconnu"
        return 1
    fi

    log "APPLY: op_id=${op_id}"

    # ── paranoia_level → 99-paranoia.conf ────────────────────────────────────
    if [ -n "$pl" ]; then
        if ! validate_paranoia_level "$pl"; then
            log "REFUSE: paranoia_level=${pl} hors plage 1-4"
            return 1
        fi
        printf 'SecAction "id:900099,phase:1,nolog,pass,t:none,setvar:tx.paranoia_level=%s,setvar:tx.blocking_paranoia_level=%s,setvar:tx.detection_paranoia_level=%s"\n' \
            "$pl" "$pl" "$pl" > "${PARANOIA_CONF}.tmp"
        mv "${PARANOIA_CONF}.tmp" "$PARANOIA_CONF"
        log "paranoia_level=${pl} → ${PARANOIA_CONF}"
    fi

    # ── rule_engine → 97-engine.conf ─────────────────────────────────────────
    if [ -n "$rule_engine" ]; then
        if ! validate_rule_engine "$rule_engine"; then
            log "REFUSE: rule_engine=${rule_engine} invalide (attendu: blocking|inspection)"
            return 1
        fi
        case "$rule_engine" in
            blocking)    directive="On" ;;
            inspection)  directive="DetectionOnly" ;;
        esac
        printf 'SecRuleEngine %s\n' "$directive" > "${ENGINE_CONF}.tmp"
        mv "${ENGINE_CONF}.tmp" "$ENGINE_CONF"
        log "rule_engine=${rule_engine} → SecRuleEngine ${directive} → ${ENGINE_CONF}"
    fi

    # ── inbound_anomaly_threshold → 96-threshold.conf ────────────────────────
    if [ -n "$threshold" ]; then
        if ! validate_threshold "$threshold"; then
            log "REFUSE: inbound_anomaly_threshold=${threshold} hors plage 1-100"
            return 1
        fi
        printf 'SecAction "id:9900110,phase:1,nolog,pass,t:none,setvar:tx.inbound_anomaly_score_threshold=%s"\n' \
            "$threshold" > "${THRESHOLD_CONF}.tmp"
        mv "${THRESHOLD_CONF}.tmp" "$THRESHOLD_CONF"
        log "inbound_anomaly_threshold=${threshold} → ${THRESHOLD_CONF}"
    fi

    # ── exclusions → 98-exclusions.conf ──────────────────────────────────────
    if [ -n "$exclusion_ids" ] || grep -q '"exclusions"' "$REQUEST_FILE" 2>/dev/null; then
        > "${EXCLUSIONS_CONF}.tmp"
        for rule_id in $exclusion_ids; do
            if validate_rule_id "$rule_id"; then
                printf 'SecRuleRemoveById %s\n' "$rule_id" >> "${EXCLUSIONS_CONF}.tmp"
            else
                log "IGNORE: exclusion rule_id=${rule_id} invalide"
            fi
        done
        mv "${EXCLUSIONS_CONF}.tmp" "$EXCLUSIONS_CONF"
    fi

    # ── custom_fragment → 93-custom.conf (F85 Phase B) ───────────────────────
    if [ "$has_custom_fragment" -gt 0 ]; then
        if [ -n "$custom_fragment" ]; then
            if ! validate_custom_fragment "$custom_fragment"; then
                log "REFUSE: custom_fragment contient un pattern interdit (op_id=${op_id})"
                write_ack "$op_id" "false"
                return 1
            fi
            printf '%s\n' "$custom_fragment" > "${CUSTOM_CONF}.tmp"
            mv "${CUSTOM_CONF}.tmp" "$CUSTOM_CONF"
            log "custom_fragment appliqué → ${CUSTOM_CONF}"
        else
            rm -f "$CUSTOM_CONF"
            log "custom_fragment vide → ${CUSTOM_CONF} supprimé"
        fi
    fi

    # ── audit_engine → 95-audit.conf (F85 Phase C) ───────────────────────────
    if [ "$has_audit_engine" -gt 0 ]; then
        if [ -n "$audit_engine" ]; then
            if ! validate_audit_engine "$audit_engine"; then
                log "REFUSE: audit_engine=${audit_engine} invalide (attendu: Off|RelevantOnly|On)"
                write_ack "$op_id" "false"
                return 1
            fi
            printf 'SecAuditEngine %s\n' "$audit_engine" > "${AUDIT_CONF}.tmp"
            mv "${AUDIT_CONF}.tmp" "$AUDIT_CONF"
            log "audit_engine=${audit_engine} → ${AUDIT_CONF}"
        else
            # Champ présent mais vide = clear z-95 (rollback vers état sans audit_engine)
            rm -f "$AUDIT_CONF"
            log "audit_engine vide → ${AUDIT_CONF} supprimé"
        fi
    fi

    # Recharger nginx
    if nginx -s reload -c /tmp/nginx.conf 2>/dev/null; then
        log "OK: nginx rechargé (op_id=${op_id})"
        write_ack "$op_id" "true"
        return 0
    else
        log "ERREUR: nginx -s reload échoué (op_id=${op_id})"
        write_ack "$op_id" "false"
        return 1
    fi
}

log "Démarrage. Répertoire config: ${VOLUME_DIR}"

# Écriture de l'identité moteur pour vérification backend indépendante (F-RLB isActive).
# Fichier lu en lecture seule par le backend depuis le volume waf-ack-rw.
mkdir -p "$ACK_DIR" || true
printf '{"adapter_type":"coraza-nginx-crs","started_at":"%s"}\n' \
    "$(date -u +"%Y-%m-%dT%H:%M:%SZ")" \
    > "${ACK_DIR}/engine-state.json.tmp" 2>/dev/null && \
    mv "${ACK_DIR}/engine-state.json.tmp" "${ACK_DIR}/engine-state.json" 2>/dev/null || true
log "Identité moteur écrite: coraza-nginx-crs"

if [ -f "$REQUEST_FILE" ]; then
    log "Config trouvée au démarrage — application (réconciliation)"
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
