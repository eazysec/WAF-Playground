# UC-CAMP — Campagnes, runs et expériences

**Domaine :** Campagnes, runs et expériences comparatives
**Lots de référence :** LOT-05
**Acteurs :** Chercheur, Formateur, Analyste, Admin
**Version du document :** 1.0

---

## UC-CAMP-001 — Créer une campagne

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Chercheur, Formateur |
| Objectif | Créer une campagne associant un ensemble de scénarios à une configuration WAF donnée |
| Exigences | FUN-003, FUN-004, D-35, UX-002 |
| Lots | LOT-05 |
| Interfaces | API, CLI |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | PRÉVU |
| Testable dès | LOT-05 |
| Bloquant pour | UC-CAMP-002 |

**Critères d'acceptation :**
1. `POST /api/campaigns` accepte une liste de scénarios (par `id` stable) et une configuration WAF.
2. La campagne est créée en état `PENDING`.
3. Les entités LOT-02 existantes (`Campaign`, `Adapter`, `WafInstance`, `ConfigurationSnapshot`) sont réutilisées sans duplication (D-35).
4. Tenter de créer une campagne avec un scénario inexistant ou non validé humainement retourne une erreur explicite.
5. La campagne peut être autonome (sans expérience comparative parente).

**Tests associés :** T-05-C, T-05-G
**Qualification :** NON_EXÉCUTÉ

---

## UC-CAMP-002 — Lancer un run sur un chemin unique

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Chercheur |
| Objectif | Exécuter une campagne sur 1 chemin expérimental (A, B ou C) et collecter les résultats |
| Exigences | FUN-003, FUN-004, D-31, D-35 |
| Lots | LOT-05 |
| Interfaces | API, CLI |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | PRÉVU |
| Testable dès | LOT-05 |
| Bloquant pour | UC-CAMP-005 |

**Critères d'acceptation :**
1. Le run démarre uniquement si les protections sont actives (Watchdog `HEALTHY`, isolation VM qualifiée) : lancement refusé dans le cas contraire.
2. Un snapshot immuable est créé à la transition `PENDING` → `ADAPTER_READY` : versions images, config WAF effective, CRS actif, règles, exclusions, scénarios, runtime, profil VM.
3. Le runner exécute les scénarios sur le chemin configuré (A : runner → WAF actif → target, B : runner → WAF passthrough → target, C : runner → target-baseline direct).
4. Le `X-Correlation-ID` est injecté sur chaque requête.
5. Les résultats partiels sont reportés après chaque scénario et conservés en cas d'interruption.
6. Les 5 champs d'évaluation WAF sont renseignés par scénario : `scenario_classification`, `waf_decision_observed`, `target_behavior_observed`, `observation_provenance`, `baseline_comparison`.

**Tests associés :** T-05-C, T-05-E, T-05-G, T-05-H (G11)
**Qualification :** NON_EXÉCUTÉ

---

## UC-CAMP-003 — Lancer une expérience comparative complète (A↔B↔C)

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Chercheur, Analyste |
| Objectif | Lancer une expérience ordonnant plusieurs runs sur un même corpus avec des adaptateurs différents, et obtenir les résultats comparatifs automatiquement |
| Exigences | FUN-003, FUN-004, FUN-005, D-31, D-35, D-36 |
| Lots | LOT-05 |
| Interfaces | API, CLI |
| Version cible | V1 |
| Criticité | Critique |
| Maturité | PRÉVU |
| Testable dès | LOT-05 |
| Bloquant pour | — |

**Préconditions :**
- Le catalogue de scénarios est validé humainement (D-32).
- Les adaptateurs requis sont disponibles dans les images offline.
- Le Watchdog est en état `HEALTHY`.
- Aucun run n'est en état `RUNNING` sur le service WAF.

