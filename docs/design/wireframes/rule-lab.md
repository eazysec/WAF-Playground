# Wireframe — Rule Lab

Version : 1.0
Statut : référence de conception
Date : 2026-12-11

---

## Layout

```
┌─────────────────────────────────────────────────────────────────────────┐
│ [BlockingBanner — conditionnel, si simulation sur cible vulnérable]     │
│ ⚠ Isolation non-PASS : simulation désactivée. Statut : [FICTIF: WARN]  │
├──────────┬──────────────────────────────────────────────────────────────┤
│          │  HEADER  WAF Playground        IsolationStatus: [FICTIF: PASS]│
│ SIDEBAR  ├──────────────────────────────────────────────────────────────┤
│          │  Moteur : [FICTIF: ModSecurity/CRS 3.3.5]  ▼                 │
│ Dashboard├─────────────────────────────────┬────────────────────────────┤
│          │                                 │  PANNEAU RÉSULTAT           │
│ Campagnes│  ÉDITEUR DE RÈGLE               │                             │
│          │                                 │  Payload testé :            │
│ Events   │  ┌─────────────────────────────┐│  [FICTIF: ?id=1 UNION…]    │
│          │  │ Règle originale             ││                             │
│ Benchmark│  │                             ││  ┌─────────────────────┐   │
│          │  │ SecRule REQUEST_ARGS        ││  │ RÉSULTAT SIMULATION  │   │
│ Rule Lab ◄  │   "@rx union\s+select"      ││  │                     │   │
│          │  │ "id:942100,phase:2,         ││  │ ■ BLOQUÉ            │   │
│ Engines  │  │  deny,status:403,           ││  │ [FICTIF: rule-942100│   │
│          │  │  msg:'SQL Injection'"       ││  │ déclenché]          │   │
│ Scenarios│  └─────────────────────────────┘│  │                     │   │
│          │                                 │  │ Score : [FICTIF: 5] │   │
│          │  DIFF AVANT / APRÈS             │  │ Phase : 2           │   │
│          │  ┌─────────────────────────────┐│  │ Preuve : body match │   │
│          │  │ - "@rx union\s+select"      ││  │ "union"             │   │
│          │  │ + "@rx union[\s\S]+select"  ││  └─────────────────────┘   │
│          │  │                             ││                             │
│          │  │ (lignes modifiées surlignées││  SeverityBadge :            │
│          │  │  en jaune)                  ││  [FICTIF: ■ HIGH]           │
│          │  └─────────────────────────────┘│                             │
│          │                                 │  ┌─────────────────────┐   │
│          │  PAYLOAD DE TEST                │  │ REQUÊTE HTTP        │   │
│          │  ┌─────────────────────────────┐│  │ GET /search         │   │
│          │  │ GET /search?id=1 UNION      ││  │ ?id=1 UNION SELECT  │   │
│          │  │ SELECT 1,2,3--              ││  │ Host: target.local  │   │
│          │  │ Host: target.local          ││  │ ...                 │   │
│          │  └─────────────────────────────┘│  └─────────────────────┘   │
│          │                                 │                             │
│          │  Cible : [FICTIF: app:8080]  ▼  │  [Appliquer] [Réinitialiser]│
│          │  [▶ Simuler]                    │                             │
└──────────┴─────────────────────────────────┴─────────────────────────────┘
```

---

## Zones de contenu

### Header

- Nom de l'application (fixe, gauche).
- Composant `IsolationStatus` (droite) : état du canal d'isolation. Si non-PASS, le bouton "Simuler" est désactivé et le `BlockingBanner` s'affiche.

### Sélecteur de moteur

Liste déroulante des moteurs WAF configurés. La règle éditée est interprétée dans le contexte syntaxique du moteur sélectionné. Si aucun moteur n'est configuré : `EmptyState` ("Aucun moteur configuré — rendez-vous sur /engines").

### Éditeur de règle

Zone de texte multi-lignes avec coloration syntaxique adaptée au moteur sélectionné (ModSecurity, Coraza, etc.). Contient la règle originale telle qu'elle est stockée dans le profil actif. Toute modification est locale à la session jusqu'à l'action "Appliquer".

### DiffViewer — diff avant/après

Affiché dès qu'une modification est saisie dans l'éditeur. Format unifié (lignes supprimées en rouge préfixées `-`, lignes ajoutées en vert préfixées `+`). Si la règle n'a pas été modifiée, la zone affiche "Aucune modification — règle identique à l'originale."

