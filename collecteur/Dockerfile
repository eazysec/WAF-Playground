# collecteur/Dockerfile — Collecteur LOT-04 T-04-F
# Implémentation réelle : mTLS (CERT_REQUIRED), validation schéma JSON,
# écritures atomiques, quotas, rotation, dédoublonnage (T-04-F).
#
# Conformité PKG-01 à PKG-03 : non-root, pas de socket Docker, pas de mode privilégié.
#
# Variables d'environnement :
#   WAF_COLLECTOR_PORT          Port d'écoute (défaut 8003)
#   WAF_COLLECTOR_DATA_DIR      Répertoire des observations (défaut /data/observations)
#   WAF_COLLECTOR_MAX_VOLUME_MB Quota volume en Mo (défaut 500)
#   WAF_COLLECTOR_TLS_CERT      Cert serveur mTLS
#   WAF_COLLECTOR_TLS_KEY       Clé serveur mTLS
#   WAF_COLLECTOR_CA            CA pour vérification des certs clients

FROM python:3.11.11-slim

RUN groupadd --gid 1003 waf-collector-data && \
    useradd --uid 1003 --gid 1003 --no-create-home --shell /sbin/nologin collecteur

RUN mkdir -p /data/observations && \
    chown -R collecteur:waf-collector-data /data/observations && \
    chmod 750 /data/observations

WORKDIR /app

# Implémentation réelle T-04-F (remplace le squelette T-04-A).
COPY collecteur.py /app/collecteur.py

USER collecteur

EXPOSE 8003

# Healthcheck TCP (niveau socket) : le collecteur écoute mTLS,
# la connexion TCP simple suffit pour vérifier que le port est actif.
HEALTHCHECK --interval=10s --timeout=5s --start-period=10s --retries=3 \
    CMD python3 -c "import socket; s=socket.create_connection(('localhost', 8003), 2); s.close()"

CMD ["python3", "/app/collecteur.py"]
