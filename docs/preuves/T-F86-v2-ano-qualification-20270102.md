# Qualification VM — Anomalies F86 V2

**Date** : 2027-01-02
**VM** : waf-user@192.168.56.101
**Branche** : transversal/lot14-cloture
**Protocole** : F26 — qualification anomalies post-acceptance

---

## ANO-01 — snapshotSummary toujours null

### Cause racine

`run_repository.py::transition_to_adapter_ready()` lisait `os.environ.get("WAF_CONFIG_DATA", "{}")`.
`WAF_CONFIG_DATA` n'est défini nulle part dans le projet : le snapshot était toujours créé avec
`config_data="{}"`, et `_snapshot_summary()` retournait `{paranoiaLevel: null, crsVersion: null, wafMode: null}`.

### Impact transversal identifié

1. **Reproductibilité** : impossible de connaître la config WAF d'un run archivé.
2. **Comparabilité** : `_conditions()` retourne un dict tout-null → `comparability=not_comparable` pour toutes les paires.
3. **Benchmark RunSelector** : `paranoiaLevel` et `wafMode` affichés null.
4. **F85** : runs lancés après une modification dynamique (POST /api/waf/config) ne capturaient pas la nouvelle config.

### Correction

| Fichier | Changement |
|---|---|
| `src/backend/infrastructure/repositories/run_repository.py` | Signature `transition_to_adapter_ready(id, config_data="{}")` — env var supprimée |
| `src/backend/api/routers/waf_config.py` | Ajout `read_current_waf_config_data()` : appelle `adapter.config_read()` (lit overlay `config-request.json`) |
| `src/backend/api/routers/experiments.py` | 3 call sites mis à jour |
| `src/backend/api/routers/playground.py` | 3 call sites mis à jour |
| `tests/unit/test_run_repository_snapshot.py` | 4 tests TDD RED→GREEN |

### Preuve VM

```
POST /api/playground/shots  →  run_id: 8bb906f9-43a0-46ea-ac02-248093a0779c

GET /api/reports?limit=1
{
  "runId": "8bb906f9-43a0-46ea-ac02-248093a0779c",
  "snapshotSummary": {
    "paranoiaLevel": 1,
    "crsVersion": "4.9.0",
    "wafMode": "blocking"
  }
}
```

**Verdict** : PASS — snapshotSummary non-null pour tout nouveau run.

---

## ANO-02 — Tests E2E RunSelector : race condition + testid mismatch

### Cause racine

2 défauts distincts :

1. **Mismatch testid** : le test cherchait `[aria-label*="adapter" i]` ; le select a `aria-label="Filtrer par moteur"` (mot "adapter" absent).
2. **Race condition** : `{!loading && !error && ...}` masquait le contenu du RunSelector pendant le fetch `GET /api/reports?limit=100`. Le test interagissait avant la fin du chargement.

### Correction

| Fichier | Changement |
|---|---|
| `src/frontend/src/components/benchmark/RunSelector.tsx` | Ajout `data-testid="run-selector-loaded"` sur le wrapper de contenu + `data-testid="filter-adapter-type"` sur le select du filtre |
| `src/frontend/e2e/benchmark-autonomous.spec.ts` | `openRunSelector()` attend `[data-testid="run-selector-loaded"]` avant interaction ; sélecteur filtre mis à jour vers `[data-testid="filter-adapter-type"], [aria-label="Filtrer par moteur"]` |

### Preuve VM

```
VM_IP=192.168.56.101 npx playwright test e2e/benchmark-autonomous.spec.ts --reporter=line

Running 13 tests using 1 worker
  1 skipped   (P6 dataCompleteness=partial — absent du lab, skip légitime)
  12 passed (6.9s)
```

**Verdict** : PASS — 12/13 PASS, 0 FAIL.

---

## ANO-03 — Latences null pour execution_path=C

### Cause racine

`_observation()` dans `run_evaluation.py` forçait `perf_action_val = ""` pour `execution_path in ("B", "C")`.
La valeur vide n'est pas une clé du dictionnaire `buckets` dans `metrics_engine` → les latences du path C
n'étaient pas classifiées et n'entraient pas dans le calcul des percentiles.

**Défaut secondaire découvert à la qualification** : 3 endpoints HTTP (`run_metrics`, `run_verdicts`, `run_report`)
et `_scenario_measurements` appelaient `_evaluate_persisted_run` / `_observation` **sans** passer
`execution_path`. Le fix initial dans `run_evaluation.py` n'était donc pas appliqué à ces endpoints.
Seuls `/experiments/{id}/metrics` et `/runs/{a}/compare/{b}` passaient déjà `execution_path` correctement.

### Correction

| Fichier | Changement |
|---|---|
| `src/backend/services/run_evaluation.py` | `perf_action_val = "allowed" if execution_path == "C" else ""` |
| `src/backend/api/routers/observability.py` | `run_metrics` : pass `execution_path=run.execution_path` ; `run_verdicts` : charge `run` + pass `execution_path` ; `run_report` : pass `execution_path` ; `_scenario_measurements` : paramètre `execution_path` + propagé au call site dans `experiment_comparability` |
| `tests/unit/test_run_evaluation_observation.py` | 10 tests TDD RED→GREEN |

### Preuve VM (rétroactive — run existant)

```
GET /api/runs/48bf08e7-fc78-437c-8771-6d0bfa449974/metrics
(run execution_path=C, campagne qual-f83-p4-overhead-v3)

metrics.performance:
  latency_p50_ms_passed:  { value: 15.9,   sample_size: 4 }
  latency_p95_ms_passed:  { value: 16.495, sample_size: 4 }
  latency_p99_ms_passed:  { value: 16.579, sample_size: 4 }
```

**Verdict** : PASS — latences non-null sur run existant path C, sans nouveau run.

---

## Bilan unit tests

```
python3 -m pytest tests/unit/test_run_evaluation_observation.py tests/unit/test_run_repository_snapshot.py -v
14 passed, 1 warning in 0.76s
```

---

## État stack VM post-déploiement

```
docker compose ps  →  waf-backend: healthy, waf-frontend-nginx: healthy
GET /api/reports   →  200
GET /api/scenarios →  200
```
