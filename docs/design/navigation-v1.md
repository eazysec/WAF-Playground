# Architecture de navigation V1 — WAF Playground

**Version :** 1.0
**Router :** React Router 7
**Type :** SPA (Single Page Application) — pas de navigation côté serveur
**Authentification :** aucune (D-25)
**Routes déclarées dans :** `src/frontend/src/routes/`

---

## 1. Sidebar

### 1.1 Structure

La sidebar est **fixe** (toujours visible), **collapsible** (réduite à des icônes seules sur action utilisateur), et positionnée à gauche. Elle ne disparaît jamais, y compris dans l'état isolation bloqué.

| Propriété | Valeur |
|---|---|
| Largeur déployée | 240 px |
| Largeur réduite | 56 px |
| Position | `fixed left-0 top-0 h-screen` |
| z-index | `z-40` |
| Fond | `bg-[#1a1f2e] border-r border-[#2d3748]` |
| Transition collapse | `motion-safe:transition-width duration-200` |

### 1.2 État isolation bloquant

Quand `check_isolation_vm ≠ 0`, la sidebar affiche `IsolationStatus` en bas avec l'état correspondant. Les 2 états non-PASS sont visuellement distincts et **bloquent tous 2 les lancements** :

| Code retour | `IsolationState` | Libellé | Couleur |
|---|---|---|---|
| 0 | `pass` | Isolation : PASS | Vert |
| 1 | `fail` | Isolation : FAIL — Composants vulnérables bloqués | Rouge |
| 2 ou autre ≠ 0 | `indeterminate` | Isolation : INDÉTERMINÉ — Traité comme FAIL | Orange |