**Parcours nominal :**
1. L'utilisateur crée une expérience via `POST /api/experiments` avec une liste ordonnée de runs (adaptateur requis par run).
2. L'utilisateur démarre via `POST /api/experiments/{id}/start` ou `waf experiment start <id>`.
3. Pour chaque run en `PENDING` dans l'ordre :
   a. La CLI orchestre la bascule d'adaptateur (UC-WAF-007).
   b. Le backend passe le run en `ADAPTER_READY`.
   c. Le runner poll `/api/jobs`, réserve le run et démarre l'exécution.
   d. Le runner exécute les scénarios, envoie des heartbeats, reporte les résultats partiels.
   e. Le runner marque le run `COMPLETED` ou `FAILED`.
   f. La CLI détecte le run terminé et passe au run suivant.
4. Une fois tous les runs terminés, l'expérience passe en `COMPLETED`.
5. Les résultats comparatifs (A↔C, B↔C, A↔B selon les chemins inclus) sont disponibles via `GET /api/experiments/{id}/results`.

**Cas d'erreur :**
- Run tombant en `FAILED` : l'expérience passe en `FAILED`, sans récupération automatique.
- Incident sécurité pendant un run (`RUNNING`) : le run passe en `INTERRUPTED`, l'expérience en `INTERRUPTED`, pas de reprise automatique.
- Bascule d'adaptateur échouée (healthcheck KO, capacités incompatibles) : la CLI bloque sans fallback vers no-WAF.
- Annulation utilisateur (`POST /api/experiments/{id}/cancel`) : les runs en cours sont arrêtés proprement, les résultats partiels conservés.
- Heartbeat runner absent pendant T secondes : le backend remet le run en `ADAPTER_READY`.

**Contraintes de sécurité :**
- Exécution simultanée de plusieurs moteurs WAF interdite.
- La comparaison A↔B est toujours séquentielle : A et B utilisent le même service WAF.
- Aucun accès au socket Docker pour le runner ni le backend.

**Postconditions :**
- Chaque run en état terminal conserve ses résultats partiels ou complets.
- Les 3 types de comparaison disponibles sont calculés depuis les 5 champs d'évaluation WAF.
- L'AuditLog trace chaque transition d'état.

**Tests associés :** T-05-C, T-05-D, T-05-E, T-05-G, T-05-H (G11, G13, G17)
**Qualification :** NON_EXÉCUTÉ

---

## UC-CAMP-004 — Annuler ou interrompre un run en cours

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Chercheur, Admin |
| Objectif | Arrêter un run en cours et conserver les résultats partiels |
| Exigences | FUN-004, D-31, D-35 |
| Lots | LOT-05 |
| Interfaces | API, CLI |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | PRÉVU |
| Testable dès | LOT-05 |
| Bloquant pour | — |

**Critères d'acceptation :**
1. `POST /api/campaigns/{id}/cancel` marque le run en `CANCELLED` ; le runner lit l'état à son prochain poll et interrompt l'exécution dans un délai borné (< 1 cycle runner).
2. Un incident sécurité Watchdog fait passer le run en `INTERRUPTED` (pas `CANCELLED`) : la distinction est tracée.
3. Les résultats partiels sont conservés dans les 2 états terminaux et ne sont jamais supprimés par l'annulation.
4. Les états `CANCELLED` et `INTERRUPTED` sont immuables : aucune transition vers `PENDING` ou `RUNNING` depuis ces états.
5. La reprise automatique après `INTERRUPTED` est interdite.

**Tests associés :** T-05-C, T-05-E, T-05-G, T-05-H (G13)
**Qualification :** NON_EXÉCUTÉ

---

## UC-CAMP-005 — Consulter les résultats d'un run

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Chercheur, Analyste, Apprenant |
| Objectif | Lire les résultats détaillés d'un run, scénario par scénario, avec les 5 champs d'évaluation WAF |
| Exigences | FUN-004, FUN-005, D-35 |
| Lots | LOT-05 |
| Interfaces | API, UI |
| Version cible | V1 |
| Criticité | Normale |
| Maturité | PRÉVU |
| Testable dès | LOT-05 |
| Bloquant pour | — |

**Critères d'acceptation :**
1. `GET /api/campaigns/{id}/results` retourne les résultats paginés par scénario.
2. Chaque résultat de scénario expose les 5 champs : `scenario_classification`, `waf_decision_observed`, `target_behavior_observed`, `observation_provenance`, `baseline_comparison`.
3. `unknown` n'est pas assimilé à un succès de protection : il est affiché distinctement avec l'indication que la documentation est insuffisante.
4. Les résultats partiels d'un run `CANCELLED` ou `INTERRUPTED` sont consultables.
5. Le snapshot immuable associé au run est accessible pour vérifier les conditions d'exécution.

