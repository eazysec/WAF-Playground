# runner/Dockerfile — Runner LOT-04 T-04-H
# Implémentation réelle : polling backend, envoi trafic WAF + baseline, corrélation IDs.
#
# Conformité PKG-01 à PKG-03 : non-root, pas de socket Docker, pas de mode privilégié.
# Aucun port exposé : le runner n'écoute sur aucun port.
#
# Variables d'environnement :
#   BACKEND_URL           URL backend (défaut http://backend:8000)
#   WAF_URL               URL WAF     (défaut https://waf:443)
#   BASELINE_URL          URL baseline (défaut https://target-baseline:8001)
#   TLS_CA                Bundle CA pour validation TLS (défaut /etc/waf-tls/ca/ca.crt)
#   RUNNER_POLL_INTERVAL  Intervalle polling en secondes (défaut 5)
#   RUNNER_JOB_TIMEOUT    Timeout par requête en secondes (défaut 15)

FROM python:3.11.11-slim

RUN groupadd --gid 1002 runner && \
    useradd --uid 1002 --gid 1002 --no-create-home --shell /sbin/nologin runner

WORKDIR /app

# Copier les wheels httpx et dépendances depuis le bundle offline (contexte racine).
COPY --chown=root:root offline/python-wheels/ /tmp/wheels/

RUN pip install --no-index --find-links=/tmp/wheels \
        httpx \
        httpcore \
        h11 \
        certifi \
        idna \
        anyio \
    && rm -rf /tmp/wheels

# Implémentation réelle T-04-H (contexte racine).
COPY runner/runner.py /app/runner.py

# Émulateur curl pour check_isolation_lot04.sh (conteneur sans curl natif).
COPY runner/curl-wrapper.py /usr/local/bin/curl
RUN chmod +x /usr/local/bin/curl

USER runner

# Aucun EXPOSE : runner n'écoute sur aucun port.
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD test -f /tmp/runner.healthy

CMD ["python3", "/app/runner.py"]
