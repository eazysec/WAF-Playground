# T-09-K — Requalification LOT-09 (25 décembre 2026)

**Objet :** Rejouer les contrôles INDET de T-09-G et T-09-J sur l'image nginx déployée en production.
**Image frontend déployée :** `waf-playground-frontend-nginx:lot-09` (bundle `index-BuoVyqyj.js`)
**Méthode :** Playwright (Chromium headless) depuis la machine hôte vers `https://192.168.56.101/`
**Script :** `tests/t09k/qualify.mjs`
**Résultats JSON :** `tests/t09k/results.json` (timestamp `2026-12-25T17:28:15.086Z`)
**Captures :** `tests/t09k/captures/` (12 fichiers PNG)

## Contexte

T-09-J (23/12) avait qualifié partiellement :
- G30-G34 : FAIL sur l'image déployée (débordement 390px sur campaigns, investigation, etc.)
- G35 : PASS sur le candidat Vite, non vérifié sur l'image nginx servie
- G39 : partiel (clés i18n absentes signalées)

Depuis T-09-J, commits deployés sur la VM :
- `bcfefbf` : clarté pédagogique WAF vs protection applicative (target_mode full stack)
- `0c424a5` : endpoint GET /resets/status et schémas RestoreResponse
- `bec4d29` : Investigation.tsx — label "Investigation Studio →"

## Résultats

### G30-G34 — Largeur document à 390 px (image nginx déployée)

| Contrôle | Route | scrollWidth | Verdict |
|----------|-------|-------------|---------|
| G30-34-dashboard-390 | / | 390 px | ✅ PASS |
| G30-34-campaigns-390 | /campaigns | 390 px | ✅ PASS |
| G30-34-investigation-390 | /investigation | 390 px | ✅ PASS |
| G30-34-benchmark-390 | /benchmark | 390 px | ✅ PASS |
| G30-34-rule-lab-390 | /rule-lab | 390 px | ✅ PASS |
| G30-34-learning-390 | /learning | 390 px | ✅ PASS |
| G30-34-settings-390 | /settings | 390 px | ✅ PASS |
| G30-34-checkpoints-390 | /checkpoints | 390 px | ✅ PASS |

**8/8 PASS.** Débordement 390 px éliminé sur toutes les routes, image nginx servie.

### G35 — Navigation clavier (image nginx déployée, viewport 1440 px)

| Contrôle | Route | Observé | Verdict |
|----------|-------|---------|---------|
| G35-dashboard | / | `:focus-visible` sur `A[href]` après 2 Tab | ✅ PASS |
| G35-studio | /investigation/studio | `:focus-visible` sur `A[href]` | ✅ PASS |
| G35-benchmark | /benchmark | `:focus-visible` sur `A[href]` | ✅ PASS |
| G35-learning | /learning | `:focus-visible` sur `A[href]` | ✅ PASS |

**4/4 PASS.** Navigation clavier confirmée sur l'image servie par nginx (T-09-J l'avait seulement vérifié sur le candidat Vite).

### G39 — i18n FR/EN + persistance (viewport 1440 px)

| Contrôle | Observé | Verdict |
|----------|---------|---------|
| G39-fr-settings | "Paramètres"/"Langue" détecté sur /settings | ✅ PASS |
| G39-switch-en | Radio `lang-radio-en` cliqué → "Settings"/"Language" affiché | ✅ PASS |
| G39-persist-en | Reload → "Settings" toujours affiché, `waf-lang=en` en localStorage | ✅ PASS |

**3/3 PASS.** Passage FR→EN, affichage EN, et persistance via `waf-lang` en localStorage confirmés.

## Synthèse

| Résultat | Valeur |
|----------|--------|
| PASS | 15 |
| FAIL | 0 |
| INDET | 0 |

**0 FAIL, 0 INDET.** Tous les contrôles reportés depuis T-09-G/T-09-J sont résolus.

## Annulation du test

Le test de largeur utilise `scrollWidth` sur `document.documentElement`. Contrôle indépendant : aucun élément de page ne déborde visuellement sur les captures 390 px jointes.

---

*Méthode de qualification : non-régression T-09-G + contrôles INDET reportés uniquement.*
*C-09 soumis après cette passe : LOT-09 clos.*
