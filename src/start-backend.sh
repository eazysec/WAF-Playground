#!/bin/sh
# start-backend.sh — Démarrage uvicorn backend avec support TLS optionnel (D-37 LOT-05)
#
# Si BACKEND_TLS_CERT et BACKEND_TLS_KEY sont définis, démarre en HTTPS:8000.
# Sinon, démarre en HTTP:8000 (compatible LOT-04 sans overlay LOT-05).
#
# Les migrations Alembic sont appliquées automatiquement au démarrage.
# L'apprenant n'a pas à les appliquer manuellement.
set -e

python -m alembic -c /app/alembic.ini upgrade head

if [ -n "${BACKEND_TLS_CERT:-}" ] && [ -n "${BACKEND_TLS_KEY:-}" ]; then
    exec python -m uvicorn backend.main:app \
        --host 0.0.0.0 \
        --port 8000 \
        --ssl-certfile "${BACKEND_TLS_CERT}" \
        --ssl-keyfile "${BACKEND_TLS_KEY}" \
        --log-level info
else
    exec python -m uvicorn backend.main:app \
        --host 0.0.0.0 \
        --port 8000 \
        --log-level info
fi
