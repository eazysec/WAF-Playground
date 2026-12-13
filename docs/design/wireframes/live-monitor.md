# Wireframe — Live Monitor

Version : 1.0
Statut : référence de conception
Date : 2026-12-11

---

## Layout

```
┌─────────────────────────────────────────────────────────────────────────┐
│ [BlockingBanner — conditionnel]                                         │
├──────────┬──────────────────────────────────────────────────────────────┤
│          │  HEADER  WAF Playground        IsolationStatus: [FICTIF: PASS]│
│ SIDEBAR  ├──────────────────────────────────────────────────────────────┤
│          │  Campagne [FICTIF: SQL-Full-01]          ▶ EN COURS  [Arrêter]│
│ Dashboard├──────────────────────────────────────────────────────────────┤
│          │  METRIC CARDS (4 en ligne)                                    │
│ Campagnes│  ┌────────────┐ ┌────────────┐ ┌────────────┐ ┌───────────┐ │
│          │  │ Progression│ │ TP%        │ │ FP%        │ │ Lat. P95  │ │
│ Events   │  │            │ │            │ │            │ │           │ │
│          │  │[FICTIF:    │ │[FICTIF:    │ │[FICTIF:    │ │[FICTIF:   │ │
│ Benchmark│  │ 34 / 47   ]│ │  91%]      │ │   2%]      │ │  87 ms]   │ │
│          │  │ requêtes   │ │ détection  │ │ légitimes  │ │ runner→WAF│ │
│ Config   │  └────────────┘ └────────────┘ └────────────┘ └───────────┘ │
│          ├──────────────────────────────────────────────────────────────┤
│ Challenges  TIMELINE CHART (progression dans le temps)                  │
│          │  ┌──────────────────────────────────────────────────────────┐│
│          │  │  Req/s   ████████████████████████▒▒▒▒▒▒▒▒▒▒             ││
│          │  │  10 ─┤   ││││  ││  ││  │││  ││  │                       ││
│          │  │   5 ─┤                                                   ││
│          │  │   0 ─┼───────────────────────────────────────────────── ││
│          │  │        14:00    14:10    14:20    14:32 (live)            ││
│          │  │        [FICTIF: Campagne démarrée 14:00]                 ││
│          │  └──────────────────────────────────────────────────────────┘│
│          ├──────────────────────────────────────────────────────────────┤
│          │  PAR SCÉNARIO             │  ÉVÉNEMENTS LIVE                 │
│          │  ┌───────────────────────┐│ ┌─────────────────────────────┐  │
│          │  │ Scénario  │ TP │ FP   ││ │ 14:32:01 TP  DETECT SQL-01  │  │
│          │  │ ──────────┼────┼─────││ │ 14:32:00 TN  PASS   —       │  │
│          │  │[FICTIF:   │ 28 │  1  ││ │ 14:31:58 TP  BLOCK  SQL-01  │  │
│          │  │ SQL-01]   │    │     ││ │ 14:31:57 FP  DETECT Leg-01  │  │
│          │  │[FICTIF:   │  6 │  1  ││ │ 14:31:55 TP  DETECT SQL-02  │  │
│          │  │ SQL-02]   │    │     ││ │ ...                           │  │
│          │  └───────────────────────┘│ [Voir tous les événements ↗]  │  │
│          │                           │ └─────────────────────────────┘  │
│          ├──────────────────────────────────────────────────────────────┤
│          │  REQUEST JOURNEY (dernière requête sélectionnée)             │
│          │  ┌──────────────────────────────────────────────────────────┐│
│          │  │  [Runner] ──► [WAF] ──► [Cible]                          ││
│          │  │   POST /search        403 Forbidden                       ││
│          │  │   Body: q=1' UNION…   X-WAF-Action: detect               ││
│          │  │   t=0 ms              t=12 ms         t=18 ms             ││
│          │  │   Règle: rule-942100  Score: 5  Phase: 2                  ││
│          │  └──────────────────────────────────────────────────────────┘│
└──────────┴──────────────────────────────────────────────────────────────┘
```

---

## Zones de contenu

### Header

- Nom de l'application (fixe, gauche).
- Composant `IsolationStatus` (droite).

### BlockingBanner

Affiché en bandeau plein-largeur uniquement si l'état d'isolation est `WARN`, `FAIL` ou `UNKNOWN`. Message : "Isolation non-PASS — lancement de campagne désactivé." Lien vers la page de diagnostic isolation.

### Bandeau de campagne

Affiche : nom de la campagne, statut courant (badge + icône), et bouton "Arrêter" (uniquement si statut `EN COURS`). Le statut est rafraîchi en temps réel via le même canal que les événements live.

### MetricCards (4 en ligne)

| Carte | Métrique | Dénominateur affiché | Comportement live |
|---|---|---|---|
| Progression | Requêtes envoyées / total prévu | "requêtes" | Incrémenté en temps réel |
| TP% | Vrais positifs / requêtes malveillantes envoyées | "détection" | Recalculé à chaque nouvel événement |
| FP% | Faux positifs / requêtes légitimes envoyées | "légitimes" | Recalculé à chaque nouvel événement |
| Latence P95 | 95e percentile du temps runner → WAF | "runner→WAF" | Glissant sur les 100 dernières requêtes |

