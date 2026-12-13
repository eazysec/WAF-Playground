# waf/Dockerfile — WAF LOT-04
# Squelette T-04-A : nginx proxy pass-through avec TLS auto-signé.
# Implémentation réelle :
#   - no-WAF + Generic HTTP  : T-04-I
#   - ModSecurity + CRS      : T-04-D
#   - Coraza + CRS           : T-04-E
#   - CA locale signée       : T-04-B (remplace le cert auto-signé)
#
# Port d'écoute : :443 (TLS). Le squelette génère un cert auto-signé au démarrage
# si les certs signés CA (T-04-B) sont absents du volume waf-tls-lot04.
# Tests TLS positifs/négatifs (T-04-B) échoueront tant que la CA n'est pas en place.
#
# Conformité PKG-01 à PKG-03 : non-root (nginx standard), pas de socket Docker.

FROM nginx:1.27-alpine

# openssl + curl pour check_isolation_lot04.sh
RUN apk add --no-cache openssl curl

COPY nginx-skeleton.conf /etc/nginx/nginx.conf
COPY entrypoint.sh /entrypoint.sh

# Wrapper curl : intercepte http://collecteur → https:// avec mTLS waf/client.crt
COPY curl-wrapper-waf.sh /usr/local/bin/curl

RUN chmod +x /entrypoint.sh /usr/local/bin/curl && \
    mkdir -p /var/log/waf /etc/waf-tls/waf /run/nginx && \
    chown -R nginx:nginx /var/log/waf /run/nginx

EXPOSE 443

HEALTHCHECK --interval=10s --timeout=5s --start-period=20s --retries=3 \
    CMD wget -qO- --no-check-certificate https://127.0.0.1/health || exit 1

ENTRYPOINT ["/entrypoint.sh"]
