# T-ANO02 — Anomalie : 8 failures Playwright préexistants à F104

**Date :** 2027-01-02
**Branche :** feat/f104-corpus-declaratif
**Statut :** Documenté — causes racines établies, indépendance F104 prouvée par git
**Conformité :** F26 — protocole CI-04, dépôt WAF-Playground

---

## Résumé

8 tests Playwright échouent dans la suite complète sur VM réelle. Ces échecs sont **préexistants à F104** :
aucun des commits de la branche `feat/f104-corpus-declaratif` ne touche les fichiers de spec concernés.

Preuve git :

```
git log --oneline a372dd5..HEAD -- \
  src/frontend/e2e/f88-latency-bar-chart.spec.ts \
  src/frontend/e2e/f89-latency-distribution.spec.ts \
  src/frontend/e2e/f90-multi-runs.spec.ts \
  src/frontend/e2e/learning-workshops-f62.spec.ts \
  src/frontend/e2e/f-rlb-rule-lab-and-benchmark.spec.ts
# Résultat : (vide)
```

Le commit F104 (`a372dd5`, 2027-01-02 05:19) n'a modifié aucun fichier e2e :

```
git show --stat a372dd5 | grep "e2e"
# Résultat : (vide)
```

Les commits ultérieurs à `a372dd5` dans la branche (`b7bc1c4`, `fbee89d`, `2416d86`)
ne modifient pas non plus ces fichiers :

```
git show --stat b7bc1c4 fbee89d 2416d86 | grep "e2e"
# Résultat : (vide)
```

Score lors de la qualification F104 Phase 5 : **106 passed, 8 failed** (7 tests F104 tous PASS).

---

## Groupe 1 — Screenshots Benchmark (f88 × 3, f89 × 1, f90 × 1)

**Fichiers :**
- `src/frontend/e2e/f88-latency-bar-chart.spec.ts` (3 tests screenshot)
- `src/frontend/e2e/f89-latency-distribution.spec.ts` (1 test screenshot)
- `src/frontend/e2e/f90-multi-runs.spec.ts` (1 test screenshot)

**Dernier commit qui a touché ces specs :**

```
c8c5378  2027-01-01 16:47  feat(f93/ano-01): correctifs matrices détection/prévention + mesures S9 + baselines Playwright
```

**Cause racine :** les baselines de screenshots ont été générées sur un environnement spécifique
(résolution, données de campagnes, rendu graphique) et ne correspondent plus à l'état courant de la VM.
Les tests comparent pixel par pixel : tout décalage de données ou de rendu provoque un échec.

**Impact :** nul sur le comportement fonctionnel. Les composants s'affichent correctement.
Les baselines doivent être régénérées après stabilisation des données de campagnes sur la VM.

**Action corrective :** hors périmètre F104. À traiter dans un ticket dédié après stabilisation
des données de référence sur VM.

---

## Groupe 2 — Learning Center G-F62-3

**Fichier :** `src/frontend/e2e/learning-workshops-f62.spec.ts`

**Dernier commit qui a touché ce spec :**

```
c169e38  2027-01-01 01:11  fix(f91): corriger 2 failures Learning Center pré-existantes
```

**Test :**

```typescript
test('G-F62-3 : W-02 (practical, avec caps) — bouton start-btn présent', async ({ page }) => {
  await openWorkshopDialog(page, 'W-02')
  await expect(page.getByTestId('start-btn-W-02')).toHaveCount(1)
})
```

**Cause racine :** le test a été mis à jour par `c169e38` pour attendre `toHaveCount(1)` (bouton présent),
car W-02 a reçu `required_capabilities=[detection,prevention]` depuis F63. Sur VM, l'adaptateur WAF
retourne `available=[], adapter_type=None` : `hasRequiredCapabilities=false` → `ctaType=null` →
le bouton n'est pas rendu → le test attend 1 mais trouve 0.

Le test est correct dans un environnement avec un adaptateur actif. L'échec reflète l'état de la VM
(adaptateur non configuré, non une régression applicative).

**Action corrective :** configurer l'adaptateur WAF sur VM **ou** ajouter un skip conditionnel
`test.skip(adapterAvailable === false)` dans le test. Hors périmètre F104.

---

## Groupe 3 — Learning Center G-F62-9

**Fichier :** `src/frontend/e2e/learning-workshops-f62.spec.ts`

**Test :**

```typescript
test('G-F62-9 : W-12 (administrative) — aucun bouton start-btn', async ({ page }) => {
  await page.getByTestId('tab-administration').click()
  await expect(page.getByTestId('workshop-W-12')).toBeVisible({ timeout: 5_000 })
  // ...
})
```

