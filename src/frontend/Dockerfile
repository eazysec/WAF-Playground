# src/frontend/Dockerfile — Frontend WAF Playground — LOT-07
# Multi-stage : Node.js builder → nginx:1.27-alpine (PKG-06)
#
# ARG VITE_DATA_MODE : real (production) | simulated (démonstration autonome D-29-C)
# Injecté au build uniquement — pas de runtime switch, pas de fallback silencieux.
#
# Build offline sur VM : pré-charger le cache npm avec offline/npm-cache avant le build.
# La qualification T-07-A vérifie npm ci --prefer-offline sur VM.
#
# Contexte de build attendu : racine du dépôt (pour accéder à infra/).

# ── Stage 1 : build Node.js ───────────────────────────────────────────────────
FROM node:20-alpine AS builder

ARG VITE_DATA_MODE=real

WORKDIR /app

COPY src/frontend/package.json src/frontend/package-lock.json ./

# --prefer-offline : utilise le cache si disponible, télécharge sinon
# --legacy-peer-deps : TypeScript 7 est compatible avec react-i18next 15 (peerDep ^5 non bloquant)
RUN npm ci --prefer-offline --legacy-peer-deps --no-fund --no-audit

COPY src/frontend/ .

# VITE_DATA_MODE figé dans le bundle à la compilation
ENV VITE_DATA_MODE=$VITE_DATA_MODE
RUN npm run build

# ── Stage 2 : nginx:1.27-alpine ──────────────────────────────────────────────
FROM nginx:1.27-alpine

# openssl : génération du cert auto-signé (entrypoint.sh T-04-B fallback)
# gettext : envsubst pour substituer les variables dans nginx.conf.template
RUN apk add --no-cache openssl gettext

# Copie du bundle Vite
COPY --from=builder /app/dist /usr/share/nginx/html

# Template Nginx + entrypoint (envsubst au démarrage)
COPY infra/frontend-nginx/nginx.conf.template /etc/nginx/nginx.conf.template
COPY infra/frontend-nginx/entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

# Répertoire pour le pid Nginx (non-root safe)
RUN mkdir -p /run/nginx && chown nginx:nginx /run/nginx

EXPOSE 443

# Validation de la configuration Nginx au démarrage (entrypoint.sh appelle nginx -t)
ENTRYPOINT ["/entrypoint.sh"]
CMD ["nginx", "-g", "daemon off;"]
