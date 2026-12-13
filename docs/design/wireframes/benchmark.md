# Wireframe — Benchmark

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
│          │  Benchmark comparatif                                         │
│ Dashboard├──────────────────────────────────────────────────────────────┤
│          │  SÉLECTION DES CAMPAGNES                                     │
│ Campagnes│  Campagne A : [FICTIF: SQL-Full-01 — 11/12/26 14:00  ▼]     │
│          │  Campagne B : [FICTIF: SQL-Full-02 — 11/12/26 16:30  ▼]     │
│ Events   │  + Ajouter une campagne (optionnel, max 4)   [Comparer]      │
│          ├──────────────────────────────────────────────────────────────┤
│ Benchmark│  FILTRE PAR FAMILLE : [Toutes ▼]  [SQLi] [XSS] [Path] [LFI] │
│ ◄        ├──────────────┬───────────────────────────────────────────────┤
│ Config   │              │  Campagne A                │  Campagne B       │
│          │  CONDITIONS  │  [FICTIF: SQL-Full-01]     │  [FICTIF: SQL-02] │
│ Challenge│  ─────────── │  Moteur: [ModSecurity/CRS] │  [ModSecurity/CRS]│
│          │              │  Profil: [Production-strict]│  [Relaxed-v2]    │
│          │              │  Date:   11/12/26 14:00    │  11/12/26 16:30  │
│          │              │  Scénarios: 150            │  150              │
│          │              │  Mode: Détection           │  Prévention       │
│          ├──────────────┴───────────────────────────────────────────────┤
│          │                                                               │
│          │  MATRICES DE CONFUSION       côte à côte                     │
│          │                                                               │
│          │   Campagne A                      Campagne B                 │
│          │   ┌──────────────────────┐        ┌──────────────────────┐  │
│          │   │        Réel +  Réel -│        │        Réel +  Réel -│  │
│          │   │ Préd + VP:87  FP:6  │        │ Préd + VP:91  FP:3  │  │
│          │   │        /150   /150  │        │        /150   /150  │  │
│          │   │ Préd - FN:7   VN:50 │        │ Préd - FN:3   VN:53 │  │
│          │   │        /150   /150  │        │        /150   /150  │  │
│          │   └──────────────────────┘        └──────────────────────┘  │
│          │   ⚠ 2 requêtes à statut Inconnu                             │
│          │                                                               │
│          ├──────────────────────────────────────────────────────────────┤
│          │  MÉTRIQUES — histogrammes côte à côte                        │
│          │                                                               │
│          │  Taux détection       Taux faux positifs    Précision        │
│          │  A ████████ 87%       A ██ 6%               A ██████ 83%    │
│          │  B █████████ 91%      B █  3%               B ███████ 87%   │
│          │  /150 req malv.       /150 req légit.       /150 total      │
│          │                                                               │
│          ├──────────────────────────────────────────────────────────────┤
│          │  LATENCE (percentiles)                                        │
│          │                                                               │
│          │               P50          P95          P99                  │
│          │  Campagne A   [FICTIF:12ms] [FICTIF:48ms] [FICTIF:112ms]    │
│          │  Campagne B   [FICTIF:14ms] [FICTIF:52ms] [FICTIF:198ms]    │
│          │  (sur N=150 req. chacune, même infrastructure)               │
│          │                                                               │
│          ├──────────────────────────────────────────────────────────────┤
│          │  RADAR CHART (optionnel — affiché si ≥ 3 axes calculables)  │
│          │                                                               │
│          │        Détection                                             │
│          │            ▲                                                  │
│          │  Précision ◄─────► Rappel         ● Campagne A              │
│          │            ▼                       ○ Campagne B              │
│          │          Latence                                             │
│          │                                                               │
│          ├──────────────────────────────────────────────────────────────┤
│          │  PAR FAMILLE DE SCÉNARIOS                                    │
│          │                                                               │
│          │  Famille   │ VP-A/FN-A │ FP-A/VN-A │ VP-B/FN-B │ FP-B/VN-B │
│          │  ──────────┼───────────┼───────────┼───────────┼───────────│
│          │  SQLi      │  40/5     │  2/48     │  43/2     │  1/49     │
│          │  XSS       │  30/0     │  3/47     │  31/0     │  1/49     │
│          │  Path trav.│  12/2     │  1/47     │  12/1     │  1/49     │
│          │  LFI       │  5/0      │  0/50     │  5/0      │  0/50     │
│          │                                                               │
│          │  [Exporter le rapport (JSON)] [Exporter le rapport (PDF)]   │
└──────────┴──────────────────────────────────────────────────────────────┘
```

---

## Zones de contenu

### Sélection des campagnes

Sélecteurs déroulants listant les campagnes `COMPLETED`. Minimum 2 campagnes requises pour afficher la comparaison. Maximum 4 campagnes (au-delà, la lisibilité des graphiques côte à côte se dégrade). Le bouton "Comparer" déclenche le chargement ; il est désactivé tant que moins de 2 campagnes sont sélectionnées.

Le sélecteur affiche pour chaque campagne : nom, date, nombre de scénarios, profil WAF. Cela permet à l'utilisateur de vérifier la comparabilité avant de lancer.

### Conditions d'exécution

Bloc affiché en tête de la zone de comparaison, avant toutes les métriques. Pour chaque campagne : moteur WAF + version, profil, date, nombre de scénarios, mode (détection / prévention).

**Règle.** L'interface ne produit pas de classement arbitraire ni de verdict ("meilleur WAF"). Elle affiche les données brutes et laisse l'utilisateur conclure. Si les modes ou les profils des campagnes sont différents (ex : campagne A en détection, campagne B en prévention), un avertissement est affiché : "Ces campagnes ont été exécutées dans des modes différents — la comparaison des métriques doit tenir compte de cette différence."

### Filtre par famille

Filtre client (sans requête API supplémentaire) restreignant toutes les zones de métriques aux scénarios de la famille sélectionnée. Quand un filtre est actif, les totaux affichés (dénominateurs) sont recalculés sur le sous-ensemble filtré. Un indicateur ("Filtre actif : SQLi") est visible au-dessus de chaque zone.

### Matrices de confusion (`ConfusionMatrix`)

Affichées côte à côte (1 par campagne). Chaque cellule contient la valeur absolue et le dénominateur explicite (ex: "87 / 150"). Les 4 cellules sont toujours toutes affichées, même si certaines valent 0.

Qualification des requêtes :
- Vrai positif (VP) : requête malveillante détectée ou bloquée par le WAF.
- Faux positif (FP) : requête légitime détectée ou bloquée par le WAF.
- Vrai négatif (VN) : requête légitime passée sans action WAF.
- Faux négatif (FN) : requête malveillante passée sans action WAF.

Si des requêtes ont un statut "Inconnu" (état WAF non confirmé), elles ne sont pas comptées dans une cellule. Un avertissement est affiché sous la matrice : "N requêtes à statut Inconnu exclues du calcul." Ces requêtes sont listées dans un lien vers Events pré-filtré.

### Métriques — histogrammes (`MetricChart`)

3 graphiques en barres horizontales côte à côte (1 barre par campagne par métrique) :

| Métrique | Formule | Dénominateur affiché |
|---|---|---|
| Taux de détection (rappel) | VP / (VP + FN) | "sur N requêtes malveillantes" |
| Taux de faux positifs | FP / (FP + VN) | "sur N requêtes légitimes" |
| Précision | VP / (VP + FP) | "sur N requêtes classées positives" |

Chaque barre affiche la valeur en pourcentage à droite. Les axes sont identiques pour toutes les campagnes d'une même métrique (0 à 100 %). La formule est accessible au survol de chaque graphique.

Si une métrique ne peut pas être calculée (division par zéro, données manquantes), la barre est remplacée par `UnknownIndicator` avec le motif affiché.

### Latence (percentiles)

Tableau à double entrée : campagnes en lignes, percentiles (P50, P95, P99) en colonnes. Chaque cellule affiche la valeur en ms. Une note sous le tableau précise : "Mesuré sur N requêtes par campagne, même infrastructure" ou signale une différence d'infrastructure si détectée.

Les percentiles absents (non fournis par l'API) affichent "—".

### RadarChart (optionnel)

Affiché uniquement si au moins 3 axes sont calculables pour toutes les campagnes sélectionnées. Axes possibles : taux de détection, précision, rappel, F1, 1 - taux de faux positifs, latence normalisée (1 - P95/seuil max). Chaque axe est nommé sur le graphique. La formule de chaque axe est accessible au survol. Si le RadarChart ne peut pas être rendu : message "RadarChart non disponible — données insuffisantes pour N axes."

### Par famille de scénarios

Tableau récapitulatif avec 1 ligne par famille et 4 colonnes de valeurs par campagne (VP, FN, FP, VN). Les valeurs sont absolues avec dénominateur. Le filtre par famille (barre haute) restreint ce tableau à la famille sélectionnée.

### Export

2 boutons en bas de page :
- **Exporter (JSON)** : toutes les métriques, matrices, latences, conditions, valeurs inconnues incluses (avec flag `unknown: true`).
- **Exporter (PDF)** : rapport mise en page avec les mêmes données, daté et versionné.

Les exports incluent explicitement les requêtes à statut Inconnu et leur volume.

---

## Composants

| Composant | Rôle |
|---|---|
| `CampaignSelector` | Sélecteur déroulant de campagnes `COMPLETED` avec métadonnées visibles |
| `ConditionsSummary` | Bloc des conditions d'exécution par campagne |
| `ConfusionMatrix` | Matrice 2×2 avec valeurs absolues et dénominateurs ; gestion des inconnus |
| `MetricChart` | Histogramme horizontal multi-campagnes avec formule au survol |
| `LatencyTable` | Tableau P50/P95/P99 par campagne |
| `RadarChart` | Graphique radar multi-axes ; conditionnel à la disponibilité des données |
| `FamilyBreakdown` | Tableau récapitulatif par famille de scénarios |
| `UnknownIndicator` | Cellule ou valeur inconnue affichée explicitement |
| `FilterBar` | Filtre client par famille de scénarios |

---

## États

### Moins de 2 campagnes sélectionnées

La zone de comparaison affiche : "Sélectionnez au moins 2 campagnes pour afficher la comparaison." Aucune métrique n'est affichée.

### Chargement

Chaque zone (matrices, métriques, latence) passe en skeleton indépendamment. Le tableau des familles se charge en dernier.

### Erreur API

Message d'erreur par zone avec bouton "Réessayer". La zone en erreur n'est pas substituée par des données d'une autre zone.

### Données partiellement inconnues

Les cellules inconnues sont affichées avec `UnknownIndicator`. L'avertissement sur les requêtes inconnues exclues est toujours visible si applicable. Les métriques calculées sur des données partielles portent une annotation : "calculé sur N requêtes classifiées, M à statut Inconnu exclues."

### Campagnes non comparables (modes différents)

Avertissement affiché entre la zone des conditions et les métriques : "Modes d'exécution différents détectés. La comparaison des métriques de prévention n'est pas pertinente entre une campagne en mode Détection et une campagne en mode Prévention." L'affichage continue ; aucune donnée n'est masquée.

---

## Navigation sortante

| Élément | Destination |
|---|---|
| Lien "requêtes Inconnu" (sous matrice) | Events pré-filtré sur les événements à statut Inconnu de la campagne |
| Bouton "Exporter (JSON)" | Téléchargement direct du fichier |
| Bouton "Exporter (PDF)" | Téléchargement direct du fichier |
| Item sidebar | Toute autre page principale |
