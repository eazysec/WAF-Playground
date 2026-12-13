# Wireframe — Events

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
│          │  Événements                                                   │
│ Dashboard├──────────────────────────────────────────────────────────────┤
│          │  BARRE DE FILTRES                                             │
│ Campagnes│  Période : [11/12/26 00:00 → 11/12/26 23:59 ▼]              │
│          │  Sévérité : [Toutes ▼]  Action WAF : [Toutes ▼]             │
│ Events ◄ │  Statut détection : [Tous ▼]   [Réinitialiser les filtres]  │
│          ├──────────────────────────────────────────────────────────────┤
│ Benchmark│  TABLEAU EventTable                                           │
│          │                                                               │
│ Config   │  Timestamp    │ ID corr.  │ Source │ Action│ Détect│Prév│Sév│ │
│          │  ─────────────┼───────────┼────────┼───────┼───────┼────┼───│ │
│ Challenge│  14:32:01.421 │ [FICTIF:  │runner-1│DETECT │  TP   │ — │ H │ │
│          │               │ corr-0042]│        │       │       │    │   │ │
│          │  14:31:58.009 │ [FICTIF:  │runner-1│ PASS  │  TN   │ — │ — │ │
│          │               │ corr-0041]│        │       │       │    │   │ │
│          │  14:31:55.312 │ [FICTIF:  │runner-1│BLOCK  │  —    │ TP │ C │ │
│          │               │ corr-0040]│        │       │       │    │   │ │
│          │  14:31:52.088 │ [FICTIF:  │runner-1│DETECT │  —    │ — │ M │ │
│          │               │ corr-0039]│        │Inconnu│Inconnu│    │   │ │
│          │  14:31:49.001 │ [FICTIF:  │runner-1│ PASS  │  FP   │ — │ — │ │
│          │               │ corr-0038]│        │       │       │    │   │ │
│          │  ...                                                          │
│          ├──────────────────────────────────────────────────────────────┤
│          │  ← 1  2  3  4  5 ... 12 →    50 lignes/page ▼   147 résultats│
└──────────┴──────────────────────────────────────────────────────────────┘

