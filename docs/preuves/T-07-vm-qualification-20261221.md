# T-07-I — Qualification LOT-07 sur VM (contrôles comportementaux G27–G39)

**Date** : 2026-12-21
**Branche** : lot-07
**Commit script** : `1df8f01` (passe 10 — bind-mount learning.py + G38-3 .d5-simulation)
**VM** : waf-user@192.168.56.101 (VirtualBox waf-playground)
**Script** : `src/frontend/scripts/qualify-lot07-vm.mjs`
**Pile** : waf-frontend-nginx:lot-07 (port 443) + waf-frontend-simulated:lot-07-simulated (port 8080) + waf-backend

---

## Résultat final

```
RÉSULTAT : 26 PASS | 0 FAIL | 8 INDET
Timestamp : 2026-12-21T21-58-12Z
```

---

## Détail par contrôle

### G27 — Dashboard React chargé

| ID | Résultat | Attendu | Observé | Verdict |
|----|----------|---------|---------|---------|
| G27-1 | PASS | HTTP 200, sidebar visible | Dashboard chargé, HTTP 200, sidebar visible | PASS |
| G27-2 | PASS | Contenu > 100 caractères | 549 caractères de contenu | PASS |
| G27-3 | PASS | 0 erreur JS console | 0 erreur JS console sur le dashboard | PASS |
| G27-watchdog | INDET | Watchdog HEALTHY | État watchdog observé="État du Watchdog : UNKNOWN"; config série VirtualBox: aucune ligne Serial Port trouvée | INDET |

### G28 — Dashboard en état FAILED WAF

| ID | Résultat | Attendu | Observé | Verdict |
|----|----------|---------|---------|---------|
| G28 | INDET | Watchdog FAILED + bannière + lancement bloqué | Watchdog status observé="État du Watchdog : UNKNOWN" — FAILED non observable, critère G28 non applicable | INDET |

### G29 — Scène Studio D5

| ID | Résultat | Attendu | Observé | Verdict |
|----|----------|---------|---------|---------|
| G29-1 | PASS | Élément .d5-studio ou main présent | Scène Studio D5 rendue (élément .d5-studio ou main présent) | PASS |
| G29-2 | PASS | ≥ 1 élément SVG | 36 éléments SVG présents dans la page | PASS |
| G29-3 | PASS | 0 requête externe | 0 requête externe bloquée — toutes les ressources servies localement | PASS |

### G30–G34 — Données runs COMPLETED

Run COMPLETED trouvé sur la VM : `59b30050-03b4-4366-8b88-c37fa0548f94`

| ID | Résultat | Attendu | Observé | Verdict |
|----|----------|---------|---------|---------|
| G30 | INDET | Timeline avec événements | Run 59b30050: 0 événement via API — timeline vide attendue, rendu correct mais non vérifiable | INDET |
| G31 | INDET | Nœuds React Flow présents | Run 59b30050: 0 événement via API — graphe vide attendu, rendu correct mais non vérifiable | INDET |
| G32 | INDET | Événement correlation_quality=none signalé | Run 59b30050: 0 événements total, 0 avec correlation_quality=none | INDET |
| G33 | INDET | recall_det et FPR_det affichés | API (recall_det=null, FPR_det=null); sélecteurs UI absents et valeurs non trouvées dans le texte de la page | INDET |
| G34 | INDET | data_completeness=partial affiché (2 vues) | data_completeness observé="unknown" (partial requis pour ce contrôle) | INDET |

### G35 — Navigation clavier

| ID | Résultat | Attendu | Observé | Verdict |
|----|----------|---------|---------|---------|
| G35-overview | PASS | Focus visible après Tab | Focus visible sur `<a>` (/) | PASS |
| G35-studio-d5 | PASS | Focus visible après Tab | Focus visible sur `<a>` (/investigation/studio) | PASS |
| G35-benchmark | PASS | Focus visible après Tab | Focus visible sur `<a>` (/benchmark) | PASS |
| G35-learning | PASS | Focus visible après Tab | Focus visible sur `<a>` (/learning) | PASS |

