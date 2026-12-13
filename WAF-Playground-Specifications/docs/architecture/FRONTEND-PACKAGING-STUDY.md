# Étude — Packaging du dashboard et point d'entrée unique

**Statut :** ÉTUDE — validation humaine requise avant décision.
**Date :** 12/12/2026
**Référence :** D-24, D-29, ADR-001, PKG-01, CMP-04, ST-02
**Couvre :** packaging indépendant du frontend, 3 modes d'exploitation, D-29 point d'entrée unique.
**Bloquant :** décision avant LOT-07 (frontend indépendant) ; impacts à anticiper dès LOT-03.

---

## Contexte

**État LOT-02 :** le frontend React est servi par FastAPI via `StaticFiles` depuis le même processus et le même conteneur (futur) que le backend. Le backend écoute sur `192.168.56.101:8000`. Les ressources statiques sont à `/` et l'API à `/api`.

**D-24 :** port Vite dev = 5173. Mode développement uniquement. Le serveur Vite ne doit jamais servir de production.

**D-29 :** port 8000 interne backend, configurable. État réel LOT-02 transitoire.

**Exigence utilisateur :** étudier une unité de déploiement indépendante pour le dashboard. Préserver les acquis LOT-01 (Studio D5, composants UI). Éviter 2 implémentations divergentes du Studio.

---

## 1. Les 3 modes d'exploitation

### Mode 1 — Développement (Vite, D-24)

```
Navigateur hôte (port 5173)
  │
  └─ Vite dev server (HMR, hot reload)
       │
       └─ Proxy /api → backend FastAPI :8000
```

Caractéristiques :
- Port : 5173 (D-24, défaut Vite)
- Vite proxy renvoie les requêtes `/api/*` vers le backend
- Pas d'image Docker, pas de Compose — développement local uniquement
- Lancement : `cd src/frontend && npm run dev`
- Ne pas exposer en VM de production

### Mode 2 — Démonstration autonome (Nginx + données simulées)

```
Navigateur hôte (port 8080 exemple)
  │
  └─ Nginx (image légère)
       ├─ / → fichiers statiques du build Vite
       └─ /api/mock/* → fichier JSON statiques (données simulées)
```

Caractéristiques :
- Conteneur indépendant : `waf-dashboard-demo`
- Pas de backend nécessaire
- Données simulées : JSON statiques identifiés par commentaire HTML ou champ `"_simulated": true`
- Réutilise les mêmes composants React que le mode production (pas de fork)
- Utile pour : démo sans VM, CI, formation sans infrastructure
- Les données simulées ne doivent pas être traitées comme des mesures réelles

### Mode 3 — Production (Nginx + API réelle)

```
Navigateur hôte (port 443 → LOT-04, ou :8080 transitoire)
  │
  └─ Nginx (point d'entrée unique)
       ├─ / → fichiers statiques du build Vite (assets baked in image)
       └─ /api → proxy_pass → backend FastAPI (interne Docker, non publié)
```

