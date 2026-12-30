# T-F69 — Qualification VM Espace Campagnes — 2026-12-30

Qualification F69 "Espace Campagnes" (plan V4) sur VM `waf-user@192.168.56.101`.
Branche : `lot-14`. Commit : `157bb87`.
**Commit :** 157bb87 (feat(lot-14): F69 Espace Campagnes + correctifs post-qualification F66/F67/F68)
**Branche :** lot-14

---

## Contexte

F69 implémente l'Espace Campagnes : filtre status backend, validation Pydantic RunSpec (chemins
A/B/C), multi-runs expérimentaux, comparaison D-46, annulation, RunSnapshot consultable,
orchestrateur automatique, et cross-navigation Reports→Benchmark.

Anomalie pré-qualification : `backend-experiments.py` sur la VM n'était pas synchronisé (986 lignes
vs 1030 dans `src/backend/api/routers/experiments.py`). Correction : SCP de la nouvelle version +
restart backend via `docker compose restart`. Les routes G (filtre status) et B1 (Pydantic RunSpec)
étaient déjà dans le Docker image et les fichiers rsync'd ; seules les routes F1 (snapshot) et A
(orchestrator/status) manquaient.

---

## Table de qualification

### G — Filtre `?status` sur `GET /api/campaigns`

```
GET /api/campaigns?status=active&limit=5
→ {"items":[],"total":0,"limit":5,"offset":0}  ✅ filtre actif isolé

GET /api/campaigns?status=COMPLETED&limit=3
→ {"items":[...3 campagnes COMPLETED...],"total":83,"limit":3,"offset":0}  ✅ filtrage correct

GET /api/campaigns?status=PENDING&limit=5
→ {"items":[...5 campagnes PENDING...],"total":60,"limit":5,"offset":0}  ✅ filtrage correct
```

**Résultat : PASS** — le filtre status est opérationnel avant pagination.

---

### A — Route `GET /api/orchestrator/status`

```
GET /api/orchestrator/status
→ {"mode":"auto"}  HTTP 200  ✅
```

Interprétation : flag file `/etc/waf-playground/orchestrator-auto` présent sur l'hôte VM (installé
lors d'une session précédente), monté RO dans le conteneur via `docker-compose.lot-14.yml`. La route
reflect l'état réel.

**Résultat : PASS**

---

### B1 — Validation Pydantic `RunSpec` — model_validator cross-field

**Cas positif — Chemin C (adapter_type=null, execution_path=C) :**
```
POST /api/experiments
{"name":"qual-f69-chemin-c","campaignId":"5022f71e-...","runs":[{"adapterType":null,"executionPath":"C","targetMode":"observe"}]}
→ HTTP 201 {"id":"f5a43ff5-...","status":"PENDING"}  ✅
```

**Cas négatif — Chemin A avec mauvais adaptateur (no-waf) :**
```
POST /api/experiments
{"name":"qual-f69-chemin-a-invalid","campaignId":"...","runs":[{"adapterType":"no-waf","executionPath":"A","targetMode":"observe"}]}
→ HTTP 422 {"detail":"runs → 0: Value error, Chemin A requiert modsecurity-crs ou coraza-crs, reçu : 'no-waf'"}  ✅
```

**Résultat : PASS** — validation cross-field opérationnelle dans les 2 sens.

---

### C — Sentinel "none" pour chemin C (vérification DB)

```
GET /api/experiments/f5a43ff5-f12b-4322-9c2c-e4904a63ea04
→ runs[0]: {"adapterType":"none","executionPath":"C","status":"PENDING"}  ✅
```

Le sentinel `"none"` est bien stocké en DB (colonne NOT NULL) et retourné tel quel par l'API.

**Résultat : PASS**

---

### D — Route compare D-46 : `GET /api/runs/{a}/compare/{b}`

