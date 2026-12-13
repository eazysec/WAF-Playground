# Wireframe — Dashboard

Version : 1.0
Statut : référence de conception
Date : 2026-12-11

---

## Layout

```
┌─────────────────────────────────────────────────────────────────────────┐
│ [BlockingBanner — visible uniquement si isolation non-PASS]             │
│ ⚠ Isolation non-PASS : lancement désactivé. Statut : [FICTIF: WARN]    │
├──────────┬──────────────────────────────────────────────────────────────┤
│          │  HEADER                                                       │
│ SIDEBAR  │  WAF Playground          IsolationStatus: [FICTIF: PASS ✓]  │
│          ├──────────────────────────────────────────────────────────────┤
│ Dashboard│                                                               │
│          │  METRIC CARDS (grille 2×2)                                   │
│ Campagnes│  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐ ┌───────┐ │
│          │  │ Campagnes   │ │ Taux        │ │ Taux faux   │ │Lat.   │ │
│ Events   │  │ totales     │ │ détection   │ │ positifs    │ │P95    │ │
│          │  │             │ │             │ │             │ │       │ │
│ Benchmark│  │ [FICTIF: 12]│ │[FICTIF:87%] │ │[FICTIF: 4%] │ │[112ms]│ │
│          │  └─────────────┘ └─────────────┘ └─────────────┘ └───────┘ │
│ Config   │                                                               │
│          │  ┌───────────────────────────────┐  ┌────────────────────┐  │
│ Challenges│  │ DERNIÈRES CAMPAGNES (5 max)   │  │ TIMELINE           │  │
│          │  │                               │  │ Derniers événements│  │
│          │  │ Nom         Statut  Date       │  │                    │  │
│          │  │ ─────────── ─────── ──────────│  │ 14:32 Campagne     │  │
│          │  │ [FICTIF:    COMPL.  11/12/26] │  │ [FICTIF: SQL-01]   │  │
│          │  │ SQL-Full-01]                  │  │ terminée           │  │
│          │  │ [FICTIF:    RUNNING 11/12/26] │  │                    │  │
│          │  │ XSS-Light]                    │  │ 13:55 Règle        │  │
│          │  │ [FICTIF:    FAILED  10/12/26] │  │ ajustée            │  │
│          │  │ Path-01]                      │  │ [FICTIF: rule-942] │  │
│          │  │ [FICTIF:    COMPL.  09/12/26] │  │                    │  │
│          │  │ Mixed-02]                     │  │ 13:10 Campagne     │  │
│          │  │ [FICTIF:    COMPL.  08/12/26] │  │ [FICTIF: XSS-01]   │  │
│          │  │ Baseline-03]                  │  │ lancée             │  │
│          │  └───────────────────────────────┘  └────────────────────┘  │
│          │                                                               │
│          │  ┌───────────────────────────────────────────────────────┐  │
│          │  │ MOTEUR WAF ACTIF                                       │  │
│          │  │ Moteur : [FICTIF: ModSecurity/CRS 3.3.5]              │  │
│          │  │ Profil actif : [FICTIF: Profil "Production-strict"]   │  │
│          │  │ Mode : [FICTIF: Détection]    Version : [FICTIF: 3.3.5]│  │
│          │  └───────────────────────────────────────────────────────┘  │
└──────────┴──────────────────────────────────────────────────────────────┘
```

---

## Zones de contenu

### Header

- Nom de l'application (fixe, gauche).
- Composant `IsolationStatus` (droite) : affiche le statut courant du canal d'isolation entre le runner et la cible. Valeurs possibles : `PASS`, `WARN`, `FAIL`, `UNKNOWN`. La couleur et l'icône reflètent l'état réel ; aucune déduction n'est faite depuis d'autres signaux.

### BlockingBanner

Affiché en bandeau plein-largeur au-dessus du header uniquement si l'état d'isolation est `WARN`, `FAIL` ou `UNKNOWN`. Message : "Isolation non-PASS — lancement de campagne désactivé." Inclut un lien vers la page de diagnostic de l'isolation.

### MetricCards (grille 2×2 ou 4 en ligne selon la largeur)

| Carte | Métrique | Dénominateur affiché |
|---|---|---|
| Campagnes totales | Nombre de campagnes `COMPLETED` + `FAILED` | Sur la période sélectionnée (si filtre actif) |
| Taux de détection | Vrais positifs / (VP + FN) | "sur N requêtes malveillantes" |
| Taux de faux positifs | Faux positifs / (FP + VN) | "sur N requêtes légitimes" |
| Latence P95 | 95e percentile du temps de réponse WAF | "sur N requêtes" |

Chaque carte affiche "—" si les données sont absentes ou non calculables. La valeur "—" est un `UnknownIndicator`, jamais une valeur implicite zéro.

### Dernières campagnes

Liste des 5 campagnes les plus récentes (toutes statuts confondus). Colonnes : nom, statut (`RUNNING`, `COMPLETED`, `FAILED`), date de début. Clic sur une ligne navigue vers Investigation pré-chargé sur cette campagne.

### Timeline des événements

Flux chronologique inverse des 10 derniers événements système : lancement de campagne, fin de campagne, ajustement de règle, erreur runner. Chaque entrée : timestamp, type, identifiant de l'objet concerné.

### Moteur WAF actif

Affiche : nom du moteur, version, profil actif, mode (détection / prévention). Ces informations proviennent de l'API Config. Si l'API ne répond pas, chaque champ affiche "Inconnu" via `UnknownIndicator`.

---

## Composants

| Composant | Rôle |
|---|---|
| `IsolationStatus` | Badge coloré avec label et icône ; reflète l'état brut de l'API isolation |
| `BlockingBanner` | Bandeau d'alerte plein-largeur ; conditionnel à l'état d'isolation |
| `MetricCard` | Carte chiffre + label + dénominateur ; supporte l'état skeleton et l'état unknown |
| `CampaignRow` | Ligne de liste cliquable ; affiche statut avec badge coloré |
| `TimelineEvent` | Entrée chronologique : icône type + timestamp + description |
| `UnknownIndicator` | Remplace toute valeur absente ou non calculable par "—" ou "Inconnu" |

---

## États

### Vide (aucune campagne)

Les `MetricCard` affichent "—". La liste des campagnes affiche "Aucune campagne. Lancez votre première campagne." avec un bouton "Nouvelle campagne" (actif uniquement si isolation PASS).

### Chargement

Chaque zone indépendante passe en skeleton pendant le chargement de ses données. La navigation dans la sidebar reste active. Le header et le `IsolationStatus` se chargent en priorité.

### Erreur API

La zone en erreur affiche un message d'erreur inline avec un bouton "Réessayer". Les autres zones continuent à s'afficher normalement. Aucune valeur d'une zone en erreur n'est substituée par une valeur d'une autre zone.

### Isolation non-PASS

Le `BlockingBanner` s'affiche. Le bouton "Nouvelle campagne" est désactivé avec un tooltip expliquant la cause. Les données existantes restent lisibles.

---

## Navigation sortante

| Élément | Destination |
|---|---|
| Clic sur une campagne | Investigation — campagne pré-sélectionnée |
| Bouton "Nouvelle campagne" | Formulaire de création de campagne |
| Item sidebar "Events" | Page Events |
| Item sidebar "Benchmark" | Page Benchmark |
| Item sidebar "Config" | Page de configuration WAF |
| Item sidebar "Challenges" | Catalogue des challenges pédagogiques |
| Lien dans BlockingBanner | Page de diagnostic isolation |