Caractéristiques :
- Conteneur indépendant : `waf-dashboard`
- Backend FastAPI non publié directement (pas de port exposé sur l'hôte)
- Nginx comme seul point d'entrée publié
- TLS terminé sur Nginx (LOT-04)
- Même build Vite que le mode démonstration

---

## 2. Architecture du conteneur frontend indépendant

### Dockerfile multi-stage proposé

```dockerfile
# Stage 1 — Build
FROM node:22-alpine AS builder
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --offline
COPY . .
RUN npm run build
# → /app/dist/

# Stage 2 — Exploitation
FROM nginx:1.27-alpine
COPY --from=builder /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
HEALTHCHECK --interval=30s --timeout=5s CMD wget -qO- http://localhost/health || exit 1
```

Image finale : nginx:alpine (~50 Mo), sans Node.js, sans source.

### nginx.conf (mode production)

```nginx
server {
    listen 80;
    root /usr/share/nginx/html;
    index index.html;

    # SPA fallback
    location / {
        try_files $uri $uri/ /index.html;
    }

    # Proxy API
    location /api {
        proxy_pass http://backend:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }

    # Healthcheck
    location /health {
        return 200 "ok";
        add_header Content-Type text/plain;
    }
}
```

---

## 3. D-29 — Point d'entrée unique : étude des options

### Option A — État actuel LOT-02 (direct, 2 ports publiés)

```
Hôte → 192.168.56.101:8000 (backend FastAPI, frontend StaticFiles intégrés)
Hôte → 192.168.56.101:5173 (Vite dev uniquement)
```

Avantages : simple, déjà implémenté.
Inconvénients :
- Backend directement exposé sur l'hôte
- 2 origines possibles (CORS à gérer)
- Backend visible des tests de pénétration (pas de proxy devant)
- TLS LOT-04 : terminer TLS sur FastAPI (non standard) ou ajouter Nginx devant
- Frontend et API couplés (redéploiement commun obligatoire)

### Option B — Nginx point d'entrée unique (recommandée pour LOT-04+)

```
Hôte → 192.168.56.101:443 (Nginx, TLS)
           ├─ / → fichiers statiques frontend
           └─ /api → proxy → backend:8000 (interne Docker, non publié)
```

Avantages :
- 1 seul port publié
- Backend non exposé directement
- Même origine pour frontend et API → CORS simplifié (ou supprimé si même origine)
- TLS terminé sur Nginx (LOT-04 : CA locale)
- Versionnement indépendant frontend/backend
- Healthcheck frontend indépendant

Inconvénients :
- Composant Nginx à maintenir (image, config, Compose)
- Configuration nginx.conf à qualifier offline
- Ajout d'une couche réseau interne (latence négligeable)

### Option C — Chemin commun sur même processus FastAPI (intermédiaire)

Backend FastAPI sert `/api/*` et les assets statiques `/*`. Nginx devant uniquement pour TLS.
```
Hôte → 192.168.56.101:443 (Nginx TLS termination)
           └─ → backend:8000 (StaticFiles + API, interne Docker)
```

Avantages : backend reste central, moins de composants.
Inconvénients : frontend et backend toujours couplés. StaticFiles en Python = moins performant que Nginx. Pas de demo autonome possible.

---

## 4. Impacts architecturaux

### CORS

| Option | Comportement CORS |
|--------|------------------|
| A (actuel) | Origines explicites (192.168.56.101:8000, localhost:5173 dev) nécessaires |
| B (Nginx) | Même origine pour tout → CORS inutile en prod (optionnel en dev) |
| C (FastAPI + Nginx TLS) | Même origine → CORS inutile en prod |

### CSP (Content Security Policy)

Option B/C : même origine → CSP `default-src 'self'` strict possible.
Option A : CSP doit autoriser l'origine API explicitement.

### TLS (LOT-04)

Option A : TLS sur FastAPI (uvicorn SSL) ou Nginx devant. Ajout de Nginx inévitable en LOT-04.
Option B : TLS natif sur Nginx. Backend reste HTTP interne (non exposé → pas besoin de TLS interne).
Option C : même que B.

**Recommandation :** décider Option B dès maintenant pour anticiper LOT-04 sans refonte.
La migration d'Option A vers B ne nécessite pas de refonte du frontend.

---

## 5. Stratégie de transition proposée

| Lot | État frontend | Packaging |
|-----|--------------|-----------|
| LOT-02 (actuel) | StaticFiles FastAPI, port 8000 direct | Pas de Docker, monolithe |
| LOT-03 | Pas de changement frontend | Pas de Docker frontend (hors périmètre LOT-03) |
| LOT-04 | Dockerfile frontend + Nginx | 2 conteneurs : backend, frontend/nginx ; TLS sur Nginx |
| LOT-07 | Composants frontend enrichis | Même conteneur Nginx/LOT-04, upgrade build Vite |

La transition LOT-02 → LOT-04 ne nécessite pas de réécriture React. Seul le packaging change (StaticFiles → build Vite copié dans Nginx).

**Condition préalable à la transition :** décision D-29 validée par l'utilisateur.

---

## 6. Compose fragments proposés

### Fragment frontend (deploy/components/frontend.yaml)

```yaml
services:
  frontend:
    build:
      context: src/frontend
      dockerfile: Dockerfile
    image: waf-playground/frontend:${TAG:-dev}
    networks:
      - waf-lab-management
    ports:
      - "192.168.56.101:8080:80"   # transitoire LOT-03/04 avant TLS
    healthcheck:
      test: ["CMD", "wget", "-qO-", "http://localhost/health"]
      interval: 30s
      timeout: 5s
      retries: 3
    profiles:
      - frontend
      - full
    depends_on:
      backend:
        condition: service_healthy
```

### Fragment mode demo (deploy/components/frontend-demo.yaml)

```yaml
services:
  frontend-demo:
    build:
      context: src/frontend
      dockerfile: Dockerfile.demo
    image: waf-playground/frontend-demo:${TAG:-dev}
    ports:
      - "192.168.56.101:8081:80"
    profiles:
      - demo
```

---

## 7. Tests indépendants du conteneur frontend

| Contrôle | Méthode |
|---------|---------|
| Build Vite produit dist/ sans erreur | `npm run build` dans CI/LOT-07 |
| Image Docker construite < seuil | `docker image inspect --format '{{.Size}}'` |
| Conteneur démarre et répond /health | `docker run --rm ... wget /health` |
| Proxy /api renvoie vers backend | Test d'intégration Compose |
| Données simulées identifiées | Grep `"_simulated"` dans JSON statiques |
| Offline : import image sans pull | `docker load -i frontend.tar` + démarrage |

---

## 8. Distribution offline

Ressources à inclure dans le bundle offline :
- `frontend.tar` : image nginx:1.27-alpine exportée (~ 50 Mo)
- `node.tar` : Node.js 22 LTS + npm (pour build offline en VM)
- `npm-cache.tar` : cache npm des dépendances frontend

Build offline : `npm ci --offline && npm run build`
Import image : `docker load -i frontend.tar`

---

## 9. Exigences préservées

- Acquis LOT-01 (Studio D5, graphe React Flow, inspecteur, chronologie) : préservés intégralement
- Composants identiques entre mode demo et production : garanti par même build Vite
- Données simulées : identifiées par convention dans les JSON statiques
- 1 seul conteneur frontend (pas 1 par écran)
- Validation humaine spécifique requise avant refonte frontend

---

## 10. Variantes de l'Option B — contre-expertise 12/12/2026

L'Option B (Nginx point d'entrée unique) a été validée comme direction (D-29-A, 12/12/2026).
2 variantes d'implémentation restent à arbitrer.

