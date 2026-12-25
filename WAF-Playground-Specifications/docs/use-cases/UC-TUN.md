# UC-TUN — Tuning WAF

**Domaine :** Modification des règles et rejeu après tuning
**Lots de référence :** LOT-08
**Acteurs :** Admin, Chercheur, Analyste
**Version du document :** 1.0

---

> **Note de maturité :** LOT-08 est en BACKLOG, non autorisé. Ces UCs décrivent les fonctionnalités prévues. La qualification est BLOQUÉ(LOT-08 non autorisé) : ces UCs V1 nécessitent l'autorisation de LOT-08 pour être implémentés et qualifiés. L'architecture est conçue pour le tuning dès LOT-05 (D-02 : agnosticisme adaptateur), mais les procédures de modification de règles ne sont pas encore implémentées.

---

## UC-TUN-001 — Modifier les règles actives d'un adaptateur

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin, Analyste |
| Objectif | Modifier les règles actives d'un adaptateur WAF : paranoia level, exclusions, annotations CRS |
| Exigences | FUN-007, D-02 |
| Lots | LOT-08 |
| Interfaces | UI (Rule Lab), CLI |
| Version cible | V1 |
| Criticité | Normale |
| Maturité | PRÉVU |
| Testable dès | LOT-08 |
| Bloquant pour | UC-TUN-002, UC-TUN-003, UC-TUN-004 |

**Critères d'acceptation :**
1. Les modifications de règles passent par le SDK adaptateur (`reload_config()`) sans couplage à Nginx.
2. Les modifications sont journalisées dans l'AuditLog avec l'état avant et après.
3. Aucune modification n'est appliquée pendant un run en cours (`status=RUNNING`) : refus immédiat avec message explicatif.
4. Un `ConfigurationSnapshot` est créé avant toute modification, permettant le retour à l'état précédent.
5. Les exclusions et annotations CRS sont validées par le SDK avant application.
6. La modification respecte l'agnosticisme : elle passe par le contrat SDK, pas par une API spécifique au moteur WAF (D-02).

**Tests associés :** T-08
**Qualification :** BLOQUÉ(LOT-08 non autorisé)

---

## UC-TUN-002 — Ajuster le paranoia level CRS

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin, Analyste |
| Objectif | Modifier le paranoia level du OWASP CRS entre les niveaux 1 et 4, avec rechargement immédiat de l'adaptateur |
| Exigences | FUN-007, D-02 |
| Lots | LOT-08 |
| Interfaces | UI (Rule Lab), CLI |
| Version cible | V1 |
| Criticité | Normale |
| Maturité | PRÉVU |
| Testable dès | LOT-08 |
| Bloquant pour | UC-TUN-003, UC-TUN-004 |

**Critères d'acceptation :**
1. Les 4 niveaux (1, 2, 3, 4) sont sélectionnables.
2. Le rechargement est effectué via `reload_config()` du SDK sans recréation du conteneur si le même adaptateur est actif.
3. Le nouveau paranoia level est vérifié par `adapter.metadata()` après rechargement.
4. L'ancien paranoia level est conservé dans le snapshot précédant la modification.
5. L'opération est bloquée si un run est en cours.

**Tests associés :** T-08
**Qualification :** BLOQUÉ(LOT-08 non autorisé)

---

## UC-TUN-003 — Rejouer les scénarios après modification de configuration

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Analyste, Chercheur |
| Objectif | Relancer tout ou partie du corpus de scénarios avec la nouvelle configuration WAF active |
| Exigences | FUN-007, D-02, D-35 |
| Lots | LOT-08 |
| Interfaces | CLI, API |
| Version cible | V1 |
| Criticité | Normale |
| Maturité | PRÉVU |
| Testable dès | LOT-08 |
| Bloquant pour | UC-TUN-004 |

**Critères d'acceptation :**
1. L'utilisateur peut sélectionner un sous-ensemble de scénarios ou le corpus complet pour le rejeu.
2. Le nouveau run est créé avec un `ConfigurationSnapshot` reflétant la configuration modifiée.
3. Le run est exécuté via le mécanisme d'orchestration standard (D-35, D-36) : CLI + runner.
4. Le Watchdog doit être HEALTHY avant le démarrage du run.
5. Les résultats du rejeu sont distincts du run d'origine et conservent leur propre snapshot.

**Tests associés :** T-08
**Qualification :** BLOQUÉ(LOT-08 non autorisé)

---

## UC-TUN-004 — Comparer les résultats avant et après tuning

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Analyste, Chercheur |
| Objectif | Afficher la différence de métriques et de verdicts entre un run de référence et un run post-tuning sur le même corpus |
| Exigences | FUN-007, D-02, D-35, D-41 |
| Lots | LOT-08 |
| Interfaces | UI, API |
| Version cible | V1 |
| Criticité | Normale |
| Maturité | PRÉVU |
| Testable dès | LOT-08 |
| Bloquant pour | Usage pédagogique W-08 |

**Critères d'acceptation :**
1. L'utilisateur peut sélectionner 2 runs sur le même corpus pour les comparer.
2. La comparaison expose les variations de métriques (recall_det, FPR_det, etc.) entre les 2 runs.
3. Les verdicts modifiés par le tuning sont identifiés scénario par scénario (ex. FP corrigé, FN introduit).
4. La comparabilité est évaluée (`comparable` / `comparable_with_reservations` / `not_comparable`) selon les snapshots et profils VM.
5. La comparaison n'est pas présentée comme fiable si `comparability="not_comparable"`.
6. Les rapports HTML et JSON incluent une section de comparaison avant/après.

**Tests associés :** T-08
**Qualification :** BLOQUÉ(LOT-08 non autorisé)
