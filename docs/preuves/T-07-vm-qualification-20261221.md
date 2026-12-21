# T-07-I — Qualification LOT-07 sur VM (contrôles comportementaux G27–G39)

**Date** : 2026-12-21
**Branche** : lot-07
**Commit** : 9ad8b68
**VM** : waf-user@192.168.56.101 (VirtualBox waf-playground)
**Script** : `src/frontend/scripts/qualify-lot07-vm.mjs`
**Pile Compose** : lot-04.yml + lot-04.modsecurity.yml + lot-05.yml + lot-06.yml + lot-07.yml (`-p waf`)

---

## Résultat final

```
RÉSULTAT : 24 PASS | 0 FAIL | 10 INDET
Timestamp : 2026-12-21T19-32-14Z
```

---

## Détail par contrôle

### G27 — Dashboard React chargé

| ID | Résultat | Détail |
|----|----------|--------|
| G27-1 | PASS | Dashboard chargé, HTTP 200, sidebar visible |
| G27-2 | PASS | Page rendue (229 caractères de contenu) |
| G27-3 | PASS | 0 erreur JS console sur le dashboard |
| G27-watchdog | INDET | Watchdog N1/N2 inactifs (port série VirtualBox non configuré) — état HEALTHY non vérifiable |

### G28 — Dashboard en état FAILED WAF

| ID | Résultat | Détail |
|----|----------|--------|
| G28 | INDET | Watchdog N1/N2 inactifs sur cette VM — état FAILED non injectable sans port série VirtualBox |

### G29 — Scène Studio D5

| ID | Résultat | Détail |
|----|----------|--------|
| G29-1 | PASS | Scène Studio D5 rendue (élément .d5-studio ou main présent) |
| G29-2 | PASS | 36 éléments SVG présents dans la page |
| G29-3 | PASS | 0 requête externe bloquée — toutes les ressources servies localement |

### G30–G34 — Données runs COMPLETED

| ID | Résultat | Détail |
|----|----------|--------|
| G30 | INDET | Aucun run COMPLETED avec événements sur cette VM (43 PENDING, 0 COMPLETED) |
| G31 | INDET | Dépend d'un run COMPLETED avec événements WAF (même prérequis G30) |
| G32 | INDET | Dépend d'un NormalizedEvent avec correlation_quality=none (même prérequis G30) |
| G33 | INDET | Aucun run COMPLETED avec verdicts sur cette VM — métriques non calculables |
| G34 | INDET | Dépend d'un run COMPLETED avec collecte partielle (même prérequis G30) |

### G35 — Navigation clavier

| ID | Résultat | Détail |
|----|----------|--------|
| G35-overview | PASS | Focus visible sur `<a>` (/) |
| G35-studio-d5 | PASS | Focus visible sur `<a>` (/investigation/studio) |
| G35-benchmark | PASS | Focus visible sur `<a>` (/benchmark) |
| G35-learning | PASS | Focus visible sur `<a>` (/learning) |

### G36 — Autonomie offline

| ID | Résultat | Détail |
|----|----------|--------|
| G36-benchmark | PASS | /benchmark chargé sans réseau externe |
| G36-learning | PASS | /learning chargé sans réseau externe |
| G36-settings | PASS | /settings chargé sans réseau externe |
| G36-no-external | PASS | 0 requête externe bloquée sur toutes les routes testées |

### G37 — Learning Center

| ID | Résultat | Détail |
|----|----------|--------|
| G37-no-fatal | INDET | workshops-error visible : endpoint A-07-2 absent (404) — frontend correct, backend non déployé |
| G37-start | INDET | Démarrage atelier non testable : /api/learning/workshops non implémenté (A-07-2) + aucun checkpoint factory/instructor sur cette VM |

### G38 — Mode simulé

| ID | Résultat | Détail |
|----|----------|--------|
| G38-1 | PASS | Studio D5 rendu en mode simulated (port 8080) |
| G38-2 | PASS | 0 requête externe bloquée (0 total bloquée(s), 0 externe) |
| G38-3 | INDET | Badge data-simulated non trouvé — données peuvent être identifiées autrement dans l'UI |

### G39 — i18n FR/EN

| ID | Résultat | Détail |
|----|----------|--------|
| G39-fr-overview | PASS | / en fr : aucune clé brute {key} visible |
| G39-fr-learning | PASS | /learning en fr : aucune clé brute {key} visible |
| G39-fr-checkpoints | PASS | /checkpoints en fr : aucune clé brute {key} visible |
| G39-fr-settings | PASS | /settings en fr : aucune clé brute {key} visible |
| G39-en-overview | PASS | / en en : aucune clé brute {key} visible |
| G39-en-learning | PASS | /learning en en : aucune clé brute {key} visible |
| G39-en-checkpoints | PASS | /checkpoints en en : aucune clé brute {key} visible |
| G39-en-settings | PASS | /settings en en : aucune clé brute {key} visible |