### Variante B1 — Conteneur Gateway séparé du conteneur Frontend

```
Hôte → Nginx Gateway (conteneur waf-gateway, port 443)
           ├─ / → proxy → Frontend (conteneur waf-frontend, port 80 interne, non publié)
           └─ /api → proxy → Backend (conteneur waf-backend, port 8000 interne, non publié)
```

Conteneurs :
- `waf-gateway` : Nginx, 1 seul port publié (443), aucun fichier statique. Rôle : routage uniquement.
- `waf-frontend` : Nginx + build Vite (assets statiques). Port 80 interne uniquement.
- `waf-backend` : FastAPI, port 8000 interne uniquement.

Avantages :
- Séparation de responsabilités stricte (routage ≠ contenu).
- La Gateway peut être remplacée (Traefik, Caddy) sans toucher au conteneur Frontend.
- Le Frontend peut être redéployé sans toucher à la configuration de routage.
- Isolement réseau plus précis (Frontend et Backend sur réseaux différents si voulu).

Inconvénients :
- 3 conteneurs au lieu de 2.
- Double saut Nginx (Gateway → Frontend, Gateway → Backend) pour les requêtes statiques.
- 2 configurations nginx.conf à maintenir.
- Complexité Compose supérieure.

### Variante B2 — Nginx Frontend gère routing statique + proxy API

```
Hôte → Nginx Frontend (conteneur waf-frontend, port 443)
           ├─ / → fichiers statiques (build Vite intégré à l'image)
           └─ /api → proxy → Backend (conteneur waf-backend, port 8000 interne, non publié)
```

Conteneurs :
- `waf-frontend` : Nginx + build Vite + configuration proxy. Port 443 publié.
- `waf-backend` : FastAPI, port 8000 interne uniquement.

Avantages :
- 2 conteneurs (1 de moins que B1).
- 1 seul saut réseau pour les assets statiques.
- 1 seule configuration nginx.conf à maintenir.
- Compose plus simple.