DRAWER (coulisse depuis la droite au clic sur une ligne)
┌──────────────────────────────────────────────────────┐
│  Événement corr-0042                           [×]   │
│                                                       │
│  ┌──────────────────────────────────────────────┐    │
│  │ REQUÊTE HTTP                                  │    │
│  │ POST /search HTTP/1.1                         │    │
│  │ Host: [FICTIF: target.local]                  │    │
│  │ Content-Type: application/x-www-form-urlencoded│   │
│  │ Body: q=1' UNION SELECT ...                   │    │
│  └──────────────────────────────────────────────┘    │
│                                                       │
│  ┌──────────────────────────────────────────────┐    │
│  │ RÉPONSE HTTP                                  │    │
│  │ 403 Forbidden                                 │    │
│  │ X-WAF-Action: detect                          │    │
│  │ Statut WAF : Détecté (confirmé)              │    │
│  └──────────────────────────────────────────────┘    │
│                                                       │
│  ┌──────────────────────────────────────────────┐    │
│  │ RÈGLES DÉCLENCHÉES                            │    │
│  │ rule-942100  SQLi (UNION-based)  Score: 5     │    │
│  │ Preuve: body match "UNION SELECT"             │    │
│  │ Phase: 2                                      │    │
│  └──────────────────────────────────────────────┘    │
│                                                       │
│  [Voir dans Investigation]  [Rejouer]                 │
└──────────────────────────────────────────────────────┘
```

---

## Zones de contenu

### Barre de filtres

Tous les filtres sont cumulatifs (ET logique). Ils s'appliquent côté serveur (requête API à chaque changement). Un indicateur de chargement s'affiche pendant la requête sans désactiver les filtres.

| Filtre | Type | Valeurs |
|---|---|---|
| Période | Sélecteur plage de dates + heures | Prédéfinis (1h, 6h, 24h, 7j) + personnalisé |
| Sévérité | Liste déroulante multi-sélection | Critique, Haute, Moyenne, Faible, Inconnue |
| Action WAF | Liste déroulante multi-sélection | PASS, DETECT, BLOCK, INCONNU |
| Statut détection | Liste déroulante multi-sélection | TP, TN, FP, FN, Inconnu |
| Scénario | Champ de texte libre (filtrage par famille ou ID) | — |

Le bouton "Réinitialiser les filtres" remet tous les filtres à leurs valeurs par défaut (période : 24 dernières heures, reste : tous).

### Tableau EventTable

Colonnes :

| Colonne | Type | Description |
|---|---|---|
| Timestamp | Date + heure ms | Horodatage de réception de l'événement côté runner |
| ID corrélation | Texte | Identifiant permettant de regrouper les requêtes d'une même session |
| Source | Texte | Identifiant du runner ayant envoyé la requête |
| Action WAF | Badge | Action rapportée par le WAF : `PASS`, `DETECT`, `BLOCK` |
| Statut détection | Badge | Qualification par rapport au scénario : `TP`, `TN`, `FP`, `FN` |
| Statut prévention | Badge | `TP`, `TN`, `FP`, `FN` pour la dimension prévention |
| Sévérité | Badge | Niveau de sévérité de la règle la plus haute déclenchée |
| Scénario | Texte | Famille ou identifiant du scénario d'attaque |

**Affichage des valeurs inconnues.** Toute cellule dont la valeur n'est pas disponible affiche un `UnknownIndicator` ("—" ou "Inconnu" selon la largeur de la colonne). Aucune cellule n'est laissée vide sans indicateur explicite. La colonne "Statut prévention" est "—" si le WAF est en mode détection seul (ce n'est pas une erreur, le tooltip l'explique).

Le tableau est trié par timestamp décroissant par défaut. Tri possible sur chaque colonne (1 clic = croissant, 2 clics = décroissant, 3 clics = retour au défaut).

### Pagination

- N lignes par page, configurable : 25, 50, 100.
- Navigation : première page, précédente, numéros de page (fenêtre de 5), suivante, dernière.
- Affichage du total de résultats filtré (ex : "147 résultats").
- Si le total dépasse 10 000, un avertissement est affiché : "Plus de 10 000 résultats — affinez les filtres pour des performances optimales."

### Drawer de détail

Coulisse depuis le bord droit au clic sur une ligne du tableau. Ne remplace pas la page. La ligne sélectionnée reste surlignée dans le tableau.

Contenu du drawer :

#### HttpDetail — Requête
Affichage brut de la requête HTTP envoyée par le runner. Champs absents : "—".

#### HttpDetail — Réponse
Code HTTP, en-têtes, corps. Champ "Statut WAF" distinct du code HTTP (voir Investigation pour la règle complète). Un code 403 sans signal WAF confirmé donne "Statut WAF : Inconnu".

#### RuleDetail
Liste des règles déclenchées : identifiant, description, score, preuve, phase. Si aucune règle : "Aucune règle déclenchée." Si données absentes : "Inconnu".

#### Boutons du drawer

- **Voir dans Investigation** : navigate vers Investigation, campagne et requête pré-sélectionnées.
- **Rejouer** : disponible uniquement si isolation PASS. Désactivé avec tooltip sinon.

---

## Composants

| Composant | Rôle |
|---|---|
| `EventTable` | Tableau triable et paginé des événements |
| `FilterBar` | Ensemble de filtres cumulatifs avec réinitialisation |
| `EventDrawer` | Panneau latéral de détail coulissant |
| `HttpDetail` | Affichage requête + réponse HTTP (réutilisé depuis Investigation) |
| `RuleDetail` | Liste des règles déclenchées (réutilisé depuis Investigation) |
| `UnknownIndicator` | Cellule ou champ inconnu affiché explicitement |
| `Pagination` | Navigation de page avec affichage du total |

---

## États

### Tableau vide

Aucun événement ne correspond aux filtres : message "Aucun événement pour ces filtres." avec bouton "Réinitialiser les filtres".

### Chargement

Tableau en skeleton pendant le chargement initial ou après changement de filtre. La barre de filtres reste active.

### Erreur API

Message d'erreur au-dessus du tableau : "Impossible de charger les événements. [Réessayer]". Le tableau précédent n'est pas affiché de manière trompeuse (il disparaît).

### Drawer ouvert

La ligne correspondante est surlignée. Le drawer se ferme au clic sur "×" ou sur la touche Échap. La navigation dans le tableau (changement de filtre, pagination) ne ferme pas le drawer automatiquement ; elle met à jour la liste, et si la ligne sélectionnée disparaît du résultat filtré, le drawer affiche un avertissement : "Cet événement n'est plus dans les résultats filtrés actuels."

---

## Navigation sortante

| Élément | Destination |
|---|---|
| Bouton "Voir dans Investigation" (drawer) | Investigation — campagne + requête pré-sélectionnées |
| Bouton "Rejouer" (drawer) | Produit un événement ; le nouvel événement apparaît dans la liste |
| Item sidebar | Toute autre page principale |
