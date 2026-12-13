# Wireframe — Reports

Version : 1.0
Statut : référence de conception
Date : 2026-12-11

---

## Layout

### État normal (rapports disponibles)

```
┌─────────────────────────────────────────────────────────────────────────┐
│          │  HEADER  WAF Playground        IsolationStatus: [FICTIF: PASS]│
│ SIDEBAR  ├──────────────────────────────────────────────────────────────┤
│          │  RAPPORTS DE CAMPAGNE                                         │
│ Dashboard│                                                               │
│          │  METRIC CARDS                                                 │
│ Campagnes│  ┌──────────────────┐  ┌──────────────────┐                 │
│          │  │ Rapports générés │  │ Dernière campagne │                 │
│ Events   │  │                  │  │ analysée          │                 │
│          │  │ [FICTIF: 8]      │  │ [FICTIF: SQL-01]  │                 │
│ Benchmark│  └──────────────────┘  └──────────────────┘                 │
│          │                                                               │
│ Reports  ◄  Filtres : Campagne [Toutes ▼]  Période [Toutes ▼]           │
│          │                                                               │
│ Config   │  ┌──────────────────────────────────────────────────────┐   │
│          │  │ TABLE DES RAPPORTS                                    │   │
│          │  │                                                        │   │
│          │  │ Nom rapport          Campagne     Date       Statut   │   │
│          │  │ ──────────────────── ──────────── ────────── ──────── │   │
│          │  │ [FICTIF:             SQL-Full-01  11/12/26   ■ COMPL. │   │
│          │  │  rapport-sql-01]                             [FICTIF] │   │
│          │  │ [FICTIF:             XSS-Light-02 10/12/26   ■ COMPL. │   │
│          │  │  rapport-xss-02]                             [FICTIF] │   │
│          │  │ [FICTIF:             Mixed-03     09/12/26   ■ COMPL. │   │
│          │  │  rapport-mixed-03]                           [FICTIF] │   │
│          │  │ [FICTIF:             Baseline-04  08/12/26   ■ FAILED │   │
│          │  │  rapport-base-04]                            [FICTIF] │   │
│          │  └──────────────────────────────────────────────────────┘   │
│          │                                                               │
│          │  [◄ Préc.]  Page 1 / 2  [Suiv. ►]                            │
└──────────┴──────────────────────────────────────────────────────────────┘
```

### Vue détail d'un rapport (panneau latéral)

```
┌─────────────────────────────────────────────────────────────────────────┐
│          │  HEADER  WAF Playground        IsolationStatus: [FICTIF: PASS]│
│ SIDEBAR  ├────────────────────────────┬────────────────────────────────┤
│          │  TABLE DES RAPPORTS        │  DÉTAIL — rapport-sql-01        │
│          │  (réduite, même contenu)   │                                 │
│ Dashboard│                            │  Campagne : SQL-Full-01         │
│          │  [FICTIF: rapport-sql-01]◄─┤  Date : 11/12/2026              │
│ Campagnes│  [FICTIF: rapport-xss-02] │  Moteur : ModSecurity/CRS 3.3.5 │
│          │  [FICTIF: rapport-mixed-03]│                                 │
│ Events   │  [FICTIF: rapport-base-04] │  SeverityBadge : [■ HIGH]       │
│          │                            │                                 │
│ Benchmark│                            │  APERÇU JSON / HTML             │
│          │                            │  ┌──────────────────────────┐   │
│ Reports  ◄                            │  │ {                        │   │
│          │                            │  │   "campaign": "SQL-01",  │   │
│ Config   │                            │  │   "detection_rate": 0.87,│   │
│          │                            │  │   "fp_rate": 0.04,       │   │
│          │                            │  │   "requests_total": 150, │   │
│          │                            │  │   ...                    │   │
│          │                            │  │ }                        │   │
│          │                            │  └──────────────────────────┘   │
│          │                            │  [JSON] [HTML]  ← onglets       │
│          │                            │                                 │
│          │                            │  [⬇ Exporter JSON]              │
│          │                            │  ⚠ Export PDF : hors périmètre  │
│          │                            │    V1 — prévu en V2             │
└──────────┴────────────────────────────┴─────────────────────────────────┘
```

