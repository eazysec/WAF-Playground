# Wireframe — Scenarios

Version : 1.0
Statut : référence de conception
Date : 2026-12-11

---

## Layout

```
┌─────────────────────────────────────────────────────────────────────────┐
│ [BlockingBanner — conditionnel]                                         │
│ ⚠ Isolation non-PASS : lancement désactivé. Statut : [FICTIF: WARN ⚠]  │
├──────────┬──────────────────────────────────────────────────────────────┤
│          │  HEADER  WAF Playground        IsolationStatus: [FICTIF: PASS]│
│ SIDEBAR  ├──────────────────────────────────────────────────────────────┤
│          │  Scénarios d'attaque                                          │
│ Dashboard├──────────────────────────────────────────────────────────────┤
│          │  BARRE DE FILTRES                                             │
│ Campagnes│  Catégorie OWASP : [Toutes ▼]   Sévérité : [Toutes ▼]       │
│          │  Statut : [Tous ▼]   Recherche : [________________]          │
│ Events   │  [Réinitialiser les filtres]           [FICTIF: 42 résultats]│
│          ├──────────────────────────────────────────────────────────────┤
│ Benchmark│  TABLEAU ScenarioTable                                        │
│          │                                                               │
│ Config   │  Nom            │ Catégorie OWASP │ Sévérité │ Statut │ Req. │ │
│          │  ───────────────┼─────────────────┼──────────┼────────┼──────│ │
│ Challenges  [FICTIF:       │ [FICTIF: A03    │ ■ CRIT.  │ ✓ Dispo│  47  │ │
│          │   SQL-01]       │  Injection]     │          │        │      │ │
│          │  [FICTIF:       │ [FICTIF: A03    │ ▲ HAUTE  │ ✓ Dispo│  12  │ │
│          │   SQL-02-Blind] │  Injection]     │          │        │      │ │
│          │  [FICTIF:       │ [FICTIF: A07    │ ■ CRIT.  │ ✓ Dispo│  28  │ │
│          │   XSS-Reflect]  │  XSS]           │          │        │      │ │
│          │  [FICTIF:       │ [FICTIF: A01    │ ● MOY.   │ ⚠ Beta │   8  │ │
│          │   PathTrav-01]  │  Broken Access] │          │        │      │ │
│          │  [FICTIF:       │ [FICTIF: A05    │ — INC.   │ ? Inc. │  —   │ │
│          │   Fuzzer-02]    │  Misconfig.]    │          │        │      │ │
│          │  ...                                                          │
│          ├──────────────────────────────────────────────────────────────┤
│          │  ← 1  2  3  4  5 ... 9 →    50 lignes/page ▼   42 résultats │
└──────────┴──────────────────────────────────────────────────────────────┘
```

---

## Zones de contenu

### Header

- Nom de l'application (fixe, gauche).
- Composant `IsolationStatus` (droite) : état du canal d'isolation. Valeurs possibles : `PASS`, `WARN`, `FAIL`, `UNKNOWN`.

### BlockingBanner

Affiché en bandeau plein-largeur au-dessus du header uniquement si l'état d'isolation est `WARN`, `FAIL` ou `UNKNOWN`. Message : "Isolation non-PASS — lancement de campagne désactivé." Lien vers la page de diagnostic isolation.

### Barre de filtres

Tous les filtres sont cumulatifs (ET logique). Ils s'appliquent côté serveur (requête API à chaque changement). Un indicateur de chargement s'affiche pendant la requête sans désactiver les filtres.

| Filtre | Type | Valeurs |
|---|---|---|
| Catégorie OWASP | Liste déroulante multi-sélection | A01 à A10 (libellés complets), Inconnue |
| Sévérité | Liste déroulante multi-sélection | Critique, Haute, Moyenne, Faible, Inconnue |
| Statut | Liste déroulante | Disponible, Beta, Incomplet, Inconnu |
| Recherche | Champ texte libre | Filtre sur le nom et l'identifiant du scénario |

Le bouton "Réinitialiser les filtres" remet tous les filtres à leurs valeurs par défaut (tous).

