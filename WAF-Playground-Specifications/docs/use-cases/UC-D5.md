# UC-D5 — Studio D5 (Investigation)

**Domaine :** Investigation et analyse causale des décisions WAF
**Lots de référence :** LOT-07
**Acteurs :** Analyste, Chercheur, Formateur
**Version du document :** 1.0

---

> **Note de maturité :** LOT-07 est en BACKLOG, non autorisé. Ces UCs décrivent les fonctionnalités prévues pour la V1 du dashboard. La qualification est BLOQUÉ(LOT-07 non autorisé) : ces UCs V1 nécessitent l'autorisation de LOT-07 pour être implémentés et qualifiés. Les contrats API préparatoires (endpoints `/api/runs/{id}/events`, `/api/runs/{id}/events/{event_id}`) sont définis et implémentés en LOT-06.

---

## UC-D5-001 — Accéder au Studio D5

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Analyste |
| Objectif | Naviguer vers le Studio D5 via la route `/investigation/studio` depuis le dashboard |
| Exigences | FUN-008, UX-003, UX-004 |
| Lots | LOT-07 |
| Interfaces | UI |
| Version cible | V1 |
| Criticité | Normale |
| Maturité | PRÉVU |
| Testable dès | LOT-07 |
| Bloquant pour | UC-D5-002, UC-D5-003, UC-D5-004, UC-D5-005 |

**Critères d'acceptation :**
1. La route `/investigation/studio` est accessible depuis le menu principal du dashboard.
2. En V1 (skeleton UI LOT-07) : la page s'affiche sans erreur avec un état vide ou un message explicatif si aucun run n'est sélectionné.
3. L'accès est possible sans authentification (D-25 : session implicite mono-utilisateur).
4. La page est fonctionnelle sans connexion réseau externe (VM offline, D-18).

**Tests associés :** T-07
**Qualification :** BLOQUÉ(LOT-07 non autorisé)

---

## UC-D5-002 — Visualiser le graphe de causalité d'une décision WAF

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Analyste |
| Objectif | Afficher le graphe causal liant une requête, les règles déclenchées et la décision finale du WAF |
| Exigences | FUN-008, UX-004 |
| Lots | LOT-07 |
| Interfaces | UI |
| Version cible | V1 |
| Criticité | Normale |
| Maturité | PRÉVU |
| Testable dès | LOT-07 |
| Bloquant pour | Usage pédagogique W-07 |

**Critères d'acceptation :**
1. Pour un événement sélectionné, le graphe affiche : la requête entrante, les règles déclenchées (`rulesTriggered`), la règle principale (`ruleIdNormalized`), et la décision finale (`action`).
2. Les données sont lues depuis `GET /api/runs/{id}/events/{event_id}` (contrat préparé en LOT-06).
3. Les étapes non observées sont signalées explicitement (`observationLimits`) : ce qui n'est pas observé n'est pas inventé.
4. Les données avec `impact_simulated=True` sont identifiées visuellement.
5. Le graphe est rendu avec React Flow (D-23), qualifié en mode offline (T-01-G).

**Tests associés :** T-07
**Qualification :** BLOQUÉ(LOT-07 non autorisé)

---

## UC-D5-003 — Rejouer une requête depuis le Studio

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Analyste |
| Objectif | Relancer une requête d'un scénario existant depuis le Studio D5 et observer le nouvel événement produit |
| Exigences | FUN-008 |
| Lots | LOT-07 |
| Interfaces | UI, API |
| Version cible | V1 |
| Criticité | Faible |
| Maturité | PRÉVU |
| Testable dès | LOT-07 |
| Bloquant pour | — |

**Critères d'acceptation :**
1. L'utilisateur peut sélectionner un événement existant et déclencher son rejeu.
2. Le rejeu crée un nouveau run ou une exécution ponctuelle via l'API (sans modifier le run source).
3. Le nouvel événement produit est corrélé et affiché dans le Studio.
4. L'opération est bloquée si un run est en cours (`status=RUNNING`).
5. Les destinations autorisées restent celles définies par la configuration runner (jamais par les données d'affichage).

**Tests associés :** T-07
**Qualification :** BLOQUÉ(LOT-07 non autorisé)

---

## UC-D5-004 — Consulter la timeline d'un événement

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Analyste, Formateur |
| Objectif | Afficher la chronologie complète d'un événement composant par composant : runner, WAF, cible |
| Exigences | FUN-008, UX-004 |
| Lots | LOT-07 |
| Interfaces | UI |
| Version cible | V1 |
| Criticité | Normale |
| Maturité | PRÉVU |
| Testable dès | LOT-07 |
| Bloquant pour | Usage pédagogique W-07 |

**Critères d'acceptation :**
1. La timeline affiche les événements dans l'ordre `timestamp`, filtrés par `source` (runner, WAF, target).
2. Les champs affichés par événement : `correlationId`, `source`, `componentId`, `eventType`, `direction`, `processingStage`, `detectionStatus`, `action`, `provenance`, `correlationQuality`, `maskedAt`, `timestamp`.
3. `observationLimits` est affiché si des étapes du parcours sont non observées.
4. Les données sont lues depuis `GET /api/runs/{id}/events?source=runner|waf|target&order=timestamp` (contrat LOT-06).
5. `raw_data` n'est jamais affiché.

**Tests associés :** T-07
**Qualification :** BLOQUÉ(LOT-07 non autorisé)

---

## UC-D5-005 — Corréler une décision WAF avec les observations target

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Analyste |
| Objectif | Relier la décision WAF (action, règles) aux observations de la target (code HTTP, comportement) pour un même scénario |
| Exigences | FUN-008, UX-004 |
| Lots | LOT-07 |
| Interfaces | UI |
| Version cible | V1 |
| Criticité | Normale |
| Maturité | PRÉVU |
| Testable dès | LOT-07 |
| Bloquant pour | Usage pédagogique W-07 |

**Critères d'acceptation :**
1. Pour un scénario sélectionné, l'UI affiche côte à côte : la décision WAF (`action`, `detectionStatus`, `rulesTriggered`) et l'observation target (`target_behavior_observed`, code HTTP, latence).
2. `correlation_quality` est affiché explicitement : `direct`, `indirect` ou `none`.
3. L'absence de corrélation directe (`none`) est signalée sans inventer de causalité.
4. `impact_simulated` est affiché si la cible était en mode simulate.
5. Les données sont lues depuis `GET /api/runs/{id}/verdicts` (contrat LOT-06).

**Tests associés :** T-07
**Qualification :** BLOQUÉ(LOT-07 non autorisé)
