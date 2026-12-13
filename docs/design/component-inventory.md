# Inventaire des composants React V1 — WAF Playground

**Version :** 1.0
**Racine des composants :** `src/frontend/src/components/`
**Stack :** React 18 + TypeScript + Tailwind CSS 3 + shadcn/ui + Lucide React
**Conventions :** 1 fichier = 1 composant, nommage PascalCase, export nommé

> **Règle Monaco :** `DiffViewer` est le seul composant qui charge Monaco Editor. L'import est toujours **dynamique** (`React.lazy` + `Suspense`) pour maintenir Monaco hors du bundle principal. Cette règle ne souffre aucune exception.

---

## Catégorie 1 — Fondamentaux

Composants de base réutilisés dans toute l'application.

### SeverityBadge

| Champ | Valeur |
|---|---|
| **Chemin** | `src/frontend/src/components/ui/SeverityBadge.tsx` |
| **Description** | Affiche un niveau de sévérité avec 3 signaux simultanés : couleur, libellé texte, pictogramme. L'information n'est jamais transmise par la couleur seule. |
| **Props clés** | `level: 'critical' \| 'high' \| 'medium' \| 'low' \| 'info' \| 'ok' \| 'unknown'`, `size?: 'sm' \| 'md'`, `showIcon?: boolean`, `showLabel?: boolean` |
| **États** | 7 niveaux (Critique, Haute, Moyenne, Basse, Info, OK, Inconnu) |
| **Dépendances** | Lucide React (`Flame`, `AlertTriangle`, `AlertCircle`, `Info`, `CheckCircle`, `HelpCircle`) |
| **Périmètre** | V1 |

---

### IsolationStatus

| Champ | Valeur |
|---|---|
| **Chemin** | `src/frontend/src/components/ui/IsolationStatus.tsx` |
| **Description** | Affiche l'état du check d'isolation de la VM (résultat de `check_isolation_vm`). 3 états : PASS, FAIL, INDÉTERMINÉ. |
| **Props clés** | `state: 'pass' \| 'fail' \| 'indeterminate'`, `returnCode?: number`, `compact?: boolean` |
| **États** | pass / fail / indeterminate |
| **Dépendances** | Lucide React (`ShieldCheck`, `ShieldX`, `ShieldQuestion`), shadcn/ui `Tooltip` |
| **Périmètre** | V1 |

---

### MetricCard

| Champ | Valeur |
|---|---|
| **Chemin** | `src/frontend/src/components/ui/MetricCard.tsx` |
| **Description** | Card affichant 1 métrique clé : label, valeur principale, unité optionnelle, variation signée, icône, coloration par sévérité. |
| **Props clés** | `label: string`, `value: number \| string \| null`, `unit?: string`, `delta?: number`, `deltaLabel?: string`, `icon?: LucideIcon`, `severity?: SeverityLevel`, `loading?: boolean` |
| **États** | Normal, Chargement (skeleton), Valeur inconnue (`null` → `UnknownIndicator`) |
| **Dépendances** | `UnknownIndicator`, `SeverityBadge`, Lucide React |
| **Périmètre** | V1 |

---

### EmptyState

| Champ | Valeur |
|---|---|
| **Chemin** | `src/frontend/src/components/ui/EmptyState.tsx` |
| **Description** | Affiché quand une liste ou un jeu de données est vide. Icône centrée, titre, description optionnelle, action optionnelle. |
| **Props clés** | `title: string`, `description?: string`, `icon?: LucideIcon`, `action?: { label: string; onClick: () => void }` |
| **États** | Statique |
| **Dépendances** | Lucide React (`Inbox` par défaut) |
| **Périmètre** | V1 |

---

### LoadingState

| Champ | Valeur |
|---|---|
| **Chemin** | `src/frontend/src/components/ui/LoadingState.tsx` |
| **Description** | Remplace le contenu pendant un chargement. Génère des skeletons adaptés au variant. Respecte `prefers-reduced-motion`. |
| **Props clés** | `variant?: 'table' \| 'cards' \| 'chart' \| 'full'`, `rows?: number`, `message?: string` |
| **États** | Animé (`animate-pulse`) ou statique (si `prefers-reduced-motion`) |
| **Dépendances** | shadcn/ui `Skeleton` |
| **Périmètre** | V1 |

---

### UnknownIndicator

| Champ | Valeur |
|---|---|
| **Chemin** | `src/frontend/src/components/ui/UnknownIndicator.tsx` |
| **Description** | Représentation explicite d'une valeur inconnue, non disponible ou hors plage. Interdit de masquer une valeur `null` ou `undefined`. |
| **Props clés** | `mode?: 'dash' \| 'label'`, `tooltip?: string`, `inline?: boolean` |
| **États** | 2 modes d'affichage : "—" (dash) ou "Inconnu" (label) |
| **Dépendances** | shadcn/ui `Tooltip` |
| **Périmètre** | V1 |