Chaque carte affiche "—" si les données sont absentes ou non calculables. La valeur "—" est un `UnknownIndicator`.

### TimelineChart

Graphique linéaire du débit de requêtes (req/s) sur l'axe du temps, depuis le démarrage de la campagne jusqu'à "maintenant" (ou jusqu'à la fin si la campagne est terminée). La zone hachurée (▒) représente la partie déjà exécutée, la zone vide représente le reste prévu. Un marqueur vertical indique l'instant courant.

Le graphique est en lecture seule. Pas d'interaction (zoom, sélection) dans cette version.

### Tableau par scénario

Synthèse des métriques agrégées par scénario inclus dans la campagne. Mise à jour en temps réel.

Colonnes :

| Colonne | Type | Description |
|---|---|---|
| Scénario | Texte | Nom du scénario |
| TP | Nombre entier | Vrais positifs accumulés |
| FP | Nombre entier | Faux positifs accumulés |

Les valeurs "—" s'affichent si aucune donnée n'a encore été reçue pour ce scénario. Pas de confusion avec un 0 réel.

### EventTable live

Flux des 50 derniers événements reçus, en temps réel, trié par timestamp décroissant. Nouvelles lignes insérées en haut. Chaque ligne affiche : timestamp (ms), qualification (TP/TN/FP/FN), action WAF (PASS/DETECT/BLOCK), scénario concerné.

Un clic sur une ligne charge le détail dans le composant `RequestJourney`. Le lien "Voir tous les événements ↗" navigue vers `/events` avec la campagne courante pré-filtrée.

### RequestJourney

Représentation du chemin d'une requête individuelle : Runner → WAF → Cible. Pour chaque nœud : timestamp relatif, données HTTP (méthode, chemin, code retour, en-têtes pertinents), règles déclenchées. Si des données sont absentes à un nœud, ce nœud affiche "Inconnu" via `UnknownIndicator`.

Initialisé sur la dernière requête reçue. Mis à jour au clic sur une ligne de l'`EventTable`.

---

## Composants

| Composant | Rôle |
|---|---|
| `IsolationStatus` | Badge coloré avec label et icône ; reflète l'état brut de l'API isolation |
| `BlockingBanner` | Bandeau d'alerte plein-largeur ; conditionnel à l'état d'isolation |
| `MetricCard` | Carte chiffre + label + dénominateur ; supporte l'état skeleton et l'état unknown |
| `TimelineChart` | Graphique de débit en temps réel (ou figé si campagne terminée) |
| `ScenarioMetricTable` | Tableau de métriques agrégées par scénario, mis à jour en temps réel |
| `EventTable` | Flux des 50 derniers événements live, trié par timestamp décroissant |
| `RequestJourney` | Visualisation du chemin Runner → WAF → Cible pour une requête individuelle |
| `UnknownIndicator` | Remplace toute valeur absente ou non calculable par "—" ou "Inconnu" |

---

## États

### Chargement

Les `MetricCard`, le `TimelineChart` et l'`EventTable` passent en skeleton pendant le chargement initial. Le bandeau de campagne se charge en priorité pour afficher le nom et le statut.

### Normal (campagne active)

Toutes les zones sont en mise à jour continue. L'`EventTable` reçoit les nouvelles lignes via le canal temps réel. Les `MetricCard` se recalculent à chaque événement reçu. Le bouton "Arrêter" est actif.

### Terminé (campagne finie)

Le bandeau de campagne affiche le statut `COMPLETÉE` ou `ÉCHOUÉE` (badge + icône). Les données sont figées ; le `TimelineChart` affiche la courbe complète. Le bouton "Arrêter" disparaît. L'`EventTable` affiche le message "Campagne terminée — les données sont figées." Un bouton "Voir dans Investigation" apparaît en bas de page, naviguant vers `/investigation` avec la campagne pré-sélectionnée.

### Erreur

Si la connexion au canal temps réel est perdue, un bandeau d'erreur inline s'affiche sous les `MetricCard` : "Connexion perdue — les données peuvent être incomplètes. [Reconnecter]". Les données déjà reçues restent affichées, sans être effacées ni substituées.

### Isolation non-PASS

Le `BlockingBanner` s'affiche. Les données de la campagne en cours restent lisibles. Aucune nouvelle campagne ne peut être lancée depuis cet écran (ce n'est pas l'écran de lancement).

---

## Navigation sortante

| Élément | Destination |
|---|---|
| Lien "Voir tous les événements ↗" (EventTable) | `/events` — campagne courante pré-filtrée |
| Bouton "Voir dans Investigation" (état Terminé) | `/investigation` — campagne pré-sélectionnée |
| Bouton "← Campagnes" (bandeau) | `/campaigns` |
| Lien dans BlockingBanner | Page de diagnostic isolation |
| Item sidebar | Toute autre page principale |
