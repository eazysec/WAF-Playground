#!/bin/sh
# start-backend.sh — Démarrage uvicorn backend avec support TLS optionnel (D-37 LOT-05)
#
# Si BACKEND_TLS_CERT et BACKEND_TLS_KEY sont définis, démarre en HTTPS:8000.
# Sinon, démarre en HTTP:8000 (compatible LOT-04 sans overlay LOT-05).
#
# Les migrations Alembic sont appliquées automatiquement au démarrage.
# L'apprenant n'a pas à les appliquer manuellement.
set -e

# GV-10 : permissions 600 sur les fichiers SQLite.
# umask 0077 → tout nouveau fichier créé par alembic ou SQLAlchemy a au plus 600.
umask 0077

python -m alembic -c /app/alembic.ini upgrade head

# Chmod explicite sur les fichiers .db déjà présents dans le volume (créés avant ce fix).
find /app /data -name '*.db' -exec chmod 600 {} \; 2>/dev/null || true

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