La navigation reste entièrement accessible quelle que soit la valeur. Les pages concernées affichent le `BlockingBanner` (message adapté à l'état) et désactivent les actions de lancement dans les 2 cas non-PASS.

### 1.3 Ordre des entrées (V1)

1. Dashboard
2. WAF Engines
3. Scenarios
4. Campaigns
5. Live Monitor *(accessible depuis une campagne)*
6. Events
7. Investigation
8. Benchmark
9. Rule Lab
10. Learning
11. Reports
12. Adapters
13. Settings

---

## 2. Table des 13 écrans V1

### Dashboard — `/`

| Champ | Valeur |
|---|---|
| **Route** | `/` |
| **Description** | Vue d'ensemble : métriques globales, état des campagnes actives, derniers événements, statut d'isolation |
| **Composants principaux** | `MetricCard`, `IsolationStatus`, `EventTable` (aperçu 5 lignes), `BlockingBanner` (conditionnel) |
| **États** | Chargement, Normal, Bloqué (isolation) |
| **Navigation sortante** | `/campaigns`, `/campaigns/:id/monitor`, `/events`, `/engines` |
| **Périmètre** | V1 |

---

### WAF Engines — `/engines`

| Champ | Valeur |
|---|---|
| **Route** | `/engines` |
| **Description** | Liste des moteurs WAF configurés (ModSecurity, Coraza, AWS WAF…), état, version, adaptateur associé |
| **Composants principaux** | Table engines, `IsolationStatus`, `MetricCard` (disponibilité), `EmptyState`, `BlockingBanner` (conditionnel) |
| **États** | Chargement, Vide (aucun engine configuré), Normal, Erreur, Bloqué |
| **Navigation sortante** | `/adapters`, `/settings` |
| **Périmètre** | V1 |

---

### Scenarios — `/scenarios`

| Champ | Valeur |
|---|---|
| **Route** | `/scenarios` |
| **Description** | Catalogue des scénarios d'attaque disponibles, filtrés par catégorie OWASP, sévérité, statut |
| **Composants principaux** | Table scenarios, `SeverityBadge`, `EmptyState`, `BlockingBanner` (conditionnel) |
| **États** | Chargement, Vide, Normal, Bloqué |
| **Navigation sortante** | `/campaigns` (création avec scénario présélectionné) |
| **Périmètre** | V1 |

---

### Campaigns — `/campaigns`

| Champ | Valeur |
|---|---|
| **Route** | `/campaigns` |
| **Description** | Liste des campagnes de test, création, statut d'exécution, résultats agrégés |
| **Composants principaux** | Table campaigns, `SeverityBadge`, `IsolationStatus`, formulaire de création, `BlockingBanner` (conditionnel) |
| **États** | Chargement, Vide, Normal, Erreur, Bloqué |
| **Navigation sortante** | `/campaigns/:id/monitor`, `/scenarios`, `/engines` |
| **Périmètre** | V1 |

> **Isolation :** si `check_isolation_vm ≠ 0`, le bouton « Lancer une campagne » est désactivé (`disabled` + tooltip explicatif). Les campagnes existantes restent visibles.

---

### Live Monitor — `/campaigns/:id/monitor`

| Champ | Valeur |
|---|---|
| **Route** | `/campaigns/:id/monitor` |
| **Description** | Suivi temps réel d'une campagne en cours : progression, événements live, métriques par scénario |
| **Composants principaux** | `TimelineChart`, `MetricCard`, `EventTable` (live), `RequestJourney`, `BlockingBanner` (conditionnel) |
| **États** | Chargement, Normal (campagne active), Terminé (campagne finie), Erreur, Bloqué |
| **Navigation sortante** | `/campaigns`, `/events`, `/investigation` |
| **Périmètre** | V1 |

---

### Events — `/events`

| Champ | Valeur |
|---|---|
| **Route** | `/events` |
| **Description** | Journal global de tous les événements WAF, avec filtres par sévérité, moteur, campagne, date |
| **Composants principaux** | `EventTable` (pagination complète), `SeverityBadge`, `HttpDetail`, filtres |
| **États** | Chargement, Vide, Normal, Erreur |
| **Navigation sortante** | `/investigation`, `/campaigns/:id/monitor` |
| **Périmètre** | V1 |

---

### Investigation — `/investigation`

| Champ | Valeur |
|---|---|
| **Route** | `/investigation` |
| **Description** | Analyse détaillée d'un événement : requête/réponse HTTP brute, règles déclenchées, scores, preuves |
| **Composants principaux** | `HttpDetail`, `RuleDetail`, `SeverityBadge`, `RequestJourney` |
| **États** | Chargement, Normal, Vide (aucun événement sélectionné), Erreur |
| **Navigation sortante** | `/events` |
| **Périmètre** | V1 |

---

### Benchmark — `/benchmark`

| Champ | Valeur |
|---|---|
| **Route** | `/benchmark` |
| **Description** | Comparaison de performances entre moteurs WAF : matrice de confusion, métriques TP/FP/TN/FN, latences P50/P95/P99 |
| **Composants principaux** | `ConfusionMatrix`, `MetricChart`, `RadarChart`, `SeverityBadge`, `UnknownIndicator` |
| **États** | Chargement, Vide (aucune campagne terminée), Normal, Erreur |
| **Navigation sortante** | `/campaigns`, `/reports` |
| **Périmètre** | V1 |

---

### Rule Lab — `/rule-lab`

| Champ | Valeur |
|---|---|
| **Route** | `/rule-lab` |
| **Description** | Éditeur de configuration WAF : paranoia_level, exclusions, custom_fragment, audit_engine — Apply, Rollback, snapshots, liens vers HTTP Playground et Campaigns |
| **Composants principaux** | `DiffViewer`, `HttpDetail`, `SeverityBadge`, `BlockingBanner` (conditionnel) |
| **États** | Normal, Bloqué (si simulation implique une cible vulnérable) |
| **Navigation sortante** | `/engines`, `/scenarios`, `/investigation?tab=playground`, `/campaigns` |
| **Gap documenté (F-RLB-03)** | L'orientation « simulation sur payload » (envoi d'un payload à la règle en cours d'édition, résultat immédiat) n'est pas implémentée. HTTP Playground (`/investigation?tab=playground`) couvre aujourd'hui le besoin de test sur requête réelle. L'orientation est conservée comme cible envisagée. |
| **Périmètre** | V1 |

---

### Learning — `/learning`

| Champ | Valeur |
|---|---|
| **Route** | `/learning` |
| **Description** | Parcours pédagogiques : challenges guidés, progression par module, explications des mécanismes WAF |
| **Composants principaux** | `ProgressModule`, `SeverityBadge`, `EmptyState` |
| **États** | Chargement, Normal, Vide (aucun module disponible), Erreur |
| **Navigation sortante** | `/scenarios`, `/benchmark` |
| **Périmètre** | V1 |

---

### Reports — `/reports`

| Champ | Valeur |
|---|---|
| **Route** | `/reports` |
| **Description** | Rapports de campagne générés, liste, aperçu JSON/HTML, export |
| **Composants principaux** | Table reports, `SeverityBadge`, `MetricCard`, `EmptyState` |
| **États** | Chargement, Vide, Normal, Erreur |
| **Navigation sortante** | `/benchmark`, `/campaigns` |
| **Périmètre** | V1 |

> **V2 :** export PDF via `/reports/pdf` (hors périmètre V1, documenté section 3).

---

### Adapters — `/adapters`

| Champ | Valeur |
|---|---|
| **Route** | `/adapters` |
| **Description** | Configuration des adaptateurs de connexion aux moteurs WAF (API, socket, fichier log) |
| **Composants principaux** | Table adapters, formulaire de configuration, `IsolationStatus`, `EmptyState` |
| **États** | Chargement, Vide, Normal, Erreur |
| **Navigation sortante** | `/engines` |
| **Périmètre** | V1 |

---

### Settings — `/settings`

| Champ | Valeur |
|---|---|
| **Route** | `/settings` |
| **Description** | Paramètres globaux : chemins, timeouts, préférences UI, vérification isolation |
| **Composants principaux** | Formulaires de configuration, `IsolationStatus`, `MetricCard` (état système) |
| **États** | Normal, Erreur (sauvegarde échouée) |
| **Navigation sortante** | `/adapters`, `/engines` |
| **Périmètre** | V1 |

---

## 3. Pages V2 (documentées, hors périmètre V1)

| Route | Description | Raison du report |
|---|---|---|
| `/packs` | Gestion des packs de scénarios OWASP groupés | Dépend de la V2 du catalogue scénarios |
| `/reports/pdf` | Export PDF d'un rapport de campagne | Dépend d'un renderer PDF (Puppeteer ou équivalent) non intégré en V1 |

Ces routes ne sont pas déclarées dans `src/frontend/src/routes/` en V1. Elles ne doivent pas apparaître dans la sidebar V1.

---

## 4. Règle de l'état isolation bloquant

### 4.1 Déclencheur et mapping d'états

Le code de retour de `check_isolation_vm` est lu au démarrage de l'application et rafraîchi toutes les 30 secondes. Il est disponible dans un contexte React global (`IsolationContext`) sous la forme d'un `IsolationState`.

| Code retour | `IsolationState` | Lancement autorisé |
|---|---|---|
| 0 | `pass` | Oui |
| 1 | `fail` | **Non** |
| 2 ou autre ≠ 0 | `indeterminate` | **Non** |

Les 2 états non-PASS bloquent les lancements. FAIL indique un échec confirmé de l'isolation ; INDÉTERMINÉ indique que le contrôle n'a pas pu conclure (ex. : droits insuffisants, contrôle H-3 partiel). Les 2 s'affichent avec `BlockingBanner` et les actions de lancement désactivées.

### 4.2 Comportement par page

Le comportement est identique pour FAIL et INDÉTERMINÉ : `BlockingBanner` affiché avec le message adapté à l'état, actions de lancement désactivées.

| Page | Comportement si isolation FAIL ou INDÉTERMINÉ |
|---|---|
| Dashboard | `BlockingBanner` affiché en haut, aucune action désactivée (page lecture seule) |
| Campaigns | `BlockingBanner` + bouton « Lancer » désactivé + tooltip |
| Live Monitor | `BlockingBanner` + bouton « Démarrer / Reprendre » désactivé |
| Rule Lab | `BlockingBanner` + bouton « Simuler » désactivé si la simulation cible une VM |
| Engines | `BlockingBanner` informatif, pas d'action désactivée |
| Scenarios | `BlockingBanner` informatif, pas d'action désactivée |
| Events, Investigation, Benchmark, Reports, Learning, Adapters, Settings | Pas de `BlockingBanner` (pages sans action de lancement) |

### 4.3 Navigation

La navigation n'est **jamais** bloquée. L'utilisateur peut accéder à toutes les pages quelle que soit la valeur de `check_isolation_vm`. Seules les actions de lancement (boutons « Lancer », « Simuler », « Démarrer ») sont désactivées sur les pages concernées.

---

## 5. Règles techniques

| Règle | Détail |
|---|---|
| Pas de navigation côté serveur | SPA pure — React Router 7 gère toutes les routes côté client |
| Routes déclarées dans `src/routes/` | Fichier central `src/frontend/src/routes/index.tsx` |
| Pas d'authentification | D-25 : toutes les routes sont accessibles sans garde d'authentification |
| Paramètres de route | Utiliser `useParams()` de React Router 7, typé avec un schéma Zod ou TypeScript |
| Navigation programmatique | `useNavigate()` de React Router 7, jamais `window.location.href` |
| Liens | `<Link>` de React Router 7 pour la navigation interne, jamais `<a href>` |
| Scroll | Rétablissement du scroll en haut à chaque changement de route via `ScrollRestoration` |
