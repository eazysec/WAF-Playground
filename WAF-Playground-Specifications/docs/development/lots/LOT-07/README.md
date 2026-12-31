# LOT-07 — Frontend et investigation

**Statut :** CLÔTURÉ — C-07 accordé 25/12/2026. Qualification VM 2026-12-21 : 26P / 0F / 8 INDET acceptés. (Mise à jour rétroactive 2026-12-29 — README resté au statut "PLAN ACCORDÉ" par oubli.)

**Fonctionnalités introduites :** Dashboard React (Investigation, Learning, Benchmark, Playground), Studio D5, composant WafConfigPanel, Centre d'apprentissage avec ateliers.

Prérequis obligatoires avant démarrage :
1. LOT-01 clos.
2. C-06 accordé.
3. Autorisation explicite de démarrage.

Dépendances : LOT-01 accordé et clôturé (skeleton React, prototype Studio D5, composants fondamentaux). LOT-06 accordé et clôturé (C-06) pour la qualification VM et les fonctionnalités d'investigation.

Rappels d'implémentation (lors du démarrage autorisé) : capitaliser sur les fondations LOT-01 ; préserver la vision D5 ; respecter les contrats des lots précédents ; organiser selon les dépendances réelles ; paralléliser dans la limite de DEV-001 ; TDD tout au long ; boucle GitHub Issues → correction → requalification Codex ; FR et EN qualifiés ; Debian et Windows cibles V1 sans compatibilité revendiquée sans preuve ; mesurer et maîtriser les ressources hôte/VM ; préserver les non-régressions des lots précédents. Principes : SOLID, KISS, DRY, YAGNI, couplage faible, défense en profondeur.

---

## Contexte

LOT-07 transforme le skeleton React de LOT-01 en un dashboard fonctionnel. Il consomme les API définies en LOT-02 à LOT-06 et débloque les ateliers pédagogiques W-05, W-06, W-07, W-09. Le Studio D5, prototype validé en LOT-01 (T-01-G, `docs/design/studio-d5.md`), passe de ses fixtures synthétiques aux données réelles de LOT-06.

---

## Périmètre

| Espace | Contenu fonctionnel |
|--------|----------------------|
| Overview | État global de l'environnement, métriques synthétiques |
| Security & Health | Watchdog, isolation, quotas, alertes |
| Lab Management | Adaptateurs WAF (consultation), cibles (consultation), Settings |
| Scenarios | Catalogue validé, paramètres par scénario |
| Campaigns | Création, lancement, suivi, annulation des campagnes et expériences A/B/C |
| Live Monitor | Suivi temps réel d'un run actif, reconnexion navigateur sans relancement |
| Investigation Studio D5 | Scène SVG, graphe causal React Flow, timeline, inspecteur contextuel, rejeu visuel |
| Benchmark | Métriques de détection/prévention/performance, comparaisons A↔B↔C |
| Reports | Consultation et export des rapports HTML et JSON produits par LOT-06 |
| Learning Center | Catalogue ateliers, démarrage, checkpoints user, vue formateur |
| Checkpoints | Création, liste, restauration des checkpoints (rôles factory/instructor/user) |
| Settings | Langue (FR/EN), préférences d'interface |

**Mode démonstration autonome (D-29-C, A-07-1) :** livré en LOT-07. `VITE_DATA_MODE=simulated|real` injecté au build. Aucun fallback silencieux vers les données synthétiques. Opérations d'administration et de campagne désactivées en mode `simulated`. Données simulées identifiées par `"_simulated":true`. Studio D5, RequestJourney, 4 états décision WAF, topologie statique, graphe causal, chronologie et rejeu visuel en mode `simulated`.

**Hors périmètre :**
- Transition d'adaptateur depuis l'UI : interdit (D-36 — CLI uniquement).
- Replay API générant une nouvelle requête HTTP (UC-D5-003) : reporté à LOT-08 (D-44). Le replay visuel historique sur données capturées est dans le périmètre LOT-07.
- Monaco fonctionnel Rule Lab : LOT-08.
- Tuning WAF : LOT-08.
- Thème clair : V2 (D-22).
- PDF export : V2 (D-05).
- Packs, gamification, moteur CTF : V2/V3.
- Multi-agent UI : V3 (D-04).
- Authentification / rôles : post-V1 (D-25).
- Création ou suppression de checkpoint `factory` ou `instructor` depuis l'UI.
- Traduction du patrimoine pédagogique existant : hors C-07 (ateliers FR en V1 ; EN progressif et indépendant).

---

## Architecture frontend

### Stack (D-20, C-01)

React 18, TypeScript 5, Vite 5, Tailwind CSS 3, shadcn/ui, ECharts 5, React Flow 11, React Router 6, react-i18next + i18next (D-43), Monaco Editor (lazy-loaded, hors scope fonctionnel LOT-07), Playwright, Vitest, axe-core.

**Choix react-i18next / i18next (D-43) :** ~25 Ko gzippé, offline natif (JSON embarqués, pas de CDN), TypeScript typé, lazy loading par espace de noms, détection des clés manquantes (`i18next-parser`). Alternatives exclues : `react-intl` (plus lourd, ~60 Ko), `lingui` (compile-time — rebuild requis à chaque ajout de locale), custom (complexité disproportionnée).

### 3 modes d'exploitation (D-29-C, PKG-06)

| Mode | Point d'entrée | Backend | Données |
|------|---------------|---------|---------|
| Développement | Vite dev :5173, proxy `/api` → backend | Requis | Réelles |
| Démonstration | Nginx :8080 (`waf-dashboard-demo`) | Non requis | Synthétiques identifiées |
| Production | Nginx :443/80 (`waf-dashboard`), proxy `/api` → backend interne | Requis | Réelles |

### Conteneur (B2, PKG-06)