### Tableau ScenarioTable

Colonnes :

| Colonne | Type | Description |
|---|---|---|
| Nom | Texte | Identifiant lisible du scénario ; clic ouvre un drawer de détail |
| Catégorie OWASP | Texte | Catégorie OWASP Top 10 associée (ex. : A03 Injection) ; "Inconnue" si absente |
| Sévérité | Badge + icône | Niveau de sévérité : Critique (■), Haute (▲), Moyenne (●), Faible (▼), Inconnue (—) |
| Statut | Badge + icône | `Disponible` (✓ vert), `Beta` (⚠ jaune), `Incomplet` (✕ rouge), `Inconnu` (? gris) |
| Requêtes | Nombre entier | Nombre de requêtes que le scénario envoie lors d'une exécution ; "—" si non renseigné |

**Affichage des valeurs inconnues.** Toute cellule dont la valeur n'est pas disponible affiche un `UnknownIndicator` ("—" ou "Inconnu" selon la largeur). La colonne "Sévérité" affiche "—" uniquement si la valeur est réellement absente en base, jamais par défaut.

Le tableau est trié par sévérité décroissante puis par nom, par défaut. Tri possible sur chaque colonne.

### Drawer de détail scénario

Coulisse depuis le bord droit au clic sur une ligne. Ne remplace pas la page. La ligne sélectionnée reste surlignée.

Contenu :
- Identifiant et nom complet du scénario.
- Description : objectif pédagogique et technique.
- Catégorie OWASP et sévérité (badge + libellé).
- Liste des types de requêtes envoyées (chemin, méthode, payload type).
- Statut et éventuelles notes (ex. : "Beta — résultats non garantis sur Coraza < 3.0").
- Bouton **"Utiliser dans une campagne"** : navigue vers `/campaigns` avec ce scénario pré-sélectionné dans le formulaire de création. Désactivé si isolation non-PASS, avec tooltip expliquant la cause.

---

## Composants

| Composant | Rôle |
|---|---|
| `IsolationStatus` | Badge coloré avec label et icône ; reflète l'état brut de l'API isolation |
| `BlockingBanner` | Bandeau d'alerte plein-largeur ; conditionnel à l'état d'isolation |
| `ScenarioTable` | Tableau des scénarios triable et paginé |
| `SeverityBadge` | Badge icône + texte pour la sévérité ; jamais couleur seule |
| `StatusBadge` | Badge icône + texte pour le statut d'un scénario ; jamais couleur seule |
| `FilterBar` | Ensemble de filtres cumulatifs avec réinitialisation |
| `ScenarioDrawer` | Panneau latéral de détail coulissant |
| `EmptyState` | Message et action suggérée quand le catalogue est vide ou qu'aucun filtre ne correspond |
| `UnknownIndicator` | Remplace toute valeur absente ou non calculable par "—" ou "Inconnu" |
| `Pagination` | Navigation de page avec affichage du total de résultats |

---

## États

### Chargement

Tableau en skeleton pendant le chargement initial ou après changement de filtre. La barre de filtres reste active.

### Vide (catalogue vide)

Aucun scénario en base : `EmptyState` avec message "Aucun scénario disponible. Contactez votre administrateur." Pas de bouton d'action.

### Vide (filtres trop restrictifs)

Des scénarios existent mais aucun ne correspond aux filtres actifs : `EmptyState` avec message "Aucun scénario pour ces filtres." et bouton "Réinitialiser les filtres".

### Normal

Tableau affiché avec au moins 1 scénario.

### Isolation non-PASS

Le `BlockingBanner` s'affiche. Le tableau reste lisible. Le bouton "Utiliser dans une campagne" (drawer) est désactivé avec tooltip.

---

## Navigation sortante

| Élément | Destination |
|---|---|
| Bouton "Utiliser dans une campagne" (drawer) | `/campaigns` — formulaire de création avec ce scénario pré-sélectionné |
| Lien dans BlockingBanner | Page de diagnostic isolation |
| Item sidebar | Toute autre page principale |
