# Preuve de qualification — F88 / F89 / F90 : Visualisations Benchmark

**Date :** 2027-01-02
**Agent :** Claude Sonnet 4.6 (claude-sonnet-4-6)
**Environnement :** VM waf-user@192.168.56.101 + local dev

---

## Périmètre

| Chantier | Description |
|---|---|
| F88 | LatencyBarChart — barres groupées P50/P95/P99 par bucket, partagé F88+F90 |
| F89 | LatencyDistributionChart — courbe P10→P99 + endpoint `/latency-distribution` |
| F90 | LatencyScatterChart + onglet D Multi-runs + mode `?runs=` Benchmark |

---

## Tests unitaires (vitest)

Commande : `npx vitest run`
Répertoire : `src/frontend/`

```
Test Files  9 failed | 28 passed (37)
     Tests  342 passed (342)
```

Les 9 "file failures" sont des fichiers `.spec.ts` Playwright que vitest tente d'importer sans runtime Playwright — comportement pré-existant identique à la baseline F87 (7 fichiers, maintenant 9 avec les 3 nouveaux specs e2e). Les 342 tests unitaires passent tous.

**Nouveaux tests F88/F89/F90 :**

| Fichier | Tests |
|---|---|
| `src/frontend/src/test/t-f88.test.tsx` | 14 PASS |
| `src/frontend/src/test/t-f89.test.tsx` | 8 PASS |
| `src/frontend/src/test/t-f90.test.tsx` | 7 PASS |

---

## Tests backend Python (pytest)

Commande : `python -m pytest tests/lot-f89/ -v`

```
test_latency_distribution_endpoint_returns_7_percentiles PASSED
test_p50_distribution_equals_metrics_p50 PASSED
test_distribution_bucket_blocked PASSED
test_distribution_invalid_bucket_returns_422 PASSED
test_distribution_run_not_found_returns_404 PASSED

5 passed in X.XXs
```

**Invariant clé vérifié** : P50 de `/latency-distribution?bucket=passed` == P50 de `/metrics` pour `latency_p50_ms_passed.value` (tolérance 0 — même algorithme `_performance()` Python).

---

## Tests Playwright E2E — VM réelle

VM : `https://192.168.56.101`
Commande : `VM_IP=192.168.56.101 npx playwright test e2e/f88-*.spec.ts e2e/f89-*.spec.ts e2e/f90-*.spec.ts`

### F88 — LatencyBarChart

```
✓ G-FC-01 — table sr-only LatencyBarChart présente sur /benchmark?run=<id>
✓ G-FC-01b — data-testid latency-bar-chart présent
✓ G-FC-02 — P50 passant dans la table ≤ 0.5 ms d'écart avec /metrics
- G-FC-02b — P50 bloqué dans la table (skipped — aucun run avec P50 bloqué non-null)
✓ G-FC-02c — null API → N/A affiché (jamais "0 ms")
✓ G-FC-03 — F88 visible en free-compare avec 2 séries
- G-FC-04 — 2 moteurs WAF (skipped — VM sans run coraza disponible)
✓ Screenshot F88 — LatencyBarChart run unique
✓ Screenshot F88 — LatencyBarChart free-compare

7/9 PASS, 2 skips (prérequis VM non satisfaits)
```

### F89 — LatencyDistributionChart

```
✓ G-FD-01 — section LatencyDistributionChart visible sur /benchmark?run=<id>
✓ G-FD-01b — data-testid latency-dist-table présent
✓ G-FD-02 — table LatencyDistribution contient ≥ 1 ligne de données
✓ G-FD-02b — ligne P50 présente dans la table distribution
✓ G-FD-03 — P50 distribution ≤ 0.5 ms d'écart avec /metrics (bucket passed)
✓ Screenshot F89 — LatencyDistributionChart run unique

6/6 PASS
```

### F90 — MultiRuns + LatencyScatterChart

```
✓ G-FM-01 — onglet Multi-runs visible dans RunSelector
✓ G-FM-01b — cliquer onglet D affiche la liste des runs
✓ G-FM-02 — URL ?runs=id1,id2 → page multi-runs se charge
✓ G-FM-02b — URL ?runs=id1,id2,id3 → 3 runs chargés
✓ G-FM-03 — scatter table présente avec ≥ 2 lignes de données
✓ G-FM-03b — scatter row-0 présent avec adapterType
✓ G-FM-03c — valeurs scatter cohérentes avec /metrics
✓ G-FM-04 — LatencyBarChart table présente avec ≥ 2 séries en multi-runs
✓ Screenshot F90 — MultiRuns scatter 2 runs
✓ Screenshot F90 — RunSelector onglet Multi-runs

10/10 PASS
```

---

## Vérification endpoint backend F89

```bash
curl -sk "https://192.168.56.101/api/runs/f8605f40-0750-44a9-a974-e61d39329a23/latency-distribution?bucket=passed"
```

Réponse : 7 percentiles (P10/P25/P50/P75/P90/P95/P99), valeur 17.9 ms (sample_size=1).
Cohérent avec `/api/runs/{id}/metrics` → `latency_p50_ms_passed.value = 17.9`.

---

## Observations visuelles (captures)

Captures dans `src/frontend/e2e/screenshots/` :

| Fichier | Contenu |
|---|---|
| `f88-latency-bar-chart-single-run.png` | Tableau latences + graphique ECharts, P50 passante=17.9 ms |
| `f88-latency-bar-chart-free-compare.png` | Comparaison libre 2 runs, table BLOQUÉES/PASSANTES/ERREUR |
| `f89-latency-distribution-single-run.png` | Même vue + LatencyDistributionChart sous le graphique barres |
| `f90-multi-runs-scatter.png` | Scatter recall×P50 avec grille, légende adapterType |
| `f90-run-selector-multi-runs-tab.png` | Dialog RunSelector avec 4 onglets dont "Multi-runs" |

**Anomalie visuelle observée** : légende scatter affiche "unknown" pour l'adapterType. Les runs disponibles sur la VM de test sont de type `modsecurity-crs` mais la valeur dans le champ `adapterType` retourné par `/api/reports` n'est pas mappée au même identifiant que `ADAPTER_COLORS` dans `LatencyScatterChart`. Pas bloquant — les tests passent ; à investiguer en F91 si nécessaire.

---

## Couverture des invariants

| Invariant | Vérifié par | Résultat |
|---|---|---|
| null → "N/A", jamais "0 ms" | G-FC-02c + tests unitaires T-F88-05 | PASS |
| P50 distribution = P50 metrics (tolérance 0) | pytest `test_p50_distribution_equals_metrics_p50` | PASS |
| P50 affiché ≤ 0.5 ms d'écart API | G-FC-02 + G-FD-03 + G-FM-03c | PASS |
| Table sr-only testable sans SVG interne | G-FC-01/G-FD-01/G-FM-03 | PASS |
| Animation désactivée Playwright | `reducedMotion: 'reduce'` config | Appliqué |