Dockerfile multi-stage : stage Node.js (`npm ci --offline` + `npm run build`) → stage `nginx:1.27-alpine`. Build Vite injecte `VITE_DATA_MODE`. Configuration Nginx sans rebuild : `envsubst` sur template (`NGINX_BACKEND_HOST`, `NGINX_BACKEND_PORT`). Validation configuration au démarrage. Jamais de secret en variable Nginx. Nginx Frontend distinct du Nginx WAF expérimental (D-29-A).

### Sécurité frontend

- Pas de `dangerouslySetInnerHTML` sur données issues de l'API, logs, observations, rapports. React JSX échappe par défaut. Grep comme première détection, tests comportementaux indépendants obligatoires (voir T-07-H).
- Payload WAF/XSS : affiché comme texte opaque, jamais exécuté ni rendu activement. Contenu Markdown non rendu dynamiquement.
- CSP strict : `default-src 'self'` sur Nginx (B2 même origine). Compatibilité React Flow v11 et ECharts avec `default-src 'self'` vérifiée en T-07-A — ne jamais affaiblir silencieusement la CSP pour une dépendance.
- `raw_data` absent de toutes les réponses API (LOT-06 T-06-E).
- Aucune ressource externe dans le bundle (CDN, fonts distantes, images remote).
- `VITE_DATA_MODE` injecté au build uniquement : pas de runtime switch, pas de fallback silencieux.
- Données `impact_simulated=True` : identifiées par `data-simulated="true"`.
- Les états de sécurité (Watchdog, isolation) sont affichés à titre informatif uniquement : les protections effectives résident dans le backend et l'infrastructure, pas dans des boutons désactivés.

### Couplage faible

Le frontend consomme les API des lots précédents sans implémenter de logique métier (calcul métriques, verdicts, corrélations). Une modification de `learning/` ne déclenche pas de reconstruction des composants techniques.

---

## T-07-A — Infrastructure frontend (Dockerfile, modes, i18n, CSP)

**Objectif :** produire le Dockerfile multi-stage, les 3 modes d'exploitation, l'infrastructure i18n et la CSP qualifiée.

**Livrables :**
- `src/frontend/Dockerfile` multi-stage (PKG-06).
- `infra/frontend-nginx/nginx.conf.template` avec CSP `default-src 'self'` et proxy `/api`.
- `src/frontend/src/lib/dataProvider.ts` : abstraction fournisseur de données (simulated/real), sans fallback silencieux.
- Fixtures synthétiques `src/frontend/src/fixtures/` pour mode démonstration, identifiées par `"_simulated":true`.
- `src/frontend/src/i18n/` : configuration react-i18next, namespaces (`ui`, `domains`, `errors`), fichiers JSON `fr.json` et `en.json`.
- Aucune chaîne UI dispersée dans le code React : toutes passent par `t()` ou `Trans`.
- `i18next-parser` configuré en CI : échoue si clé de traduction manquante dans FR ou EN.

**Tests TDD T-07-A :**
- `npm ci --offline` sur VM → PASS.
- `vite build` sans réseau → PASS, bundle produit.
- `grep -r "cdn\|unpkg\|jsdelivr\|fonts.google" src/frontend/` → 0 résultat.
- Bundle size hors Monaco < 1 Mo (seuil C-01).
- Grep `dangerouslySetInnerHTML` → 0 résultat dans `src/frontend/src/`.
- CSP `default-src 'self'` : React Flow v11 charge sans violation CSP (Playwright + headers) PASS.
- ECharts charge sans violation CSP PASS.
- Mode `simulated` : 0 appel réseau réel (`dataProvider` injecte les fixtures) PASS.
- Mode `real` + backend absent → erreur explicite, 0 fallback vers `simulated` PASS.
- `i18next-parser` : 0 clé manquante en FR et EN PASS.
- Composant rendu : chaîne FR affichée en `fr`, chaîne EN affichée en `en` (Vitest) PASS.
- Modification `learning/workshops/` → aucun rebuild frontend requis PASS.

---

## T-07-B — Overview et Security & Health

**Objectif :** écran d'accueil et tableau de bord de sécurité.

**UC couverts (dimension UI) :** UC-WD-001, UC-WD-002, UC-ISOL-001, UC-ISOL-002, UC-RSRC-001 à UC-RSRC-004.

**Données :** `GET /api/health`, `GET /api/resets/status`, `GET /api/campaigns`, `GET /api/adapters`.

**Contenu :**

*Overview :*
- État isolation (composant `IsolationStatus`, LOT-01 T-01-F) en premier plan. HEALTHY n'est pas présenté comme preuve d'isolation.
- Adaptateur WAF actif, profil VM détecté.
- Campagnes récentes avec dernier statut de run.
- Métriques synthétiques dernière campagne (recall_det, FPR_det, avec `na_reason` si null).
- Quota disque depuis `/api/resets/status` : avertissement si seuil N% atteint, blocage si seuil M%.
- Liens vers Investigation, Benchmark, Learning, Reports.

*Security & Health :*
- États Watchdog distincts : HEALTHY, FAILED, UNKNOWN et état périmé (absence de heartbeat depuis T). Causes de blocage affichées. Actions autorisées listées.
- `BlockingBanner` (LOT-01 T-01-F) si isolation non HEALTHY.
- Résultats des derniers contrôles d'isolation disponibles.

**États obligatoires :** aucune campagne (EmptyState), chargement (skeleton), erreur API, Watchdog FAILED, quota critique.

**Tests TDD T-07-B :**
- Watchdog FAILED → BlockingBanner visible, lancement bloqué PASS.
- Statut HEALTHY → aucun badge "isolation certifiée" PASS.
- État périmé (absence heartbeat) → distinct de FAILED dans l'UI PASS.
- Quota critique → avertissement visible PASS.
- EmptyState sur dashboard vierge PASS.
- FR/EN : libellés d'état corrects dans les 2 langues PASS.

---

## T-07-C — Lab Management