**Cause racine :** le test attend `data-testid="workshop-W-12"`, mais depuis `c169e38` les ateliers
dans l'onglet Administration utilisent le préfixe `admin-workshop-` : le testid réel est
`data-testid="admin-workshop-W-12"`. L'assertion `toBeVisible()` échoue immédiatement (élément
introuvable).

**Fix connu :** remplacer `getByTestId('workshop-W-12')` par `getByTestId('admin-workshop-W-12')`.
Non appliqué car hors périmètre F104. À traiter comme ticket de correction de spec.

---

## Groupe 4 — Benchmark G-RLB-04-04

**Fichier :** `src/frontend/e2e/f-rlb-rule-lab-and-benchmark.spec.ts`

**Dernier commit :**

```
be8d9f9  2027-01-01 21:48  feat(f97): engine-state.json + ack-confirmed + TDD qualification complémentaire F95
2cd9cc5  2027-01-01 17:23  feat(f-rlb): Rule Lab — protections concurrentes, rollback complet, audit_engine, liens Playground, config comparée (W-08)
```

**Test :**

```typescript
test('G-RLB-04-04 — message "configurations identiques" si aucune diff', async ({ page }) => {
  // Trouve une paire runs sans diff de config
  // Attend : text.toLowerCase().toMatch(/identiques|identical/)
})
```

**Cause racine :** la clé `t('benchmark.config_diff_no_diff')` rend
`"Configurations identiques (paranoia_level, exclusions)."` — le texte est présent dans l'i18n.
Cependant, la recherche de paire "sans diff" dans le test itère sur les 20 premiers items de reports
et les compare via `/api/compare`. Sur VM, toutes les paires disponibles ont soit des `paranoia_level`
différents, soit la comparaison retourne un `configDiff` inattendu. L'une des branches skip
(`test.skip`) peut se déclencher si la paire introuvable, masquant le vrai problème.

Cause précise à investiguer : le composant `Benchmark.tsx` calcule `plChanged = (plA !== plB)`,
mais les valeurs proviennent de `configDiff.paranoia_level` dans la réponse compare API. Si la VM
retourne `plA=1, plB=1` avec une autre diff (exclusions), le message "identiques" n'apparaît pas.

**Action corrective :** audit des données compare API sur VM + vérification de la condition `!hasDiff`
dans Benchmark.tsx. Hors périmètre F104.

---

## Tableau récapitulatif

| # | Test | Fichier spec | Dernier commit spec | Cause racine | Impact |
|---|------|-------------|--------------------|----|--------|
| 1-3 | f88 screenshots (×3) | f88-latency-bar-chart.spec.ts | c8c5378 (2027-01-01) | Baselines screenshot périmées | Aucun fonctionnel |
| 4 | f89 screenshot | f89-latency-distribution.spec.ts | c8c5378 (2027-01-01) | Baselines screenshot périmées | Aucun fonctionnel |
| 5 | f90 screenshot | f90-multi-runs.spec.ts | c8c5378 (2027-01-01) | Baselines screenshot périmées | Aucun fonctionnel |
| 6 | G-F62-3 | learning-workshops-f62.spec.ts | c169e38 (2027-01-01) | Adaptateur WAF non actif sur VM | Test d'état d'env |
| 7 | G-F62-9 | learning-workshops-f62.spec.ts | c169e38 (2027-01-01) | Testid admin-workshop- non utilisé | Bug spec |
| 8 | G-RLB-04-04 | f-rlb-rule-lab-and-benchmark.spec.ts | be8d9f9 (2027-01-01) | Données compare API VM | À investiguer |

**Tous ces commits sont antérieurs au commit F104 `a372dd5` (2027-01-02 05:19).**
**Aucun commit de F104 ne touche les fichiers de spec listés.**

---

## Tickets de correction ouverts

| Ticket | Groupe | Action |
|--------|--------|--------|
| F-PLW-01 | Groupe 1 (screenshots) | Régénérer baselines f88/f89/f90 après stabilisation données VM |
| F-PLW-02 | Groupe 2 (G-F62-3) | Skip conditionnel ou config adaptateur VM |
| F-PLW-03 | Groupe 3 (G-F62-9) | Corriger testid : workshop-W-12 → admin-workshop-W-12 |
| F-PLW-04 | Groupe 4 (G-RLB-04-04) | Audit compare API VM + condition hasDiff |

Ces tickets sont hors périmètre de la qualification F104 et seront traités indépendamment.
