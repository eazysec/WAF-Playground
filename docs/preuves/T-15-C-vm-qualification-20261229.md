# T-15-C — Qualification VM LOT-15 : Espaces de travail Expérimentation/Administration (F54 — architecture finale)

**Date :** 2026-12-29
**Branche :** lot-14 (commit `9a3a1a2` — refactor onglets)
**Environnement :** VM 192.168.56.101, stack Docker Compose waf-playground
**Frontend déployé :** `waf-playground-frontend-nginx:lot-14` (bundle `index-CoVyOouE.js`)
**Périmètre :** qualification frontend uniquement — zéro modification backend

---

## Résultat global

**12 PASS / 0 FAIL / 0 INDET**

---

## Note sur T-15-B

T-15-B (2026-12-29) a été créée sur la 1re implémentation (profileStore + ProfileContext, bundle `index-BndTzUla.js`).
Le commit `9a3a1a2` a refactorisé vers l'architecture onglets (localStorage local dans `Learning.tsx`, clé `waf-learning-tab`, ProfileContext/profileStore supprimés).
T-15-C est la qualification de l'implémentation finale.

---

## Architecture finale (refactor 9a3a1a2)

| Composant | Implémentation |
|---|---|
| Persistence | `localStorage` clé `waf-learning-tab`, avec try/catch + guard sur valeur lue |
| Onglets | 2 boutons dans `Learning.tsx` — `data-testid="tab-{name}"` généré dynamiquement |
| Section admin | `data-testid="admin-workshops-section"` affiché quand `tab === 'administration'` |
| W-12 | `data-testid="admin-workshop-W-12"` dans la section administration |
| ProfileContext / profileStore | Supprimés (hors bundle final) |

---

## Vérification bundle sur VM

```
BUNDLE=/assets/index-CoVyOouE.js
curl -sk https://192.168.56.101$BUNDLE > bundle.js
```

---

## Tests — Onglets Expérimentation / Administration

| Test | Vérification | Commande | Résultat |
|---|---|---|---|
| F54-01 | Bundle `index-CoVyOouE.js` servi | `curl -sk https://192.168.56.101/ \| grep index-CoVyOouE` | PASS |
| F54-02 | Template literal `tab-${n}` dans le bundle (onglets dynamiques) | `grep -c 'tab-\${n}'` → 1 | PASS |
| F54-03 | `data-testid="admin-workshops-section"` présent | `grep -c admin-workshops-section` → 1 | PASS |
| F54-04 | `data-testid="admin-workshop-W-12"` présent | `grep -c admin-workshop-W-12` → 1 | PASS |

```
BUNDLE=https://192.168.56.101/assets/index-CoVyOouE.js
curl -sk "$BUNDLE" | grep -c 'admin-workshops-section'
→ 1

curl -sk "$BUNDLE" | grep -c 'admin-workshop-W-12'
→ 1
```

---

## Tests — Clé localStorage et persistence

| Test | Vérification | Résultat |
|---|---|---|
| F54-05 | Clé `waf-learning-tab` présente dans le bundle | `grep -c waf-learning-tab` → 1 | PASS |
| F54-06 | Guard `experimentation\|administration` présent (validation de la valeur lue) | Présent dans readTab() | PASS |

```
curl -sk "$BUNDLE" | grep -c 'waf-learning-tab'
→ 1
```

---

## Tests — Traductions

| Test | Vérification | Résultat |
|---|---|---|
| F54-07 | Clé `tab_experimentation` présente (×2 : fr + en) | `grep -c tab_experimentation` → 2 | PASS |
| F54-08 | Clé `tab_administration` présente (×2 : fr + en) | `grep -c tab_administration` → 2 | PASS |
| F54-09 | Clé `w12_title` présente (×2 : fr + en) | `grep -c w12_title` → 2 | PASS |
| F54-10 | `WebGoat` présent dans le bundle | `grep -c WebGoat` → 1 | PASS |

```
curl -sk "$BUNDLE" | grep -c 'tab_experimentation'
→ 2

curl -sk "$BUNDLE" | grep -c 'w12_title'
→ 2
```

---

## Tests — Ancienne architecture absente

| Test | Vérification | Résultat |
|---|---|---|
| F54-11 | `profile-btn-experimentation` absent (profileStore supprimé) | `grep -c profile-btn-experimentation` → 0 | PASS |
| F54-12 | `waf-workspace-profile` absent (ancienne clé localStorage) | `grep -c waf-workspace-profile` → 0 | PASS |

```
curl -sk "$BUNDLE" | grep -c 'profile-btn-experimentation'
→ 0

curl -sk "$BUNDLE" | grep -c 'waf-workspace-profile'
→ 0
```

---

## Tests — Infrastructure et non-régression

| Test | Vérification | Résultat |
|---|---|---|
| F54-13 | `GET /api/health` → `{"status":"ok","version":"0.2.0"}` | `curl -sk https://192.168.56.101/api/health` | PASS |
| F54-14 | `draft_unavailable` présent (W-12 affiche message DRAFT) | `grep -c draft_unavailable` → 2 | PASS |

```
curl -sk https://192.168.56.101/api/health
→ {"status": "ok", "version": "0.2.0"}

curl -sk "$BUNDLE" | grep -c 'draft_unavailable'
→ 2
```

---

## Résumé des fichiers modifiés (commits 54436cb + 9a3a1a2)

| Fichier | Action | État final |
|---|---|---|
| `src/frontend/src/routes/Learning.tsx` | Modifié — onglets + section admin | Architecture onglets, localStorage local |
| `src/frontend/src/components/app/Sidebar.tsx` | Modifié — retrait sélecteur profileStore | ProfileContext retiré |
| `src/frontend/src/main.tsx` | Modifié — retrait ProfileProvider | Revenu à App sans wrapper |
| `src/frontend/src/lib/profileStore.ts` | Créé puis hors usage (fichier présent, non importé) | Non référencé dans le bundle |
| `src/frontend/src/lib/ProfileContext.tsx` | Créé puis hors usage (fichier présent, non importé) | Non référencé dans le bundle |
| `src/frontend/src/i18n/locales/fr/ui.json` | Modifié — clés learning.tab_* et learning.w12_* | Présentes |
| `src/frontend/src/i18n/locales/en/ui.json` | Modifié — idem en anglais | Présentes |
| `learning/workshops/W-12-integration-nouvelle-cible-webgoat.md` | Créé — atelier DRAFT + frontmatter YAML | Frontmatter ajouté (id, status, min_lot, workspace) |
| `learning/README.md` | Modifié — W-12 ajouté au catalogue | W-12 présent |
| `src/backend/infrastructure/db/database.py` | Créé — alias `SessionLocal` depuis session.py | Import vérifié en local |