**Objectif :** consulter l'état des composants du laboratoire (UC-WAF-001, UC-WAF-002, UC-TGT-001, UC-TGT-002, UC-SCN-001 à UC-SCN-003).

**Données :** `GET /api/adapters`, `GET /api/adapters/{id}/capabilities`, `GET /api/targets`, `GET /api/scenarios`.

**Contenu :**

*Adaptateurs WAF :*
- Adaptateur actif (nom, version, mode, état healthcheck) et adaptateurs disponibles avec capacités déclarées.
- Raisons pour lesquelles certaines actions nécessitent la CLI : message explicite avec instruction opérationnelle autorisée (`waf adapter switch`). Boutons de bascule d'adaptateur absents (D-36) — pas désactivés avec tooltip : absents.
- **Cohérence D-36 / orchestration A/B/C :** l'UI initie une expérience via `POST /api/experiments/{id}/start`. Le run passe en `ADAPTER_READY`. La CLI exécute la bascule (`waf adapter switch`). Le backend reçoit `adapter-ready` et passe en `RUNNING`. Aucune contradiction structurelle : l'UI pilote la logique expérimentale, la CLI gère les opérations Docker. L'UI affiche l'état `ADAPTER_READY` avec instruction CLI explicite.

*Cibles :* cible active, mode (simulate/normal), état.

*Scénarios :* catalogue avec classification, validation humaine (D-32), `WAF-SQLI-003` (malicious/unknown), `WAF-AMBIG-001/002` (ambiguous, hors matrices).

*Settings :* langue (FR/EN), densité d'affichage.

**Tests TDD T-07-C :**
- 0 bouton de bascule d'adaptateur dans le DOM PASS.
- État `ADAPTER_READY` → message instruction CLI affiché PASS.
- Capacités adaptateur listées PASS.
- Scénario `ambiguous` : badge hors matrices PASS.
- Scénarios validés D-32 identifiés PASS.

---

## T-07-D — Campaigns et Live Monitor

**Objectif :** lancer et suivre campagnes et expériences A/B/C (UC-CAMP-001 à UC-CAMP-006).

**Données :** `POST /api/campaigns`, `POST /api/experiments`, `GET /api/campaigns/{id}`, `GET /api/experiments/{id}`, `GET /api/jobs/{id}`, `POST /api/campaigns/{id}/cancel`, `GET /api/runs/{id}/completeness`.

**États de run :** PENDING, ADAPTER_READY, RUNNING, COMPLETED, FAILED, INTERRUPTED, CANCELLED. Transitions immuables respectées.

**Contenu :**

*Campagnes :*
- Formulaire : snapshot, adaptateur, profil, corpus (scénarios validés D-32 uniquement — erreur explicite sinon).
- Expérience A/B/C : ordonnancement séquentiel. État `ADAPTER_READY` → instruction CLI affichée.
- Liste expériences avec statut agrégé et détail par run.

*Live Monitor :*

**Polling adaptatif (A-07-3) :**
- Intervalle 2 s si run RUNNING, 10 s sinon (valeurs initiales à qualifier par mesure).
- Page Visibility API : suspension du polling quand l'onglet n'est pas visible ; reprise à la réactivation.
- AbortController : annulation de la requête précédente avant le prochain cycle (0 requête concurrente redondante).
- Backoff exponentiel borné en cas d'erreur réseau (ex. 2 s → 4 s → 8 s → plafond 30 s), réinitialisation à la réussite.
- Pagination et récupération incrémentale des résultats partiels quand l'API le supporte.
- Indicateur de fraîcheur des données (timestamp dernier rafraîchissement, badge "données en attente" si backoff actif).
- Reconnexion navigateur : polling reprend depuis l'état courant, sans relancer la campagne ni le run.
- Annulation run : `POST /api/campaigns/{id}/cancel` → état CANCELLED reflété.
- INTERRUPTED (Watchdog) vs CANCELLED (utilisateur) : distinction claire.
- Résultats partiels consultables sur run CANCELLED ou INTERRUPTED.
- `data_completeness` affiché en temps réel.

**Tests TDD T-07-D :**
- Polling suspendu quand page invisible (Page Visibility API) PASS.
- 0 requête concurrente redondante (AbortController) PASS.
- Backoff sur erreur réseau : intervalle augmente, réinitialisation à la réussite PASS.
- Reconnexion navigateur → polling reprend sans relancement campagne PASS.
- Cancel → CANCELLED affiché, résultats partiels accessibles PASS.
- INTERRUPTED → badge distinct de CANCELLED PASS.
- Scénario non validé → erreur à la création PASS.
- Mesures : CPU/RAM/I/O backend sous polling actif documentées (profils Minimal + Recommandé) PASS.

---

## T-07-E — Studio D5 (Investigation)

**Objectif :** investigation causale d'une décision WAF par événement (UC-D5-001 à UC-D5-005). Capitalise sur `docs/design/studio-d5.md` et le prototype T-01-G.

**Route :** `/investigation/studio`

**Données :** `GET /api/runs/{id}/events`, `GET /api/runs/{id}/events/{event_id}`, `GET /api/runs/{id}/verdicts`, `GET /api/runs/{id}/observations`.

### Modèle de données partagé

Un seul pipeline de transformation : réponses API LOT-06 → `StudioJourneyModel` (TypeScript). La scène SVG et le graphe React Flow consomment `StudioJourneyModel` sans transformation supplémentaire. Pas de modèle métier concurrent.

```
API LOT-06 → mapper → StudioJourneyModel → { SVGScene, CausalGraphFlow, Timeline, Inspector }
```

`StudioJourneyModel` : liste d'étapes (acteur, timestamp, direction, detectionStatus, action, provenance, correlationQuality, observationLimits, impactSimulated, rulesTriggered, nativeScore masqué) + relations de corrélation entre étapes.

### Architecture de rendu (depuis studio-d5.md, D-23)

