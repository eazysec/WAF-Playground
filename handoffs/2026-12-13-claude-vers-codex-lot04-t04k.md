# Relais Claude Code → Codex — LOT-04 · T-04-K Frontend B2 (passe 5)

## Référence

- Issue GitHub : aucune issue ouverte spécifiquement pour T-04-K (relais local)
- Lot / chantier : LOT-04
- Branche : `transversal/agent-contract`
- SHA de base (point de départ de ce relais) : `d3751ec`
- SHA livré : `d3751ec` — **tout le code LOT-04 est non committé (untracked/modified)**
- Date : 2026-12-13
- **Passe : 5** — corrections appliquées suite à CI-04 passe 4 (révision requise)

> **Note état Git.** L'intégralité du code LOT-04 est présente dans le worktree mais non committée.
> Codex travaille en lecture seule sur ces fichiers. Ne rien committer, ne rien modifier.
> Vérifier l'état avant de lire : `git status && git log --oneline -3`

---

## Corrections appliquées depuis la passe 4

| Point | Correction |
|-------|-----------|
| Critère 13 — plateforme musl/Alpine | Commande de seed du cache npm corrigée : `docker run node:20.20.0-alpine` (plateforme musl, identique au builder) au lieu du npm hôte (glibc). Évite les variantes natives incompatibles dans le cache. |
| Critère 13 — node_modules hôte | `.dockerignore` créé à la racine du projet. `src/frontend/node_modules/` exclu du contexte de build : `COPY src/frontend/ .` ne peut plus copier le `node_modules` de l'hôte dans le stage builder. |

---

## Mission autorisée

**Revue CI-04 uniquement.** Aucune modification, aucun commit.

Codex relit les fichiers du packaging frontend B2 listés ci-dessous et rend un avis CI-04 :
- Verdict DONE si tous les critères de qualification T-04-K sont satisfaits.
- Révision requise si un point est non conforme.

La revue porte sur le code présent dans le worktree (fichiers non committés).

---

## Fichiers à examiner

