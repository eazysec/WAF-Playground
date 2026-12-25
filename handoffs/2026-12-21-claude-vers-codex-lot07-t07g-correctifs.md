## Relais Claude Code → Codex — LOT-07 · T-07-G correctifs (4 écarts)

### Référence

| Champ | Valeur |
|-------|--------|
| Branche | `lot-07` |
| SHA de base | `8e70fde` (T-07-H, relais précédent) |
| SHA livré | `c62c3e6` |
| Date | 2026-12-21 |
| Agent sortant | Claude Code (Sonnet 4.6) |
| Agent entrant | Codex |

---

### Mission autorisée

Revue statique CI-04 du commit `c62c3e6` : vérifier que les 4 écarts signalés dans la revue précédente sont corrigés. Rendre un verdict CI-04 (DONE ou Révision requise) sur ces 4 points uniquement.

---

### Fichiers modifiés

| Fichier | Nature de la modification |
|---------|--------------------------|
| `src/frontend/src/routes/Checkpoints.tsx` | Réécriture complète : contrat array, garde `activeRuns`, formulaire création |
| `src/frontend/src/routes/Learning.tsx` | Commentaires dépendance A-07-2 ajoutés |
| `src/frontend/src/fixtures/index.ts` | `simulatedCheckpoints` → tableau camelCase ; `simulatedResetStatus` ajouté |
| `src/frontend/src/i18n/locales/fr/ui.json` | Clé `checkpoints.create_name` ajoutée |
| `src/frontend/src/i18n/locales/en/ui.json` | Clé `checkpoints.create_name` ajoutée |
| `src/frontend/src/test/t07g.test.tsx` | 15 tests (garde activeRuns + POST body) |
| `src/frontend/src/test/t07h.test.tsx` | Mock XSS Checkpoints mis à jour au format array |
| `src/frontend/src/test/fixtures.test.ts` | `simulatedCheckpoints` exclu de `ALL_FIXTURES`, structure test adaptée |

---

### Critères à vérifier

#### Écart 1 — Contrat array camelCase

- `CheckpointsData` supprimé ; `useData<CheckpointItem[]>` lit le tableau directement.
- `CheckpointItem` : champs camelCase (`createdAt`, `scenarioCorpusHash`, `targetImageDigest`, `targetMode`, `protected: boolean`).
- Protection basée sur `ckpt.protected` (booléen backend) et non sur `ckpt.role`.
- `simulatedCheckpoints` est un tableau `const` sans enveloppe ; `fixtures.test.ts` le reflète.
- Test `checkpoints-empty` : `mockFetch('/api/checkpoints' → [])` → `checkpoints-empty` affiché, `checkpoint-list` absent.
- Test checkpoint protégé : `protected: true` sur factory/instructor → `protected-notice-{id}` présent.

#### Écart 2 — Garde `GET /api/resets/status`

- `activeRunState` supprimé ; remplacé par `statusState = useData('/api/resets/status', ...)`.
- `createAllowed = statusState.status === 'ok' && statusState.data.activeRuns === 0`.
- `hasActiveRun = statusState.status === 'ok' && statusState.data.activeRuns > 0`.
- `create-checkpoint-btn disabled={!createAllowed}` : désactivé dans tous les états sauf `ok + activeRuns=0`.
- 5 cas couverts dans `t07g.test.tsx` : loading (never-resolve), activeRuns=1 (run-active-error affiché), activeRuns=0 (bouton actif), 500 (`ok: false, status: 500`), réseau (`Promise.reject`).

#### Écart 3 — POST `/api/checkpoints` avec corps `CheckpointCreate`

- Formulaire de création : `data-testid="create-form"` affiché après clic sur `create-checkpoint-btn`.
- Input nom : `data-testid="create-name-input"`.
- `handleCreate` envoie `fetch('/api/checkpoints', { method: 'POST', body: JSON.stringify({name, role: 'user', targetMode, targetConfigSnapshot, targetImageDigest, scenarioCorpusHash}) })`.
- Test : clic → saisie nom → clic confirm → `fetch.mock.calls` vérifié → `body.name === 'mon-snapshot'`, `body.role === 'user'`.
- Note code explicite : `targetMode / targetImageDigest / scenarioCorpusHash` nécessiteraient un endpoint d'état lab dédié (A-07-2 non livrée). Valeurs envoyées : chaînes vides (`''`).

#### Écart 4 — Dépendance A-07-2 déclarée

- Commentaire en tête de `Learning.tsx` : `GET /api/learning/workshops` et `POST /start` absents du backend livré.
- `data_completeness` formateur : stub `N/A` documenté explicitement dans le même commentaire.
- Comportements Learning vérifiés sur fixtures uniquement (verdict à déclarer dans le compte rendu).

---

### Points d'attention pour la revue

- **`targetMode: ''` dans le POST** : FastAPI accepte-t-il une chaîne vide pour `target_mode: str` ? Le backend ne valide pas le contenu (juste `str`), donc 201 est attendu. En production, ces valeurs seraient fournies par un endpoint dédié.
- **`simulatedCheckpoints` sans `_simulated`** : intentionnel — le tableau retourné par l'API ne peut pas porter ce marqueur. `fixtures.test.ts` exclut explicitement cette fixture de `ALL_FIXTURES`.
- **`{ skip: IS_SIMULATED }` sur `statusState`** : en mode démo la garde est sautée (`IS_SIMULATED = true`). En mode test (`IS_SIMULATED = false`), la garde est active → `fetch` déclenché → les mocks couvrent les 5 cas.
- **`window.location.reload()`** après création réussie : déclenche l'avertissement `Not implemented: navigation` dans jsdom — attendu, pas un échec.
- **t07d backoff flaky** (pré-existant) : réinitialisation du `backoffDelay` après erreur puis succès — échoue occasionnellement en suite complète, passe en isolation. Non introduit par ce commit.

---

### Critères vérifiés sur fixtures uniquement (à déclarer)

| Comportement | Raison |
|-------------|--------|
| Catalogue Learning (`GET /api/learning/workshops`) | Route absente du backend livré (A-07-2) |
| Démarrage atelier (`POST /api/learning/workshops/{id}/start`) | Route absente du backend livré |
| `data_completeness` formateur | Stub N/A — données réelles via `/api/runs/{id}/completeness` |

---

### Suite ouverte (hors portée de cette revue)

- T-07-I : qualification VM G27–G39.
- E2E Playwright, axe-core, performances.
- Accord humain C-07.