| Composant | Technologie | Raison |
|-----------|------------|--------|
| Scène principale D5 | SVG à coordonnées maîtrisées | Contrôle total de la composition, pas de débordement viewport aux 4 résolutions |
| Cartouches HTTP | HTML/CSS | Lisibilité, accessibilité native |
| Graphe causal panoramique | React Flow | Zoom, pan, nœuds dynamiques. Validé offline T-01-G. |
| Chronologie | HTML/CSS | Liste sémantique, accessible |
| Inspecteur | HTML/CSS | Formulaire de détail, focus naturel |

**Tokens D5 (studio-d5.md) :** `--d5-bg` #05111e, `--d5-panel` #0a192a, `--d5-raised` #10233a, cyan #63d3ff (requête), blocage #ff8291, autorisation #8ae5b3, détection #ffcd72, incertitude #b7c8e0.

**Composants :**

*Scène SVG :*
- Acteurs Runner, WAF, cible dessinés en SVG (faces, volumes, socles). Flux HTTP bidirectionnels (requête/réponse). Canaux continus = flux parcouru, traits discontinus = étape future/indéterminée/interrompue.
- 4 états décision WAF : autorisé, bloqué, détecté, inconnu — couleur + forme + texte (jamais couleur seule).
- Étapes non observées : trait discontinu + libellé `observationLimits`. Rien n'est inventé.
- Données `impact_simulated=True` : identifiées visuellement.
- Responsive : inspecteur empilé aux largeurs étroites, liste HTML pour les événements.
- Qualification sur les 4 résolutions de référence (desktop large, desktop normal, tablette paysage, mobile).

*Chronologie (UC-D5-004) :*
- Événements dans l'ordre `timestamp`, filtrés par `source`. Champs affichés : `correlationId`, `source`, `componentId`, `eventType`, `direction`, `processingStage`, `detectionStatus`, `action`, `provenance`, `correlationQuality`, `maskedAt`, `timestamp`. `observationLimits` si étapes non observées.
- Sélection d'un événement → scène, graphe, inspecteur et rejeu partagent le même `event_id`.

*Graphe causal React Flow (UC-D5-002) :*
- Nœuds : composant source, règles déclenchées (`rulesTriggered`), règle principale (`ruleIdNormalized`), décision finale (`action`), score natif masqué si disponible.
- Nœuds non observés : `observationLimits` explicite.
- Rendu offline (aucune ressource externe).

*Inspecteur contextuel :*
- Provenance OBSERVED/INFERRED/SIMULATED/UNKNOWN : libellé explicite. `correlation_quality` : direct/indirect/none. Scores natifs masqués ; limites d'interprétation indiquées. `raw_data` absent.

*Corrélation WAF-target (UC-D5-005) :*
- Décision WAF + observation target côte à côte. `correlation_quality` explicite. 403 ≠ blocage WAF prouvé (note affichée). Absence événement WAF ≠ non-détection.

*Rejeu visuel :*
- Animation sur données capturées. Aucun échange HTTP réel. Commandes clavier (flèches, Home/End). `prefers-reduced-motion` respecté.

*Replay API (UC-D5-003, D-44) :* reporté à LOT-08. Le Studio LOT-07 affiche un bouton visible mais désactivé avec note "Disponible en LOT-08" pour préserver la traçabilité dans la V1.

**Tests TDD T-07-E :**
- `StudioJourneyModel` : mapper produit un modèle cohérent depuis une fixture API PASS (Vitest).
- Scène SVG et graphe React Flow consomment le même `StudioJourneyModel` PASS (Vitest).
- État BLOQUÉ → couleur + forme + texte corrects (pas couleur seule) PASS.
- `observationLimits` présent → étapes manquantes affichées, pas inventées PASS.
- `correlation_quality=none` → signalé sans invention PASS.
- 403 → note "non suffisant comme preuve de blocage WAF" présente PASS.
- `raw_data` absent de l'affichage PASS.
- Graphe React Flow sans violation CSP `default-src 'self'` PASS.
- Navigation clavier : nœuds et boutons de rejeu focusables, focus visible PASS.
- 4 résolutions de référence : scène rendue sans débordement PASS (Playwright).
- 100 événements dans la timeline → pas de freeze (mesuré) PASS.
- Mode démo : fixture identifiée `_simulated`, aucun appel API réel PASS.
- FR/EN : libellés provenance et états corrects dans les 2 langues PASS.

---

## T-07-F — Métriques, Benchmark et Reports

**Objectif :** consulter les métriques et comparer les adaptateurs (UC-MET-001 à UC-MET-005, UC-CAMP-005, UC-CAMP-006, UC-DATA-005). Étendu en F86 (lot-14) : Benchmark autonome, RunSelector, comparaison libre, filtres `/api/reports`, `snapshotSummary`.

**Routes :** `/benchmark`, `/reports`

### Benchmark

**Données :** `GET /api/runs/{id}/metrics`, `GET /api/experiments/{id}/metrics`, `GET /api/runs/{id}/verdicts`, `GET /api/runs/{id}/completeness`.

**Contenu :**
- Matrices détection et prévention affichées séparément. Chaque ratio : valeur + numérateur + dénominateur + `na_reason` si null (jamais masqué).
- Latences P50/P95/P99 bloquées / passantes / erreur **séparément**. `sample_size`, `low_sample`, `percentile_method` visibles.
- Section `unknowns` (effectif + raisons), section `coverage`, section complétude.
- 403 ≠ blocage WAF prouvé : note explicite. Absence d'événement WAF ≠ absence de détection : note explicite.
- `impact_simulated=True` : données séparées, identifiées.
- Comparaisons A↔C, B↔C, A↔B : `comparability` affiché. `not_comparable` → mise en garde, chiffres sans présentation comme résultats fiables. Raisons listées.
- ECharts : histogramme latences par type d'action.

### Benchmark autonome — F86 (lot-14)