| Fichier | Rôle |
|---------|------|
| `Dockerfile.frontend-nginx` | Build multi-stage Node 20 → nginx |
| `.dockerignore` | Exclusion src/frontend/node_modules/ du contexte de build |
| `infra/frontend-nginx/nginx.conf.template` | Gateway TLS + proxy /api (template envsubst, 4 variables) |
| `infra/frontend-nginx/entrypoint.sh` | Cert CA ou fallback /run/tls + envsubst nginx.conf |
| `docker-compose.lot-04.yml` | Variables NGINX_BACKEND_HOST/PORT, pas de depends_on frontend |
| `offline/npm-cache/.gitkeep` | Placeholder cache npm (contenu pré-seedé hors git) |
| `.gitignore` | offline/npm-cache/* ignoré, .gitkeep tracké |
| `src/frontend/` | Sources React/TypeScript (Vite) |
| `src/frontend/src/routes/InvestigationStudio.tsx` | Route D5 — point de non-régression critique |
| `src/frontend/src/components/studio/studioText.ts` (ou équivalent) | Labels démo / simulation |
| `src/frontend/index.html` | Vérification ressources offline (aucun CDN) |
| `src/frontend/package.json` | Dépendances (aucune dépendance réseau à runtime) |

---

## Contrat d'interface applicatif

**Proxy Nginx → backend :**
- Route `/api/` → `http://backend:8000` (HTTP interne, réseau `waf-lab-management`)
- Résolveur DNS Docker : `127.0.0.11`
- Timeout proxy : `proxy_read_timeout 30s`, `proxy_connect_timeout 5s`
- En-têtes propagés : `X-Real-IP`, `X-Forwarded-For`, `X-Forwarded-Proto: https`
- DNS résolu à la première requête (variable `$upstream`), pas au démarrage Nginx

**TLS frontend :**
- Port `443` uniquement (exposition hôte)
- Port `8080` sur `127.0.0.1` uniquement (loopback HEALTHCHECK, non publié)
- Certs CA (T-04-B) : `/etc/waf-tls/frontend/tls.crt` + `.key` (volume `waf-tls-lot04`, `:ro`)
- Fallback : cert auto-signé 1 jour généré dans `/run/tls/frontend/` (couche inscriptible du conteneur, non persistant)
- SAN fallback : `DNS:frontend-nginx`, `DNS:localhost`, `IP:192.168.56.101`
- Protocols : TLSv1.2 + TLSv1.3
- Chemins TLS injectés par envsubst : `${NGINX_TLS_CERT}`, `${NGINX_TLS_KEY}`

**SPA fallback :**
- `try_files $uri $uri/ /index.html` (React Router)

**Health :**
- `GET /health` → `200 {"status":"healthy","service":"frontend-nginx"}` (répond sans backend)
- Endpoint loopback HTTP `127.0.0.1:8080/health` : utilisé par HEALTHCHECK Docker uniquement
- Endpoint TLS `https://localhost/health` : accessible depuis l'hôte pour tests externes (G8)

**Pipeline de build (PKG-06) :**
1. Hôte connecté (avant premier build) — seed du cache sur plateforme Alpine/musl :
   ```bash
   docker run --rm -v "$(pwd)/offline/npm-cache:/root/.npm" -v "$(pwd)/src/frontend:/app" -w /app node:20.20.0-alpine npm ci --cache /root/.npm
   ```
2. Build Docker (hôte connecté, contexte racine projet) :
   ```bash
   docker build -f Dockerfile.frontend-nginx -t waf-playground-frontend-nginx:lot-04 .
   ```
3. Déploiement VM (images préchargées, sans réseau) :
   ```bash
   docker load -i offline/images/frontend-nginx.tar
   docker compose -f docker-compose.lot-04.yml up --no-build --pull never frontend-nginx backend
   ```

---

## Décisions applicables

| ID | Contenu |
|----|---------|
| D-05 | Maquette Cyber Investigation Studio (D5) rendue correctement — non-régression bloquante |
| D-15 | CA locale auto-générée, TLS terminé au frontend, clé CA jamais distribuée |
| D-29-A | Architecture B2 : Nginx gateway point d'entrée unique, backend non publié hôte |
| D-29-C | Mode dev Vite/HMR préservé hors Compose (séparé du profil lot-04) |
| PKG-06 | Build multi-stage : Node en stage builder (`COPY offline/npm-cache/` + `npm ci --offline` + `npm run build`), Nginx en production. Configuration via envsubst au démarrage. |
| ADR-001 | Architecture hybride validée — Nginx gateway avec proxy /api |

---

## Contraintes non négociables

1. **Offline strict.** Aucune ressource réseau à runtime : pas de CDN, pas de `fonts.googleapis.com`, pas d'`unpkg`, pas de `jsdelivr`. Toutes les polices sont `system-ui` ou locales. Build Docker : cache npm pré-seedé sur plateforme Alpine + `npm ci --offline`. VM : `--no-build --pull never`.

2. **Pas de Node en production.** Le stage final est `nginx:1.27-alpine` uniquement. Node ne doit pas apparaître dans l'image finale.

3. **Non-régression D5.** `InvestigationStudio.tsx` doit :
   - Rendre la maquette Cyber Investigation Studio correctement
   - Contenir le marqueur `d5-simulation` (span ou div de classe `d5-simulation`)
   - Afficher explicitement les données simulées comme telles (texte "Simulation" ou équivalent via `studioText`)

4. **Marqueurs démo explicites.** Les données simulées sont marquées visuellement et ne peuvent pas être confondues avec des données réelles.

5. **TLS non contourné.** Pas de `--insecure`, pas de `ssl_verify off`, pas de `--no-check-certificate`. Le HEALTHCHECK utilise le loopback HTTP (non TLS).

6. **Mode dev séparé.** `docker-compose.dev.yml` gère le HMR Vite. Le `Dockerfile.frontend-nginx` ne doit pas inclure le serveur de dev Vite dans le stage final.

7. **Port unique exposé.** Le frontend n'expose que `:443` sur l'hôte. Le port `:8080` est lié sur `127.0.0.1` uniquement (loopback conteneur, non publié sur l'hôte, non accessible depuis les réseaux Docker).

---

## Hors périmètre — ne pas toucher ni décider seul

- `AGENTS.md`, `CLAUDE.md`, `PROGRESS.md`, `INTERFACE-CONTRACT.md`
- `WAF-Playground-Specifications/docs/governance/*`
- Tout fichier backend (`src/backend/`, `Dockerfile.backend`)
- Tout fichier WAF (`waf/`, `docker-compose.lot-04.yml`)
- Tout fichier runner / collecteur / watchdog
- `tests/lot04/` (tests TDD — déjà PASS, ne pas modifier)

---

## Questions ouvertes — escalader si elles émergent

Aucune question ouverte bloquante identifiée pour T-04-K. Si Codex identifie un point nécessitant arbitrage humain (sécurité, offline, contrat d'interface), escalader avant de proposer une correction.

---

## Vérifications faites par Claude Code (agent sortant)

**Passes 1–4 :** voir historique (nginx.conf.template, entrypoint.sh, Dockerfile, docker-compose, offline/npm-cache).

**Passe 5 :**
- `.dockerignore` créé : `src/frontend/node_modules/` exclu du contexte de build, ainsi que `src/backend/`, `.git/`, `docs/`, `WAF-Playground-Specifications/`, `tests/`, `waf/`, `infra/checks/`, `infra/scripts/`, `infra/watchdog/`.
- Commande de seed npm corrigée dans le brief : `docker run node:20.20.0-alpine npm ci --cache /root/.npm` (plateforme musl identique au builder).
- Lecture croisée : aucun `--no-check-certificate`, aucun `--insecure` dans les fichiers frontend.

---

## Ce qui reste à faire

- **Prérequis build** (hôte connecté, 1 fois) : seed du cache npm via `docker run node:20.20.0-alpine` (voir pipeline ci-dessus).
- **Exécution en VM** : `docker load` + `docker compose up --no-build --pull never`. Vérification D5 dans le navigateur (GUI requis).
- **Revue Codex passe 5** (ce brief) : verdict CI-04 attendu.

---

## Critères de qualification T-04-K

| # | Critère | Vérifiable par grep/lecture | Vérifiable VM |
|---|---------|----------------------------|---------------|
| 1 | Build multi-stage : Node builder + nginx final | Dockerfile.frontend-nginx | — |
| 2 | Pas de Node dans l'image finale | Dockerfile.frontend-nginx | docker image inspect |
| 3 | Proxy `/api/` → `backend:8000` configuré | nginx.conf.template | curl /api/health depuis hôte |
| 4 | TLS port 443 uniquement (exposition hôte) | nginx.conf.template | ss -tlnp dans VM |
| 5 | SPA fallback `try_files` | nginx.conf.template | navigation React Router |
| 6 | Health `/health` sans backend (pas de depends_on) | docker-compose.lot-04.yml + nginx.conf.template | — |
| 7 | Fallback cert auto-signé avec SAN dans /run/tls/ (hors volume RO) | entrypoint.sh | — |
| 8 | Aucun CDN dans `src/frontend/` | grep | — |
| 9 | Polices system-ui (aucune Google Fonts) | index.html + CSS | — |
| 10 | Marqueur `d5-simulation` présent | InvestigationStudio.tsx | navigateur |
| 11 | Données simulées marquées comme telles | studioText + InvestigationStudio.tsx | navigateur |
| 12 | Mode dev (HMR) absent du stage final | Dockerfile.frontend-nginx | — |
| 13 | COPY offline/npm-cache/ + npm ci --offline (PKG-06 strict) + .dockerignore (node_modules exclu) + cache seedé sur Alpine | Dockerfile.frontend-nginx + .dockerignore + offline/npm-cache/.gitkeep + .gitignore | — |
| 14 | Pas de `--insecure` / `ssl_verify off` / `--no-check-certificate` | grep frontend + entrypoint + Dockerfile | — |

**Commandes de vérification recommandées :**
```bash
# Depuis la racine du projet
grep -rn "cdn\|unpkg\|jsdelivr\|fonts.google" src/frontend/index.html src/frontend/src/
grep -n "d5-simulation\|studioText\|simulated\|Simulation" src/frontend/src/routes/InvestigationStudio.tsx
grep -n "listen" infra/frontend-nginx/nginx.conf.template        # 127.0.0.1:8080 et 443 ssl
grep -n "ssl_certificate" infra/frontend-nginx/nginx.conf.template  # ${NGINX_TLS_CERT}
grep -n "ssl_verify\|insecure\|no-check-certificate" infra/frontend-nginx/nginx.conf.template infra/frontend-nginx/entrypoint.sh Dockerfile.frontend-nginx src/frontend/src/
grep "FROM" Dockerfile.frontend-nginx            # 2 stages, dernier = nginx
grep -n "npm\|COPY.*npm" Dockerfile.frontend-nginx  # COPY offline/npm-cache/ + npm ci --offline
grep -n "depends_on" docker-compose.lot-04.yml   # aucun depends_on sur frontend-nginx
grep "node_modules" .dockerignore                # src/frontend/node_modules/ présent
grep -n "NGINX_TLS\|FALLBACK_DIR\|run/tls" infra/frontend-nginx/entrypoint.sh
grep "npm-cache" .gitignore                     # offline/npm-cache/* ignoré
ls offline/npm-cache/                           # .gitkeep uniquement (cache non seedé)
```
