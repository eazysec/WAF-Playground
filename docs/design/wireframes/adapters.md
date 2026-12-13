# Wireframe — Adapters

Version : 1.0
Statut : référence de conception
Date : 2026-12-11

---

## Layout

### État normal (adaptateurs configurés)

```
┌─────────────────────────────────────────────────────────────────────────┐
│          │  HEADER  WAF Playground        IsolationStatus: [FICTIF: PASS]│
│ SIDEBAR  ├──────────────────────────────────────────────────────────────┤
│          │  ADAPTATEURS DE CONNEXION                                     │
│ Dashboard│                                                               │
│          │  IsolationStatus global : [FICTIF: ■ PASS ✓]                 │
│ Campagnes│                                                               │
│ Events   │  [+ Ajouter un adaptateur]                                   │
│          │                                                               │
│ Benchmark│  ┌──────────────────────────────────────────────────────┐   │
│          │  │ TABLE DES ADAPTATEURS                                 │   │
│ Config   │  │                                                        │   │
│          │  │ Nom           Type     Moteur       Statut            │   │
│ Adapters ◄  │ ───────────── ──────── ──────────── ───────────────── │   │
│          │  │ [FICTIF:      API      ModSecurity  ■ Connecté ✓     │   │
│          │  │  adapter-ms]                        [FICTIF]          │   │
│          │  │ [FICTIF:      Socket   Coraza        ■ Connecté ✓     │   │
│          │  │  adapter-cz]                        [FICTIF]          │   │
│          │  │ [FICTIF:      Log file AWS WAF       ■ Dégradé ⚠      │   │
│          │  │  adapter-aws]                       [FICTIF]          │   │
│          │  │ [FICTIF:      API      NGINXwaf      ■ Déconnecté ✗   │   │
│          │  │  adapter-ng]                        [FICTIF]          │   │
│          │  └──────────────────────────────────────────────────────┘   │
│          │                                                               │
│          │  Actions : [✎ Modifier]  [⟳ Tester]  [✕ Supprimer]          │
│          │  (sur la ligne sélectionnée)                                 │
└──────────┴──────────────────────────────────────────────────────────────┘
```

### Formulaire de configuration (panneau latéral)

```
┌─────────────────────────────────────────────────────────────────────────┐
│          │  HEADER  WAF Playground        IsolationStatus: [FICTIF: PASS]│
│ SIDEBAR  ├────────────────────────────┬────────────────────────────────┤
│          │  TABLE DES ADAPTATEURS     │  CONFIGURATION ADAPTATEUR       │
│          │  (réduite)                 │                                 │
│ Dashboard│                            │  Nom *                          │
│          │  [adapter-ms]  ◄ sélectionné│  [adapter-ms                 ] │
│ Campagnes│  [adapter-cz]              │                                 │
│          │  [adapter-aws]             │  Type de connexion *            │
│ Events   │  [adapter-ng]              │  [API ▼]                        │
│          │                            │  Options : API / Socket /       │
│ Benchmark│                            │            Fichier log          │
│          │                            │                                 │
│ Config   │                            │  Moteur WAF associé *           │
│          │                            │  [ModSecurity ▼]               │
│ Adapters ◄                            │                                 │
│          │                            │  URL / Chemin *                 │
│          │                            │  [http://waf:8080/api/v1     ]  │
│          │                            │                                 │
│          │                            │  Timeout (ms)                   │
│          │                            │  [3000                       ]  │
│          │                            │                                 │
│          │                            │  Token / Clé API (optionnel)    │
│          │                            │  [••••••••••••••              ] │
│          │                            │                                 │
│          │                            │  IsolationStatus de cet adapt.: │
│          │                            │  [FICTIF: ■ PASS ✓]            │
│          │                            │                                 │
│          │                            │  [⟳ Tester la connexion]        │
│          │                            │  Résultat : [FICTIF: ■ OK — 23ms]│
│          │                            │                                 │
│          │                            │  [Enregistrer]  [Annuler]       │
└──────────┴────────────────────────────┴─────────────────────────────────┘
```

---

## Zones de contenu

### Header

- Nom de l'application (fixe, gauche).
- Composant `IsolationStatus` (droite) : état global de l'isolation, agrégé sur tous les adaptateurs actifs. Si au moins un est FAIL : FAIL. Si au moins un est WARN : WARN. Si tous sont PASS : PASS. Si aucun adaptateur : UNKNOWN via `UnknownIndicator`.