**Données supplémentaires :** `GET /api/reports?adapter_type=&execution_path=&campaign_name=` (filtres), `GET /api/runs/{A}/compare/{B}` (comparaison libre cross-campagne).

**4 modes d'accès :**

| URL | Mode |
|-----|------|
| `/benchmark` | État vide (liste des 5 derniers runs ou message) |
| `/benchmark?run=<id>` | Run individuel — métriques F82/F83 |
| `/benchmark?experiment=<id>` | Expérience A/B/C — paires et overhead |
| `/benchmark?run_a=<id>&run_b=<id>` | Comparaison libre cross-campagne |

**RunSelector (`src/frontend/src/components/benchmark/RunSelector.tsx`) :** dialog 3 onglets.
- Onglet A : liste des runs depuis `/api/reports?limit=100`, filtres `adapter_type`, `execution_path`, `campaign_name`. `snapshotSummary` affiché (paranoia, crsVersion, wafMode). Clic → URL `?run=<id>`.
- Onglet B : 2 sélecteurs indépendants, bouton Comparer activé dès 2 runs distincts → URL `?run_a=...&run_b=...`.
- Onglet C : groupby `experimentId`, seuls les groupes ≥ 2 runs sont affichés. Clic → URL `?experiment=<id>`.

**Mode comparaison libre :** appelle `GET /api/runs/{A}/compare/{B}`. Affiche `comparability`, `study_variable_differences`, latences P50/P95/P99 côte à côte, mention "Surcoût WAF" uniquement si un run a `execution_path=C`.

**Filtres `/api/reports` (backend, F86) :** `adapter_type` (exact), `execution_path` (exact), `campaign_name` (ILIKE). `snapshotSummary : {paranoiaLevel, crsVersion, wafMode}` chargé en 1 requête bulk.

**Champs supplémentaires dans `/api/runs/{A}/compare/{B}` :** `runA.executionPath`, `runA.campaignId`, `runA.campaignName`, `runB.executionPath`, `runB.campaignId`, `runB.campaignName` (pour breadcrumb et affichage contexte).

### Reports (enrichi F75)

**Données :** `GET /api/reports?offset=0&limit=20` → liste paginée des runs terminaux (COMPLETED / FAILED / INTERRUPTED / CANCELLED) ayant au moins 1 ScenarioResult. Triés par `completed_at` décroissant.

**Champs par item :** `runId`, `campaignId`, `campaignName`, `experimentId`, `executionPath`, `adapterType`, `targetMode`, `completedAt`, `dataCompleteness`, `htmlUrl` (`/api/runs/{id}/reports/html`), `jsonUrl` (`/api/runs/{id}/reports/json`).

**Libellés des chemins d'exécution (`PATH_LABELS`) :**

| Chemin | Libellé affiché |
|--------|-----------------|
| A | WAF-actif |
| B | WAF-passif |
| C | Baseline-directe |

**Affichage par carte :** `campaignName_pathLabel_adapterType` (délimiteur `_`). `data_completeness=partial` → texte en jaune. HTML chargé en lazy via `fetch` + `iframe srcdoc` sandboxé (pas de `dangerouslySetInnerHTML`). JSON exporté via `<a href download>`.

**Tests Playwright (10) :** `src/frontend/e2e/reports-f75.spec.ts` — page charge sans erreur JS, titre visible, état liste/vide/erreur, `GET /api/reports` 200 + champs requis, pagination offset/limit, boutons HTML/JSON visibles si items, clic iframe, `GET .../reports/html` 200 text/html, `GET .../reports/json` 200 schema_version 1.0.

**Tests TDD T-07-F :**
- `metric_value=null` → `na_reason` affiché, valeur absente PASS.
- Latences bloquées / passantes dans des colonnes distinctes PASS.
- `comparability=not_comparable` → mise en garde, chiffre non présenté PASS.
- `data_completeness=partial` → mention explicite PASS.
- `low_sample=true` → flag visible PASS.
- Note 403 présente PASS. Note absence événement présente PASS.
- Rapport HTML consultable sans quitter l'UI PASS.
- FR/EN : libellés métriques corrects dans les 2 langues PASS.

**Tests TDD F86 (lot-14) :**
- Bouton "Sélectionner une analyse" présent sur `/benchmark` PASS (`t-benchmark-selector.test.tsx`).
- Bouton "Changer d'analyse" présent quand run chargé PASS.
- RunSelector : dialog s'ouvre, onglet A affiche les items PASS.
- Onglet A : filtre `adapter_type` envoie paramètre au backend PASS.
- Onglet A : item avec `snapshotSummary=null` → rendu sans crash PASS.
- Onglet B : bouton Comparer désactivé avec 1 seul run sélectionné PASS.
- Onglet C : groupby `experimentId` correct PASS.
- Mode `?run_a=A&run_b=B` : appel `/api/runs/A/compare/B` PASS (`t-benchmark-free-compare.test.tsx`).
- Latences P50/P95/P99 affichées côte à côte PASS.
- Mention "Surcoût WAF" absente sans `execution_path=C` (test négatif) PASS.
- Mention "Surcoût WAF" présente avec `execution_path=C` (test positif) PASS.
- `comparability=not_comparable` → mise en garde visible PASS.
- `dataCompleteness.runA=partial` → mention explicite PASS.
- Erreur 404 → message d'erreur orientant PASS.
- Backend : `GET /api/reports?adapter_type=X` → filtre effectif PASS (`test_reports_filters.py`).
- Backend : `GET /api/reports?execution_path=A` → filtre effectif PASS.
- Backend : `GET /api/reports?campaign_name=foo` → ILIKE effectif PASS.
- Backend : `adapter_type` inexistant → `[]` sans erreur 500 PASS.
- Backend : `snapshotSummary` présent si `run_snapshot_id` non null PASS.
- Backend : snapshots chargés en 1 requête bulk PASS.