---

### BlockingBanner

| Champ | Valeur |
|---|---|
| **Chemin** | `src/frontend/src/components/ui/BlockingBanner.tsx` |
| **Description** | Bandeau non dismissible affiché quand `check_isolation_vm ≠ 0`. Informe l'utilisateur que les actions de lancement sont désactivées. |
| **Props clés** | `returnCode: number`, `message?: string` |
| **États** | Toujours affiché tant que l'isolation est non-PASS. Non dismissible par construction. |
| **Dépendances** | Lucide React (`ShieldX`), `IsolationContext` |
| **Périmètre** | V1 |

---

## Catégorie 2 — Affichage de données

Composants de tableau et de vue détaillée.

### EventTable

| Champ | Valeur |
|---|---|
| **Chemin** | `src/frontend/src/components/data/EventTable.tsx` |
| **Description** | Tableau des événements WAF avec filtrage multi-critères, pagination, tri, et coloration des sévérités. Utilisé en mode aperçu (5 lignes, Dashboard) et en mode complet (Events). |
| **Props clés** | `events: WafEvent[]`, `loading?: boolean`, `pagination?: PaginationConfig`, `filters?: EventFilters`, `onRowClick?: (event: WafEvent) => void`, `compact?: boolean` |
| **États** | Chargement, Vide, Normal (avec ou sans résultats filtrés), Erreur |
| **Dépendances** | `SeverityBadge`, `UnknownIndicator`, shadcn/ui `Table`, `Badge`, `Pagination` |
| **Périmètre** | V1 |

Colonnes V1 : horodatage, sévérité (`SeverityBadge`), moteur WAF, scénario, règle déclenchée, action (BLOCK / PASS / LOG), source IP.

Filtres V1 : sévérité (multi-select), moteur WAF, campagne, plage de dates, action.

---

### HttpDetail

