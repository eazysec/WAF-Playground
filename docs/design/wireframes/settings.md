# Wireframe — Settings

Version : 1.0
Statut : référence de conception
Date : 2026-12-11

---

## Layout

### État normal

```
┌─────────────────────────────────────────────────────────────────────────┐
│          │  HEADER  WAF Playground        IsolationStatus: [FICTIF: PASS]│
│ SIDEBAR  ├──────────────────────────────────────────────────────────────┤
│          │  PARAMÈTRES GLOBAUX                                           │
│ Dashboard│                                                               │
│          │  ÉTAT SYSTÈME                                                 │
│ Campagnes│  ┌──────────────────┐  ┌──────────────────┐                 │
│          │  │ Isolation globale│  │ Adaptateurs actifs│                 │
│ Events   │  │                  │  │                  │                 │
│          │  │ ■ PASS ✓         │  │ [FICTIF: 3 / 4]  │                 │
│ Benchmark│  │ [FICTIF]         │  │                  │                 │
│          │  └──────────────────┘  └──────────────────┘                 │
│ Config   │                                                               │
│          │  ─────────────────────────────────────────────────────────── │
│ Settings ◄  CHEMINS ET STOCKAGE                                         │
│          │                                                               │
│          │  Dossier de données                                           │
│          │  [/home/waf/data                                           ]  │
│          │                                                               │
│          │  Dossier de logs                                              │
│          │  [/var/log/waf-playground                                  ]  │
│          │                                                               │
│          │  Dossier d'export (rapports)                                  │
│          │  [/home/waf/exports                                        ]  │
│          │                                                               │
│          │  ─────────────────────────────────────────────────────────── │
│          │  TIMEOUTS                                                     │
│          │                                                               │
│          │  Timeout de connexion aux adaptateurs (ms)                    │
│          │  [3000                                                     ]  │
│          │                                                               │
│          │  Timeout de simulation Rule Lab (ms)                          │
│          │  [10000                                                    ]  │
│          │                                                               │
│          │  Timeout de campagne (s)                                      │
│          │  [300                                                      ]  │
│          │                                                               │
│          │  ─────────────────────────────────────────────────────────── │
│          │  PRÉFÉRENCES INTERFACE                                        │
│          │                                                               │
│          │  Thème                                                        │
│          │  [● Sombre  ○ Clair]   (D-22 : thème sombre par défaut)      │
│          │                                                               │
│          │  Langue                                                       │
│          │  [Français ▼]                                                 │
│          │                                                               │
│          │  Afficher les valeurs inconnues                               │
│          │  [● Toujours afficher "—"  ○ Masquer]                        │
│          │  Note : la valeur "Masquer" est interdite (UnknownIndicator   │
│          │  doit toujours être visible — règle U-01)                    │
│          │                                                               │
│          │  ─────────────────────────────────────────────────────────── │
│          │  VÉRIFICATION DE L'ISOLATION                                  │
│          │                                                               │
│          │  IsolationStatus : [FICTIF: ■ PASS ✓]                        │
│          │  Dernière vérification : [FICTIF: 11/12/2026 à 14:32]        │
│          │                                                               │
│          │  [⟳ Vérifier l'isolation maintenant]                         │
│          │                                                               │
│          │  ─────────────────────────────────────────────────────────── │
│          │  [Enregistrer les paramètres]  [Réinitialiser les valeurs]   │
└──────────┴──────────────────────────────────────────────────────────────┘
```

### État — erreur de sauvegarde

```
┌─────────────────────────────────────────────────────────────────────────┐
│          │  HEADER  WAF Playground        IsolationStatus: [FICTIF: PASS]│
│ SIDEBAR  ├──────────────────────────────────────────────────────────────┤
│          │  PARAMÈTRES GLOBAUX                                           │
│ ...      │  ...                                                          │
│          │                                                               │
│          │  ┌──────────────────────────────────────────────────────┐   │
│          │  │ ✗ Erreur — sauvegarde impossible                     │   │
│          │  │                                                        │   │
│          │  │ Cause : [FICTIF: dossier /home/waf/data introuvable] │   │
│          │  │ Les paramètres n'ont pas été appliqués.               │   │
│          │  │                                                        │   │
│          │  │ [Réessayer]                                           │   │
│          │  └──────────────────────────────────────────────────────┘   │
│          │                                                               │
│          │  [Enregistrer les paramètres]  [Réinitialiser les valeurs]   │
└──────────┴──────────────────────────────────────────────────────────────┘
```

---

## Zones de contenu

### Header

- Nom de l'application (fixe, gauche).
- Composant `IsolationStatus` (droite) : état global courant de l'isolation, en lecture seule ici.

