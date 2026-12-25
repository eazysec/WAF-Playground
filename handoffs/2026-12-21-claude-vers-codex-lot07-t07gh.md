## Relais Claude Code → Codex — LOT-07 · T-07-G + T-07-H

### Référence

| Champ | Valeur |
|-------|--------|
| Branche | `lot-07` |
| SHA de base | `aa61e28` (T-07-F livré, début de ce relais) |
| SHA livré | `8e70fde` |
| Date | 2026-12-21 |
| Agent sortant | Claude Code (Sonnet 4.6) |
| Agent entrant | Codex |

---

### Mission autorisée

Revue statique CI-04 des commits `9914775` (T-07-G) et `8e70fde` (T-07-H) : vérifier que les critères C-07 vérifiables sans VM sont satisfaits dans le code livré. Rendre un verdict CI-04 (DONE ou Révision requise).

Hors périmètre : qualification VM G27–G39, E2E Playwright (PJ-004, PJ-008), mesures CPU/RAM, axe-core sur vrai navigateur, accord C-07.

---

### Livrables de ce relais

**T-07-G — `9914775`** : Learning Center + Checkpoints (11 tests, 169/169 PASS)

| Fichier | Rôle |
|---------|------|
| `src/frontend/src/routes/Learning.tsx` | Catalogue ateliers, bouton Démarrer conditionnel (READY + lot), vue formateur |
| `src/frontend/src/routes/Checkpoints.tsx` | Liste checkpoints, protection factory/instructor, garde run actif, restauration confirmée |
| `src/frontend/src/App.tsx` | Route `/checkpoints` ajoutée |
| `src/frontend/src/test/t07g.test.tsx` | 11 tests |

**T-07-H — `8e70fde`** : Transversaux sécurité/i18n (15 tests, 184/184 PASS)

| Fichier | Rôle |
|---------|------|
| `src/frontend/src/test/t07h.test.tsx` | 15 tests transversaux |

---

### Critères à vérifier (C-07 périmètre statique)

#### T-07-G

1. **Bouton Démarrer absent si PLANNED/DRAFT** : `isStartable = workshop.status === 'READY' && workshop.min_lot <= CURRENT_LOT`. Le bouton `start-btn-{id}` n'existe pas dans le DOM si `isStartable = false`.
2. **Indication d'indisponibilité** : `data-testid="unavailable-{id}"` présent si `!isStartable`.
3. **Protection factory/instructor** : aucun `delete-btn-{id}` ni `edit-btn-{id}` dans le DOM pour ces rôles. `data-testid="protected-notice-{id}"` affiché.
4. **Garde run actif** : `create-checkpoint-btn` désactivé et `run-active-error` affiché quand `/api/runs/active` retourne 200 avec un run.
5. **Bouton actif sans run** : `create-checkpoint-btn` activé quand `/api/runs/active` retourne 404.
6. **Vue formateur** : `data-testid="instructor-view-{id}"` et `data-testid="data-completeness-{id}"` présents après clic sur `instructor-view-btn`.
7. **Listes vides** : `workshops-empty` / `checkpoints-empty` sans `workshops-error` / `checkpoints-error`.
8. **FR/EN** : `learning.title` FR contient « apprentissage », `checkpoints.title` EN ≠ FR.

#### T-07-H

1. **grep dangerouslySetInnerHTML={** dans `src/routes/` et `src/components/` → 0 usage réel (commentaires exclus ligne par ligne).
2. **grep `.raw_data`** dans `src/routes/` → 0 accès à ce champ.
3. **grep CDN** (cdn., unpkg.com, jsdelivr.net, fonts.google) dans `src/` hors `test/` → 0 résultat.
4. **XSS Learning** : payload `<script>alert(1)</script>` dans `title` → rendu comme texte brut, `window.alert` non appelé.
5. **XSS Markdown** : lien `[cliquez](javascript:alert(1))` dans `title` → aucun `<a href="javascript:">` dans le DOM.
6. **XSS Checkpoints** : `<img onerror=alert(2)>` dans `name` → rendu texte brut, `window.alert` non appelé.
7. **i18n complétude** : toutes les clés `ui.json` FR présentes en EN et vice versa. Idem `errors.json`.
8. **i18n distincts** : 12 titres de section FR ≠ EN (sauf `studio.title` qui est intentionnellement identique — nom de produit).
9. **403 intact** : `studio.403_not_proof` contient la chaîne `"403"` en FR et EN.

---

### Contraintes non négociables

- Aucun merge sur `main` sans accord humain explicite.
- `dangerouslySetInnerHTML` sur données API : interdit. Contenu HTML dans les rapports : `<iframe srcdoc>` sandboxé.
- `raw_data` absent de toutes les vues (politiques D-29-C + T-06-E).
- `--force` absent de l'UI Checkpoints (D-38).
- Boutons de bascule d'adaptateur absents (D-36 — pas désactivés : absents).

---

### Points d'attention pour la revue

- **`iframe srcdoc`** dans `Reports.tsx` : vérifier que `sandbox="allow-same-origin"` est présent et que `srcdoc` n'est pas `dangerouslySetInnerHTML`.
- **`useData('/api/runs/active', null, { skip: IS_SIMULATED })`** dans `Checkpoints.tsx` : en mode test (`IS_SIMULATED=false`), le fetch est déclenché. Un 404 de retour → `status=error` → `hasActiveRun=false`. Vérifier la cohérence de cette logique.
- **`CURRENT_LOT = 7`** hardcodé dans `Learning.tsx` : valeur conforme à l'état d'avancement (LOT-07). Pas un fallback silencieux.
- **Exclusion des tests du grep CDN** : `collectFiles` filtre `src/test/` pour éviter de détecter la regex CDN dans le fichier de test lui-même.
- **`studio.title` FR = EN** : intentionnel, exclu de la liste comparée. Vérifier que c'est bien le seul cas.

---

### Ce qui reste à faire (hors portée revue statique)

1. Qualification VM G27–G39 (T-07-I) sur VM réelle.
2. E2E Playwright PJ-004, PJ-008 (Playwright sur VM).
3. axe-core WCAG 2.2 AA sur vrai navigateur.
4. `prefers-reduced-motion` : vérification comportementale navigateur.
5. Performances : bundle < 1 Mo, chargement < 3 s, 100 événements D5 sans freeze (mesurés).
6. Qualification Windows V1 (conditionne le label, pas C-07).
7. Accord humain C-07.
