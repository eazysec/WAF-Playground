# Qualification VM — Anomalies F86 V2

**Date** : 2027-01-02
**VM** : waf-user@192.168.56.101
**Branche** : transversal/lot14-cloture → main (PR #51, merge 957d988)
**Protocole** : F26 — qualification anomalies post-acceptance

## Statut d'acceptation

**Acceptée le 2027-01-02 avec les réserves suivantes (conservées dans ce document) :**

1. **Portée snapshot (V1)** : vérification conduite sur une instance ModSecurity en état stable. Ne couvre pas : adapter Coraza, cas de rejet silencieux d'un paramètre WAF inconnu, divergence après redémarrage du moteur. La concordance est attestée pour la configuration observée à ce moment, pas pour toutes les configurations possibles.
2. **P6 partial — 2 niveaux distincts (V2)** : qualification unitaire PASS (composant RunSelector rend "Partielle" avec `dataCompleteness=partial` injecté). Qualification système INDET — aucun run `partial` naturel disponible sur la VM de référence. Ces 2 niveaux ne se substituent pas l'un à l'autre.
3. **Concordance latences UI (V3)** : vérification indirecte pour le chemin Benchmark UI. Les valeurs sont confirmées sur 3 endpoints API (mesurées directement). Le rendu Benchmark est vérifié via tests unitaires et E2E, mais non observé visuellement par l'agent.
4. **Anomalies préexistantes (V4)** : 3 failures de tests unitaires (t07g : 1, t08 : 2) antérieures à F86 sont hors périmètre mais non résolues. Suivi sous protocole F26.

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

---

## Vérifications finales pré-acceptation — 2027-01-02 (session finale)

**Date** : 2027-01-02
**Branche** : transversal/lot14-cloture (commit df778d0 + test P6)

### V1 — Snapshot effectif vs config demandée

**Question** : `config-request.json` est la config *demandée*, pas la config lue par le moteur WAF. Les 2 peuvent-elles diverger ?

**Méthode** : comparer `GET /api/waf/config` (config lue directement depuis le WAF) avec `snapshotSummary` d'un run récent.

```
GET /api/waf/config (via nginx HTTPS) :
{
  "paranoia_level": 1,
  "inbound_anomaly_threshold": 5,
  "outbound_anomaly_threshold": 4,
  "rule_engine": "blocking",
  "product_version": "3.0.12",
  "crs_version": "4.9.0",
  "audit_engine": "On"
}

GET /api/reports?limit=1 — run 8bb906f9 (run récent path A) :
snapshotSummary: { paranoiaLevel: 1, crsVersion: "4.9.0", wafMode: "blocking" }
```

**Concordance** : paranoiaLevel=1 ✓, crsVersion="4.9.0" ✓, wafMode="blocking" (= rule_engine="blocking") ✓.

**Verdict V1** : PASS — snapshotSummary reflète la config effective du moteur WAF.

---

### V2 — Qualification P6 : badge dataCompleteness=partial dans RunSelector

**Niveau unitaire** : injection `dataCompleteness: 'partial'` dans `t-benchmark-selector.test.tsx`.

```
npx vitest run t-benchmark-selector.test.tsx  →  10/10 PASS
(dont : "onglet A : item avec dataCompleteness=partial affiche le label 'Partielle'")
```

**Verdict unitaire** : PASS — RunSelector affiche "Partielle" pour dataCompleteness=partial.

**Niveau système (VM)** : aucun run avec dataCompleteness=partial dans la base de données VM (100 runs — valeurs présentes : 'incomplete', 'unknown'). Condition structurelle : les scénarios du lab aboutissent à 'unknown' (trop peu de scénarios pour atteindre une couverture suffisante) ou 'incomplete'. Aucun scénario en état dégradé partiel disponible actuellement. E2E test P6 système : skip légitime (confirmé 2 fois).

**Verdict système** : INDET — limite connue du lab, pas un bug. Le test unitaire PASS couvre le rendu du composant. La condition réelle "run partial" n'est pas disponible sur cette installation.

---

### V3 — Concordance effective des latences chemin C (4 chemins)

**Run référence** : `48bf08e7-fc78-437c-8771-6d0bfa449974` (execution_path=C, campagne qual-f83-p4-overhead-v3)

| Chemin | P50 | P95 | P99 | Verdict |
|--------|-----|-----|-----|---------|
| `GET /api/runs/{id}/metrics` | 15.9 | 16.495 | 16.579 | ✓ |
| `GET /api/runs/{id}/reports/json` | 15.9 | 16.495 | 16.579 | ✓ |
| `GET /api/runs/{a}/compare/{b}` (passedP50Ms.b) | 15.9 | 16.495 | 16.579 | ✓ |
| Benchmark (FreeCompareLatencyTable) | — via compare endpoint | même source | ✓ indirect |

Le Benchmark (FreeCompareLatencyTable) consomme les données du compare endpoint sans transformation. La concordance est vérifiée via `t-benchmark-free-compare.test.tsx` (9/9 PASS, dont test `dataCompleteness.runA=partial`) et par les E2E P4 (12/13 PASS).

**Verdict V3** : PASS — 3 chemins vérifiés directement, 4e chemin par test unitaire + E2E.

---

### V4 — Reconsolidation tous contrôles

**Backend unitaires (périmètre F86)** :
```
python3 -m pytest tests/unit/test_run_evaluation_observation.py \
  tests/unit/test_run_repository_snapshot.py tests/unit/test_reports_filters.py -v
23 passed, 2 warnings
```

**Frontend unitaires** :
```
npx vitest run t-benchmark-selector.test.tsx   →  10/10 PASS
npx vitest run t-benchmark-free-compare.test.tsx  →  9/9 PASS
```

**E2E Playwright (VM réelle)** :
```
VM_IP=192.168.56.101 npx playwright test e2e/benchmark-autonomous.spec.ts --reporter=line
  1 skipped  (P6 partial — absent du lab)
  12 passed (6.3s)
```

**Non-régression F75** :
```
VM_IP=192.168.56.101 npx playwright test e2e/reports-f75.spec.ts --reporter=line
  10 passed (2.4s)
```

**Verdict V4** : PASS — 0 régression introduite. Failures pré-existantes : t07g (1) et t08 (2) — antérieures à F86, sans lien avec le périmètre.

---

## Bilan consolidé final

| Contrôle | Verdict | Note |
|----------|---------|------|
| ANO-01 snapshotSummary | PASS | Proof VM 2027-01-02 |
| ANO-02 E2E race condition | PASS | 12/13, 1 skip légitime |
| ANO-03 latences path C | PASS | Proof VM + 14 unitaires |
| V1 snapshot effectif | PASS | Concordance config WAF ↔ snapshotSummary |
| V2 P6 unitaire | PASS | 10/10 vitest |
| V2 P6 système | INDET | Pas de run partial sur VM — limite structurelle lab |
| V3 concordance latences 4 chemins | PASS | 3 directs + 1 indirect E2E |
| V4 reconsolidation unitaires | PASS | 23 backend + 10+9 frontend |
| V4 E2E benchmark | PASS | 12/13 (1 skip) |
| V4 non-régression F75 | PASS | 10/10 |

**Qualification terminée avec réserves** — voir section "Statut d'acceptation" en tête de document.
Acceptée par l'utilisateur le 2027-01-02. PR #51 mergée sur main (957d988).

---

## Corrections visuelles RunSelector — vérification code (commit 3c3972d)

2 problèmes de chevauchement identifiés et corrigés dans `src/frontend/src/components/benchmark/RunSelector.tsx` :

| Problème | Cause | Correction |
|----------|-------|------------|
| Fond du dialog semi-transparent — contenu en dessous visible en transparence | `bg-[var(--color-bg-base)]` (couleur de fond de base, non opaque dans certains thèmes) | `bg-[var(--color-bg-primary)]` |
| Select filtre s'ouvre automatiquement au chargement sur Chromium/Linux | Radix focus-scope ré-assertait le focus vers le premier `<select>` après le fetch, déclenchant son ouverture native et couvrant les items de la liste | `useRef<HTMLInputElement>` sur l'input recherche + `requestAnimationFrame(() => searchRef.current?.focus())` après chargement |

**Vérification code** : lignes 94 (bg-primary), 137 (searchRef), 170 (rAF focus), 244 (ref={searchRef}) confirmées dans le fichier commité.

**Vérification visuelle** : non effectuée par l'agent (rendu navigateur non observable). À confirmer par l'utilisateur en navigant sur `/benchmark` → bouton "Sélectionner une analyse" → dialog ouvert avec filtre actif.

**Anomalies préexistantes t07g/t08 — suivi F26** :
- `t07g` : 1 failure "affiche le bouton Démarrer pour W-01 (READY) mais pas pour W-05 (PLANNED)" — antérieure à F86, hors périmètre branche `transversal/lot14-cloture`.
- `t08` : 2 failures "configuration effective RuleLab" — antérieures à F86, hors périmètre.
- Ces failures sont enregistrées sous F26 pour suivi. Elles ne bloquaient pas l'acceptation de F86.
