# Note de mapping — États d'isolation dans les wireframes

**Date :** 12/12/2026
**Décision :** T-01-D option 2 — les wireframes sont conservés tels quels ; ce fichier fait le lien avec le code.

---

## Contexte

Les wireframes V1 ont été rédigés avec 4 états d'isolation :

| État wireframe | Symbole | Sens dans le wireframe |
|---|---|---|
| `PASS` | ✓ vert | Isolation confirmée, lancement autorisé |
| `WARN` | ⚠ orange | Anomalie détectée, lancement bloqué |
| `FAIL` | ✗ rouge | Échec confirmé, lancement bloqué |
| `UNKNOWN` | ❓ gris | État indéterminé, lancement bloqué |

Le code (`IsolationStatus.tsx`, `IsolationContext`) implémente 3 états :

| `IsolationState` code | Code retour `check_isolation_vm` | Couleur | Lancement |
|---|---|---|---|
| `pass` | 0 | Vert | Autorisé |
| `fail` | 1 | Rouge | **Bloqué** |
| `indeterminate` | 2 ou tout autre ≠ 0 | Orange | **Bloqué** |

---

## Mapping wireframes → code

| État wireframe | `IsolationState` code | Statut |
|---|---|---|
| `PASS` | `pass` | Implémenté |
| `FAIL` | `fail` | Implémenté |
| `WARN` | `indeterminate` | Fusionné dans `indeterminate` en V1 |
| `UNKNOWN` | `indeterminate` | Fusionné dans `indeterminate` en V1 |

Le code retour 1 correspond au FAIL confirmé (script retourne 1). Tout code ≠ 0 et ≠ 1 (dont les cas où le script ne peut pas conclure) est traité comme `indeterminate`, ce qui couvre les intentions WARN et UNKNOWN des wireframes.

Le comportement utilisateur est identique pour `fail` et `indeterminate` : `BlockingBanner` affiché, lancements désactivés. Seul le libellé et la couleur diffèrent.

---

## États à implémenter (versions futures)

Les points suivants dans les wireframes impliquent une logique plus fine que le code V1 :

| Wireframe | Description | Statut |
|---|---|---|
| `adapters.md` | Agrégation : FAIL si ≥ 1 adaptateur FAIL, WARN si ≥ 1 WARN, UNKNOWN si aucun adaptateur | Différé — V1 retourne un seul code depuis `check_isolation_vm` |
| `adapters.md` | État UNKNOWN distinct (aucun adaptateur configuré) via `UnknownIndicator` | Différé — `indeterminate` en V1 |
| `dashboard.md`, `campaigns.md`, `scenarios.md`, `waf-engines.md`, `live-monitor.md`, `rule-lab.md` | État WARN distinct de FAIL (avertissement vs échec) | Différé — fusionné dans `indeterminate` en V1 |

Ces points restent dans les wireframes comme intentions de design pour une version future. Ils ne sont pas bloquants pour C-01.

---

## Wireframes concernés

Les 7 fichiers suivants utilisent les états WARN ou UNKNOWN :

- `dashboard.md`
- `campaigns.md`
- `scenarios.md`
- `waf-engines.md`
- `live-monitor.md`
- `rule-lab.md`
- `adapters.md`

Les 6 autres wireframes (`benchmark.md`, `events.md`, `investigation.md`, `learning.md`, `reports.md`, `settings.md`) ne font pas référence à WARN ou UNKNOWN.
