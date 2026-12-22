#!/bin/sh
# waf/coraza-watcher.sh — Watcher de configuration Coraza (LOT-08, Alternative C).
#
# Surveille /var/waf-config/config-request.json (volume waf-config-rw, lecture seule).
# Applique les changements via modification de /etc/coraza/rules/99-paranoia.conf
# et /etc/coraza/rules/98-exclusions.conf, puis nginx -s reload.
#
# Validation stricte : seuls paranoia_level (1-4) et exclusions (IDs numériques) acceptés.
# Aucune commande construite à partir de l'entrée. Idempotent.
#
# Confirmation : le backend vérifie via test comportemental (saga étape 8).
#
# Prérequis : jq (apk add --no-cache jq), nginx en cours d'exécution.

set -e

VOLUME_DIR="${WAF_CONFIG_VOLUME:-/var/waf-config}"
REQUEST_FILE="${VOLUME_DIR}/config-request.json"
PARANOIA_CONF="/etc/coraza/rules/99-paranoia.conf"
EXCLUSIONS_CONF="/etc/coraza/rules/98-exclusions.conf"
POLL_INTERVAL="${WAF_WATCHER_POLL_INTERVAL:-2}"

LAST_CHECKSUM=""

log() {
    echo "[coraza-watcher] $1" >&2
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
    # ID CRS : entier positif 6 chiffres max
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
        log "REFUSE: op_id ou paranoia_level absent (op_id=${op_id:-?})"
        return 1
    fi

    if ! validate_paranoia_level "$pl"; then
        log "REFUSE: paranoia_level=${pl} hors plage 1-4 (op_id=${op_id})"
        return 1
    fi

    # Lire les exclusions (liste d'IDs numériques)
    exclusion_ids=$(jq -r '.exclusions[]? // empty' "$REQUEST_FILE" 2>/dev/null)

    log "APPLY: op_id=${op_id} paranoia_level=${pl}"

    # Écrire le fichier paranoia (même mécanisme que coraza-entrypoint.sh)
    printf 'SecAction "id:900099,phase:1,nolog,pass,t:none,setvar:tx.paranoia_level=%s,setvar:tx.blocking_paranoia_level=%s,setvar:tx.detection_paranoia_level=%s"\n' \
        "$pl" "$pl" "$pl" > "${PARANOIA_CONF}.tmp"
    mv "${PARANOIA_CONF}.tmp" "$PARANOIA_CONF"

    # Écrire le fichier d'exclusions (si présentes)
    > "${EXCLUSIONS_CONF}.tmp"
    ex_id=900100
    for rule_id in $exclusion_ids; do
        if validate_rule_id "$rule_id"; then
            printf 'SecRuleRemoveById %s\n' "$rule_id" >> "${EXCLUSIONS_CONF}.tmp"
        else
            log "IGNORE: exclusion rule_id=${rule_id} invalide"
        fi
        ex_id=$((ex_id + 1))
    done
    mv "${EXCLUSIONS_CONF}.tmp" "$EXCLUSIONS_CONF"

    # Recharger nginx. Le PID est dans /run/nginx/nginx.pid (défini dans /tmp/nginx.conf).
    # Passer -c /tmp/nginx.conf pour que nginx -s reload trouve le bon PID file.
    if nginx -s reload -c /tmp/nginx.conf 2>/dev/null; then
        log "OK: nginx rechargé (op_id=${op_id} paranoia_level=${pl})"
        return 0
    else
        log "ERREUR: nginx -s reload échoué (op_id=${op_id})"
        return 1
    fi
}

# Initialisation au démarrage : appliquer la dernière config connue si présente
log "Démarrage. Répertoire config: ${VOLUME_DIR}"
if [ -f "$REQUEST_FILE" ]; then
    log "Config trouvée au démarrage — application (réconciliation)"
    apply_config || log "Réconciliation échouée au démarrage"
    LAST_CHECKSUM=$(sha256sum "$REQUEST_FILE" 2>/dev/null | awk '{print $1}')
fi

# Boucle principale de surveillance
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