Inconvénients :
- Couplage : redéployer le frontend implique rechargement de la config de routage.
- Remplacer Nginx par un autre reverse proxy nécessite de toucher au même conteneur.
- Moins de granularité pour les politiques réseau (Frontend accède au Backend depuis le même conteneur qui reçoit les requêtes utilisateur).

### Comparaison B1 / B2

| Critère | B1 (Gateway séparée) | B2 (Frontend+Routing) |
|---------|---------------------|----------------------|
| Nombre de conteneurs | 3 | 2 |
| Séparation routage/contenu | Oui | Non |
| Remplacement Gateway indépendant | Oui | Non (refonte image) |
| Configurations nginx à maintenir | 2 | 1 |
| Latence assets statiques | +1 proxy | Directe |
| Complexité Compose | Élevée | Moyenne |
| Conformité PKG-01 (conteneur = 1 responsabilité) | Stricte | Partielle |
| Adaptation LOT-04 → LOT-07 | Meilleure | Acceptable |

**Recommandation :** B2 pour LOT-04 (pragmatisme, 2 conteneurs, Compose simple). Prévoir migration B1 en LOT-07 ou LOT-08 si la topologie devient plus complexe. La migration B2 → B1 ne nécessite pas de modification du build Vite ni du backend.

**Question ouverte :** accord utilisateur sur B2 pour LOT-04, avec note de migration B1 planifiable en LOT-07.

---

## 11. D-29-B — StaticFiles transitoire en LOT-03

**Validé 12/12/2026 :** FastAPI StaticFiles maintenu en LOT-03.

Conditions de maintien acceptables :
- Aucun nouveau couplage frontend/backend introduit en LOT-03.
- Le build Vite reste géré indépendamment (pas de dépendance build dans le backend).
- Les assets sont servis depuis `/static/` ou `/` selon la config actuelle : ne pas modifier ce montage.
- Pas de logique métier dans les routes statiques.

Conditions de suppression (LOT-04) :
- Dockerfile multi-stage frontend créé et qualifié (PKG-06).
- Compose updated avec le conteneur frontend + proxy Nginx.
- Tests de non-régression frontend passés.
- Accord humain LOT-04.

**Aucune modification de la configuration StaticFiles en LOT-03.**

---

## 12. D-29-C — Mode démonstration autonome : périmètre