**Tests E2E Playwright F86 :** `src/frontend/e2e/benchmark-autonomous.spec.ts`
- P1 : `/benchmark` charge sans erreur JS, état vide ou liste visible PASS.
- P2 : RunSelector s'ouvre, onglet A et filtre adapter_type fonctionnels PASS.
- P3 : clic run → URL `?run=<id>`, bouton "Changer d'analyse" présent PASS.
- P4 : onglet B → URL `?run_a=...&run_b=...`, section latences visible PASS.
- P5 : changement de sélection met à jour l'URL sans rechargement de page PASS.
- P6 : non-régression F82/F83 — métriques, partial, snapshotSummary PASS.

---

## T-07-G — Learning Center et Checkpoints

**Objectif :** ateliers pédagogiques et gestion des checkpoints (UC-PED-001 à UC-PED-005, UC-CKPT-001 à UC-CKPT-005).

**Routes :** `/learning`, `/checkpoints`

**Données :** métadonnées ateliers via endpoint backend `GET /api/learning/workshops` (backend sert `learning/` en lecture seule). `GET /api/checkpoints`, `POST /api/checkpoints`, `POST /api/checkpoints/{id}/restore`.

**Endpoint `GET /api/learning/workshops` (A-07-2) :**
- Backend sert les fichiers `learning/` en lecture seule. Aucune DB dédiée. Aucun service de plugins.
- Validation des chemins : protection contre les traversées de répertoire (path traversal). Accès restreint au répertoire `learning/`.
- Validation des métadonnées et références (statut, lot, niveau valides).
- Cache HTTP côté backend (ETag / Last-Modified) : modifications de `learning/` détectées sans redémarrage.
- Contenu malveillant dans les métadonnées : échappé côté frontend (React JSX par défaut). Markdown non rendu dynamiquement.
- Maîtrise des lectures disque : lecture à la demande, pas de scan récursif systématique à chaque requête.
- Moteur fonctionnel sans patrimoine pédagogique (liste vide, pas d'erreur fatale).

**Learning Center :**
- Catalogue : ID, titre, statut, lot minimum, niveau, durée, prérequis, capacités requises.
- Atelier PLANNED/DRAFT ou lot minimum non qualifié → bouton Démarrer absent.
- Démarrage : restaure checkpoint `factory` ou `instructor` via `LabResetService.restore_checkpoint()`. Pré-validations (hash corpus, digests, Watchdog HEALTHY, 0 run actif) affichées avant action.
- Vue formateur (UC-PED-005) : runs de session, métriques, `data_completeness`, liens rapports. Mono-utilisateur (D-25) : pas de RBAC implicite.

**Checkpoints :**
- Liste avec rôle, date, hash corpus, digest image.
- Création checkpoint `user` : hors run actif uniquement. Confirmation explicite.
- Restauration : confirmation avec nom du checkpoint saisi (D-38). Pré-validations PV-1 à PV-12 affichées. Résultat : PASS ou `needs-verification`.
- Checkpoints `factory` et `instructor` : boutons Supprimer et Modifier absents (D-38). `--force` absent de l'UI.

**Tests TDD T-07-G :**
- Atelier PLANNED → bouton Démarrer absent PASS.
- Restauration réussie → consignes affichées PASS.
- Restauration avec hash corpus divergent → blocage, message explicite PASS.
- Checkpoint `factory` → boutons Supprimer et Modifier absents PASS.
- Création checkpoint en run actif → refus immédiat PASS.
- `data_completeness` explicite dans la vue formateur PASS.
- Path traversal : `GET /api/learning/workshops?path=../../etc/passwd` → 400/404 PASS.
- Moteur sans `learning/` → liste vide sans erreur fatale PASS.
- Modification `learning/workshops/` → aucun rebuild frontend requis PASS.
- FR/EN : libellés ateliers et checkpoints corrects dans les 2 langues PASS.

---

## T-07-H — Transversaux (accessibilité, sécurité comportementale, offline, performances, E2E, plateformes)

**Objectif :** valider les critères C-07 transversaux pour l'ensemble des écrans.

### Accessibilité

- axe-core : 0 violation critique WCAG 2.2 AA sur chaque écran (Playwright).
- Navigation clavier Tab → focus visible (`:focus-visible`) sur chaque composant interactif.
- Alternatives textuelles aux graphes (SVG D5 `aria-label`, ECharts table cachée accessible).
- Reflow : lisible à 320 px de largeur.
- `prefers-reduced-motion` : animations désactivées, contenu inchangé.
- Tests manuels ciblés sur les aspects non démontables par axe-core : lisibilité densité information, ergonomie interactive D5, navigation séquentielle chronologie.

### Sécurité frontend — tests comportementaux indépendants

Le grep `dangerouslySetInnerHTML` est une première détection. Les tests suivants valident le comportement réel (Playwright) :

- Payload XSS (`<script>alert(1)</script>`) dans un nom de scénario, observation ou rapport → affiché comme texte, 0 alert exécuté PASS.
- Contenu Markdown malveillant (`[text](javascript:alert(1))`) dans une métadonnée atelier → rendu texte brut PASS.
- Lien externe dans un rapport HTML (`http://external`) → non rendu comme lien cliquable dans le dashboard PASS.
- Chargement de ressource externe bloqué : CSP violation loguée en console, 0 ressource externe chargée PASS.
- CSP header effectivement présent et correctement configuré sur toutes les routes Nginx PASS.
- React Flow v11 : 0 violation CSP `default-src 'self'` lors du rendu (Playwright network log) PASS.
- Mode `real` + données `_simulated` : 0 donnée synthétique affichée PASS.
- Appel API direct non autorisé depuis le navigateur (ex. `POST /api/admin/reset`) : backend refuse si route inexistante ou protégée PASS.

### Internationalisation

- FR et EN : tous les écrans lisibles sans clé manquante ni texte brut `{key}` PASS.
- Sélection de la langue dans Settings : persistance locale (localStorage), rechargement instantané PASS.
- `i18next-parser` : 0 clé manquante en CI PASS.
- Identifiants techniques (noms de règles WAF, CWE, payloads) : non traduits PASS.
- Dates et fuseaux : ISO 8601 UTC, affichage local cohérent via Intl.DateTimeFormat PASS.

### Offline et bundle

- Offline VM : application fonctionnelle sans accès réseau externe PASS.
- 0 URL externe dans le HTML Vite (`http://`, `https://`, `//` absents du bundle) PASS.
- `raw_data` absent de tous les affichages PASS.

### Performances

- Bundle size hors Monaco < 1 Mo PASS.
- Chargement initial sur VM Minimal (2 vCPU / 3,8 Go) < 3 s (mesuré) PASS.
- 100 événements dans la timeline Studio D5 → pas de freeze (Playwright, mesuré) PASS.
- Rafraîchissement Live Monitor sur run 15 scénarios : 0 accumulation mémoire (mesuré) PASS.
- CPU/RAM hôte (navigateur) et VM (backend + Watchdog) sous consultation simultanée : mesurés séparément, documentés sur Minimal et Recommandé PASS.

### E2E (Playwright)

- PJ-004 (Investigation) : événements corrélés, graphe affiché, parcours complet PASS.
- PJ-008 (Pédagogie) : atelier démarré depuis checkpoint instructor, formateur consulte les résultats PASS.
- PJ-002 (dimension UI) : campagne depuis checkpoint restauré, run A complété, résultats consultables PASS.
- PJ-006 (dimension UI) : rapport HTML et JSON accessibles et exportables PASS.
- Parcours FR et EN : chaque parcours E2E principal exécuté dans les 2 langues PASS.
- Non-régression résultats réels C-05 et C-06 PASS.

### Plateformes

- **Debian hôte** (priorité) : navigateur Chromium ou Firefox. Qualification complète.
- **Windows hôte** : installation offline, isolation réseau, Watchdogs N1/N2, certificats + confiance navigateur, accès dashboard, campagnes, parcours fonctionnels, ressources, performances, cycle de vie. Statut : NON_EXÉCUTÉ jusqu'à qualification réelle. Aucune compatibilité Windows déclarée sans preuve. 0 dépendance Windows dans le code applicatif (D-11).

---

## T-07-I — Contrôles comportementaux VM (G27–G39)

Non-régression G1–G26 en tête de script (bloquant si FAIL).

| ID | Scénario | Bloquant C-07 |
|----|----------|--------------|
| G27 | Dashboard charge sur VM réelle, Watchdog HEALTHY, campagne réelle affichée | Oui |
| G28 | Watchdog FAILED : BlockingBanner visible, lancement bloqué | Oui |
| G29 | Studio D5 : scène SVG rendue sur VM offline, sans ressource externe dans le DOM | Oui |
| G30 | Studio D5 : timeline d'un run réel affiche les événements corrélés en ordre chronologique | Oui |
| G31 | Graphe causal React Flow : nœuds règles et décision corrects sur un run réel | Oui |
| G32 | `correlation_quality=none` : signalé sans invention de causalité | Oui |
| G33 | Métriques run réel : recall_det et FPR_det correspondent aux verdicts manuellement vérifiables | Oui |
| G34 | `data_completeness=partial` : mention explicite dans métriques et Live Monitor | Oui |
| G35 | Navigation clavier Tab visible sur Overview, Studio D5, Benchmark et Learning | Oui |
| G36 | Offline : application fonctionnelle sans accès réseau externe | Oui |
| G37 | Démarrage atelier depuis l'UI : checkpoint restauré, consignes affichées, run possible | Oui |
| G38 | Mode démonstration (`simulated`) : Studio D5 affiché, données identifiées, 0 appel API réel | Oui |
| G39 | Interface FR et EN : écrans principaux lisibles sans clé manquante ni texte brut | Oui |

---

## Critère C-07

| Critère | Bloquant |
|---------|---------|
| **T-07-A** Dockerfile multi-stage : `npm ci --offline` + `vite build` PASS. Bundle < 1 Mo hors Monaco. 0 URL externe. | Oui |
| **T-07-A** Mode `real` + backend absent → erreur explicite, 0 fallback silencieux. | Oui |
| **T-07-A** CSP `default-src 'self'` : React Flow et ECharts sans violation. | Oui |
| **T-07-A** i18n : 0 clé manquante FR/EN en CI. 0 chaîne UI dispersée dans le code. | Oui |
| **T-07-B** Overview + Security & Health : Watchdog FAILED bloquant. HEALTHY sans badge fausse certification. | Oui |
| **T-07-C** Lab Management : 0 bouton bascule adaptateur. État ADAPTER_READY + instruction CLI affichée. | Oui |
| **T-07-D** Campaigns : tous états run affichés. INTERRUPTED distinct de CANCELLED. | Oui |
| **T-07-D** Live Monitor : polling suspendu page invisible. 0 requête concurrente. Backoff actif. Reconnexion sans relancement. | Oui |
| **T-07-E** Studio D5 : modèle partagé `StudioJourneyModel`. Scène SVG, graphe React Flow, timeline, inspecteur. | Oui |
| **T-07-E** `observationLimits` affiché. `raw_data` absent. 403 ≠ preuve blocage WAF. `correlation_quality=none` sans invention. | Oui |
| **T-07-E** 4 résolutions de référence qualifiées. Replay visuel fonctionnel au clavier. | Oui |
| **T-07-F** Métriques : numérateur/dénominateur visibles. `na_reason` non masqué. Latences séparées. `comparability=not_comparable` → mise en garde. | Oui |
| **T-07-F / F86** Benchmark autonome : RunSelector 3 onglets, mode libre `?run_a&run_b`, filtres `/api/reports` (adapter_type, execution_path, campaign_name ILIKE), `snapshotSummary` bulk. | Oui (lot-14) |
| **T-07-G** Learning Center : catalogue, démarrage atelier, vue formateur. 0 RBAC implicite. | Oui |
| **T-07-G** Checkpoints : factory/instructor protégés (boutons absents). Path traversal bloqué. | Oui |
| **T-07-H** axe-core : 0 violation critique WCAG 2.2 AA sur chaque écran. Tests manuels accessibilité ciblés. | Oui |
| **T-07-H** Tests comportementaux XSS, Markdown, liens, CSP effective, React Flow CSP compat. | Oui |
| **T-07-H** Performances : chargement < 3 s sur Minimal. 100 événements D5 sans freeze. CPU/RAM mesurés séparément hôte/VM. | Oui |
| **T-07-H** PJ-004 et PJ-008 complets. Parcours E2E en FR et EN. Non-régression C-05 et C-06. | Oui |
| **T-07-H** Plateau Debian hôte qualifié. Windows NON_EXÉCUTÉ déclaré explicitement. | Oui |
| **T-07-I** G27–G39 PASS. Non-régression G1–G26 incluse. | Oui |
| Accord humain explicite avant clôture (C-07). | Oui |

**Qualification Windows V1 :** conditionne la labellisation "V1 compatible Windows", pas la clôture de C-07. Critères listés en T-07-H.

---

## Qualification fonctionnelle indépendante (Codex — FQ-01 à FQ-10)

**Outils :** Playwright (qualifié offline en T-01-G), axe-core, pytest (dimensions API/CLI). Tests manuels pour aspects non automatisables (ergonomie D5, accessibilité interactive).

**UC couverts (nouvelles dimensions UI) :**

| Domaine | UC | Dimension nouvelle |
|---------|----|--------------------|
| UC-D5 | 001–005 | UI (toutes nouvelles) |
| UC-PED | 001–005 | UI |
| UC-CAMP | 001–006 | UI |
| UC-CKPT | 001–005 | UI |
| UC-MET | 001–005 | UI |
| UC-WD | 001–002 | UI |
| UC-WAF | 001–002 | UI |
| UC-ISOL | 001–002 | UI |
| UC-RSRC | 001–004 | UI |
| UC-DATA | 005 | UI |
| UC-SCN | 001–003 | UI |
| UC-TGT | 001–002 | UI |

Aucun nouveau UC requis. 0 doublon dans le catalogue 118 UC.

**Parcours transversaux activés :** PJ-004 (Investigation), PJ-008 (Pédagogie), PJ-002 et PJ-006 (dimension UI).

**Qualification :** FR et EN qualifiés. Mode démonstration et exploitation réelle qualifiés séparément. Boucle GitHub Issues `functional-test lot-07` → correction TDD Claude → requalification Codex → clôture après preuve. DEV-001 : 1 agent actif à la fois.

---

## Gouvernance et prérequis

- LOT-01 accordé et clôturé : skeleton React, routes stubées, composants fondamentaux, prototype Studio D5, design system.
- LOT-06 accordé et clôturé (C-06) pour la qualification VM et les écrans d'investigation réels.
- Développement local T-07-A à T-07-H sur données synthétiques autorisé après accord LOT-01.
- DEV-001 : 1 seul agent actif à la fois sur le code.
- Accord humain requis avant démarrage de l'implémentation.
- Accord humain requis avant clôture LOT-07 (C-07).
- GOV-02 : aucune décision structurante sans accord humain.
- Avant tout nouveau composant partagé : vérifier l'inventaire LOT-01 (`docs/design/component-inventory.md`).
- Le frontend ne devient pas une source de vérité métier.

---

## Impact pédagogique

- **W-05** : PLANNED → READY.
- **W-06** : PLANNED → READY (matrices UI).
- **W-07** : PLANNED → READY (Studio D5 qualifié).
- **W-09** : PLANNED → READY (Benchmark UI qualifié).

Les ateliers restent en PLANNED jusqu'à exécution réelle qualifiée. Données simulées identifiées séparément.

---

## Références

- Design Studio D5 et décision SVG/React Flow : [`docs/design/studio-d5.md`](../../../../../docs/design/studio-d5.md)
- Prototype T-01-G et preuves qualification D5 : [`docs/preuves/reprise-lot-01-d5-20261212/README.md`](../../../../../docs/preuves/reprise-lot-01-d5-20261212/README.md)
- Skeleton React, stack, composants fondamentaux : [`LOT-01/README.md`](../LOT-01/README.md)
- Contrats API D5, métriques, verdicts : T-06-E dans [`LOT-06/README.md`](../LOT-06/README.md)
- Architecture frontend B2 et modes : [`FRONTEND-PACKAGING-STUDY.md`](../../../architecture/FRONTEND-PACKAGING-STUDY.md)
- Cas d'utilisation : [`UC-D5.md`](../../../use-cases/UC-D5.md), [`UC-MET.md`](../../../use-cases/UC-MET.md), [`UC-PED.md`](../../../use-cases/UC-PED.md), [`UC-CAMP.md`](../../../use-cases/UC-CAMP.md), [`UC-CKPT.md`](../../../use-cases/UC-CKPT.md)
- Parcours transversaux : [`TRANSVERSAL-JOURNEYS.md`](../../../use-cases/TRANSVERSAL-JOURNEYS.md) (PJ-004, PJ-008)
- Qualification fonctionnelle Codex : [`FUNCTIONAL-QUALIFICATION.md`](../../../testing/FUNCTIONAL-QUALIFICATION.md) (FQ-01 à FQ-10)
- Décisions : [`DECISIONS.md`](../../../governance/DECISIONS.md) (D-20, D-23, D-25, D-29-A, D-29-C, D-36, D-38, D-43, D-44, PKG-06)
- Sécurité : [`SECURITY.md`](../../../security/SECURITY.md)
- Développement : [`DEVELOPMENT.md`](../../DEVELOPMENT.md)
