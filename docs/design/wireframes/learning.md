# Wireframe — Learning

Version : 1.0
Statut : référence de conception
Date : 2026-12-11

---

## Layout

### État normal (modules disponibles)

```
┌─────────────────────────────────────────────────────────────────────────┐
│          │  HEADER  WAF Playground        IsolationStatus: [FICTIF: PASS]│
│ SIDEBAR  ├──────────────────────────────────────────────────────────────┤
│          │  PARCOURS PÉDAGOGIQUES                                        │
│ Dashboard│                                                               │
│          │  Progression globale : [FICTIF: 3 / 7 modules terminés]      │
│ Campagnes│  [████████░░░░░░░░░░░░] 42 %                                 │
│          │                                                               │
│ Events   │  MODULE 1 — Fondamentaux WAF                                 │
│          │  ┌──────────────────────────────────────────────────────┐    │
│ Benchmark│  │ ■ Qu'est-ce qu'un WAF ?       ✓ Terminé              │    │
│          │  │   Durée estimée : 10 min                              │    │
│ Learning ◄  │                                                       │    │
│          │  │ ■ Modes détection / prévention  ✓ Terminé            │    │
│ Config   │  │   Durée estimée : 15 min                              │    │
│          │  │                                                       │    │
│          │  │ ■ Faux positifs et faux négatifs  → En cours          │    │
│          │  │   Durée estimée : 20 min                              │    │
│          │  └──────────────────────────────────────────────────────┘    │
│          │                                                               │
│          │  MODULE 2 — Injections SQL                                   │
│          │  ┌──────────────────────────────────────────────────────┐    │
│          │  │ ■ Anatomie d'une injection SQL    ○ Non commencé      │    │
│          │  │   SeverityBadge : [■ HIGH]        Durée : 25 min      │    │
│          │  │                                                       │    │
│          │  │ ■ Règles CRS anti-SQLi            ○ Non commencé      │    │
│          │  │   SeverityBadge : [■ HIGH]        Durée : 30 min      │    │
│          │  └──────────────────────────────────────────────────────┘    │
│          │                                                               │
│          │  MODULE 3 — XSS                                              │
│          │  ┌──────────────────────────────────────────────────────┐    │
│          │  │ ■ XSS réfléchi vs stocké          ○ Non commencé      │    │
│          │  │   SeverityBadge : [■ MEDIUM]      Durée : 20 min      │    │
│          │  └──────────────────────────────────────────────────────┘    │
│          │                                                               │
│          │  [Continuer →] (reprend le dernier challenge en cours)        │
└──────────┴──────────────────────────────────────────────────────────────┘
```

### État vide (aucun module disponible)

```
┌─────────────────────────────────────────────────────────────────────────┐
│          │  HEADER  WAF Playground        IsolationStatus: [FICTIF: PASS]│
│ SIDEBAR  ├──────────────────────────────────────────────────────────────┤
│          │  PARCOURS PÉDAGOGIQUES                                        │
│          │                                                               │
│          │        ┌───────────────────────────────────────┐             │
│          │        │  ○ Aucun module disponible            │             │
│          │        │                                       │             │
│          │        │  Aucun parcours pédagogique n'a       │             │
│          │        │  été chargé dans cette instance.      │             │
│          │        │                                       │             │
│          │        │  [Configurer les scénarios]           │             │
│          │        └───────────────────────────────────────┘             │
└──────────┴──────────────────────────────────────────────────────────────┘
```

---

## Zones de contenu

### Header

- Nom de l'application (fixe, gauche).
- Composant `IsolationStatus` (droite).

### Progression globale

Barre de progression affichant le nombre de modules terminés sur le total, et le pourcentage. Si aucun module commencé : "0 / N modules terminés — 0 %". Si le total est inconnu : `UnknownIndicator` ("— modules").

### Liste des modules (ProgressModule)

Chaque module est un bloc collapsible (déployé par défaut). Il contient :

- Titre du module.
- Liste des challenges qui le composent.

Chaque challenge affiche :

- Titre du challenge.
- Statut : `✓ Terminé`, `→ En cours`, `○ Non commencé`.
- `SeverityBadge` : niveau de sévérité du concept abordé (INFO / LOW / MEDIUM / HIGH / CRITICAL). Toujours icône + label texte, jamais couleur seule.
- Durée estimée (en minutes). Si non renseignée : `UnknownIndicator` ("— min").

Clic sur un challenge navigue vers la vue de ce challenge dans `/scenarios`.

### Bouton "Continuer"

Reprend le dernier challenge dont le statut est "En cours". Si aucun challenge est en cours, le bouton est libellé "Commencer" et pointe vers le premier challenge non commencé. Si tous les challenges sont terminés, le bouton est libellé "Tout est terminé" et est désactivé.

---

## Composants

| Composant | Rôle |
|---|---|
| `ProgressModule` | Bloc collapsible d'un module avec sa liste de challenges et leurs statuts |
| `SeverityBadge` | Badge niveau avec icône et label texte ; jamais couleur seule |
| `EmptyState` | Message structuré quand aucun module n'est disponible, avec action suggérée |
| `UnknownIndicator` | Remplace toute valeur absente (durée, total) par "—" ou "Inconnu" |

---

## États

### Chargement

Chaque bloc `ProgressModule` passe en skeleton indépendamment. La barre de progression globale passe en skeleton. La navigation dans la sidebar reste active.

### Normal

Les modules sont affichés dans l'ordre de leur progression recommandée. Le module contenant le challenge "En cours" est déployé par défaut ; les autres sont collapsés.

### Vide (aucun module disponible)

`EmptyState` centré dans la zone de contenu. Message : "Aucun module disponible — aucun parcours pédagogique n'a été chargé dans cette instance." Lien vers `/scenarios` pour configurer les scénarios.

### Erreur

Message d'erreur inline dans la zone de contenu : "Impossible de charger les modules." avec un bouton "Réessayer". Le sidebar reste actif.

---

## Navigation sortante

| Élément | Destination |
|---|---|
| Clic sur un challenge | /scenarios — challenge pré-sélectionné |
| Bouton "Continuer" / "Commencer" | /scenarios — challenge ciblé |
| Lien EmptyState "Configurer les scénarios" | /scenarios |
| Bouton "Voir les résultats" (challenge terminé) | /benchmark — filtré sur ce challenge |
| Item sidebar | Toute autre page principale |
