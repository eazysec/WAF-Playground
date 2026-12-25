# UC-OBS — Observabilité

**Domaine :** Observabilité et collecte des événements WAF
**Lots de référence :** LOT-06
**Acteurs :** Analyste, Développeur
**Version du document :** 1.0

---

## UC-OBS-001 — Collecter les événements WAF natifs

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Développeur |
| Objectif | Recevoir les événements natifs du WAF et de la target via mTLS et les écrire dans le volume collecteur dédié |
| Exigences | FUN-006, D-42, SEC-002 |
| Lots | LOT-06 |
| Interfaces | Bash, API interne (mTLS) |
| Version cible | V1 |
| Criticité | Critique |
| Maturité | PRÉVU |
| Testable dès | LOT-06 |
| Bloquant pour | UC-OBS-002, UC-OBS-003, UC-OBS-005 |

**Critères d'acceptation :**
1. Le service collecteur réside dans `waf-lab-observation` et reçoit les événements WAF et target via mTLS uniquement.
2. Les événements sont écrits dans un volume dédié, distinct du volume backend.
3. Le backend monte ce volume en lecture seule ; il ne rejoint pas `waf-lab-observation`.
4. Le compteur `dropped_count` est persisté dans `collector_cursors` et survit aux redémarrages.
5. La granularité du curseur est `(run_id, adapter_instance_id, source_name)` conformément à D-42.
6. Un événement dépassant `MAX_EVENT_SIZE` est rejeté, le curseur est avancé et `drop_reason="size_exceeded"` est enregistré.

**Tests associés :** T-06-C
**Qualification :** NON_EXÉCUTÉ — LOT-06 en attente C-05

---

## UC-OBS-002 — Normaliser les événements WAF

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Développeur |
| Objectif | Transformer les événements natifs bruts en événements normalisés avec masquage de `native_data` avant toute persistance |
| Exigences | FUN-006, D-42, SEC-002 |
| Lots | LOT-06 |
| Interfaces | API interne (SDK adaptateur) |
| Version cible | V1 |
| Criticité | Critique |
| Maturité | PRÉVU |
| Testable dès | LOT-06 |
| Bloquant pour | UC-OBS-003, UC-OBS-006, UC-MET-001 |

**Préconditions :**
- Le collecteur a écrit des événements dans le volume dédié.
- L'adaptateur actif implémente `events(cursor)` et `normalize(event)`.

**Parcours nominal :**
1. Le backend appelle `adapter.events(cursor)` pour lire les dicts natifs depuis le volume collecteur.
2. Pour chaque événement, le backend appelle `adapter.normalize(event)`.
3. `normalize()` masque les données sensibles dans `native_data` : IP internes, tokens, cookies, secrets remplacés par `[REDACTED]`.
4. `masked_at` est renseigné dans l'objet `Event` retourné.
5. Les événements normalisés sont persistés dans `raw_waf_events` (native_data masqué) et `normalized_events`.
6. Le curseur est mis à jour dans `collector_cursors` atomiquement avec les événements (même transaction SQLite).

**Cas d'erreur :**
- Champ indispensable absent ou invalide (`event_id`, `event_type`) : `InvalidEventError` levée, événement rejeté.
- Champ absent : `"absent"` (jamais `"unknown"`).
- Champ invalide : `"invalid"`.
- Rotation de fichier log détectée : `RotationDetectedError`, reprise depuis le début du nouveau fichier, `drop_reason="rotation"`.
- No-WAF : `UnsupportedOperationError(reason="no_waf")`, `detection_status="unsupported"`.
- Generic : `UnsupportedOperationError(reason="unknown_adapter")`, `detection_status="unknown"` (pas `"not_detected"`).

**Contraintes de sécurité :**
- Aucune donnée non masquée ne persiste dans SQLite, l'AuditLog, l'API ni les rapports.
- Le masquage est opéré par `normalize()` avant tout retour : le backend ne persiste aucun dict natif brut.
- `native_data` est absent de toutes les réponses API (`raw_data` absent de tous les endpoints).
- `masked_at` atteste du moment du masquage, pas de son exhaustivité : valider l'absence de secrets sur l'ensemble du parcours (volume, SQLite, AuditLog, API, rapports, logs backend).
- Les logs natifs du volume collecteur contiennent des données non masquées : l'accès est protégé par contrôle d'accès Docker (backend lecture seule uniquement).

**Postconditions :**
- Les tables `raw_waf_events` et `normalized_events` contiennent les événements avec `native_data` masqué.
- Le curseur dans `collector_cursors` est avancé atomiquement.

**Tests associés :** T-06-B, T-06-C
**Qualification :** NON_EXÉCUTÉ — LOT-06 en attente C-05

---

## UC-OBS-003 — Corréler une observation avec un run et un scénario

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Analyste |
| Objectif | Relier un événement WAF normalisé à un run et à un scénario précis via `correlationId` et `observationId` |
| Exigences | FUN-006, D-42 |
| Lots | LOT-06 |
| Interfaces | API |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | PRÉVU |
| Testable dès | LOT-06 |
| Bloquant pour | UC-MET-001, UC-D5-005 |

