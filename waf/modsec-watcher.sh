#!/bin/sh
# waf/modsec-watcher.sh — Watcher de configuration ModSecurity + CRS (LOT-08, Alternative C).
#
# Surveille /var/waf-config/config-request.json (volume waf-config-rw, lecture seule).
# Applique les changements via un fichier d'override CRS et nginx -s reload.
#
# Structure image owasp/modsecurity-crs :
#   Les règles d'override s'écrivent dans le répertoire CRS configuré via
#   WAF_RULES_OVERRIDE_DIR (défaut : /etc/modsecurity.d/owasp-crs, à qualifier G41 sur VM).
#
# Confirmation : le backend vérifie via test comportemental (saga étape 8).

set -e

VOLUME_DIR="${WAF_CONFIG_VOLUME:-/var/waf-config}"
REQUEST_FILE="${VOLUME_DIR}/config-request.json"
# Répertoire des règles d'override CRS (chemin image owasp/modsecurity-crs à qualifier G41)
RULES_OVERRIDE_DIR="${WAF_RULES_OVERRIDE_DIR:-/etc/modsecurity.d/owasp-crs}"
PARANOIA_OVERRIDE="${RULES_OVERRIDE_DIR}/z-99-tuning-paranoia.conf"
EXCLUSIONS_OVERRIDE="${RULES_OVERRIDE_DIR}/z-98-tuning-exclusions.conf"
POLL_INTERVAL="${WAF_WATCHER_POLL_INTERVAL:-2}"

LAST_CHECKSUM=""

log() {
    echo "[modsec-watcher] $1" >&2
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

apply_config() {
    op_id=$(jq -r '.op_id // empty' "$REQUEST_FILE" 2>/dev/null)
    pl=$(jq -r '.paranoia_level // empty' "$REQUEST_FILE" 2>/dev/null)

    if [ -z "$op_id" ] || [ -z "$pl" ]; then
        log "REFUSE: op_id ou paranoia_level absent"
        return 1
    fi

    if ! validate_paranoia_level "$pl"; then
        log "REFUSE: paranoia_level=${pl} hors plage 1-4"
        return 1
    fi

    exclusion_ids=$(jq -r '.exclusions[]? // empty' "$REQUEST_FILE" 2>/dev/null)

    log "APPLY: op_id=${op_id} paranoia_level=${pl}"

    mkdir -p "$RULES_OVERRIDE_DIR"

    # Override paranoia_level (après crs-setup.conf, id dans la plage réservée CRS 900000-900099)
    # CRS 4.x utilise TX.blocking_paranoia_level (blocage) + TX.detection_paranoia_level (détection).
    # TX.paranoia_level est conservé pour compatibilité affichage /health.
    printf 'SecAction "id:900001,phase:1,nolog,pass,t:none,setvar:TX.paranoia_level=%s,setvar:TX.blocking_paranoia_level=%s,setvar:TX.detection_paranoia_level=%s"\n' \
        "$pl" "$pl" "$pl" > "${PARANOIA_OVERRIDE}.tmp"
    mv "${PARANOIA_OVERRIDE}.tmp" "$PARANOIA_OVERRIDE"

    # Exclusions
    > "${EXCLUSIONS_OVERRIDE}.tmp"
    for rule_id in $exclusion_ids; do
        if validate_rule_id "$rule_id"; then
            printf 'SecRuleRemoveById %s\n' "$rule_id" >> "${EXCLUSIONS_OVERRIDE}.tmp"
        else
            log "IGNORE: exclusion rule_id=${rule_id} invalide"
        fi
    done
    mv "${EXCLUSIONS_OVERRIDE}.tmp" "$EXCLUSIONS_OVERRIDE"

    if nginx -s reload 2>/dev/null; then
        log "OK: nginx rechargé (op_id=${op_id} paranoia_level=${pl})"
        return 0
    else
        log "ERREUR: nginx -s reload échoué (op_id=${op_id})"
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