---

## Zones de contenu

### Header

- Nom de l'application (fixe, gauche).
- Composant `IsolationStatus` (droite).

### MetricCards

| Carte | Métrique |
|---|---|
| Rapports générés | Nombre total de rapports présents dans l'instance |
| Dernière campagne analysée | Nom de la campagne du rapport le plus récent |

Chaque carte affiche "—" si les données sont absentes via `UnknownIndicator`.

### Filtres

- **Campagne** : liste déroulante des campagnes ayant au moins un rapport. Option "Toutes" par défaut.
- **Période** : plage de dates. Option "Toutes" par défaut.

Les filtres sont appliqués immédiatement sans rechargement de page.

### Table des rapports

Colonnes : nom du rapport, campagne associée, date de génération, statut (COMPLETED / FAILED). Le statut est affiché avec un `SeverityBadge` (icône + label). Tri par date décroissante par défaut. Tri par colonne activable. Pagination par lot de 10.

Clic sur une ligne ouvre le panneau de détail latéral. La ligne sélectionnée est mise en évidence.

### Panneau de détail (latéral droit)

Affiché au clic sur une ligne. Contient :

- **Métadonnées** : nom du rapport, campagne associée, date, moteur WAF utilisé.
- **SeverityBadge** : sévérité globale déduite du rapport (niveau le plus élevé détecté). Si non calculable : `UnknownIndicator`.
- **Aperçu du contenu** : onglets JSON / HTML. L'onglet JSON affiche le contenu brut du rapport (tronqué à 50 lignes, bouton "Voir tout"). L'onglet HTML affiche un rendu HTML du rapport dans une iframe sandboxée.
- **Bouton "Exporter JSON"** : déclenche le téléchargement du fichier JSON.
- **Note export PDF** : mention explicite "hors périmètre V1 — prévu en V2." Pas de bouton désactivé, pas de placeholder.

### Pagination

Affichée sous la table. Navigation par page, avec indication "Page N / M". Si un seul lot : pagination masquée.

---

## Composants

| Composant | Rôle |
|---|---|
| `Table reports` | Table triable et paginée des rapports avec sélection de ligne |
| `SeverityBadge` | Badge avec icône et label texte pour le statut et la sévérité |
| `MetricCard` | Carte chiffre + label ; supporte l'état unknown |
| `EmptyState` | Message structuré quand aucun rapport n'est disponible |
| `UnknownIndicator` | Remplace toute valeur absente par "—" ou "Inconnu" |

---

## États

### Chargement

La table passe en skeleton (lignes grises). Les `MetricCard` passent en skeleton. Le panneau de détail reste vide avec un message "Sélectionnez un rapport."

### Vide (aucun rapport)

`EmptyState` centré dans la zone de contenu. Message : "Aucun rapport généré — lancez une campagne pour produire un rapport." Lien vers `/benchmark` pour lancer une campagne.

### Normal

Table peuplée, tri et filtres actifs. Premier rapport sélectionné automatiquement si la liste est non vide.

### Erreur

Message d'erreur inline dans la zone de la table : "Impossible de charger les rapports." avec un bouton "Réessayer". Le panneau de détail est vide.

---

## Navigation sortante

| Élément | Destination |
|---|---|
| Lien EmptyState "Lancer une campagne" | /benchmark |
| Lien "Voir la campagne associée" (panneau détail) | /benchmark — campagne pré-sélectionnée |
| Item sidebar "Campaigns" | /campaigns (si page dédiée) |
| Item sidebar | Toute autre page principale |

**Note V2 :** l'export PDF est hors périmètre V1. Aucun bouton désactivé ni placeholder ne doit laisser croire à une fonctionnalité accessible.