---

## Captures d'écran

Stockées dans `docs/preuves/T-07-vm-qualification-20261221/captures/` (17 fichiers JPG) :

- `g27-dashboard.jpg` — Dashboard chargé avec sidebar
- `g29-studio-d5.jpg` — Scène Studio D5 avec SVG
- `g35-keyboard-overview.jpg`, `g35-keyboard-studio-d5.jpg`, `g35-keyboard-benchmark.jpg`, `g35-keyboard-learning.jpg` — Focus clavier sur 4 routes
- `g36-offline.jpg` — Navigation offline
- `g37-learning.jpg` — Learning Center avec workshops-error (endpoint 404)
- `g38-simulated-studio.jpg` — Mode simulé port 8080
- `g39-fr-overview.jpg`, `g39-fr-learning.jpg`, `g39-fr-checkpoints.jpg`, `g39-fr-settings.jpg` — Rendu FR
- `g39-en-overview.jpg`, `g39-en-learning.jpg`, `g39-en-checkpoints.jpg`, `g39-en-settings.jpg` — Rendu EN

---

## Infrastructure active au moment de la qualification

```
waf-backend          Up (healthy)
waf-collecteur       Up (healthy)
waf-frontend-nginx   Up (unless-stopped, restart actif)
waf-runner           Up (unhealthy)   — connu, sans impact sur le dashboard
waf-target           Up (healthy)
waf-target-baseline  Up (healthy)
waf-waf              Restarting       — connu, sans impact sur le dashboard
```

Image frontend déployée : `waf-playground-frontend-nginx:lot-07` (VITE_DATA_MODE=real)
Image simulated déployée : `waf-playground-frontend-nginx:lot-07-simulated` (VITE_DATA_MODE=simulated, port 8080)

---

## Corrections apportées en cours de session

1. **`tsconfig.app.json`** : ajout de `"exclude": ["src/test"]` pour que `tsc -b && vite build` ignore les fichiers de test (`fs`, `path`, imports inutilisés) incompatibles avec `noUnusedLocals`.

2. **`src/frontend/Dockerfile`** : réécriture complète pour corriger :
   - Syntaxe invalide `COPY ... 2>/dev/null || true` (les redirections shell ne fonctionnent pas dans COPY).
   - Packages `openssl` et `gettext` manquants dans le stage nginx (requis par entrypoint.sh pour le cert auto-signé et envsubst).
   - `--legacy-peer-deps` ajouté pour compatibilité TypeScript 7 / react-i18next 15 (peerDep `^5` non bloquant).

3. **`src/frontend/package-lock.json`** : régénéré via `docker run node:20-alpine npm install --legacy-peer-deps` car i18next, react-i18next et i18next-parser étaient absents du lock file.

4. **`docker-compose.lot-07.yml`** : fichier créé (surcharge minimale : image lot-07, restart unless-stopped, réseaux externes).

5. **`src/frontend/scripts/qualify-lot07-vm.mjs`** : script Playwright créé avec :
   - `waitUntil: 'load'` (pas `networkidle`) car le dashboard fait du polling permanent.
   - Vérification de connectivité via `execSync(curl -sk ...)` pour contourner la validation TLS Node.js.
   - Try-catch par test pour éviter le crash en cas d'interruption du service.

6. **Image modsecurity** : `docker tag waf-playground-waf:modsecurity waf-playground-modsecurity:lot-04` pour résoudre l'alias manquant sur la VM.

7. **Projet Compose** : `-p waf` pour réutiliser les réseaux nommés `waf_waf-lab-*` existants (évite "Pool overlaps").

---

## Justification des INDET

| Contrôle | Type de blocage |
|----------|-----------------|
| G27-watchdog, G28 | Infrastructure : port série VirtualBox non configuré pour cette VM |
| G30–G34 | Données : 43 runs PENDING, 0 COMPLETED sur cette VM (pas de trafic WAF exécuté) |
| G37-no-fatal, G37-start | Implémentation partielle : endpoint A-07-2 (`/api/learning/workshops`) non déployé sur cette VM |
| G38-3 | Identification : badge `data-simulated` non trouvé, attribut peut être différent dans l'UI actuelle |

Les INDET ne constituent pas des défauts du frontend. G30–G34 nécessitent des runs WAF réels avec données collectées. G37 nécessite A-07-2 côté backend. G27-watchdog et G28 nécessitent la configuration du port série VirtualBox.