### État système (MetricCards)

| Carte | Métrique |
|---|---|
| Isolation globale | État `IsolationStatus` global (PASS / WARN / FAIL / UNKNOWN) avec icône + label |
| Adaptateurs actifs | Nombre d'adaptateurs dont le statut est "Connecté" sur le total configuré |

Chaque carte affiche "—" via `UnknownIndicator` si les données sont absentes.

### Chemins et stockage

3 champs de type chemin de fichier ou dossier :

- **Dossier de données** : stockage des campagnes, payloads, résultats.
- **Dossier de logs** : fichiers de logs système et WAF.
- **Dossier d'export** : destination des rapports exportés.

Chaque champ est une zone de texte libre. La valeur est validée à l'enregistrement (existence du chemin, droits d'écriture). En cas d'erreur de validation : message inline sous le champ concerné.

### Timeouts

3 champs numériques :

- **Timeout de connexion aux adaptateurs** : en millisecondes. Appliqué à chaque test de connexion.
- **Timeout de simulation Rule Lab** : en millisecondes. Délai maximal pour une simulation de règle.
- **Timeout de campagne** : en secondes. Durée maximale d'une campagne avant interruption automatique.

Les valeurs sont entières et positives. Minimum : 100 ms pour les timeouts en ms, 10 s pour les timeouts en s. En cas de valeur hors limites : message de validation inline.

### Préférences interface

- **Thème** : bouton radio Sombre / Clair. Thème sombre sélectionné par défaut (contrainte D-22). Le changement de thème est appliqué immédiatement sans rechargement.
- **Langue** : liste déroulante. Option "Français" par défaut. Les langues disponibles sont celles chargées dans l'instance.
- **Afficher les valeurs inconnues** : option toujours fixée à "Toujours afficher —". L'option "Masquer" est présente dans l'interface mais désactivée avec un tooltip expliquant la contrainte U-01 (l'`UnknownIndicator` ne peut jamais être masqué). Cette règle n'est pas contournable via les paramètres.

### Vérification de l'isolation

- Affiche l'`IsolationStatus` courant et l'horodatage de la dernière vérification. Si aucune vérification n'a encore eu lieu : `UnknownIndicator` pour l'horodatage.
- **Bouton "Vérifier l'isolation maintenant"** : déclenche un test immédiat et met à jour l'`IsolationStatus` ainsi que l'horodatage. Lien "Configurer les adaptateurs" pointe vers `/adapters`.

### Boutons globaux

- **Enregistrer les paramètres** : valide l'ensemble du formulaire, enregistre si aucune erreur. Affiche un message de confirmation inline si succès, ou un bloc d'erreur si échec.
- **Réinitialiser les valeurs** : ramène tous les champs aux valeurs enregistrées actuellement (non aux valeurs d'usine). Confirmation explicite requise.

---

## Composants

| Composant | Rôle |
|---|---|
| `IsolationStatus` | Badge état isolation : global (header + section dédiée) et résultat de test immédiat |
| `MetricCard` | Carte état système : isolation globale + adaptateurs actifs |
| `UnknownIndicator` | Remplace toute valeur absente (horodatage, statut, compteur) par "—" ou "Inconnu" |

---

## États

### Normal

Formulaire peuplé avec les valeurs enregistrées. `IsolationStatus` à jour. Bouton "Enregistrer" actif.

### Chargement initial

Les champs sont en skeleton pendant la lecture des paramètres depuis l'API. Les `MetricCard` sont en skeleton. Le bouton "Enregistrer" est désactivé.

### Validation en cours (après clic "Enregistrer")

Le bouton "Enregistrer" passe en état de chargement (spinner + "Enregistrement…"). Les champs sont en lecture seule pendant la validation. Les erreurs de validation par champ s'affichent inline au retour.

### Erreur de sauvegarde

Bloc d'erreur affiché sous le formulaire avec la cause précise. Les valeurs saisies sont conservées. Le bouton "Réessayer" relance la sauvegarde sans modifier les valeurs.

### Erreur API (chargement)

Message d'erreur pleine-zone : "Impossible de charger les paramètres." avec bouton "Réessayer". Les champs ne sont pas affichés vides avec des valeurs par défaut : l'erreur est explicite.

---

## Navigation sortante

| Élément | Destination |
|---|---|
| Lien "Configurer les adaptateurs" (section isolation) | /adapters |
| Lien "Voir les moteurs" (section isolation si FAIL) | /engines |
| Item sidebar "Adapters" | /adapters |
| Item sidebar "Engines" | /engines |
| Item sidebar | Toute autre page principale |
