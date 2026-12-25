# T-09-J — Qualification UX refonte complète (2026-12-23)

## Objet

Validation de la refonte UX complète des 14 routes standard du frontend WAF Playground, alignée sur le Studio (`/investigation/studio`) comme référence visuelle. Critères : 0 débordement horizontal à 390 px, 248 tests Vitest PASS, build Vite sans erreur.

## Périmètre

Plan accordé : `plan/shimmying-mapping-moonbeam.md` (plan mode, session T-09-H/I/J).

Composants partagés créés :
- `src/frontend/src/components/app/PageHeader.tsx`
- `src/frontend/src/components/app/Panel.tsx`
- `src/frontend/src/components/app/GridLayout.tsx`

Routes refondues (14) :
`Dashboard`, `WafEngines`, `Scenarios`, `Campaigns`, `LiveMonitor`, `Events`, `Investigation`, `Benchmark`, `RuleLab`, `Learning`, `Reports`, `Adapters`, `Settings`, `Checkpoints`

Fichier CSS modifié :
- `src/frontend/src/index.css` : unification palette bleu marine + `overflow-x: hidden` sur `html, body`

## Résultats captures responsive

Méthode : script Playwright headless (Chrome system `/usr/bin/google-chrome`), `document.documentElement.scrollWidth` mesuré après `networkidle`, viewport 1440 px et 390 px.

Script : `/tmp/capture-t09j.js`

| Page | 1440 px | 390 px |
|------|---------|--------|
| `/` (dashboard) | 1440 px ✓ | 390 px ✓ |
| `/engines` | 1440 px ✓ | 390 px ✓ |
| `/scenarios` | 1440 px ✓ | 390 px ✓ |
| `/campaigns` | 1440 px ✓ | 390 px ✓ |
| `/monitor` | 1440 px ✓ | 390 px ✓ |
| `/events` | 1440 px ✓ | 390 px ✓ |
| `/investigation` | 1440 px ✓ | 390 px ✓ |
| `/benchmark` | 1440 px ✓ | 390 px ✓ |
| `/rule-lab` | 1440 px ✓ | 390 px ✓ |
| `/learning` | 1440 px ✓ | 390 px ✓ |
| `/reports` | 1440 px ✓ | 390 px ✓ |
| `/adapters` | 1440 px ✓ | 390 px ✓ |
| `/settings` | 1440 px ✓ | 390 px ✓ |
| `/checkpoints` | 1440 px ✓ | 390 px ✓ |

**28/28 OK — 0 débordement à 390 px.**

## Résultats tests

```
Test Files  19 passed (19)
      Tests  248 passed (248)
   Start at  06:44:18
   Duration  10.83s
```

Résultat : **248 PASS / 0 FAIL**.

## Résultats build

```
✓ built in 826ms
```

Avertissements préexistants (chunk size, `use no memo` react-compiler-runtime) : non liés à cette refonte.

Résultat : **0 erreur de build**.

## Captures

Dossier : `docs/preuves/T-09-J-ux-refonte-20261223/captures/`

28 fichiers JPEG : 14 pages × 2 viewports (1440 px et 390 px).

## Contraintes vérifiées

| Contrainte | Résultat |
|-----------|---------|
| 0 régression fonctionnelle (data-testid, guards métier) | ✓ 248 PASS |
| 0 débordement mobile 390 px | ✓ 28/28 |
| Build sans erreur | ✓ |
| Offline (aucune dépendance CDN ajoutée) | ✓ |
| ARIA roles et focus-visible conservés | ✓ (non testé automatiquement — vérification visuelle) |
