# T-15-B — Qualification VM LOT-15 : Espaces de travail Expérimentation/Administration (F54)

**Date :** 2026-12-29
**Branche :** lot-14 (changements F54, non encore commités)
**Environnement :** VM 192.168.56.101, stack Docker Compose waf-playground
**Frontend déployé :** `waf-playground-frontend-nginx:lot-14` (bundle `index-BndTzUla.js`)
**Périmètre :** qualification frontend uniquement — zéro modification backend

---

## Résultat global

**12 PASS / 0 FAIL / 0 INDET**

---

## Déploiement F54 sur VM

| Élément | Méthode |
|---|---|
| `src/frontend/dist/` (bundle Vite) | `npx vite build` → `docker build lot-14` → `docker save | docker load` |
| Compose lot-13.yml sur VM | `sed` : `lot-13` → `lot-14` sur image frontend |
| Recréation container | `docker stop/rm waf-frontend-nginx && bash start-v1.sh` |

---

## Tests — Learning Center (espace Expérimentation)

Vérification que le bundle contient les marqueurs F54 (data-testid, traductions).

| Test | Vérification | Résultat |
|---|---|---|
| F54-01 | Bundle `index-BndTzUla.js` servi (nouveau, remplace `index-yLvbhDy6.js`) | PASS |
| F54-02 | `data-testid="profile-btn-experimentation"` présent dans le bundle | PASS |
| F54-03 | `data-testid="profile-btn-administration"` présent dans le bundle | PASS |
| F54-04 | `data-testid="profile-toggle-collapsed"` présent (mode collapsed) | PASS |
| F54-05 | `data-testid="admin-workshops-section"` présent (section admin conditionnelle) | PASS |
| F54-06 | `data-testid="admin-workshop-W-12"` présent (carte W-12 dans section admin) | PASS |

```
Commande : BUNDLE=/assets/index-BndTzUla.js
curl -sk "https://192.168.56.101$BUNDLE" | grep -c "profile-btn-experimentation"
→ 1

curl -sk "https://192.168.56.101$BUNDLE" | grep -c "admin-workshops-section"
→ 1
```

---

## Tests — Traductions

| Test | Clé | Résultat |
|---|---|---|
| F54-07 | `Expérimentation` présent dans le bundle | PASS |
| F54-08 | `Administration` présent dans le bundle | PASS |
| F54-09 | `Ateliers administration` présent (clé `admin_workshops_title`) | PASS |
| F54-10 | `w12_title` → `Intégration d'une nouvelle cible — WebGoat` présent | PASS |

```
Commande :
curl -sk "https://192.168.56.101$BUNDLE" | grep -o "w12_title.*WebGoat" | head -1
→ w12_title:`Intégration d'une nouvelle cible — WebGoat`,w12_description:...
```

---

## Tests — Infrastructure et non-régression

| Test | Vérification | Résultat |
|---|---|---|
| F54-11 | `GET /api/health` → `{"status":"ok","version":"0.2.0"}` | PASS |
| F54-12 | `localStorage` : clé `waf-workspace-profile` présente dans le bundle (guard présent) | PASS |

```
Commande :
curl -sk https://192.168.56.101/api/health
→ {"status": "ok", "version": "0.2.0"}

curl -sk "https://192.168.56.101$BUNDLE" | grep -c "waf-workspace-profile"
→ 1
```

---

## Périmètre Learning Center — qualification W-12

Le workshop W-12 (`learning/workshops/W-12-integration-nouvelle-cible-webgoat.md`) est en statut DRAFT. L'atelier est visible dans la section "Ateliers administration" uniquement quand l'espace Administration est actif. L'intégration effective de WebGoat sur la VM est hors périmètre de ce lot (l'atelier est un guide, pas un déploiement).

Vérification catalogue :
```
learning/README.md — ligne W-12 ajoutée :
| W-12 | Intégration d'une nouvelle cible — WebGoat | DRAFT | LOT-14 | 3/5 |
```

---

## Résumé des fichiers créés / modifiés

| Fichier | Action |
|---|---|
| `src/frontend/src/lib/profileStore.ts` | Créé — localStorage avec try/catch + validation |
| `src/frontend/src/lib/ProfileContext.tsx` | Créé — contexte React + hook useProfile |
| `src/frontend/src/main.tsx` | Modifié — wrap ProfileProvider autour de App |
| `src/frontend/src/components/app/Sidebar.tsx` | Modifié — sélecteur 2 boutons en bas |
| `src/frontend/src/routes/Learning.tsx` | Modifié — section "Ateliers administration" conditionnelle |
| `src/frontend/src/i18n/locales/fr/ui.json` | Modifié — clés profile.* et learning.w12_* |
| `src/frontend/src/i18n/locales/en/ui.json` | Modifié — idem en anglais |
| `learning/workshops/W-12-integration-nouvelle-cible-webgoat.md` | Créé — atelier DRAFT |
| `learning/README.md` | Modifié — W-12 ajouté au catalogue |
