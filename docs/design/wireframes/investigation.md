# Wireframe — Investigation / RequestJourney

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
│          │  Campagne : [FICTIF: SQL-Full-01]  ▼   Requête : #42 / 150 ▼ │
│ Dashboard├─────────────────────────────────────┬────────────────────────┤
│          │                                     │  PANNEAU DE DÉTAIL     │
│ Campagnes│   GRAPHE RequestJourney (React Flow)│                        │
│          │                                     │  ┌──────────────────┐  │
│ Events   │   ┌──────────┐                      │  │ REQUÊTE HTTP     │  │
│          │   │  RUNNER  │                      │  │ POST /login      │  │
│ Benchmark│   │[FICTIF:  │                      │  │ Host: target.loc │  │
│          │   │ runner-01│                      │  │ ...              │  │
│ Config   │   └────┬─────┘                      │  └──────────────────┘  │
│          │        │ ══════════► (animé)         │                        │
│ Challenge│   ┌────▼─────┐                      │  ┌──────────────────┐  │
│          │   │   WAF    │                      │  │ RÉPONSE HTTP     │  │
│          │   │[FICTIF:  │                      │  │ 403 Forbidden    │  │
│          │   │ModSec]   │                      │  │ Statut WAF:      │  │
│          │   └────┬─────┘                      │  │ [Inconnu]        │  │
│          │        │ ══════════► (animé)         │  └──────────────────┘  │
│          │   ┌────▼─────┐                      │                        │
│          │   │  CIBLE   │                      │  ┌──────────────────┐  │
│          │   │[FICTIF:  │                      │  │ RÈGLES DÉCLENCH. │  │
│          │   │ app:8080]│                      │  │ [FICTIF:         │  │
│          │   └──────────┘                      │  │ rule-942100]     │  │
│          │                                     │  │ Score: 5         │  │
│          │   LÉGENDE                           │  │ Preuve: body     │  │
│          │   ══► Autorisé  ══► Détecté         │  │ match "union"    │  │
│          │   ══► Bloqué    ══► Inconnu         │  └──────────────────┘  │
│          │                                     │                        │
│          │                                     │  [Rejouer] [Ajuster]   │
│          │                                     │                        │
└──────────┴─────────────────────────────────────┴────────────────────────┘
```

---

## Zones de contenu

### Sélecteurs (barre haute)

- **Sélecteur de campagne** : liste déroulante des campagnes `COMPLETED` et `FAILED`. Campagne pré-sélectionnée si navigation depuis le Dashboard.
- **Sélecteur de requête** : navigation dans les requêtes de la campagne (N° + total). Flèches précédent/suivant + champ de saut direct. Filtre optionnel par état (autorisé / détecté / bloqué / inconnu).

### Graphe RequestJourney (React Flow)

3 nœuds fixes, disposition verticale :

| Nœud | Contenu |
|---|---|
| Runner | Nom du runner, adresse source |
| WAF | Nom du moteur, version |
| Cible | URL ou adresse de la cible |

2 arêtes animées (Runner → WAF, WAF → Cible). L'animation et la couleur de chaque arête reflètent l'état de la requête sélectionnée :

| État | Couleur | Animation |
|---|---|---|
| Autorisé (passé sans détection) | Vert | Flux continu |
| Détecté (loggé, non bloqué) | Jaune | Flux avec clignotement |
| Bloqué (réponse WAF, non transmis) | Rouge | Flux arrêté sur le nœud WAF |
| Inconnu (état non confirmé) | Gris | Flux pointillé |

**Règle.** Un code HTTP 403 reçu par le runner ne suffit pas à établir l'état "Bloqué" : le WAF doit avoir fourni un signal explicite (log de blocage, en-tête `X-WAF-Action: block`, ou équivalent selon le moteur). En l'absence de ce signal, l'arête WAF → Cible reste grise et l'état affiché est "Inconnu".

### Panneau de détail (latéral droit)

Divisé en 3 sections empilées, chacune refermable :

#### HttpDetail — Requête
Affichage brut de la requête HTTP envoyée par le runner : méthode, URL, en-têtes, corps (tronqué à 2 Ko, bouton "Voir tout"). Aucun champ n'est masqué ; les champs absents sont affichés "—".

#### HttpDetail — Réponse
Code HTTP, en-têtes de réponse, corps (tronqué). **Important** : le champ "Statut WAF" est distinct du code HTTP. Il affiche l'état confirmé par le WAF. Si le WAF n'a pas fourni de signal : "Inconnu" via `UnknownIndicator`, avec un tooltip expliquant pourquoi l'état ne peut pas être déduit du code HTTP seul.

#### RuleDetail — Règles déclenchées
Liste des règles ayant produit un signal pour cette requête. Chaque règle affiche :
- Identifiant de la règle (ex: `rule-942100`)
- Description courte
- Score de sévérité (0-10)
- Preuve : extrait du champ qui a déclenché la règle (payload, pattern, position)
- Phase WAF (1-5 selon ModSecurity)

Si aucune règle n'a été déclenchée : "Aucune règle déclenchée — trafic autorisé sans log." Si les données de règles sont absentes : "Inconnu" (G-04).

### Légende des états

Bloc fixe en bas du graphe, toujours visible. Affiche les 4 états possibles (couleur + label + description en 1 ligne). Inclut une note : "Inconnu : le WAF n'a pas fourni de signal confirmé pour cette requête."

### Boutons d'action

- **Rejouer** : renvoie la requête sélectionnée au runner. Disponible uniquement si isolation PASS. Produit un nouvel événement visible dans Events. Désactivé si isolation non-PASS, avec tooltip.
- **Ajuster règle** : ouvre un formulaire permettant de modifier la règle déclenchée sélectionnée dans `RuleDetail` (seuil, exclusion, désactivation). Confirmation explicite requise avant application. L'ajustement est tracé dans l'historique du profil.

---

## Composants

| Composant | Rôle |
|---|---|
| `RequestJourney` | Graphe React Flow 3 nœuds, arêtes animées selon état |
| `HttpDetail` | Affichage brut requête + réponse HTTP avec champs explicitement vides si absents |
| `RuleDetail` | Liste des règles déclenchées avec score et preuve |
| `UnknownIndicator` | Remplace toute valeur non confirmée par "Inconnu" ou "—" avec tooltip explicatif |
| `ReplayButton` | Bouton conditionnel à l'état d'isolation |
| `RuleAdjustForm` | Formulaire de modification de règle avec confirmation |

---

## États

### Chargement d'une requête

Chaque section du panneau de détail passe en skeleton indépendamment. Le graphe affiche les 3 nœuds avec arêtes grises pendant le chargement.

### Requête sans données WAF

Les arêtes sont grises, l'état est "Inconnu". Le panneau `RuleDetail` affiche "Inconnu — aucune donnée WAF disponible pour cette requête." La section `HttpDetail — Réponse` affiche le code HTTP reçu mais marque "Statut WAF : Inconnu".

### Erreur de rejeu

Message d'erreur inline sous le bouton "Rejouer". Causes possibles : timeout runner, erreur réseau, isolation non-PASS. Aucun état intermédiaire n'est silencieux.

### Isolation non-PASS

`BlockingBanner` affiché. Bouton "Rejouer" désactivé. Consultation des données existantes non impactée.

---

## Navigation sortante

| Élément | Destination |
|---|---|
| Sélecteur campagne → changer | Reload de la page Investigation sur la nouvelle campagne |
| Bouton "Rejouer" | Produit un événement ; lien vers cet événement dans Events |
| Bouton "Ajuster règle" | Modal inline (pas de navigation) |
| Item sidebar | Toute autre page principale |