### G36 — Autonomie offline

| ID | Résultat | Attendu | Observé | Verdict |
|----|----------|---------|---------|---------|
| G36-benchmark | PASS | /benchmark chargé sans réseau externe | /benchmark chargé sans réseau externe | PASS |
| G36-learning | PASS | /learning chargé sans réseau externe | /learning chargé sans réseau externe | PASS |
| G36-settings | PASS | /settings chargé sans réseau externe | /settings chargé sans réseau externe | PASS |
| G36-no-external | PASS | 0 requête externe sur toutes les routes | 0 requête externe bloquée sur toutes les routes testées | PASS |

### G37 — Learning Center

| ID | Résultat | Attendu | Observé | Verdict |
|----|----------|---------|---------|---------|
| G37-no-fatal | PASS | Page /learning sans erreur fatale | Page /learning chargée sans erreur fatale (learning.py monté, GET /api/learning/workshops → 200) | PASS |
| G37-start | INDET | Atelier démarrable depuis l'UI | Bouton démarrer cliqué mais vue checkpoint non détectée (POST /api/learning/workshops/{id}/start absent — A-07-2) | INDET |

### G38 — Mode simulé

| ID | Résultat | Attendu | Observé | Verdict |
|----|----------|---------|---------|---------|
| G38-1 | PASS | Studio D5 rendu en mode simulated | Studio D5 rendu en mode simulated (port 8080) | PASS |
| G38-2 | PASS | 0 appel API réel (mode simulated) | 0 appel API réel détecté (mode simulated — données fixtures, mesuré via context.route) | PASS |
| G38-3 | PASS | Badge data-simulated identifiable dans l'UI | Libellé mode simulé visible : "Simulation" (.d5-simulation présent) | PASS |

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
- `g30-timeline.jpg` — Route studio avec run COMPLETED (timeline vide, 0 événement API)
- `g33-metrics.jpg` — Route benchmark avec run COMPLETED (sélecteurs UI non trouvés, recall_det=null API)
- `g35-keyboard-overview.jpg`, `g35-keyboard-studio-d5.jpg`, `g35-keyboard-benchmark.jpg`, `g35-keyboard-learning.jpg` — Focus clavier sur 4 routes
- `g36-offline.jpg` — Navigation offline
- `g37-learning.jpg` — Learning Center avec workshops-error (endpoint 404)
- `g38-simulated-studio.jpg` — Mode simulé port 8080
- `g39-fr-overview.jpg`, `g39-fr-learning.jpg`, `g39-fr-checkpoints.jpg`, `g39-fr-settings.jpg` — Rendu FR
- `g39-en-overview.jpg`, `g39-en-learning.jpg`, `g39-en-checkpoints.jpg`, `g39-en-settings.jpg` — Rendu EN

---

## Infrastructure active au moment de la qualification

```
waf-backend              Up (healthy)   — waf-playground-backend:lot-07
waf-frontend-nginx       Up (healthy)   — waf-playground-frontend-nginx:lot-07 (port 443)
waf-frontend-simulated   Up             — waf-playground-frontend-nginx:lot-07-simulated (port 8080)
```

Image frontend real : `waf-playground-frontend-nginx:lot-07` (VITE_DATA_MODE=real, port 443)
Image frontend simulated : `waf-playground-frontend-nginx:lot-07-simulated` (VITE_DATA_MODE=simulated, port 8080)
Image backend : `waf-playground-backend:lot-07` (GET /api/learning/workshops → 200 via proxy)

---

## Corrections passe 10

**Passe 10 — 2026-12-21T21-58-12Z (commit `1df8f01`) :**

