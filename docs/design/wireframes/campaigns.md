# Wireframe — Campaigns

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
│          │  Campagnes                                                    │
│ Dashboard├──────────────────────────────────────────────────────────────┤
│          │                   [+ Lancer une campagne]  (désactivé si ≠ PASS)
│ Campagnes│                                                               │
│          │  BARRE DE FILTRES                                             │
│ Events   │  Statut : [Tous ▼]   Moteur : [Tous ▼]   Sévérité : [Toutes ▼]│
│          │  Période : [7 derniers jours ▼]   [Réinitialiser les filtres]│
│ Benchmark├──────────────────────────────────────────────────────────────┤
│          │  TABLEAU CampaignTable                                        │
│ Config   │                                                               │
│          │  Nom         │ Statut   │ Moteur      │ Sévérité │ Date   │ TP%│
│ Challenges  ────────────┼──────────┼─────────────┼──────────┼────────┼───│
│          │  [FICTIF:    │ ✓ COMPL. │ [FICTIF:    │ ■ CRIT.  │11/12  │ 94%│
│          │   SQL-Full-01│          │  ModSec]    │          │ 14:32 │    │
│          │  [FICTIF:    │ ▶ EN COURS│ [FICTIF:   │ ▲ HAUTE  │11/12  │ — │
│          │   XSS-Light] │          │  Coraza]    │          │ 13:55 │    │
│          │  [FICTIF:    │ ✕ ÉCHEC  │ [FICTIF:    │ ■ CRIT.  │10/12  │ — │
│          │   Path-01]   │          │  ModSec]    │          │ 09:10 │    │
│          │  [FICTIF:    │ ✓ COMPL. │ [FICTIF:    │ ● MOY.   │09/12  │ 71%│
│          │   Mixed-02]  │          │  Coraza]    │          │ 16:00 │    │
│          │  [FICTIF:    │ ✓ COMPL. │ [FICTIF:    │ ▼ FAIBLE │08/12  │ 88%│
│          │   Baseline-03│          │  AWS WAF]   │          │ 11:20 │    │
│          │  ...                                                          │
│          ├──────────────────────────────────────────────────────────────┤
│          │  ← 1  2  3  4 →    25 lignes/page ▼   18 résultats           │
└──────────┴──────────────────────────────────────────────────────────────┘

MODAL — Formulaire de création (s'ouvre au clic sur "+ Lancer une campagne")
┌──────────────────────────────────────────────────────────┐
│  Nouvelle campagne                               [×]      │
│                                                           │
│  Nom *                                                    │
│  [______________________________________]                 │
│                                                           │
│  Scénarios *                   [Parcourir les scénarios ↗]│
│  [_________________________________ ▼ + Ajouter]         │
│  ● [FICTIF: SQL-01]  ■ CRIT.  [×]                        │
│  ● [FICTIF: XSS-Reflect]  ▲ HAUTE  [×]                   │
│                                                           │
│  Moteur WAF *                  [Gérer les moteurs ↗]      │
│  [_________________________________ ▼]                    │
│  Moteur sélectionné : [FICTIF: ModSecurity 2.9.7]         │
│                                                           │
│  IsolationStatus : [FICTIF: PASS ✓]                       │
│                                                           │
│  [Annuler]                      [Lancer]                  │
│  (désactivé + tooltip si isolation ≠ PASS)                │
└──────────────────────────────────────────────────────────┘
```

---

## Zones de contenu

### Header

- Nom de l'application (fixe, gauche).
- Composant `IsolationStatus` (droite) : état du canal d'isolation. Valeurs possibles : `PASS`, `WARN`, `FAIL`, `UNKNOWN`.

### BlockingBanner

Affiché en bandeau plein-largeur au-dessus du header uniquement si l'état d'isolation est `WARN`, `FAIL` ou `UNKNOWN`. Message : "Isolation non-PASS — lancement de campagne désactivé." Lien vers la page de diagnostic isolation.

### Bouton "Lancer une campagne"

Positionné en haut à droite de la zone de contenu. Si l'isolation est différente de `PASS`, le bouton est désactivé (état `disabled`) et un tooltip explique la cause : "Lancement impossible : isolation non-PASS. Vérifiez le statut de l'isolation." Le bouton reste visible (jamais masqué).

### Barre de filtres

Tous les filtres sont cumulatifs (ET logique). Ils s'appliquent côté serveur.

| Filtre | Type | Valeurs |
|---|---|---|
| Statut | Liste déroulante multi-sélection | EN COURS, COMPLETÉE, ÉCHOUÉE, INCONNUE |
| Moteur | Liste déroulante multi-sélection | Noms des moteurs configurés |
| Sévérité max | Liste déroulante multi-sélection | Critique, Haute, Moyenne, Faible, Inconnue |
| Période | Sélecteur plage de dates | Prédéfinis (1j, 7j, 30j) + personnalisé |

### Tableau CampaignTable

Colonnes :

| Colonne | Type | Description |
|---|---|---|
| Nom | Texte | Nom de la campagne ; clic navigue vers `/campaigns/:id/monitor` |
| Statut | Badge + icône | `EN COURS` (▶ bleu), `COMPLETÉE` (✓ vert), `ÉCHOUÉE` (✕ rouge), `INCONNUE` (? gris) |
| Moteur | Texte | Nom du moteur WAF utilisé ; "Inconnu" si non résolu |
| Sévérité max | Badge + icône | Sévérité la plus haute des scénarios inclus (même badges que `SeverityBadge`) |
| Date | Date + heure | Date de démarrage de la campagne |
| TP% | Pourcentage | Taux de vrais positifs final ; "—" si campagne non terminée ou données absentes |

**Affichage des valeurs inconnues.** Toute cellule sans données affiche un `UnknownIndicator`. La colonne TP% affiche "—" pour toute campagne `EN COURS` ou `ÉCHOUÉE` sans données partielles exploitables (ce n'est pas une erreur).

Le tableau est trié par date décroissante par défaut. Tri possible sur chaque colonne.

### Modal de création de campagne

Champs obligatoires marqués d'un astérisque (*). Le bouton "Lancer" en bas de modal est désactivé :
- si les champs obligatoires sont incomplets,
- ou si l'isolation est différente de `PASS` (tooltip identique au bouton principal).

Liens contextuels dans le modal :
- "Parcourir les scénarios" : navigue vers `/scenarios` (ouvre dans un nouvel onglet pour ne pas perdre le formulaire).
- "Gérer les moteurs" : navigue vers `/engines` (même comportement).

Le composant `IsolationStatus` est affiché dans le modal pour informer l'utilisateur de l'état courant sans qu'il ait à fermer la fenêtre.

---

## Composants

| Composant | Rôle |
|---|---|
| `IsolationStatus` | Badge coloré avec label et icône ; reflète l'état brut de l'API isolation |
| `BlockingBanner` | Bandeau d'alerte plein-largeur ; conditionnel à l'état d'isolation |
| `CampaignTable` | Tableau des campagnes triable et paginé |
| `SeverityBadge` | Badge icône + texte pour la sévérité ; jamais couleur seule |
| `StatusBadge` | Badge icône + texte pour le statut d'une campagne ; jamais couleur seule |
| `FilterBar` | Ensemble de filtres cumulatifs avec réinitialisation |
| `CampaignCreateModal` | Formulaire modal de création de campagne |
| `EmptyState` | Message et action suggérée quand la liste est vide |
| `UnknownIndicator` | Remplace toute valeur absente ou non calculable par "—" ou "Inconnu" |
| `Pagination` | Navigation de page avec affichage du total de résultats |

---

## États

### Chargement

Tableau en skeleton pendant le chargement initial ou après changement de filtre. La barre de filtres et le bouton "Lancer une campagne" restent actifs (ou désactivés si isolation non-PASS).

### Vide (aucune campagne)

`EmptyState` : "Aucune campagne. Lancez votre première campagne." avec bouton "Lancer une campagne" (actif uniquement si isolation PASS, sinon désactivé avec tooltip).

### Vide (filtres trop restrictifs)

Des campagnes existent mais aucune ne correspond aux filtres : `EmptyState` avec message "Aucune campagne pour ces filtres." et bouton "Réinitialiser les filtres".

### Normal

Tableau affiché avec au moins 1 campagne.

### Erreur API

Message d'erreur inline au-dessus du tableau : "Impossible de charger les campagnes. [Réessayer]". Le tableau précédent n'est pas affiché de manière trompeuse.

### Isolation non-PASS

Le `BlockingBanner` s'affiche. Le bouton "Lancer une campagne" est désactivé avec tooltip. Le tableau reste lisible. Si le modal était ouvert, le bouton "Lancer" à l'intérieur passe également en état `disabled`.

---

## Navigation sortante

| Élément | Destination |
|---|---|
| Clic sur une ligne du tableau | `/campaigns/:id/monitor` |
| Lien "Parcourir les scénarios" (modal) | `/scenarios` (nouvel onglet) |
| Lien "Gérer les moteurs" (modal) | `/engines` (nouvel onglet) |
| Lien dans BlockingBanner | Page de diagnostic isolation |
| Item sidebar | Toute autre page principale |
