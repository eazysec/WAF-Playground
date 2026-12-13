#!/bin/sh
# waf/entrypoint.sh — Entrée WAF squelette LOT-04 T-04-A
#
# Génère un cert TLS auto-signé si les certs signés CA (T-04-B) sont absents.
# En T-04-B, ce bloc est court-circuité par la présence de /etc/waf-tls/waf/tls.crt.

set -e

CERT_DIR="/etc/waf-tls/waf"
CERT="${CERT_DIR}/server.crt"
KEY="${CERT_DIR}/server.key"

if [ ! -f "${CERT}" ] || [ ! -f "${KEY}" ]; then
    echo "[waf] Certificats CA absents (T-04-B non exécuté). Génération d'un cert auto-signé." >&2
    mkdir -p "${CERT_DIR}"
    openssl req -x509 -nodes -newkey rsa:2048 \
        -keyout "${KEY}" \
        -out "${CERT}" \
        -days 1 \
        -subj "/CN=waf-skeleton" \
        -addext "subjectAltName=DNS:waf,DNS:localhost" \
        2>/dev/null
    echo "[waf] Cert auto-signé généré (1 jour, non CA). Remplacer par T-04-B." >&2
fi

exec nginx -g "daemon off;"