### Payload de test

Zone de texte libre pour saisir la requête HTTP à simuler (méthode, URL, en-têtes, corps). Un ensemble de payloads prédéfinis est proposé via un sélecteur ("Injecter un exemple : SQLi / XSS / Path traversal / …"). Le payload sélectionné remplace le contenu de la zone.

### Sélecteur de cible

Liste déroulante des cibles disponibles (URL ou adresse). Requis pour simuler. Si isolation non-PASS, le sélecteur est désactivé.

### Bouton "Simuler"

Envoie le payload à la cible via le moteur WAF avec la version modifiée de la règle (non encore appliquée au profil). Désactivé si isolation non-PASS, avec tooltip. Désactivé si l'éditeur est vide ou la règle syntaxiquement invalide.

### Panneau résultat

Affiché après simulation. Contient :

- **BlockingBanner** conditionnel : affiché si le résultat de simulation est "Bloqué" et que la cible est marquée vulnérable.
- **Résultat de simulation** : état (`AUTORISÉ`, `DÉTECTÉ`, `BLOQUÉ`, `INCONNU`) avec icône et label texte. Jamais couleur seule.
- **SeverityBadge** : sévérité de la règle déclenchée. Si aucune règle déclenchée : badge "INFO" ou `UnknownIndicator` si non renseigné.
- **HttpDetail** : affichage de la requête envoyée et de la réponse reçue. Champs absents affichés "—" via `UnknownIndicator`.

### Boutons "Appliquer" / "Réinitialiser"

- **Appliquer** : écrit la version modifiée de la règle dans le profil actif. Confirmation explicite requise. L'opération est tracée dans l'historique du profil.
- **Réinitialiser** : ramène l'éditeur à la version originale de la règle. Le diff disparaît.

---

## Composants

| Composant | Rôle |
|---|---|
| `DiffViewer` | Affichage diff unifié avant/après modification de la règle |
| `HttpDetail` | Requête + réponse HTTP de la simulation ; champs absents en `UnknownIndicator` |
| `SeverityBadge` | Badge sévérité avec icône et label texte ; jamais couleur seule |
| `BlockingBanner` | Bandeau conditionnel si simulation bloquante sur cible vulnérable ou isolation non-PASS |
| `UnknownIndicator` | Remplace toute valeur absente ou non confirmée par "—" ou "Inconnu" |

---

## États

### Normal (règle non modifiée)

L'éditeur affiche la règle originale. Le `DiffViewer` affiche "Aucune modification." Le panneau résultat est vide avec un message "Lancez une simulation pour voir le résultat."

### Simulation en cours

Le bouton "Simuler" passe en état de chargement (spinner + label "Simulation en cours…"). Le panneau résultat affiche un skeleton. Les boutons "Appliquer" et "Réinitialiser" sont désactivés pendant la simulation.

### Résultat — Bloqué

L'état "BLOQUÉ" est affiché avec icône ■ et label. Si la cible est vulnérable, le `BlockingBanner` s'affiche en haut de l'écran. Le `SeverityBadge` reflète la sévérité de la règle déclenchée.

### Résultat — Autorisé (règle modifiée)

L'état "AUTORISÉ" est affiché. Un avertissement inline signale que la modification a supprimé la détection sur ce payload. L'utilisateur doit confirmer avant "Appliquer".

### Résultat — Inconnu

Le WAF n'a pas fourni de signal confirmé. L'état affiché est "INCONNU" via `UnknownIndicator`, avec un tooltip expliquant l'absence de signal WAF.

### Erreur de simulation

Message d'erreur inline sous le panneau résultat. Causes possibles : timeout, moteur injoignable, isolation non-PASS détectée en cours de simulation. Bouton "Réessayer" disponible.

### Isolation non-PASS

`BlockingBanner` affiché. Bouton "Simuler" désactivé avec tooltip. Bouton "Appliquer" désactivé. L'éditeur et le `DiffViewer` restent accessibles en lecture.

---

## Navigation sortante

| Élément | Destination |
|---|---|
| Sélecteur de moteur | Reste sur Rule Lab, recharge le contexte syntaxique |
| Lien "configurer un moteur" (EmptyState) | /engines |
| Lien dans BlockingBanner | /scenarios (si contexte de scénario) ou /engines |
| Item sidebar "Engines" | /engines |
| Item sidebar "Scenarios" | /scenarios |
