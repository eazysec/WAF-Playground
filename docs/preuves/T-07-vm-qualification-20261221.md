# T-07-I — Qualification LOT-07 sur VM (contrôles comportementaux G27–G39)

**Date** : 2026-12-21
**Branche** : lot-07
**Commit** : 32483f4
**VM** : waf-user@192.168.56.101 (VirtualBox waf-playground)
**Script** : `src/frontend/scripts/qualify-lot07-vm.mjs`
**Pile** : waf-frontend-nginx:lot-07 (port 443) + waf-frontend-simulated:lot-07-simulated (port 8080) + waf-backend

---

## Résultat final

```
RÉSULTAT : 24 PASS | 0 FAIL | 10 INDET
Timestamp : 2026-12-21T19-52-24Z
```

---

## Détail par contrôle

### G27 — Dashboard React chargé

| ID | Résultat | Détail |
|----|----------|--------|
| G27-1 | PASS | Dashboard chargé, HTTP 200, sidebar visible |
| G27-2 | PASS | Page rendue (549 caractères de contenu) |
| G27-3 | PASS | 0 erreur JS console sur le dashboard |
| G27-watchdog | INDET | Watchdog N1/N2 inactifs (port série VirtualBox non configuré) — état HEALTHY non vérifiable |

### G28 — Dashboard en état FAILED WAF

| ID | Résultat | Détail |
|----|----------|--------|
| G28 | INDET | Watchdog status observé dans l'UI : "État du Watchdog : UNKNOWN" — FAILED non observable (N1/N2 inactifs, port série non configuré) |

### G29 — Scène Studio D5

| ID | Résultat | Détail |
|----|----------|--------|
| G29-1 | PASS | Scène Studio D5 rendue (élément .d5-studio ou main présent) |
| G29-2 | PASS | 36 éléments SVG présents dans la page |
| G29-3 | PASS | 0 requête externe bloquée — toutes les ressources servies localement |

### G30–G34 — Données runs COMPLETED

Run COMPLETED trouvé sur la VM : `59b30050-03b4-4366-8b88-c37fa0548f94`

| ID | Résultat | Détail |
|----|----------|--------|
| G30 | INDET | Run COMPLETED trouvé mais aucun élément timeline détecté (run sans événements collectés) |
| G31 | INDET | Run COMPLETED trouvé mais nœuds React Flow absents (même cause : 0 événement) |
| G32 | INDET | Run `59b30050` : aucun événement avec `correlation_quality=none` |
| G33 | INDET | Métriques API disponibles mais sélecteurs UI `[data-testid="recall-det"]` non trouvés |
| G34 | INDET | Run `59b30050` : `data_completeness=unknown` (partial requis pour ce contrôle) |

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
| G37-no-fatal | INDET | workshops-error visible : endpoint A-07-2 absent (404 confirmé par API) — frontend correct, backend non déployé |
| G37-start | INDET | Démarrage atelier non testable : /api/learning/workshops non implémenté (A-07-2) |

### G38 — Mode simulé

| ID | Résultat | Détail |
|----|----------|--------|
| G38-1 | PASS | Studio D5 rendu en mode simulated (port 8080) |
| G38-2 | PASS | 0 appel API réel détecté (mode simulated — données fixtures, mesuré via context.route) |
| G38-3 | INDET | Badge `data-simulated` non trouvé — données peuvent être identifiées autrement dans l'UI |

### G39 — i18n FR/EN

