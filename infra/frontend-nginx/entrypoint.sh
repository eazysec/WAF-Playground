#!/bin/sh
# infra/frontend-nginx/entrypoint.sh — Entrée frontend-nginx LOT-04 T-04-A
#
# Génère un cert TLS auto-signé si les certs signés CA (T-04-B) sont absents.
# En T-04-B, le volume waf-tls-lot04 contiendra les certs signés CA : ce bloc est sauté.

set -e

# VM_IP transmis par docker-compose (environment: VM_IP) ; validation faite côté host.
: "${VM_IP:?VM_IP non défini — vérifier environment docker-compose}"

# ── Certificats TLS ───────────────────────────────────────────────────────────
# Volume waf-tls-lot04 monté en lecture seule sur /etc/waf-tls.
# Si les certs signés CA (T-04-B) sont présents → on les utilise.
# Sinon → cert auto-signé généré dans /run/tls/frontend/ (tmpfs inscriptible,
# indépendant du volume RO).
CERT_VOL="/etc/waf-tls/frontend/tls.crt"
KEY_VOL="/etc/waf-tls/frontend/tls.key"
FALLBACK_DIR="/run/tls/frontend"

if [ -f "${CERT_VOL}" ] && [ -f "${KEY_VOL}" ]; then
    NGINX_TLS_CERT="${CERT_VOL}"
    NGINX_TLS_KEY="${KEY_VOL}"
else
    echo "[frontend-nginx] Certificats CA absents (T-04-B non exécuté). Génération d'un cert auto-signé." >&2
    mkdir -p "${FALLBACK_DIR}"
    openssl req -x509 -nodes -newkey rsa:2048 \
        -keyout "${FALLBACK_DIR}/tls.key" \
        -out "${FALLBACK_DIR}/tls.crt" \
        -days 1 \
        -subj "/CN=frontend-nginx-skeleton" \
        -addext "subjectAltName=DNS:frontend-nginx,DNS:localhost,IP:${VM_IP}" \
        2>/dev/null
    echo "[frontend-nginx] Cert auto-signé généré dans ${FALLBACK_DIR} (1 jour). Remplacer par T-04-B." >&2
    NGINX_TLS_CERT="${FALLBACK_DIR}/tls.crt"
    NGINX_TLS_KEY="${FALLBACK_DIR}/tls.key"
fi

# ── Substitution des variables de configuration (PKG-06) ─────────────────────
# nginx.conf.template contient ${NGINX_BACKEND_HOST}, ${NGINX_BACKEND_PORT},
# ${NGINX_TLS_CERT} et ${NGINX_TLS_KEY}.
# envsubst produit /etc/nginx/nginx.conf avec les valeurs réelles.
# La liste explicite évite de substituer les variables internes Nginx ($host, etc.).
NGINX_BACKEND_HOST=${NGINX_BACKEND_HOST:-backend}
NGINX_BACKEND_PORT=${NGINX_BACKEND_PORT:-8000}
NGINX_BACKEND_SCHEME=${NGINX_BACKEND_SCHEME:-http}
export NGINX_BACKEND_HOST NGINX_BACKEND_PORT NGINX_TLS_CERT NGINX_TLS_KEY NGINX_BACKEND_SCHEME
envsubst '${NGINX_BACKEND_HOST} ${NGINX_BACKEND_PORT} ${NGINX_TLS_CERT} ${NGINX_TLS_KEY} ${NGINX_BACKEND_SCHEME}' \
    < /etc/nginx/nginx.conf.template > /etc/nginx/nginx.conf
nginx -t

exec nginx -g "daemon off;"