**Validé 12/12/2026 (arbitrage en attente d'accord utilisateur sur le lot).**

### Périmètre fonctionnel inclus

Le mode demo inclut, avec données simulées :
- Dashboard (métriques globales, état de la plateforme)
- Studio D5 : graphe causal, chronologie, vue replay, vue "journey"
- RequestJourney (parcours d'une requête WAF)
- 4 états de décision WAF : PASS, BLOCK, CHALLENGE, LOG
- Topologie réseau (diagramme statique, non interactif)
- Graphe causal : relations entre événements simulés
- Chronologie : timeline des événements de campagne simulée
- Replay : rejouer un scénario simulé étape par étape
- Observations simulées (journal d'événements)

### Périmètre fonctionnel exclu (hors demo)

- Lancement de campagne (opération admin)
- Configuration WAF (opération admin)
- Gestion des cibles (opération admin)
- Rapports générés à la demande
- Toute opération modifiant l'état d'un conteneur ou d'un service

### Fournisseur de données interchangeable

Le mode demo repose sur un **fournisseur de données** (data provider) interchangeable :
- Mode simulé : JSON statiques (`/data/*.json`), servis par Nginx sans backend.
- Mode réel : requêtes vers l'API backend (`/api/*`).

Le composant React ne sait pas quel fournisseur est actif. La sélection se fait à la construction de l'image (variable `VITE_DATA_MODE=simulated|real` injectée au build).

Pas de fallback silencieux : si le fournisseur configuré est indisponible (ex. backend inaccessible en mode réel), afficher une erreur explicite. Ne jamais basculer automatiquement sur les données simulées en production.

Les données simulées sont identifiées dans les fichiers JSON par `"_simulated": true` au niveau racine de chaque objet.

### Coût de maintenance

Le mode demo partage le même build Vite et les mêmes composants React que le mode production.
La seule différence : le fournisseur de données injecté et la présence des JSON statiques dans l'image.

Coût additionnel estimé :
- 1 fichier de configuration nginx.conf supplémentaire (servir `/data/`).
- N fichiers JSON statiques à maintenir (1 par écran du périmètre inclus).
- Qualification offline : vérifier que l'image demo démarre sans backend.

**Le mode demo ne doit pas être étendu avant que le mode production soit qualifié pour les mêmes fonctionnalités.**

### Lot de mise en œuvre (non décidé)

| Option | Lot | Avantage | Risque |
|--------|-----|---------|--------|
| Avec le conteneur frontend | LOT-04 | 1 seul chantier packaging | Périmètre LOT-04 augmenté |
| Séparément | LOT-07 | LOT-04 plus ciblé | Décalage formation |

**Question ouverte :** valider D-29-C pour LOT-04 ou LOT-07 (accord utilisateur requis).

---

## 13. PKG-06 — Configuration API et réutilisation d'image

**Validé 12/12/2026 :** Dockerfile multi-stage est le principe retenu. Mécanisme de configuration API à arbitrer.

### Contrainte

L'image Docker frontend doit pointer vers le backend (`proxy_pass http://backend:8000`). En mode demo, elle n'a pas besoin de backend. L'adresse du backend peut varier selon l'environnement de déploiement.

Options de configuration au moment du build :
- **Variable VITE_ injectée au build :** `VITE_API_URL` → baked dans le JS. 1 image par environnement.
- **Config runtime nginx.conf via variable d'environnement :** `NGINX_BACKEND_HOST` → `envsubst` dans le template nginx.conf au démarrage. 1 seule image, reconfigurable.

**Recommandation :** utiliser `envsubst` sur le nginx.conf template au démarrage du conteneur. La variable `NGINX_BACKEND_HOST` est passée dans Compose via `environment:`. Défaut : `backend`. L'image est identique entre environments (CI, dev VM, staging).

Modèle nginx.conf template :

```nginx
# /etc/nginx/templates/default.conf.template
server {
    listen 80;
    root /usr/share/nginx/html;
    index index.html;

    location / {
        try_files $uri $uri/ /index.html;
    }

    location /api {
        proxy_pass http://${NGINX_BACKEND_HOST}:${NGINX_BACKEND_PORT:-8000};
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }

    location /health {
        return 200 "ok";
        add_header Content-Type text/plain;
    }
}
```

Nginx officiel (`nginx:1.27-alpine`) supporte nativement `envsubst` via `/etc/nginx/templates/` : les fichiers `*.conf.template` sont traités automatiquement au démarrage.

Secrets : ne jamais passer de secret via `environment:` dans le nginx.conf. Les URLs backend ne sont pas des secrets (elles sont visibles dans les logs HTTP). Si un secret est requis (token interne), utiliser Docker secrets (non applicable en LOT-04 initial).

### Qualification graphique non-régression

Avant LOT-04 : produire des captures du Studio D5 et des écrans principaux en mode StaticFiles (LOT-02/LOT-03).
Après LOT-04 : comparer visuellement (ou par test Playwright) les mêmes écrans en mode Nginx. Les 2 ensembles de captures constituent la référence de non-régression.

---

## 14. Décisions à arbitrer

| ID | Question | Statut | Impact |
|----|---------|--------|--------|
| D-29-A | Valider Option B (Nginx point d'entrée unique) pour LOT-04 | VALIDÉ 12/12/2026 | Anticipe TLS, simplifie CORS |
| D-29-B | Maintenir StaticFiles FastAPI en LOT-03 (transitoire) | VALIDÉ 12/12/2026 | Pas de Dockerfile frontend avant LOT-04 |
| D-29-B2 | Variante B2 (Frontend+Routing) pour LOT-04, migration B1 en LOT-07 | EN ATTENTE accord | Nombre de conteneurs, complexité Compose |
| D-29-C | Mode demo autonome : LOT-04 ou LOT-07 ? | EN ATTENTE accord | Formation sans infrastructure |
| PKG-06 | Valider Dockerfile multi-stage + envsubst nginx template | EN ATTENTE accord | Réutilisabilité image |

---

**Ce document est une ÉTUDE. Aucune modification du frontend ni du packaging sans accord explicite.**