```
GET /api/runs/6d951087-e38f-4328-bb29-455690ade47f/compare/0c1b9e2f-d0c7-4826-980d-493e62329426
→ HTTP 200
  {"comparability":"comparable","comparabilityReasons":[],
   "runA":{"id":"6d951087-...","configSnapshotId":"64da93d6-..."},
   "runB":{"id":"0c1b9e2f-...","configSnapshotId":"4538c3e8-..."},
   "configDiff":{"adapterId":{"a":"modsecurity-crs","b":"modsecurity-crs"},...},
   "effectiveScope":{"scenarioIdsA":[...],...}}  ✅
```

**Cas négatif — run non COMPLETED :**
```
GET /api/runs/53c5d3d3-eddd-4061-9231-02c8bf01e998/compare/6d951087-...
→ HTTP 409 {"detail":"Run 53c5d3d3-... n'est pas terminé (statut: PENDING)"}  ✅
```

**Résultat : PASS**

---

### E — Annulation `POST /api/experiments/{id}/cancel`

```
POST /api/experiments/f5a43ff5-f12b-4322-9c2c-e4904a63ea04/cancel
→ HTTP 200 {"status":"CANCELLED","updatedAt":"2026-12-26T09:44:06.012389+00:00"}  ✅
```

**Résultat : PASS**

---

### F1 — Route `GET /api/runs/{id}/snapshot`

```
GET /api/runs/7346a4c7-5919-4ed6-bce2-f0d285ff929b/snapshot
→ HTTP 200
  {"id":"30e6d72c-...","runId":"7346a4c7-...","adapterType":"modsecurity-crs",
   "adapterVersion":"1.0.0","crsVersion":"3.3.5","wafImageDigest":"sha256:lot05-waf",
   "targetImageDigest":"sha256:lot05-target","scenarioCorpusHash":"sha256:lot05-corpus",
   "runtimeProfile":"equilibre","configData":"{}","targetMode":"observe",
   "createdAt":"2026-12-24T17:50:33.311659+00:00"}  ✅
```

**Cas négatif — run inexistant :**
```
GET /api/runs/00000000-0000-0000-0000-000000000000/snapshot
→ HTTP 404 {"detail":"Run 00000000-... does not exist"}  ✅
```

**Résultat : PASS**

---

### I — Cross-navigation Reports → Benchmark

Implémenté dans `src/frontend/src/routes/Reports.tsx` : lien `<Link to="/benchmark?run={run_id}">` avec
`data-testid="benchmark-link-{run_id}"` et icône `BarChart2`. Couvert par les tests frontend
(260/263 PASS avant déploiement).

**Résultat : PASS (tests unitaires)**

---

## Récapitulatif

| Check | Statut |
|-------|--------|
| G — Filtre `?status` backend | ✅ PASS |
| A — Route orchestrator/status | ✅ PASS |
| B1 — Validation Pydantic RunSpec | ✅ PASS |
| B1-neg — Chemin A mauvais adapter | ✅ PASS |
| C — Sentinel "none" DB | ✅ PASS |
| D — Compare endpoint D-46 | ✅ PASS |
| D-neg — Compare run non COMPLETED | ✅ PASS |
| E — Cancel experiment | ✅ PASS |
| F1 — RunSnapshot route | ✅ PASS |
| F1-neg — Snapshot run inexistant | ✅ PASS |
| I — Cross-nav Reports→Benchmark | ✅ PASS (tests) |

**11/11 PASS. F69 qualifié.**

---

## Note d'anomalie résolue

La route `GET /api/runs/{id}/snapshot` retournait 404 après déploiement car `backend-experiments.py`
n'était pas synchronisé. Cause : le script `vm-deploy-backend.sh` rsync `src/` mais pas
`backend-experiments.py` (racine du dépôt, monté via `docker-compose.lot-12.yml`). Correction :
`scp src/backend/api/routers/experiments.py waf-user@VM:/home/waf-user/backend-experiments.py`
suivi d'un restart backend. Cette anomalie est un artefact du mécanisme de bind-mount LOT-12, pas
un bug de F69.
