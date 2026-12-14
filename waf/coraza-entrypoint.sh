#!/bin/sh
# waf/coraza-entrypoint.sh — Entrée WAF Coraza (T-04-E).
#
# Vérifie la présence des certs TLS (T-04-B).
# Si absents (CA non initialisée) : génère un cert auto-signé temporaire.

set -e

CERT_DIR="/etc/waf-tls/waf"
CERT="${CERT_DIR}/server.crt"
KEY="${CERT_DIR}/server.key"

if [ ! -f "${CERT}" ] || [ ! -f "${KEY}" ]; then
    echo "[waf/coraza] Certificats CA absents (T-04-B non exécuté). Génération d'un cert auto-signé temporaire." >&2
    mkdir -p "${CERT_DIR}"
    openssl req -x509 -nodes -newkey rsa:2048 \
        -keyout "${KEY}" \
        -out "${CERT}" \
        -days 1 \
        -subj "/CN=waf-coraza-skeleton" \
        -addext "subjectAltName=DNS:waf,DNS:localhost" \
        2>/dev/null
    echo "[waf/coraza] Cert auto-signé généré (1 jour). Remplacer par T-04-B pour les tests TLS." >&2
fi

# Substituer PARANOIA dans la config nginx (niveau de paranoïa CRS, défaut 1).
export PARANOIA="${PARANOIA:-1}"
envsubst '${PARANOIA}' < /etc/nginx/nginx.conf.template > /etc/nginx/nginx.conf

# Écrire la règle Coraza qui impose tx.paranoia_level au moteur.
# Ce fichier est chargé via "Include /etc/coraza/rules/*.conf" (alphabétiquement après
# crs-setup.conf.example qui fixe paranoia_level=1 par défaut).
# L'id 900099 est dans la plage réservée CRS aux overrides de setup (900000-900099).
printf 'SecAction "id:900099,phase:1,nolog,pass,t:none,setvar:tx.paranoia_level=%s,setvar:tx.detection_paranoia_level=%s"\n' \
    "${PARANOIA}" "${PARANOIA}" > /etc/coraza/rules/99-paranoia.conf

exec nginx -g "daemon off;"
