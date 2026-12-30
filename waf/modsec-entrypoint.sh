#!/bin/sh
# waf/modsec-entrypoint.sh — Script d'initialisation TLS pour l'image ModSecurity (T-04-D).
#
# Placé dans /docker-entrypoint.d/ de l'image owasp/modsecurity-crs.
# Exécuté automatiquement avant le démarrage de nginx.
#
# Rôle : vérifier la présence des certs TLS (T-04-B).
# Si absents (CA non initialisée) : génère un cert auto-signé temporaire.
# En production, les certs CA sont montés via le volume waf-tls-lot04.

set -e

CERT_DIR="/etc/waf-tls/waf"
CERT="${CERT_DIR}/server.crt"
KEY="${CERT_DIR}/server.key"

if [ ! -f "${CERT}" ] || [ ! -f "${KEY}" ]; then
    echo "[waf/modsec] Certificats CA absents (T-04-B non exécuté). Génération d'un cert auto-signé temporaire." >&2
    mkdir -p "${CERT_DIR}"
    openssl req -x509 -nodes -newkey rsa:2048 \
        -keyout "${KEY}" \
        -out "${CERT}" \
        -days 1 \
        -subj "/CN=waf-modsec-skeleton" \
        -addext "subjectAltName=DNS:waf,DNS:localhost" \
        2>/dev/null
    echo "[waf/modsec] Cert auto-signé généré (1 jour). Remplacer par T-04-B pour les tests TLS." >&2
fi

# Variables requises par nginx-modsec.conf (envsubst effectué par l'image de base).
export PARANOIA="${PARANOIA:-1}"
export WAF_TARGET_HOST="${WAF_TARGET_HOST:-target}"
export WAF_TARGET_PORT="${WAF_TARGET_PORT:-8001}"
export WAF_TLS_CA="${WAF_TLS_CA:-/etc/waf-tls/ca/ca.crt}"

# F66: Watcher avec redémarrage borné (max 5 tentatives, backoff exponentiel)
_start_watcher_with_retry() {
    _watcher_ack_dir="${WAF_ACK_VOLUME:-/var/waf-ack}"
    _max=5
    _attempt=0
    _delay=1
    while true; do
        /watcher.sh || true
        _attempt=$((_attempt + 1))
        if [ "$_attempt" -ge "$_max" ]; then
            echo "[waf/modsec] watcher.sh échoué $_max fois, écriture sentinelle watcher.failed" >&2
            mkdir -p "$_watcher_ack_dir" || true
            printf 'watcher failed after %d attempts\n' "$_attempt" \
                > "${_watcher_ack_dir}/watcher.failed" || true
            return 1
        fi
        echo "[waf/modsec] watcher.sh terminé (tentative $_attempt/$_max), redémarrage dans ${_delay}s" >&2
        sleep "$_delay"
        _delay=$((_delay * 2))
    done
}
_start_watcher_with_retry &
