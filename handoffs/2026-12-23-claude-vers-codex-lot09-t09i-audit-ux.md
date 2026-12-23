# Handoff Claude → Codex — LOT-09 T-09-I — Corrections audit UX V1

**Date** : 2026-12-23
**Branche** : lot-09
**Base** : 09a7f0b
**Preuve** : docs/preuves/T-09-I-audit-ux-20261223.md

---

## Ce qui a été fait

Corrections des anomalies identifiées dans l'audit Codex du 2026-12-23 (`handoffs/2026-12-23-codex-vers-claude-audit-interface.md`).

**Résultat des suites de tests :**
- Vitest : 248 PASS / 0 FAIL (était 227 ; +21 nouveaux tests ciblés dans `src/test/t09-ux.test.tsx`)
- pytest : 801 PASS / 4 skipped (inchangé)
- `npx vite build` : ✓

**Anomalies résolues (11 PASS) :**

| Route/Composant | Anomalie | Correction |
|---|---|---|
| `/scenarios` | Stub T-01-F | Réécrit : notice V1 + liste scénarios + lien `/adapters` |
| `/events` | Stub T-01-F | Réécrit : notice V1 + liens `/monitor` + `/investigation` |
| `/settings` | Stub T-01-F | Réécrit : sélecteur FR/EN fonctionnel + persistance localStorage |
| `/monitor` | État vide « Aucun élément » | 2 paragraphes descriptifs (`data-testid="no-run-selected"`) |
| `/investigation` | « Prototype T-01-G » exposé | Badge nettoyé ; `data-testid="simulated-badge"` |
| `/reports` | Complétude bilingue | `formatCompleteness()` + clés i18n `completeness_partial/complete` |
| `/adapters` | Nom+version accolés | `\u00A0` espace insécable avant "v" |
| `/checkpoints` | Absent du menu | Ajouté dans `Sidebar.tsx` (NAV_ITEMS + icône CheckSquare) |
| URL inconnue | Contenu vide | Composant `NotFound` + route wildcard `path="*"` |
| Sidebar collapsed | Noms inaccessibles | `aria-label`/`title` sur chaque lien ; `aria-expanded` sur bouton repli |
| Lang attribute | `<html lang="en">` initial | `index.html` → `lang="fr"` + `syncDocLang()` dans `i18n/index.ts` |

**Corrections partielles :**
- `/campaigns` : liens `/live-monitor?` → `/monitor?` corrigés (responsive INDETERMINATE)
- `/learning` : statuts traduits, UX simulation/succès ajoutée (test unitaire dédié non ajouté)

**Indéterminées (vérification navigateur requise) :**
- Responsive à 390 px et 320 px pour toutes les routes (9 dépassements signalés)
- Titres d'onglet par route
- `/engines` titre, `/rule-lab` lisibilité réduite

**En attente accord humain :**
- Learning Center : restructuration UX type TryHackMe demandée dans le handoff → nécessite maquettes soumises à validation UX-008 avant implémentation

---

## Pour Codex — tâches restantes

1. **Requalification VM** : ouvrir les 15 routes + 1 URL inconnue dans Chrome headless en FR et EN, à 1440 px et 390 px. Consigner captures + largeurs mesurées. Mettre à jour `docs/preuves/T-09-I-audit-ux-20261223.md` avec les résultats réels.

2. **Responsive** : si des dépassements persistent après `min-w-0` + `overflow-x-auto`, identifier les éléments responsables route par route et proposer les corrections minimales.

3. **Learning Center maquettes** : si l'accord humain est obtenu sur la restructuration UX-006, implémenter les maquettes validées. Ne pas implémenter avant l'accord.

4. **Commit** : non commité — attendre l'accord utilisateur. Périmètre : tous les fichiers modifiés dans `src/frontend/` + `docs/preuves/T-09-I-audit-ux-20261223.md`.

---

## SHA de référence

```
09a7f0b  docs(lot-09): ajouter SHA de référence dans le handoff Codex T-09-H
```

Les modifications sont locales (non commitées) sur cette base.
