# Preuve F87 — Correction failures préexistantes tests unitaires

**Date :** 2027-01-02
**Branche :** `fix/f87-unit-test-failures`
**Commit :** 7b196ec
**Environnement :** local offline (NODE_PATH=/tmp/test-libs/node_modules, npx vitest run)

---

## Contexte

3 failures préexistantes identifiées lors de la qualification F86 :

| Fichier | Failure | Cause racine |
|---------|---------|--------------|
| `t08.test.tsx` × 2 | `toHaveAttribute` non défini | Stub jest-dom `/tmp` manquait ce matcher |
| `t07g.test.tsx` × 1 | `start-btn-W-01` / `unavailable-W-05` introuvables | Test cherchait des éléments dans des dialogs non ouverts + testid absent dans WorkshopDialog |

---

## Corrections apportées

### Fix 1 — jest-dom stub versionné

- **Fichier créé :** `src/frontend/src/test/jest-dom-stub.js`
- Contenu : stub existant + matcher `toHaveAttribute` ajouté (vérification présence attribut et/ou valeur)
- **Fichier modifié :** `src/frontend/vitest.config.ts` ligne 21
- Alias `@testing-library/jest-dom` pointe maintenant vers `${import.meta.dirname}/src/test/jest-dom-stub.js` (versionné, stable) au lieu de `/tmp/test-libs/node_modules/@testing-library/jest-dom` (éphémère)

### Fix 2 — data-testid WorkshopDialog

- **Fichier modifié :** `src/frontend/src/components/app/WorkshopDialog.tsx` ligne 268
- `data-testid={\`unavailable-${workshopId}\`}` ajouté sur le paragraphe affiché pour les ateliers DRAFT/PLANNED
- Observabilité pure, aucun changement de comportement

### Fix 3 — Fixture + logique test t07g

- **Fichier modifié :** `src/frontend/src/test/t07g.test.tsx`
- Fixture `baseWorkshops` remplacée : W-01 retiré (théorique dans le catalogue, utilisé incorrectement comme pratique READY), remplacé par :
  - `W-PRACTICAL` (pratique READY, workspace: 'experimentation', destination_path: '/benchmark') → bouton Démarrer visible
  - `W-THEORETICAL` (théorique READY, workspace: 'administration') → pas de bouton (ctaType=null)
  - `W-05` (pratique PLANNED, workspace: 'experimentation') → pas de bouton (showStartZone=false)
- Test refactoré : ouvre chaque WorkshopDialog via `consult-btn-{id}`, ferme avec Escape, passe à l'onglet administration pour W-THEORETICAL
- `localStorage.clear()` ajouté dans `afterEach` pour isoler les états de navigation entre tests
- Test instructeur mis à jour : `instructor-view-W-01` → `instructor-view-W-PRACTICAL`

---

## Résultats — Tests ciblés

Commande : `NODE_PATH=/tmp/test-libs/node_modules npx vitest run --reporter=verbose src/test/t07g.test.tsx src/test/t08.test.tsx`

| Fichier | Tests | PASS | FAIL |
|---------|-------|------|------|
| `t07g.test.tsx` | 16 | 16 | 0 |
| `t08.test.tsx` | 32 | 32 | 0 |
| **Total** | **48** | **48** | **0** |

---

## Résultats — Suite frontend complète

Commande : `NODE_PATH=/tmp/test-libs/node_modules npx vitest run --reporter=verbose` (depuis `src/frontend/`)

```
Test Files  6 failed | 21 passed (27)
      Tests  263 passed (263)
```

**21/21 fichiers unitaires (src/test/) : PASS — 263/263 tests : PASS — 0 FAIL**

Les 6 "fichiers FAIL" sont des specs Playwright e2e (`e2e/*.spec.ts`) ramassées par défaut par vitest qui ne sait pas les exécuter. Ces fichiers existent déjà sur `main` avant F87 : problème préexistant hors scope.

**Test négatif** : avant le fix, les 3 failures ont été observées par l'identification lors de F86. Les corrections sont ciblées et vérifiées.

---

## Non-régression

Aucun test unitaire préexistant ne régresse. Le `localStorage.clear()` ajouté dans `afterEach` isole les tests entre eux sans affecter les assertions existantes (la valeur par défaut du tab étant 'experimentation', ce qui est ce que chaque test attendait déjà).
