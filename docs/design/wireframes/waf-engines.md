# Wireframe — WAF Engines

Version : 1.0
Statut : référence de conception
Date : 2026-12-11

---

## Layout

```
┌─────────────────────────────────────────────────────────────────────────┐
│ [BlockingBanner — conditionnel]                                         │
│ ⚠ Isolation non-PASS : lancement désactivé. Statut : [FICTIF: FAIL ✗]  │
├──────────┬──────────────────────────────────────────────────────────────┤
│          │  HEADER  WAF Playground        IsolationStatus: [FICTIF: PASS]│
│ SIDEBAR  ├──────────────────────────────────────────────────────────────┤
│          │  Moteurs WAF                                                  │
│ Dashboard├──────────────────────────────────────────────────────────────┤
│          │  METRIC CARDS (3 en ligne)                                    │
│ Campagnes│  ┌─────────────────┐  ┌─────────────────┐  ┌──────────────┐ │
│          │  │ Moteurs actifs  │  │ Disponibilité   │  │ Adaptateurs  │ │
│ Events   │  │                 │  │ moyenne         │  │ associés     │ │
│          │  │ [FICTIF: 2 / 3] │  │ [FICTIF: 99.1%] │  │ [FICTIF: 3]  │ │
│ Benchmark│  └─────────────────┘  └─────────────────┘  └──────────────┘ │
│          ├──────────────────────────────────────────────────────────────┤
│ Config   │  TABLEAU EngineTable                                          │
│          │                                                               │
│ Challenges  Nom             │ Version       │ Adaptateur  │ État   │ Disp.│
│          │  ────────────────┼───────────────┼─────────────┼────────┼─────│
│          │  [FICTIF:        │ [FICTIF:      │ [FICTIF:    │ ● Actif│ 100%│ │
│          │   ModSecurity]   │  2.9.7]       │  mod-nginx] │        │     │ │
│          │  [FICTIF:        │ [FICTIF:      │ [FICTIF:    │ ● Actif│  98%│ │
│          │   Coraza]        │  3.0.4]       │  coraza-go] │        │     │ │
│          │  [FICTIF:        │ [FICTIF:      │ [FICTIF:    │ ○ Inact│  — │ │
│          │   AWS WAF]       │  Inconnu]     │  aws-waf]   │        │     │ │
│          │                                                               │
└──────────┴──────────────────────────────────────────────────────────────┘
```

---

## Zones de contenu

### Header

- Nom de l'application (fixe, gauche).
- Composant `IsolationStatus` (droite) : état du canal d'isolation. Valeurs possibles : `PASS`, `WARN`, `FAIL`, `UNKNOWN`.

### BlockingBanner

Affiché en bandeau plein-largeur au-dessus du header uniquement si l'état d'isolation est `WARN`, `FAIL` ou `UNKNOWN`. Message : "Isolation non-PASS — lancement de campagne désactivé." Lien vers la page de diagnostic isolation.

### MetricCards (3 en ligne)

| Carte | Métrique | Dénominateur affiché |
|---|---|---|
| Moteurs actifs | Nombre de moteurs à l'état `ACTIF` | "sur N moteurs configurés" |
| Disponibilité moyenne | Moyenne de disponibilité sur 24 h, tous moteurs actifs | "sur les 24 dernières heures" |
| Adaptateurs associés | Nombre d'adaptateurs déclarés (liés ou non à un moteur actif) | — |

Chaque carte affiche "—" si les données sont absentes ou non calculables. La valeur "—" est un `UnknownIndicator`, jamais une valeur implicite zéro.

### Tableau EngineTable

Colonnes :

| Colonne | Type | Description |
|---|---|---|
| Nom | Texte | Nom du moteur WAF (ModSecurity, Coraza, AWS WAF…) |
| Version | Texte | Version déclarée par l'adaptateur ; "Inconnu" si non remontée |
| Adaptateur | Texte + lien | Identifiant de l'adaptateur associé ; clic navigue vers `/adapters` filtré sur cet adaptateur |
| État | Badge + icône | `ACTIF` (● vert), `INACTIF` (○ gris), `ERREUR` (✕ rouge), `INCONNU` (? gris) |
| Disponibilité | Pourcentage | Disponibilité mesurée sur 24 h ; "—" si non mesurée |

**Affichage des valeurs inconnues.** Toute cellule dont la valeur n'est pas disponible affiche un `UnknownIndicator` ("—" ou "Inconnu" selon la largeur). La colonne "Disponibilité" est "—" pour un moteur `INACTIF` (ce n'est pas une erreur, le tooltip l'explique).

Le tableau est trié par état (actifs en premier) puis par nom, par défaut. Tri possible sur chaque colonne.

---

## Composants

| Composant | Rôle |
|---|---|
| `IsolationStatus` | Badge coloré avec label et icône ; reflète l'état brut de l'API isolation |
| `BlockingBanner` | Bandeau d'alerte plein-largeur ; conditionnel à l'état d'isolation |
| `MetricCard` | Carte chiffre + label + dénominateur ; supporte l'état skeleton et l'état unknown |
| `EngineTable` | Tableau des moteurs WAF triable, avec badges d'état |
| `StateBadge` | Badge icône + texte pour l'état d'un moteur ; jamais couleur seule |
| `UnknownIndicator` | Remplace toute valeur absente ou non calculable par "—" ou "Inconnu" |

---

## États

### Chargement

Chaque zone indépendante passe en skeleton pendant le chargement de ses données. La navigation dans la sidebar reste active.

### Vide (aucun engine configuré)

Les `MetricCard` affichent "—". Le tableau affiche un `EmptyState` : "Aucun moteur WAF configuré. Ajoutez un moteur dans les paramètres." avec un bouton "Paramètres" qui navigue vers `/settings`.

### Normal

Tableau affiché avec au moins 1 moteur. Les cartes affichent les métriques calculées.

### Erreur API

La zone en erreur affiche un message inline : "Impossible de charger les moteurs. [Réessayer]". Les autres zones continuent à s'afficher normalement.

### Isolation non-PASS

Le `BlockingBanner` s'affiche. Les données existantes restent lisibles. Aucune action de lancement n'est disponible depuis cet écran (les campagnes se lancent depuis `/campaigns`).

---

## Navigation sortante

| Élément | Destination |
|---|---|
| Clic sur un adaptateur (colonne Adaptateur) | `/adapters` — filtré sur l'adaptateur concerné |
| Bouton "Paramètres" (EmptyState) | `/settings` |
| Lien dans BlockingBanner | Page de diagnostic isolation |
| Item sidebar | Toute autre page principale |