### IsolationStatus global

Affiché sous le header sous forme de bandeau de synthèse. Reprend la valeur agrégée. Lien "Voir le détail" scrolle vers la table.

### Bouton "Ajouter un adaptateur"

Ouvre le formulaire de configuration dans le panneau latéral en mode création (champs vides). Toujours disponible quelle que soit l'isolation.

### Table des adaptateurs

Colonnes : nom, type (API / Socket / Fichier log), moteur WAF associé, statut de connexion. Le statut est affiché avec icône + label texte (jamais couleur seule) :

| Statut | Icône | Label |
|---|---|---|
| Connecté | ✓ | Connecté |
| Dégradé | ⚠ | Dégradé |
| Déconnecté | ✗ | Déconnecté |
| Inconnu | — | Inconnu |

Le statut "Inconnu" est affiché via `UnknownIndicator` si le dernier test de connexion n'a pas eu lieu ou si le résultat est absent.

Clic sur une ligne sélectionne l'adaptateur et ouvre le formulaire de configuration en mode édition dans le panneau latéral.

### Actions sur la ligne sélectionnée

- **Modifier** : ouvre le formulaire en mode édition.
- **Tester** : déclenche un test de connexion immédiat. Le statut de la ligne est mis à jour après le test.
- **Supprimer** : confirmation explicite requise. L'adaptateur est supprimé si aucun moteur actif ne le référence ; sinon un message d'erreur indique les moteurs bloquants.

### Formulaire de configuration

Champs :

| Champ | Obligatoire | Description |
|---|---|---|
| Nom | Oui | Identifiant libre de l'adaptateur |
| Type de connexion | Oui | API / Socket / Fichier log |
| Moteur WAF associé | Oui | Sélection parmi les moteurs configurés dans /engines |
| URL / Chemin | Oui | URL pour API/Socket, chemin fichier pour log |
| Timeout (ms) | Non | Délai d'attente en millisecondes. Défaut : 3 000 ms |
| Token / Clé API | Non | Masqué par défaut, bouton "Afficher" |

Le champ "Token / Clé API" n'est jamais affiché en clair dans la table. Il est affiché masqué (•••) dans le formulaire, avec un bouton "Afficher" pour le révéler.

**IsolationStatus de l'adaptateur** : affiché dans le formulaire en lecture seule. Reflète le dernier résultat de test connu. Si aucun test n'a été effectué : `UnknownIndicator`.

**Bouton "Tester la connexion"** : déclenche un test immédiat et affiche le résultat inline (statut + latence mesurée). Si le test échoue : message d'erreur détaillé (timeout, refus de connexion, erreur d'authentification).

---

## Composants

| Composant | Rôle |
|---|---|
| `Table adapters` | Table des adaptateurs configurés avec statut de connexion par ligne |
| `IsolationStatus` | Badge agrégé (global) et par adaptateur (formulaire) |
| `EmptyState` | Message structuré quand aucun adaptateur n'est configuré |
| `UnknownIndicator` | Remplace tout statut ou résultat absent par "—" ou "Inconnu" |

---

## États

### Chargement

La table passe en skeleton. L'`IsolationStatus` global affiche un skeleton. Le panneau latéral reste vide avec "Sélectionnez un adaptateur."

### Vide (aucun adaptateur configuré)

`EmptyState` centré dans la zone de contenu. Message : "Aucun adaptateur configuré — ajoutez un adaptateur pour connecter un moteur WAF." Bouton "Ajouter un adaptateur" disponible.

### Normal

Table peuplée, statuts à jour. Premier adaptateur sélectionné automatiquement si la liste est non vide.

### Erreur de chargement

Message d'erreur inline dans la zone de la table avec bouton "Réessayer". Le formulaire latéral est vide.

### Erreur de sauvegarde

Message d'erreur inline sous les boutons "Enregistrer / Annuler". Le formulaire reste ouvert avec les valeurs saisies. Causes affichées explicitement (conflit de nom, moteur introuvable, etc.).

---

## Navigation sortante

| Élément | Destination |
|---|---|
| Sélecteur "Moteur WAF associé" (formulaire) | Reste sur Adapters — le moteur doit être créé dans /engines d'abord |
| Lien "Configurer les moteurs" (si aucun moteur disponible) | /engines |
| Item sidebar "Engines" | /engines |
| Item sidebar | Toute autre page principale |