**Tests associés :** T-05-C, T-05-G
**Qualification :** NON_EXÉCUTÉ

---

## UC-CAMP-006 — Comparer les résultats de plusieurs runs

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Chercheur, Analyste |
| Objectif | Lire les résultats comparatifs d'une expérience (A↔C, B↔C, A↔B) pour le même corpus avec des adaptateurs différents |
| Exigences | FUN-004, FUN-005, D-35 |
| Lots | LOT-05 |
| Interfaces | API, UI |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | PRÉVU |
| Testable dès | LOT-05 |
| Bloquant pour | — |

**Critères d'acceptation :**
1. `GET /api/experiments/{id}/results` retourne les 3 types de comparaison disponibles selon les chemins inclus dans l'expérience : A↔C (effet global WAF), B↔C (effet proxy pur), A↔B (effet filtrage net).
2. Chaque comparaison identifie les scénarios où le comportement diffère entre les chemins.
3. Les fondations TP/TN/FP/FN sont fournies par les données (non calculées en LOT-05, mais les 5 champs d'évaluation sont présents pour permettre ce calcul en LOT-06/08).
4. Les résultats sont comparables uniquement si les 2 runs ont utilisé le même corpus de scénarios.

**Tests associés :** T-05-C, T-05-G
**Qualification :** NON_EXÉCUTÉ

---

## UC-CAMP-007 — Vérifier l'authentification runner vers backend

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Confirmer que le backend rejette toute requête runner sans token valide et qu'aucun fallback non authentifié n'existe |
| Exigences | FUN-003, D-37 |
| Lots | LOT-05 |
| Interfaces | API, Bash |
| Version cible | V1 |
| Criticité | Critique |
| Maturité | PRÉVU |
| Testable dès | LOT-05 |
| Bloquant pour | UC-CAMP-002, UC-CAMP-003 |

**Préconditions :**
- Le token `RUNNER_API_TOKEN` est généré à l'installation et injecté par variable d'environnement dans le conteneur runner.
- Le backend dispose du certificat serveur émis par la CA locale T-04-B.
- Le runner est configuré pour valider la CA locale (`verify=True`, jamais `verify=False`).

**Parcours nominal :**
1. Le runner envoie `GET /api/jobs` avec `Authorization: Bearer <RUNNER_API_TOKEN>` via HTTPS.
2. Le backend vérifie le token en entrée de chaque endpoint `/api/jobs*`.
3. Le token est valide : le backend retourne le job disponible ou HTTP 204 si aucun job.
4. Le runner envoie ses heartbeats et résultats avec le même token.

**Cas d'erreur :**
- Token absent dans le header `Authorization` : le backend retourne HTTP 401 immédiatement, sans fallback.
- Token invalide (mauvais token, token révoqué) : le backend retourne HTTP 401, sans fallback.
- TLS invalide (CA non approuvée, certificat expiré) : la connexion est refusée avant d'atteindre le backend.
- Token CLI (pour `adapter-ready`) : même mécanisme, permissions étendues distinctes du token runner selon le principe du moindre privilège.

**Contraintes de sécurité :**
- Le token est distinct de l'absence d'authentification utilisateur (D-25) : c'est une authentification service-à-service.
- Le token n'est jamais versionné ni tracé dans les logs en clair.
- Le token est révocable par remplacement.
- Les permissions du token runner sont strictement limitées aux opérations runner : `/api/jobs*` uniquement.
- mTLS est différé à V2 : en V1, la CA locale + TLS + Bearer token constituent le niveau de sécurité acceptable dans ce réseau isolé.

**Postconditions :**
- Chaque requête runner authentifiée est tracée dans l'AuditLog avec le résultat (succès / rejet).
- Aucune requête non authentifiée ne franchit le backend.

**Tests associés :** T-05-C, T-05-G, T-05-H (G18)
**Qualification :** NON_EXÉCUTÉ