**Critères d'acceptation :**
1. `X-Correlation-ID` présent dans les logs WAF et correspondant à une requête runner : `provenance="OBSERVED"`, `correlation_quality="direct"`.
2. ID absent, indices discriminants concordants (timestamp ± ε, path, method, code HTTP) : `provenance="OBSERVED"`, `correlation_quality="indirect"`.
3. Attribution impossible (plusieurs événements plausibles sans discriminant suffisant) : `correlation_quality="none"`.
4. Conclusion dérivée sans événement WAF (inférence depuis code HTTP) : `provenance="INFERRED"`, `correlation_quality="indirect"` ou `"none"`.
5. `GET /api/runs/{id}/verdicts` retourne `provenance` et `correlation_quality` par scénario.
6. Plusieurs règles déclenchées sur une même requête avec corrélation fiable : agrégées en groupe cohérent, pas traitées comme ambiguïté.

**Tests associés :** T-06-C, T-06-D, G19
**Qualification :** NON_EXÉCUTÉ — LOT-06 en attente C-05

---

## UC-OBS-004 — Identifier la provenance d'une observation

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Analyste |
| Objectif | Qualifier la source d'une observation parmi `OBSERVED`, `INFERRED`, `SIMULATED`, `UNKNOWN` |
| Exigences | FUN-006, D-42 |
| Lots | LOT-06 |
| Interfaces | API |
| Version cible | V1 |
| Criticité | Normale |
| Maturité | PRÉVU |
| Testable dès | LOT-06 |
| Bloquant pour | UC-MET-001 |

**Critères d'acceptation :**
1. Événement collecté depuis les logs WAF ou le volume collecteur : `provenance="OBSERVED"`, indépendamment de la qualité de corrélation.
2. Cible en mode simulate : `provenance` inchangée, `impact_simulated=True`.
3. Observations runner persistées via `POST /api/observations` : `observer_type` vaut `runner_experimental` ou `runner_baseline` selon le type de run.
4. Observations target-ASGI : proviennent du volume collecteur (target et collecteur dans `waf-lab-observation`), pas de l'endpoint `POST /api/observations`.
5. `impact_simulated=True` dans les données : métriques calculées séparément, identifiées dans les rapports.

**Tests associés :** T-06-C, T-06-D
**Qualification :** NON_EXÉCUTÉ — LOT-06 en attente C-05

---

## UC-OBS-005 — Consulter les observations d'un run

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Analyste |
| Objectif | Lister les événements normalisés d'un run avec pagination par curseur, conformément à D-42 |
| Exigences | FUN-006, D-42, D-40 |
| Lots | LOT-06 |
| Interfaces | API |
| Version cible | V1 |
| Criticité | Normale |
| Maturité | PRÉVU |
| Testable dès | LOT-06 |
| Bloquant pour | UC-D5-004 |

**Critères d'acceptation :**
1. `GET /api/runs/{id}/events` retourne les événements normalisés paginés.
2. Les filtres `source`, `detection_status`, `provenance` sont supportés.
3. `GET /api/runs/{id}/events/{event_id}` retourne un événement individuel (utilisé par le Studio D5 en LOT-07).
4. `GET /api/runs/{id}/completeness` retourne l'état de complétude : `complete` / `partial` / `incomplete` / `unknown`, avec `dropped_count` et `drop_reason`.
5. `raw_data` est absent de toutes les réponses API.
6. Pagination `limit`/`offset` respectée.

**Tests associés :** T-06-E
**Qualification :** NON_EXÉCUTÉ — LOT-06 en attente C-05

---

## UC-OBS-006 — Vérifier l'absence de données natives non masquées

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Développeur |
| Objectif | Garantir qu'aucune donnée native non masquée ne persiste dans SQLite, l'AuditLog, l'API ni les rapports |
| Exigences | FUN-006, D-42, SEC-002 |
| Lots | LOT-06 |
| Interfaces | Bash, API |
| Version cible | V1 |
| Criticité | Critique |
| Maturité | PRÉVU |
| Testable dès | LOT-06 |
| Bloquant pour | C-06 |

**Préconditions :**
- Un run a été exécuté et des événements ont été normalisés et persistés.

**Parcours nominal :**
1. Lecture de `raw_waf_events.raw_data` : les données natives sensibles sont remplacées par `[REDACTED]`.
2. Lecture de `normalized_events` : seuls les champs normalisés sont présents.
3. Lecture de l'AuditLog : aucune ligne ne contient `native_data`.
4. Appel API (tous les endpoints `/api/runs/{id}/events`, `/api/runs/{id}/verdicts`, `/api/runs/{id}/metrics`) : `raw_data` absent de toutes les réponses.
5. Rapport HTML généré : aucune URL externe, contenu non fiable échappé via `html.escape()`.
6. Rapport JSON généré : seuls les champs normalisés et masqués sont présents.

**Cas d'erreur :**
- `normalize()` lève une exception avant persistance : l'événement est rejeté, aucune donnée brute n'est écrite.
- Écriture SQLite échoue après masquage mais avant persistance : rollback, aucune donnée partielle non masquée ne subsiste.

**Contraintes de sécurité :**
- Le masquage est effectif avant toute persistance contrôlée : `normalize()` est toujours appelé avant écriture dans `raw_waf_events.raw_data`.
- Les logs natifs du WAF et le volume collecteur contiennent des données non masquées : accès restreint au backend en lecture seule par montage Docker.
- Bearer token D-37 : son périmètre reste les opérations runner, jamais inclus dans les observations ni les logs.
- Les rapports HTML n'intègrent aucune ressource externe (`http://`, `https://`, `//` absents du source).

**Postconditions :**
- Toutes les couches de stockage et d'exposition ne contiennent que des données masquées ou normalisées.

**Tests associés :** T-06-B, T-06-C, T-06-E, T-06-G
**Qualification :** NON_EXÉCUTÉ — LOT-06 en attente C-05