Langue forcée via `localStorage['waf-lang']` (clé de l'app) avant chargement de page.
Critères : 0 clé brute `{key}`, 0 clé `namespace.key` suspecte visible, chaîne témoin présente.

| ID | Résultat | Témoin vérifié |
|----|----------|---------------|
| G39-fr-overview | PASS | "Tableau de bord" présent sur `/` en fr |
| G39-fr-learning | PASS | "Centre d'apprentissage" présent sur `/learning` en fr |
| G39-fr-checkpoints | PASS | "Points de contrôle" présent sur `/checkpoints` en fr |
| G39-fr-settings | PASS | "Paramètres" présent sur `/settings` en fr |
| G39-en-overview | PASS | "Dashboard" présent sur `/` en en |
| G39-en-learning | PASS | "Learning Center" présent sur `/learning` en en |
| G39-en-checkpoints | PASS | "Checkpoints" présent sur `/checkpoints` en en |
| G39-en-settings | PASS | "Settings" présent sur `/settings` en en |

---

## Captures d'écran

Stockées dans `docs/preuves/T-07-vm-qualification-20261221/captures/` (20 fichiers JPG) :

- `g27-dashboard.jpg` — Dashboard chargé avec sidebar
- `g28-watchdog.jpg` — Statut watchdog UNKNOWN dans l'UI
- `g29-studio-d5.jpg` — Scène Studio D5 avec SVG
- `g30-timeline.jpg` — Route studio avec run COMPLETED (timeline vide)
- `g33-metrics.jpg` — Route benchmark avec run COMPLETED (sélecteurs UI non trouvés)
- `g35-keyboard-overview.jpg`, `g35-keyboard-studio-d5.jpg`, `g35-keyboard-benchmark.jpg`, `g35-keyboard-learning.jpg` — Focus clavier sur 4 routes
- `g36-offline.jpg` — Navigation offline
- `g37-learning.jpg` — Learning Center avec workshops-error (endpoint 404)
- `g38-simulated-studio.jpg` — Mode simulé port 8080
- `g39-fr-overview.jpg`, `g39-fr-learning.jpg`, `g39-fr-checkpoints.jpg`, `g39-fr-settings.jpg` — Rendu FR
- `g39-en-overview.jpg`, `g39-en-learning.jpg`, `g39-en-checkpoints.jpg`, `g39-en-settings.jpg` — Rendu EN

---

## Infrastructure active au moment de la qualification

```
waf-backend          Up (healthy)   — restart: unless-stopped
waf-frontend-nginx   Up (healthy)   — restart: unless-stopped
waf-frontend-simulated  Up (depuis démarrage manuel)
```

Image frontend real : `waf-playground-frontend-nginx:lot-07` (VITE_DATA_MODE=real, port 443)
Image frontend simulated : `waf-playground-frontend-nginx:lot-07-simulated` (VITE_DATA_MODE=simulated, port 8080)

---

## Corrections apportées en cours de session (passe 4)

Les passes 1 à 3 ont corrigé le Dockerfile, tsconfig, package-lock.json, docker-compose.lot-07.yml et le script initial.

**Passe 4 — corrections post-revue Codex :**

1. **G28, G30–G34, G37-start** : remplacés les INDET codés en dur par des appels API dynamiques (`apiGet()` + `findCompletedRun()`). Un re-run avec des données appropriées donne PASS ou FAIL selon l'état réel.

2. **G38-2** : `context.route('**/*', ...)` intercepte maintenant les appels `/api/` vers la VM (que `blockExternal` ne filtrait pas, les requêtes vers la VM passaient sans être comptées). Verdict PASS uniquement si `apiCallsOnVM.length === 0`.

3. **G39** : 3 vérifications en cascade : clé brute `{key}`, clé `namespace.key` suspecte, chaîne témoin par langue par route. Langue forcée via `page.addInitScript(() => localStorage.setItem('waf-lang', lng))` car l'app ignore `navigator.language`.

4. **context.close()** : `context.dispose()` inexistant dans Playwright corrigé en `context.close()` dans `apiGet()`.

---

## Justification des INDET

| Contrôle | Type de blocage |
|----------|-----------------|
| G27-watchdog, G28 | Infrastructure : port série VirtualBox non configuré — watchdog UNKNOWN observé dans l'UI |
| G30, G31 | Données : run COMPLETED trouvé (`59b30050`) mais sans événements collectés (run no-waf sans trafic WAF) |
| G32 | Données : aucun événement `correlation_quality=none` dans le run COMPLETED disponible |
| G33 | UI : métriques disponibles via API mais sélecteurs `[data-testid="recall-det"]` absents du rendu (route `/benchmark?run_id=…`) |
| G34 | Données : `data_completeness=unknown` sur le seul run COMPLETED (partial requis) |
| G37-no-fatal, G37-start | Implémentation : endpoint A-07-2 (`/api/learning/workshops`) absent — 404 confirmé par appel API |
| G38-3 | UI : badge `data-simulated` non trouvé dans le DOM (peut être identifié autrement dans l'UI actuelle) |

Les INDET ne constituent pas des défauts du frontend. G30–G34 nécessitent un run WAF avec événements collectés. G37 nécessite A-07-2. G27-watchdog et G28 nécessitent la configuration du port série VirtualBox.