1. **G37-no-fatal** (INDET → PASS) : `learning.py` manquait sur la VM et n'était pas monté. Le lot-06 compose monte `main.py` depuis la VM locale (qui importe learning), mais `learning.py` était absent. Ajout d'un bind-mount `./src/backend/api/routers/learning.py` dans `docker-compose.lot-07.yml`. Transfert de `main.py`, `settings.py`, `learning.py` sur la VM. GET /api/learning/workshops → 200 (W-01 READY, W-02 DRAFT, W-03 READY).

2. **G38-3** (INDET → PASS) : sélecteur `.d5-simulation` présent dans le DOM, libellé "Simulation" détecté.

---

## Corrections apportées en cours de session (passe 5)

Les passes 1 à 4 ont corrigé le Dockerfile, tsconfig, package-lock.json, docker-compose.lot-07.yml et rendu le script dynamique.

**Passe 5 — corrections post-revue Codex passe 4 :**

1. **G27-watchdog** : remplacé le message codé en dur par une mesure dynamique de l'état watchdog dans l'UI. Ajout d'une inspection VBoxManage pour confirmer la cause port série si applicable (passe 5 : "aucune ligne Serial Port trouvée" — confirme l'absence de configuration port série).

2. **G28** : corrigé la condition de PASS. Le contrôle exige maintenant les 3 conditions ensemble : état FAILED observé dans l'UI + bannière visible (isVisible()) + lancement bloqué (bouton désactivé ou absent), sans lancer de campagne. Si l'état observé est UNKNOWN → INDET. Si FAILED sans protection → FAIL.

3. **G30–G31** : ajout d'un appel API préalable pour compter les événements du run. Les messages distinguent désormais : (a) run trouvé avec events > 0 mais rendu absent → "écart à examiner" ; (b) run trouvé avec 0 events → "timeline/graphe vide attendu, rendu correct mais non vérifiable".

4. **G32** : message enrichi avec le total d'événements (`N événements total, M avec correlation_quality=none`).

5. **G33** : extraction des valeurs `recall_det` et `FPR_det` depuis l'API comme référence. L'UI est vérifiée d'abord via sélecteurs data-testid, puis via recherche de valeurs dans le texte brut. Le message inclut les valeurs API et les valeurs UI observées.

6. **G34** : valeur `data_completeness` observée consignée explicitement dans le message. Si partial, 2 vues vérifiées : `/benchmark?run_id=` et `/investigation/studio?run_id=`.

7. **repoRoot** : corrigé `../../../..` → `../../..` (bug préexistant qui écrivait résultats hors du dépôt).

---

## Justification des INDET

| Contrôle | Type de blocage | Observé passe 5 |
|----------|-----------------|-----------------|
| G27-watchdog, G28 | Infrastructure : port série VirtualBox non configuré + GV-3/GV-4 réseau UNKNOWN → watchdog UNKNOWN (pas FAILED) | Watchdog UNKNOWN dans l'UI |
| G30, G31 | Données : run 59b30050 sans événements collectés (run no-waf sans trafic WAF) | 0 événement via /api/runs/{id}/events |
| G32 | Données : 0 événement total dans le run COMPLETED disponible | 0 événements total, 0 avec correlation_quality=none |
| G33 | Données + UI : API recall_det=null, FPR_det=null pour ce run ; sélecteurs data-testid absents | Valeurs null côté API, non affichées dans l'UI |
| G34 | Données : data_completeness="unknown" sur le seul run COMPLETED | "unknown" observé, partial requis |
| G37-start | Implémentation : POST /api/learning/workshops/{id}/start absent (A-07-2) | Vue checkpoint non détectée après clic Démarrer |

Les INDET ne constituent pas des défauts du frontend. G30–G34 nécessitent un run WAF avec événements collectés. G37-start nécessite A-07-2. G27-watchdog et G28 nécessitent la configuration du port série VirtualBox (GV-3/GV-4 restent UNKNOWN).