| Champ | Valeur |
|---|---|
| **Chemin** | `src/frontend/src/components/data/HttpDetail.tsx` |
| **Description** | Affichage read-only d'une paire requête/réponse HTTP brute. Mise en forme des headers, corps, code de statut. Aucune édition possible. |
| **Props clés** | `request: HttpRequest`, `response?: HttpResponse`, `loading?: boolean` |
| **États** | Chargement, Normal, Réponse absente (réponse bloquée avant d'atteindre la cible) |
| **Dépendances** | Police `JetBrains Mono`, `UnknownIndicator` pour les champs absents |
| **Périmètre** | V1 |

Types :
```ts
interface HttpRequest {
  method: string
  url: string
  headers: Record<string, string>
  body?: string
}

interface HttpResponse {
  statusCode: number
  headers: Record<string, string>
  body?: string
  latencyMs?: number
}
```

---

### RuleDetail

| Champ | Valeur |
|---|---|
| **Chemin** | `src/frontend/src/components/data/RuleDetail.tsx` |
| **Description** | Affiche les règles WAF déclenchées pour un événement : identifiant de règle, score, preuves (match, partie de la requête ciblée), décision finale. |
| **Props clés** | `rules: TriggeredRule[]`, `totalScore?: number`, `decision: 'block' \| 'pass' \| 'log'`, `loading?: boolean` |
| **États** | Chargement, Normal, Vide (aucune règle déclenchée) |
| **Dépendances** | `SeverityBadge`, `UnknownIndicator`, Lucide React |
| **Périmètre** | V1 |

---

### ConfusionMatrix

| Champ | Valeur |
|---|---|
| **Chemin** | `src/frontend/src/components/data/ConfusionMatrix.tsx` |
| **Description** | Matrice de confusion TP/FP/TN/FN pour évaluer les performances de détection d'un moteur WAF. Affiche les dénominateurs, les taux dérivés (précision, rappel, F1), et indique N/A explicitement quand le calcul est impossible (division par zéro). |
| **Props clés** | `tp: number`, `fp: number`, `tn: number`, `fn: number`, `showDenominators?: boolean`, `showDerivedMetrics?: boolean` |
| **États** | Normal, N/A (dénominateur nul → `UnknownIndicator` avec tooltip explicatif) |
| **Dépendances** | `UnknownIndicator` |
| **Périmètre** | V1 |

> N/A ne signifie pas zéro. Un N/A masqué est une erreur. Chaque cellule N/A affiche `UnknownIndicator` avec `tooltip="Calcul impossible : dénominateur nul"`.

---

## Catégorie 3 — Graphiques

Composants de visualisation. Bibliothèque principale : **Apache ECharts** (via `echarts-for-react`).

### MetricChart

| Champ | Valeur |
|---|---|
| **Chemin** | `src/frontend/src/components/charts/MetricChart.tsx` |
| **Description** | Graphique combiné histogramme + courbe pour visualiser les métriques de campagne dans le temps : nombre d'événements (barres), taux de détection (courbe), latences P50/P95/P99 (courbes distinctes). |
| **Props clés** | `data: MetricDataPoint[]`, `showLatency?: boolean`, `height?: number`, `loading?: boolean` |
| **États** | Chargement, Vide, Normal |
| **Dépendances** | `echarts-for-react`, `UnknownIndicator` (latences manquantes) |
| **Périmètre** | V1 |

```ts
interface MetricDataPoint {
  timestamp: string        // ISO 8601
  eventCount: number
  detectionRate?: number   // 0–1
  p50Ms?: number
  p95Ms?: number
  p99Ms?: number
}
```

---

### RadarChart

| Champ | Valeur |
|---|---|
| **Chemin** | `src/frontend/src/components/charts/RadarChart.tsx` |
| **Description** | Graphique radar pour comparer les capacités de plusieurs moteurs WAF sur N dimensions (détection SQLi, XSS, traversée de chemin, faux positifs, latence, couverture). |
| **Props clés** | `engines: RadarEngine[]`, `dimensions: string[]`, `height?: number`, `loading?: boolean` |
| **États** | Chargement, Vide (moins de 2 moteurs comparables), Normal |
| **Dépendances** | `echarts-for-react` |
| **Périmètre** | V1 (optionnel — affiché uniquement si au moins 2 moteurs ont des données complètes) |

---

### TimelineChart

| Champ | Valeur |
|---|---|
| **Chemin** | `src/frontend/src/components/charts/TimelineChart.tsx` |
| **Description** | Chronologie des événements d'une campagne sur un axe temporel. Chaque événement est représenté par un point coloré selon sa sévérité. Supporte le défilement et le zoom. |
| **Props clés** | `events: WafEvent[]`, `startTime: string`, `endTime?: string`, `height?: number`, `loading?: boolean` |
| **États** | Chargement, Vide, Normal (campagne en cours avec `endTime` absent) |
| **Dépendances** | `echarts-for-react`, `SeverityBadge` (légende) |
| **Périmètre** | V1 |

---

## Catégorie 4 — Navigation

Composants de structure et de navigation globale.

### Sidebar

| Champ | Valeur |
|---|---|
| **Chemin** | `src/frontend/src/components/layout/Sidebar.tsx` |
| **Description** | Sidebar fixe collapsible (240 px déployée, 56 px réduite). Liste les 13 entrées de navigation V1 avec icône et libellé. Affiche `IsolationStatus` en bas. |
| **Props clés** | `collapsed: boolean`, `onToggle: () => void`, `isolationState: IsolationState` |
| **États** | Déployée, Réduite (icônes seules) |
| **Dépendances** | React Router 6 (`NavLink`), `IsolationStatus`, Lucide React |
| **Périmètre** | V1 |

---

### Breadcrumb

| Champ | Valeur |
|---|---|
| **Chemin** | `src/frontend/src/components/layout/Breadcrumb.tsx` |
| **Description** | Fil d'Ariane généré automatiquement depuis la route active. Affiché en haut de chaque page. |
| **Props clés** | `items: BreadcrumbItem[]` |
| **États** | Statique |
| **Dépendances** | React Router 6 (`Link`), Lucide React (`ChevronRight`) |
| **Périmètre** | V1 |

---

### PageHeader

| Champ | Valeur |
|---|---|
| **Chemin** | `src/frontend/src/components/layout/PageHeader.tsx` |
| **Description** | En-tête de page standard : titre, description optionnelle, actions (boutons) à droite, `Breadcrumb` au-dessus. |
| **Props clés** | `title: string`, `description?: string`, `actions?: ReactNode` |
| **États** | Statique |
| **Dépendances** | `Breadcrumb` |
| **Périmètre** | V1 |

---

## Catégorie 5 — Formulaires

Composants de saisie et de configuration.

### FilterBar

| Champ | Valeur |
|---|---|
| **Chemin** | `src/frontend/src/components/forms/FilterBar.tsx` |
| **Description** | Barre de filtres générique pour les listes (sévérité, moteur, date, statut). Gère l'état des filtres actifs et expose un callback `onChange`. |
| **Props clés** | `filters: FilterConfig[]`, `values: Record<string, unknown>`, `onChange: (values: Record<string, unknown>) => void`, `loading?: boolean` |
| **États** | Normal, Chargement (options de filtre en cours de chargement) |
| **Dépendances** | shadcn/ui `Select`, `Badge`, `DatePicker` |
| **Périmètre** | V1 |

---

### CampaignForm

| Champ | Valeur |
|---|---|
| **Chemin** | `src/frontend/src/components/forms/CampaignForm.tsx` |
| **Description** | Formulaire de création d'une campagne : sélection du moteur WAF, des scénarios, du runner, de la cible, et des options (timeout, threads). Le bouton de soumission est désactivé si `check_isolation_vm ≠ 0`. |
| **Props clés** | `onSubmit: (config: CampaignConfig) => void`, `isBlocked: boolean`, `engines: Engine[]`, `scenarios: Scenario[]`, `loading?: boolean` |
| **États** | Normal, Bloqué (`isBlocked=true` → bouton désactivé + `BlockingBanner`), Soumission en cours |
| **Dépendances** | shadcn/ui `Form`, `Select`, `Input`, `Button`, `BlockingBanner` |
| **Périmètre** | V1 |

---

## Catégorie 6 — Spéciaux

Composants complexes à usage unique ou à forte dépendance externe.

### RequestJourney

| Champ | Valeur |
|---|---|
| **Chemin** | `src/frontend/src/components/special/RequestJourney.tsx` |
| **Description** | Visualisation animée du trajet d'une requête : Runner → WAF → Cible vulnérable. Affiche l'état de chaque étape (en transit, bloqué, passé) et le verdict final. Utilise React Flow pour le graphe. |
| **Props clés** | `journey: RequestJourneyData`, `animated?: boolean`, `height?: number` |
| **États** | En transit (animation active), Bloqué (arrêt au WAF), Passé (atteint la cible), Statique |
| **Dépendances** | `reactflow` (React Flow 11+), Lucide React, `SeverityBadge` |
| **Périmètre** | V1 |

```ts
interface RequestJourneyData {
  requestId: string
  stages: {
    name: 'runner' | 'waf' | 'target'
    status: 'pending' | 'active' | 'blocked' | 'passed'
    latencyMs?: number
  }[]
  verdict: 'block' | 'pass'
}
```

---

### ProgressModule

| Champ | Valeur |
|---|---|
| **Chemin** | `src/frontend/src/components/special/ProgressModule.tsx` |
| **Description** | Affiche la progression d'un apprenant dans un module pédagogique : étapes complétées, étape active, prochaine action. |
| **Props clés** | `module: LearningModule`, `progress: ModuleProgress`, `onStepClick?: (stepId: string) => void` |
| **États** | Non commencé, En cours, Terminé |
| **Dépendances** | shadcn/ui `Progress`, Lucide React (`CheckCircle`, `Circle`, `Lock`) |
| **Périmètre** | V1 |

```ts
interface LearningModule {
  id: string
  title: string
  steps: { id: string; title: string; locked: boolean }[]
}

interface ModuleProgress {
  completedSteps: string[]
  currentStepId?: string
}
```

---

### DiffViewer

| Champ | Valeur |
|---|---|
| **Chemin** | `src/frontend/src/components/special/DiffViewer.tsx` |
| **Description** | Comparaison côte à côte (avant / après) d'une configuration de règle WAF ou d'un fichier de configuration. Mode read-only uniquement. Charge Monaco Editor en lazy loading. |
| **Props clés** | `before: string`, `after: string`, `language?: string`, `height?: number`, `loading?: boolean` |
| **États** | Chargement (Monaco en cours de chargement lazy), Normal |
| **Dépendances** | `@monaco-editor/react` chargé via `React.lazy` + `Suspense` exclusivement |
| **Périmètre** | V1 |

> **Contrainte critique :** Monaco ne doit jamais apparaître dans le bundle principal. Import dynamique obligatoire :
> ```tsx
> const MonacoDiff = React.lazy(() => import('@monaco-editor/react').then(m => ({ default: m.DiffEditor })))
> ```
> Le `Suspense` fallback utilise `LoadingState` variant `'full'`.

---

## Récapitulatif par périmètre

| Composant | Catégorie | Périmètre |
|---|---|---|
| SeverityBadge | Fondamentaux | V1 |
| IsolationStatus | Fondamentaux | V1 |
| MetricCard | Fondamentaux | V1 |
| EmptyState | Fondamentaux | V1 |
| LoadingState | Fondamentaux | V1 |
| UnknownIndicator | Fondamentaux | V1 |
| BlockingBanner | Fondamentaux | V1 |
| EventTable | Affichage données | V1 |
| HttpDetail | Affichage données | V1 |
| RuleDetail | Affichage données | V1 |
| ConfusionMatrix | Affichage données | V1 |
| MetricChart | Graphiques | V1 |
| RadarChart | Graphiques | V1 (optionnel) |
| TimelineChart | Graphiques | V1 |
| Sidebar | Navigation | V1 |
| Breadcrumb | Navigation | V1 |
| PageHeader | Navigation | V1 |
| FilterBar | Formulaires | V1 |
| CampaignForm | Formulaires | V1 |
| RequestJourney | Spéciaux | V1 |
| ProgressModule | Spéciaux | V1 |
| DiffViewer | Spéciaux | V1 |
