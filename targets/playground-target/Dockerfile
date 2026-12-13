# Dockerfile playground-target — LOT-03
# Multi-stage, non-root, dépendances épinglées, image de base fixée.
# Conformité PKG-01 à PKG-05.

# ── Stage 1 : build des dépendances ──────────────────────────────────────────
FROM python:3.11.11-slim AS builder

WORKDIR /build

COPY requirements.txt .

# Installation dans un répertoire cible (pas de venv pour simplifier le COPY)
RUN pip install --no-cache-dir --target=/deps -r requirements.txt

# ── Stage 2 : image d'exploitation ───────────────────────────────────────────
FROM python:3.11.11-slim

# Utilisateur non-root (UID/GID 1001 — distinct du backend 1000)
RUN groupadd --gid 1001 target && \
    useradd --uid 1001 --gid 1001 --no-create-home --shell /sbin/nologin target

# Répertoire de données (permissions restreintes)
RUN mkdir -p /data/target/archives && \
    chown -R target:target /data && \
    chmod 750 /data/target && \
    chmod 750 /data/target/archives

WORKDIR /app

# Copie des dépendances compilées
COPY --from=builder /deps /app/deps

# Code source de la cible
COPY src/ /app/src/
COPY main.py /app/main.py

# Émulateur curl pour check_isolation_lot04.sh (conteneur sans curl natif).
# Réécrit http://collecteur → https:// avec mTLS client target.
COPY curl-wrapper.py /usr/local/bin/curl
RUN chmod +x /usr/local/bin/curl

# Ajout des dépendances au PYTHONPATH
ENV PYTHONPATH=/app/src:/app/deps

# Mode par défaut : Simulate (sûr)
ENV WAF_TARGET_MODE=simulate
ENV WAF_TARGET_DATA_DIR=/data/target
ENV WAF_TARGET_MAX_CAPTURE_BYTES=4096
ENV WAF_TARGET_PORT=8001
ENV WAF_TARGET_HOST=0.0.0.0

USER target

EXPOSE 8001

# Healthcheck interne (utilisé par Docker Compose)
HEALTHCHECK --interval=10s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8001/health')"

CMD ["python", "-m", "uvicorn", "target.app:create_app", \
     "--factory", \
     "--host", "0.0.0.0", \
     "--port", "8001", \
     "--log-level", "info"]
