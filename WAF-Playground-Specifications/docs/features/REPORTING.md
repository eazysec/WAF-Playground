# Rapports

## Périmètre V1

Génération à la demande et consultation de rapports HTML et JSON par run et par expérience. Pas de persistance en base (table `Report` non alimentée) : le rapport est reconstruit à chaque appel depuis les données consolidées en DB.

## Endpoints

| Méthode | URL | Description |
|---------|-----|-------------|
| GET | `/api/reports` | Liste paginée des runs terminaux ayant au moins 1 ScenarioResult. Paramètres : `offset` (défaut 0), `limit` (défaut 20, max 100). |
| GET | `/api/runs/{id}/reports/html` | Rapport HTML autonome pour un run. |
| GET | `/api/runs/{id}/reports/json` | Rapport JSON `schema_version: "1.0"` pour un run. |
| GET | `/api/experiments/{id}/reports/html` | Rapport HTML pour une expérience (plusieurs runs). |
| GET | `/api/experiments/{id}/reports/json` | Rapport JSON `schema_version: "2.0"` pour une expérience. |

## Format JSON — run (`schema_version: "1.0"`)

Champs : `schema_version`, `generated_at`, `run` (id + snapshot), `data_completeness`, `metrics` (detection / prevention / performance), `simulated_metrics`, `verdicts`, `unknowns`, `coverage`, `unattributed_events`, `comparability`, `comparability_factors`, `simulated_data_note`, `_simulated`.

## Format JSON — expérience (`schema_version: "2.0"`)

Champs : `schema_version`, `generated_at`, `experiment_id`, `runs` (liste de runs avec metrics + verdicts + coverage), `comparisons` (comparability + study_variable_differences entre paires de runs).

## Format HTML

Fichier autonome : CSS inline via constante `_REPORT_CSS` (pas de fonts ou scripts externes), `<meta name="color-scheme" content="light">`, `background: #fff; color: #1a1a1a` forcés pour lisibilité dans une iframe héritant d'un thème sombre. Contenu non fiable échappé via `html.escape()`. Résultats simulés identifiés par `data-simulated="true"`.

## Frontend `/reports`

Route React affichant la liste des rapports disponibles. Chaque carte identifie le run par `campaignName_pathLabel_adapterType` avec `_` comme délimiteur. Libellés des chemins d'exécution :

| Chemin | Libellé |
|--------|---------|
| A | WAF-actif |
| B | WAF-passif |
| C | Baseline-directe |

HTML chargé en lazy (fetch + `iframe srcdoc`, pas de `dangerouslySetInnerHTML`). JSON exporté via `<a href download>`. Mention explicite de `data_completeness` : partiel → highlight jaune.

## Contraintes de sécurité

- Aucun `dangerouslySetInnerHTML` sur données API.
- Iframe avec `sandbox="allow-same-origin"` : pas d'exécution de scripts embarqués.
- Contenu non fiable systématiquement échappé côté backend.
- Pas de `raw_data` exposé dans les réponses.
- CSS et ressources statiques uniquement depuis `self` (compatible CSP `default-src 'self'`).

## Hors périmètre V1

- Persistance des rapports en base.
- Export PDF.
- Export CSV.
- Filtres et tri côté frontend.
- Pagination côté frontend (au-delà des 20 premiers items).
