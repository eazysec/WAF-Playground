# LOT-06 — Observabilité

**Statut :** PLAN ACCORDÉ — 13/12/2026. C-06 non accordé. Qualification VM en attente C-05 clos.
Dépendances : C-05 accordé et clôturé pour le déploiement et la qualification VM. Le développement local de T-06-D et T-06-G sur données synthétiques est autorisé par accord utilisateur.

**Fonctionnalités introduites (développement local T-06-D/T-06-G, non qualifiées VM) :**
- Moteur de métriques `src/core/services/metrics_engine.py` : `evaluate_run`, `verdict`, matrices TP/TN/FP/FN, corrélation directe/indirecte, métriques de latence
- Générateur de rapports `src/core/services/report_generator.py` : HTML autonome (hors ligne, sans dépendance externe) + JSON structuré, moteur partagé sans duplication
- API `/api/runs/{id}/metrics` (`src/backend/api/routers/observability.py`) : métriques par run, `na_reason` si null, pagination
- Tests TDD synthétiques couvrant verdicts, latence, corrélation, cohérence, couverture et rapports

---

## Contexte

LOT-06 complète le moteur d'expérimentation (D-34) en rendant les observations exploitables : corrélation bout-en-bout, verdicts fiables et métriques honnêtes. Les 5 champs posés en LOT-05 (`scenario_classification`, `waf_decision_observed`, `target_behavior_observed`, `observation_provenance`, `baseline_comparison`) sont les entrées. Les sorties sont des métriques de détection et de prévention calculées par matrices distinctes, des métriques de performance comparables, et des rapports exploitables pédagogiquement et pour les benchmarks.

---

## Prérequis

- **C-05 accordé et clôturé** pour le déploiement et la qualification VM. Le développement local sur données synthétiques est ouvert à T-06-D et T-06-G.
- Après l’accord C-05, réaliser les mesures D-33 en T-06-F sur VM réelle, d’abord en profil Minimal puis en profil Recommandé. Ces preuves sont requises pour la clôture C-06.
- Runner T-05-E livré et qualifié (chemins A/B/C, heartbeat, Bearer token D-37).
- **Compatibilité target-ASGI / topologie LOT-04 vérifiée** : bloquant absolu. L'instrumentation LOT-03 (`target_asgi` middleware) doit acheminer ses observations via le collecteur (`waf-lab-observation`, mTLS), pas via un appel direct au backend (`waf-lab-management`). La target n'est pas joignable depuis `waf-lab-management`. Ne pas contourner les protections réseau. Si l'implémentation LOT-03 appelle directement `POST /api/observations` backend, un arbitrage structurel est requis avant tout démarrage.

> `events(cursor)` et `normalize(event)` ne sont **pas** des prérequis LOT-05 : leur implémentation dans les adaptateurs appartient au périmètre de ce lot (T-06-B). Ne pas bloquer LOT-06 sur une fonctionnalité qui en constitue précisément le contenu.

---

## Arbitrages validés

**D-40 (13/12/2026)** : SQLite unique, tables existantes réutilisées avec migrations Alembic. Pas de nouvelle table métier sans justification. Révision possible selon les mesures réelles de contention. L'hypothèse d'une faible contention avec 15 scénarios n'est pas démontrée : le volume réel dépend aussi des répétitions, des règles déclenchées, des observations HTTP, de la fréquence de collecte et des activités concurrentes.

**D-41 (13/12/2026)** : Rapports HTML et JSON livrés en LOT-06. HTML : autonome, statique, consultable offline, sans dépendance externe, sécurisé vis-à-vis des contenus non fiables, lisible indépendamment du dashboard, exploitable pédagogiquement. JSON : structuré, versionné, réutilisable. Les 2 formats partagent le même moteur de calcul, sans duplication de logique. Pas d'anticipation de l'interface interactive LOT-07.

**D-42 (13/12/2026)** : Table `collector_cursors` dédiée (table technique, pas métier). Granularité par `(run_id, adapter_instance_id, source_name)` — pas par `test_execution_id` (trop fin : plusieurs scénarios partagent la même source de logs WAF dans un run). Curseur et événements correspondants persistés atomiquement. Compteur de pertes persisté dans la table (survit aux redémarrages). Curseur jamais avancé au-delà d'événements non confirmés par le backend. `finalized = True` uniquement après finalisation effective et réconciliation terminée. Suppression uniquement quand `finalized = True`.

---

## Architecture de collecte

Le collecteur est un service Docker dédié, livré en LOT-04 (T-04-F). Il réside dans `waf-lab-observation` et reçoit les événements du WAF et de la target via mTLS. Il écrit dans un **volume dédié** monté en lecture seule côté backend. Le backend ne rejoint pas `waf-lab-observation`.

LOT-06 capitalise sur ce mécanisme sans le dupliquer. `events(cursor)` est appelé par le backend, qui lit le volume collecteur.

```
WAF + Target (waf-lab-observation)
  → push events + observations via mTLS → Collecteur (waf-lab-observation)
                                        → volume dédié (Option B, LOT-04)

Backend (waf-lab-management)
  → lit volume collecteur (read-only mount)
  → adapter.events(cursor) : dicts natifs, non masqués (accès local volume Docker)
  → adapter.normalize() : masquage avant toute persistance
  → persiste raw_waf_events (native_data masqué) + normalized_events

Runner → POST /api/jobs/{id}/results (LOT-05, résultats HTTP et heartbeats)
       → POST /api/observations (observations runner uniquement, réseau management)
       → aucune responsabilité de collecte d'événements WAF
```

**Séparation des responsabilités :**

| Responsabilité | Acteur |
|----------------|--------|
| Collecte des événements natifs WAF et target | Collecteur (service Docker LOT-04, mTLS) |
| Lecture du volume collecteur + normalisation | Backend via SDK `adapter.events(cursor)` + `adapter.normalize()` |
| Masquage des données natives | Backend via `adapter.normalize()` avant persistance |
| Persistance, corrélation, métriques | Backend |
| Exécution des scénarios, résultats HTTP | Runner (inchangé, LOT-05) |
| Observations runner (POST /api/observations) | Runner (réseau management uniquement) |
| Observations target-ASGI | Target → Collecteur (mTLS) → volume → Backend |
| Contrats d'interface, schémas API | Claude Code |
| Implémentation `events(cursor)` et `normalize()` dans les adaptateurs | Codex |

Le backend lit des données natives non masquées depuis le volume collecteur (accès local, volume Docker). Le masquage est effectif avant toute persistance contrôlée : `normalize()` masque `native_data` avant écriture dans `raw_waf_events.raw_data`. Aucune donnée non masquée ne persiste dans SQLite, l'AuditLog, l'API ni les rapports.

Frontières de masquage sur l'ensemble du parcours :

| Composant | Données présentes | Masquage |
|-----------|-----------------|----------|
| Volume collecteur | Données natives non masquées | Protégé par contrôle d'accès Docker (backend lecture seule) |
| `raw_waf_events.raw_data` | Données natives masquées | `normalize()` avant écriture |
| `normalized_events` | Champs normalisés | `normalize()` avant écriture |
| AuditLog | Résumé d'opération | Jamais de `native_data` |
| API | Champs normalisés uniquement | `raw_data` absent de toutes les réponses |
| Rapports HTML/JSON | Champs normalisés uniquement | Contenu non fiable échappé |

> **Incompatibilité structurelle à vérifier avant LOT-06** : les observations de la target (LOT-03, `target_asgi`) passent dans ce plan par le collecteur (target et collecteur sont tous deux dans `waf-lab-observation`). Si l'implémentation LOT-03 de la middleware ASGI appelle directement `POST /api/observations` backend, ce flux est incompatible avec la topologie réseau (target non joignable depuis `waf-lab-management`). Vérifier avant démarrage LOT-06 et corriger si nécessaire, en réacheminant ces observations via le collecteur.

Bearer token D-37 : son périmètre reste les opérations runner→backend existantes (jobs, heartbeats, résultats). Aucun nouveau token pour la lecture du volume (accès local par montage Docker). Jamais de token dans les observations ni dans les logs.

Idempotence des métriques : `metrics_engine` est déclenché explicitement (pas en arrière-plan automatique), ou protégé par un verrou applicatif si un déclenchement périodique est retenu — pour éviter les doublons en cas de plusieurs workers FastAPI.

---

## T-06-A — Migrations Alembic et enrichissement du schéma

Réutilisation des tables existantes. Aucune nouvelle table métier.

### `normalized_events` — colonnes à ajouter

| Colonne | Type | Valeurs admises |
|---------|------|----------------|
| `schema_version` | Text | versionnement du schéma normalisé |
| `run_id` | Text | run déjà vérifié par le lien à l’exécution. Nullable pour les observations historiques sans lien explicite |
| `adapter_id` | Text | id de l'instance adaptateur |
| `engine_version` | Text | version du moteur WAF |
| `detection_status` | Text | `detected` / `not_detected` / `unknown` / `unsupported` / `not_applicable` / `absent` / `invalid` |
| `action` | Text | `blocked` / `allowed` / `detected_only` / `unknown` |
| `provenance` | Text | `OBSERVED` / `INFERRED` / `SIMULATED` / `UNKNOWN` |
| `correlation_quality` | Text | `direct` / `indirect` / `none` / `unknown` |
| `waf_mode` | Text | `detection` / `prevention` / `unknown` |
| `impact_simulated` | Integer (Boolean) | 0 / 1 — impact applicatif simulé (cible en mode simulate) |
| `masked_at` | Text | ISO 8601 UTC — timestamp du masquage par le SDK |

**Distinctions obligatoires :**
- `detection_status = "unsupported"` : l'adaptateur ne supporte pas la détection (No-WAF).
- `detection_status = "unknown"` : l'adaptateur supporte la détection mais le résultat est indéterminable.
- `detection_status = "absent"` : champ attendu mais absent des logs natifs.
- `detection_status = "invalid"` : champ présent mais invalide.
- `detection_status = "not_applicable"` : hors périmètre du scénario.
- `action = "detected_only"` : détecté mais non bloqué (mode detection seule).
- Absence de logs WAF ≠ `detection_status = "not_detected"` : conserver `unknown`.

### `metric_results` — modifications

- `metric_value` → nullable.
- Ajouter `na_reason Text` nullable.
- Contrainte CHECK : `(metric_value IS NOT NULL) OR (na_reason IS NOT NULL)`.
- Ajouter `numerator Integer` nullable.
- Ajouter `denominator Integer` nullable.
- Ajouter `metric_category Text` : `ratio` / `distribution` / `count` / `duration`.

Les ratios exposent `numerator` et `denominator`. Les distributions (`latency_p95_ms`, etc.) laissent `numerator` et `denominator` NULL.

### `collector_cursors` — nouvelle table technique (D-42)

| Colonne | Type | Description |
|---------|------|-------------|
| `id` | Text(36) PK | UUID |
| `run_id` | Text(36) FK | Run concerné |
| `adapter_instance_id` | Text | Identifiant de l'instance adaptateur |
| `source_name` | Text | Nom du flux (`modsec_audit`, `coraza_json`, etc.) |
| `cursor_value` | Text | Position opaque dans le flux |
| `dropped_count` | Integer NOT NULL DEFAULT 0 | Événements perdus depuis dernière réconciliation |
| `drop_reason` | Text nullable | `queue_full` / `rotation` / `read_error` / `size_exceeded` |
| `updated_at` | Text | ISO 8601 UTC |
| `finalized` | Integer (Boolean) DEFAULT 0 | 1 uniquement après finalisation effective |
| `source_done` | Integer (Boolean) DEFAULT 0 | 1 seulement si le sceau dédié confirme la fin des deux producteurs et correspond au dernier curseur lu |

UNIQUE sur `(run_id, adapter_instance_id, source_name)`.

### `observations` — persistance effective

Table existante. L'endpoint `POST /api/observations` retourne 201 sans persister (LOT-03). LOT-06 implémente la persistance dans le handler existant. `observer_type` : valeurs admises définies — `runner_experimental` / `runner_baseline` / `target_asgi` / `unknown`.

### Contraintes de migration

- Migration sur base vierge → schéma conforme.
- Migration sur base LOT-05 existante → données antérieures intactes (colonnes ajoutées nullable).

**Tests TDD T-06-A :**
- Migration sur base vierge → schéma conforme PASS.
- Migration sur base LOT-05 → données antérieures intactes PASS.
- `metric_value=NULL, na_reason=NULL` → rejet par CHECK PASS.
- `metric_value=NULL, na_reason="denom_zero"` → insertion PASS.
- Curseur et événements dans la même transaction : rollback partiel → curseur et événements cohérents PASS.
- `(run_id, adapter_instance_id, source_name)` dupliqué → rejet UNIQUE PASS.

---

## T-06-B — `events(cursor)` et `normalize(event)` dans les adaptateurs

**Périmètre :** implémentation dans `ModSecurityAdapter` et `CorazaAdapter`. Responsabilité Codex ; contrat défini ici.

**Contexte :** `events(cursor)` est appelé par le backend pour lire les fichiers écrits par le collecteur dans le volume dédié (accès local, pas d'appel réseau). Le curseur est une position dans ces fichiers (offset, nom de fichier + position, ou format opaque propre à l'adaptateur).

**Contrat `events(cursor: Optional[str]) → Iterator[dict]` :**
- Retourne un itérateur de dicts natifs (données brutes lues dans le volume collecteur, non masquées à ce stade).
- `cursor=None` : depuis le début des fichiers disponibles pour ce run.
- `cursor=<valeur>` : depuis cette position dans le flux.
- Curseur opaque : sa structure est définie par l'adaptateur (ex. `{"file": "modsec_audit.log", "offset": 4096}`).
- Borné en taille par événement : événement dépassant `MAX_EVENT_SIZE` configurable → rejeté, curseur avancé, `drop_reason="size_exceeded"`.
- Rotation détectée (nouveau fichier, offset invalide) → lève `RotationDetectedError`.
- No-WAF et Generic → `UnsupportedOperationError` avec un champ `reason` propre à l'adaptateur. Contrat unique : même exception pour les 2 cas. Le backend distingue No-WAF et Generic via la capacité déclarée de l'adaptateur, pas via le type d'exception.

**Contrat `normalize(event: dict) → Event` :**
- Masquage de `native_data` avant retour : IP internes, tokens, cookies, secrets → `[REDACTED]`. Le masquage est l'affaire de l'adaptateur (il connaît la structure de ses logs natifs).
- `masked_at` renseigné dans le retour.
- Scores natifs préservés dans `native_data` masqué, non traduits en échelle universelle. `TX:anomaly_score` ModSecurity ≠ scoring Coraza — non fusionnés.
- Champs absents → `"absent"`. Invalides → `"invalid"`. Inconnus → `"unknown"`. Non applicables → `"not_applicable"`. Distinctions obligatoires.
- `impact_simulated = False` par défaut (l'adaptateur WAF n'a pas connaissance du mode cible).
- Événement avec champ indispensable absent ou invalide (`event_id`, `event_type`) → `InvalidEventError`.

> **Point de vigilance — masquage à la source :** `normalize()` masque les données avant persistance SQLite, mais les logs natifs du WAF et le volume collecteur contiennent des données non masquées. T-06-B doit qualifier si une minimisation en amont (côté collecteur LOT-04 ou côté instrumentation WAF) est faisable sans perdre les informations nécessaires à la corrélation. Vérifier en particulier les IPs, tokens de session, User-Agent complets et paramètres de requête. `masked_at` atteste du moment du masquage, pas de son exhaustivité : valider l'absence de secrets sur l'ensemble du parcours (volume, SQLite, AuditLog, API, rapports, logs applicatifs backend).

**No-WAF et Generic :**

| Adaptateur | `events()` | `detection_status` | Interprétation |
|-----------|-----------|-------------------|----------------|
| No-WAF | `UnsupportedOperationError(reason="no_waf")` | `unsupported` | Collecte non supportée : pas de WAF |
| Generic | `UnsupportedOperationError(reason="unknown_adapter")` | `unknown` | Capacité indéterminée : résultat inconnu, pas `not_detected` |

`UnsupportedOperationError` ne s'interprète jamais comme une absence de détection.

**Avancement du curseur :** pour chaque événement retourné par l'itérateur (y compris les événements rejetés pour taille ou format invalide), la position est avancée de sorte que la prochaine invocation ne rejoue pas le même événement. L'enregistrement des pertes (`dropped_count`, `drop_reason`) et l'avancement du curseur sont persistés atomiquement dans la même transaction SQLite.

`dropped_count` est un décompte fiable au minimum (lower bound). Lors d'une rotation, le nombre exact d'événements perdus entre l'ancien curseur et le début du nouveau fichier peut être supérieur à ce qui est dénombrable : `drop_reason` porte l'information de contexte. Ne pas inventer un nombre exact lorsque la quantité est inconnue.

`collector_volume_overflow` dans `drop_reason` est une inférence backend (discontinuité de curseur signalée par le collecteur ou détectée par le backend) : ne pas l'écrire si la cause réelle est indéterminée. Valeurs admises pour `drop_reason` : `queue_full` / `rotation` / `read_error` / `size_exceeded` / `collector_overflow` / `unknown`.

**Tests TDD T-06-B :**
- Événement natif valide → `Event` normalisé + `masked_at` présent PASS.
- `native_data` contenant IP interne → `[REDACTED]` dans `Event.native_data` PASS.
- `TX:anomaly_score` ModSecurity présent → non copié dans score Coraza PASS.
- Champ absent → `"absent"` (pas `"unknown"`) PASS.
- Événement invalide sur `event_id` → `InvalidEventError` PASS.
- No-WAF `events(None)` → `UnsupportedOperationError` PASS.
- Generic `events(None)` → `UnsupportedOperationError(reason="unknown_adapter")` PASS.
- Événement surdimensionné → rejeté + curseur avancé + `drop_reason="size_exceeded"` PASS.
- `RotationDetectedError` levé lors d'une rotation → test côté collecteur T-06-C PASS.

---

## T-06-C — Traitement des événements collectés (backend)

**Composant :** boucle de traitement dans le backend, lisant le volume collecteur via `adapter.events(cursor)` + `adapter.normalize()`. Le runner n'est pas impliqué dans la collecte des événements WAF : sa responsabilité reste l'exécution des scénarios et le reporting HTTP (LOT-05).

**Boucle de traitement backend :**

1. Pendant un run RUNNING : lecture périodique des nouveaux événements depuis le volume collecteur (`T_process` configurable).
2. Appel `adapter.events(cursor)` → itérateur de dicts natifs depuis la dernière position connue.
3. Pour chaque événement : `adapter.normalize()` → masquage + normalisation.
4. Persistance groupée dans `raw_waf_events` + `normalized_events` (N événements max ou timeout T → 1 transaction SQLite).
5. Curseur mis à jour dans `collector_cursors` atomiquement avec les événements (même transaction).
6. Curseur jamais avancé au-delà d'événements non persistés.

**Backpressure :** si SQLite est lent → la lecture du volume ralentit naturellement (pas de file réseau). Si le volume est plein côté collecteur (géré par le collecteur LOT-04 : quota, rotation) → les événements perdus avant écriture dans le volume ne sont pas récupérables par le backend. `drop_reason="collector_volume_overflow"` si détecté.

**Gestion des anomalies :**
- `RotationDetectedError` → avertissement loggué, reprise depuis le début du nouveau fichier, `drop_reason="rotation"` si des événements entre l'ancien curseur et la rotation sont perdus.
- `UnsupportedOperationError` → `data_completeness="unknown"` (capacité non disponible, pas une perte du côté backend).
- Redémarrage backend → reprise depuis le curseur persisté dans `collector_cursors`.

**Finalisation et réconciliation :**

Déclenchée par le backend à la clôture du run (run → COMPLETED ou FAILED) :

1. Dernière itération `events(cursor)` pour couvrir les événements tardifs (bounded : timeout `T_reconcile` configurable, borné en ressources).
2. Vérification finale : curseur cohérent avec la position attendue dans le volume (si l'adaptateur peut le confirmer).
3. `finalized = True` dans `collector_cursors` uniquement après cette étape.

**Réconciliation après redémarrage :**

Au démarrage du backend :

1. **Runs en état RUNNING avec lease expirée** : vérifier via le mécanisme de lease LOT-05 si le run a un heartbeat actif. Si la lease est expirée (aucun heartbeat reçu depuis `T_lease`) et qu'aucun worker actif ne revendique ce run → le run est orphelin → transition RUNNING → INTERRUPTED via signal mémoire (mécanisme existant LOT-05, pas d'écriture disque requise). Ne pas interrompre un run dont la lease est valide.
2. **Runs en état terminal (COMPLETED/FAILED/INTERRUPTED) avec `finalized=False`** : tentative de réconciliation bornée (timeout `T_startup_reconcile`). Si réconciliation impossible → `data_completeness` rétrogradé depuis `complete` vers `incomplete` si applicable (un ancien statut `complete` ne doit pas subsister après une réconciliation échouée), avertissement loggué.
3. **Runs CANCELLED avec `finalized=False`** : effectuer une réconciliation bornée pour conserver les événements déjà produits avant l'annulation (`data_completeness=partial` si des événements sont présents, `unknown` sinon). L'état terminal du run (CANCELLED) est distinct de la finalisation de sa collecte. Ne pas relancer les activités expérimentales annulées. Marquer `finalized=True` uniquement après cette réconciliation bornée (réussie ou expirée).

Pas de reprise automatique d'un run INTERRUPTED. Vérifier l'arrêt effectif des activités de collecte (curseur gelé), pas uniquement la modification de l'état en mémoire.

**États de complétude (`data_completeness` sur `EvaluationResult`) :**

| État | Condition |
|------|-----------|
| `complete` | Finalisation OK + `dropped_count=0` + curseur cohérent + aucune rotation non couverte + l'adaptateur peut garantir la complétude |
| `partial` | Données collectées mais pertes identifiées (`dropped_count > 0`, rotation non couverte, ou garanties partielles de l'adaptateur) |
| `incomplete` | Finalisation impossible (disque plein, erreur critique, ou réconciliation échouée depuis un état `complete`) |
| `unknown` | Adaptateur ne supporte pas `events()`, ou ses garanties de complétude sont indéterminées, ou la source ne peut fournir aucune garantie de complétude |

La complétude ne peut être `complete` que si l'adaptateur peut réellement garantir que tous les événements ont été écrits dans le volume collecteur. En l'absence de cette garantie (ex. crash WAF mid-run, log buffer non flushé) → `partial` ou `unknown` selon les informations disponibles.

Le fichier `.sealed-cursor` de la source dédiée peut porter `run_id`, le `cursor` opaque (`""` pour un flux vide) et les confirmations `producers.waf.source_done` et `producers.target.source_done`. Les deux producteurs doivent confirmer leur fin avant que le collecteur publie ce fichier sur le volume réservé. Le backend enregistre ces confirmations ensemble avec la finalisation. Le sceau historique contient uniquement une position. L’état `source_done` atteste la fin déclarée du flux. Établir la couverture `complete` exige aussi une preuve d’absence de perte à la source.

Une observation WAF peut porter `waf_mode` (`detection` ou `prevention`) et son `correlation_id`. Le collecteur journalise le mode et les identifiants validés après admission par le certificat du WAF. Le backend conserve ce mode déclaré avec l’événement normalisé et l’utilise dans le verdict lorsque la corrélation est directe. Des déclarations contradictoires donnent `unknown`. Le mode seul ne permet pas de déduire une décision de blocage. Le relevé du mode actif reste à vérifier avec le producteur déployé.

Un run COMPLETED avec `data_completeness != "complete"` : métriques calculées sur les données disponibles, avec mention explicite dans la réponse API et les rapports.

**Observations runner (`POST /api/observations`) :**
- Handler existant modifié pour persister dans `observations`.
- `observer_type` : `runner_experimental` ou `runner_baseline` selon le type de run.
- Ce endpoint est appelé uniquement depuis le runner (réseau `waf-lab-management`).
- Les observations target-ASGI proviennent du volume collecteur (voir architecture de collecte), pas de ce endpoint.
- `impact_simulated` : déduit du mode cible au moment de l'observation (renseigné par l'appelant).

**Tests TDD T-06-C :**
- Lecture volume + écriture groupée → N événements + curseur en 1 transaction PASS.
- Reprise depuis curseur après redémarrage backend → aucun doublon PASS.
- `dropped_count > 0` → `data_completeness=partial` PASS.
- `UnsupportedOperationError` → `data_completeness=unknown` (pas `incomplete`) PASS.
- `RotationDetectedError` → reprise depuis début nouveau fichier + `drop_reason=rotation` PASS.
- Flush final échoué → `data_completeness=incomplete` PASS.
- `finalized=True` uniquement après réconciliation terminée PASS.
- Scan startup : curseur `finalized=False` sur run terminal → tentative reconciliation bornée PASS.
- Scan startup : reconciliation impossible → avertissement loggué, pas d'erreur fatale PASS.
- Run orphelin (RUNNING, lease expirée) au démarrage → INTERRUPTED, arrêt effectif de la collecte (curseur gelé), pas uniquement état mémoire PASS.
- Run RUNNING avec lease valide au démarrage → aucune interruption PASS.
- Réconciliation échouée depuis `data_completeness=complete` → rétrogradation vers `incomplete` PASS.
- Run CANCELLED avec `finalized=False` → réconciliation bornée + `data_completeness=partial` si événements présents + `finalized=True` PASS.
- Run CANCELLED : activités expérimentales non relancées pendant la réconciliation PASS.

---

## T-06-D — Verdicts et métriques

**Module** `metrics_engine` : indépendant du collecteur et de l'API.

### Corrélation et provenance

La provenance reflète l'origine de l'événement. Un événement collecté depuis les logs WAF ou le volume collecteur est `OBSERVED` indépendamment de la qualité de sa corrélation avec une requête HTTP spécifique. `INFERRED` s'applique aux conclusions dérivées sans événement WAF direct (ex. inférence depuis un code HTTP).

| Situation | `provenance` | `correlation_quality` |
|-----------|-------------|----------------------|
| Événement collecté depuis logs WAF ou volume collecteur | `OBSERVED` | (varie selon corrélation) |
| `X-Correlation-ID` présent dans les logs WAF et correspondant | `OBSERVED` | `direct` |
| ID absent, indices discriminants concordants (timestamp ± ε, path, method, response code) | `OBSERVED` | `indirect` |
| Plusieurs événements WAF plausibles pour une même requête, attribution impossible | `OBSERVED` | `none` |
| Aucun indice discriminant suffisant | `OBSERVED` | `none` |
| Conclusion dérivée sans événement WAF (ex. inférence depuis code HTTP) | `INFERRED` | `indirect` / `none` |
| Cible en mode simulate | provenance inchangée | `impact_simulated=True` |

**Plusieurs événements WAF sur une même requête :** si plusieurs règles sont déclenchées par la même requête et que la corrélation est fiable (direct ou indirect), ils forment un groupe cohérent à agréger, pas une ambiguïté. L'ambiguïté concerne l'impossibilité d'attribuer un événement à une requête déterminée (ex. timestamps identiques, chemins similaires, sans X-Correlation-ID), non le fait d'avoir plusieurs règles déclenchées.

Corrélations indirectes : tenir compte des ambiguïtés d'attribution, des collisions et des écarts d'horloge. Si plusieurs événements WAF restent non attribuables de façon fiable à une même requête → `correlation_quality=none`.

Une corrélation directe ne garantit pas la validité sémantique de l'événement WAF.

### Éligibilité aux matrices (évaluée indépendamment par matrice)

Les matrices de détection et de prévention sont évaluées indépendamment selon les preuves disponibles pour chaque dimension.

**Matrice détection** : `scenario_classification ∈ {malicious, benign}` ET `detection_status ∈ {detected, not_detected}` ET `provenance ∈ {OBSERVED, INFERRED}`. La décision de blocage n'est pas un critère d'éligibilité : un événement peut être éligible à la matrice de détection sans que l'action soit connue.

**Matrice prévention** : `scenario_classification ∈ {malicious, benign}` ET `action ∈ {blocked, allowed, detected_only}` ET `waf_mode = "prevention"`. La detection_status n'est pas un critère d'éligibilité : un blocage observé (action=blocked) vaut TP_prev même si detection_status est unknown ou absent. Si `waf_mode = "unknown"` → `prevention_eligibility = "unknown"` (mode non déterminable, ne pas assimiler à une désactivation de la prévention). Si `waf_mode ≠ "prevention"` et déterminable (ex. "detection") → `prevention_eligibility = "not_applicable"`.

Un blocage (action=blocked) ne constitue pas une preuve de détection au sens de la matrice de détection : un WAF peut bloquer sans log de détection au niveau applicatif (rate limiting, blocage IP, circuit breaker).

Distinctions obligatoires : tous les événements WAF ne sont pas des détections. Distinguer les événements techniques (logs de connexion, diagnostics), les correspondances de règles, les décisions finales et les observations de prévention.

### Verdicts

| `scenario_classification` | `detection_status` | `waf_mode` | `action` | Verdict détection | Verdict prévention |
|--------------------------|-------------------|-----------|---------|------------------|--------------------|
| malicious | detected | prevention | blocked | TP_det | TP_prev |
| malicious | detected | prevention | allowed / detected_only | TP_det | FN_prev |
| malicious | detected | detection | allowed / detected_only | TP_det | not_applicable |
| malicious | detected | unknown | * | TP_det | unknown |
| malicious | not_detected | prevention | blocked | non-éligible mat. det. | TP_prev |
| malicious | not_detected | prevention | allowed | FN_det | FN_prev |
| malicious | not_detected | detection | allowed | FN_det | not_applicable |
| malicious | unknown / absent | prevention | blocked | non-éligible mat. det. | TP_prev |
| malicious | unknown / absent | prevention | allowed | non-éligible mat. det. | FN_prev |
| benign | not_detected | prevention | allowed | TN_det | TN_prev |
| benign | not_detected | detection | allowed | TN_det | not_applicable |
| benign | detected | prevention | blocked | FP_det | FP_prev |
| benign | detected | detection | blocked | FP_det | not_applicable |
| benign | detected | prevention | allowed | FP_det | TN_prev |
| benign | detected | unknown | allowed | FP_det | unknown |
| ambiguous | * | * | — | compté séparément | compté séparément |

**Règle clé :** mode `detection-only` → une attaque détectée mais autorisée produit TP_det et `prevention_eligibility = "not_applicable"`. Elle ne produit pas FN_prev.

Inconnus, erreurs, non applicables, ambigus : comptés séparément, jamais dans les dénominateurs des matrices.

**Suivi D-32 — capacités et métriques.** Rendre explicites les cas `unsupported` dans les effectifs et les motifs d’exclusion. Le contrôle d’admission CLI reste à établir par rapport aux capacités requises du catalogue. Ce suivi des métriques laisse applicable le critère T-05-D de C-05 sur le refus d’`adapter-ready` en cas d’incompatibilité.

### Métriques de détection

recall_det = TP/(TP+FN), FPR_det = FP/(FP+TN), FNR_det, précision_det = TP/(TP+FP), F1_det = 2TP/(2TP+FP+FN), accuracy_det = (TP+TN)/(TP+TN+FP+FN). Dénominateur zéro → `metric_value=NULL`, `na_reason` renseigné, `numerator` et `denominator` exposés.

### Métriques de prévention

Calculées sur les cas éligibles uniquement (voir ci-dessus).

### Métriques de performance

- Latences mesurées et publiées **séparément selon `action`** : bloquées / passantes / erreur. Ne pas mélanger dans un P99 commun.
- P50/P95/P99 en ms, `metric_category="distribution"`. `sample_size` exposé. `percentile_method` exposé (calcul direct vs interpolation). `low_sample` : flag qualitatif activé quand l'échantillon est insuffisant selon la méthode employée. Seuil non figé à 30 (ce n'est qu'un premier indicateur, pas une garantie statistique).
- Ne pas supposer qu'une requête bloquée est nécessairement plus rapide. Mesurer et distinguer.
- Overhead relatif baseline (A↔C, B↔C) calculé uniquement sur les scénarios avec même résultat observé (éviter le biais bloqué ≠ passant).
- Comparabilité des expériences : `comparable` / `comparable_with_reservations` / `not_comparable`. Facteurs évalués : snapshot immuable, corpus, profil VM, runtime, TLS, charge système, instrumentation, cache, répétitions. Une comparaison `not_comparable` n'est pas présentée comme un résultat fiable.

**Tests TDD T-06-D :**
- Mode detection-only, attaque détectée non bloquée → TP_det + `prevention_eligibility=not_applicable` PASS.
- Mode prevention, attaque détectée non bloquée → TP_det + FN_prev PASS.
- detection_status=unknown + action=blocked + waf_mode=prevention → non-éligible mat. det. + TP_prev PASS.
- waf_mode=unknown → `prevention_eligibility=unknown` (pas `not_applicable`) PASS.
- Plusieurs règles WAF déclenchées sur même requête (corrélation directe) → agrégées, pas ambiguïté PASS.
- Plusieurs événements non attribuables à une requête → `correlation_quality=none`, traités séparément PASS.
- benign/detected/prevention/allowed → FP_det + TN_prev PASS.
- Dénominateur zéro → `metric_value=NULL` + `na_reason` PASS.
- 403 ≠ blocage WAF prouvé (`detection_status` indépendant du code HTTP) PASS.
- Latences bloquées vs passantes dans des métriques séparées PASS.
- Comparaison A↔B runs sur snapshots incohérents → `comparability=not_comparable` PASS.
- `ambiguous` hors matrices, compté séparément PASS.
- `unknown detection_status` → hors matrice détection PASS.
- Données `impact_simulated=True` → métriques séparées PASS.
- Plusieurs événements WAF sur même `correlation_id` → agrégation documentée et testée PASS.
- Événements WAF techniques (non-détection) non comptés comme TP ni FN PASS.

---

## T-06-E — API métriques et contrats D5

**Vérification des endpoints existants avant ajout :** `GET /api/campaigns`, `POST /api/observations` (best-effort → persistant en LOT-06), `GET /api/adapters`, `GET /api/health` existent.

**Nouveaux endpoints :**

| Méthode | Chemin | Description |
|---------|--------|-------------|
| GET | `/api/runs/{id}/events` | Événements normalisés paginés (filtres : `source`, `detection_status`, `provenance`) |
| GET | `/api/runs/{id}/events/{event_id}` | Événement individuel (pour le CIS D5) |
| GET | `/api/runs/{id}/observations` | Observations HTTP du run (runner + target) |
| GET | `/api/runs/{id}/verdicts` | Verdicts par scénario + provenance + correlation_quality + prevention_eligibility |
| GET | `/api/runs/{id}/metrics` | Métriques agrégées par matrice, avec effectifs, numérateurs, dénominateurs, na_reason, couverture |
| GET | `/api/runs/{id}/completeness` | État de complétude + dropped_count + drop_reason |
| GET | `/api/experiments/{id}/metrics` | Comparaison A↔C, B↔C, A↔B avec comparability |

**Format réponse métriques — invariants :**

Ratios : `value`, `numerator`, `denominator`, `na_reason`, `metric_category="ratio"`.
Distributions : `value`, `sample_size`, `percentile_method`, `low_sample`, `metric_category="distribution"`. `numerator` et `denominator` absents.
Section `unknowns` : effectif + raisons.
Section `coverage` : scénarios évalués/éligibles + `data_completeness`.
Section `comparability` pour les métriques d'expérience.

Les endpoints ne retournent jamais `raw_data`. Seuls les champs normalisés et masqués sont exposés.

**Contrats D5 (CIS — LOT-07) — préparés en LOT-06, sans implémentation UI :**
- `GET /api/runs/{id}/events?source=runner|waf|target&order=timestamp` : chronologie et parcours HTTP composant par composant.
- Champs exposés par événement (JSON camelCase, persistance snake_case) : `correlationId`, `observationId`, `source`, `componentId` (identité du composant observateur : id de l'instance WAF ou target), `eventType`, `direction` (`request` / `response` / `both` / `unknown`), `processingStage` (ex. `request_phase_1`, `response_phase_2`, `access_log`), `detectionStatus`, `action`, `rulesTriggered` (liste normalisée des règles déclenchées), `ruleIdNormalized` (règle principale), `nativeScore` (score natif masqué, si disponible), `provenance`, `correlationQuality`, `impactSimulated`, `wafMode`, `maskedAt`, `timestamp`, `observationLimits` (liste des étapes du parcours non observées pour cet événement).
- Ce qui n'est pas observé n'est pas inventé. Champ `observation_limits` dans la réponse si des étapes du parcours sont non observées.

**Tests TDD T-06-E :**
- `GET /api/runs/{id}/metrics` sans données → toutes métriques `null` + `na_reason` PASS.
- Distributions : `numerator`/`denominator` absents dans la réponse PASS.
- `comparability=not_comparable` → comparaison non retournée comme résultat fiable PASS.
- Pagination `limit`/`offset` respectés PASS.
- `raw_data` absent de toutes les réponses API PASS.

---

## T-06-F — Maîtrise des ressources et rétention

**Budgets.** Les déduire des mesures réelles du LOT-06, dont D-33, et des preuves de référence du LOT-05 applicables. Fixer les seuils à partir des données mesurées.

**Points de mesure obligatoires :**
- Volume moyen `RawWafEvent` + `NormalizedEvent` par campagne de 15 scénarios (profil Minimal).
- Latence SQLite (écriture groupée `normalized_events`) sous campagne active + collecte simultanée : P50/P95/P99.
- Croissance du fichier WAL pendant un run.
- CPU et RAM du backend (boucle `events(cursor)` + `normalize()` + écriture SQLite groupée), en charge et en pic (burst court vs campagne longue).
- CPU et RAM du collecteur (réception mTLS entrante + écriture volume), en charge et en pic.
- D-33 — CPU, RAM RSS et I/O du Watchdog N1 (hôte) et N2 (invité), relevés séparément sur VM réelle. Mesurer d’abord le profil Minimal (2 vCPU / 3,8 Go), puis le profil Recommandé (4 vCPU / 8 Go), avec un protocole comparable. Produire des preuves datées pour les deux profils afin d’alimenter les budgets de ressources et les recommandations d’ADR-001 §7.2 et du guide d’installation.
- Croissance cumulative sur N runs répétés (pas seulement la moyenne).
- Coût des agrégations métriques sur un run de 15 scénarios.
- Coût de la rétention (DELETE + VACUUM) mesuré hors campagne active.

**Politique de rétention — par type, configurable :**

| Type | TTL initial (provisoire, configurable) | Contrainte |
|------|---------------------------------------|-----------|
| `raw_waf_events.raw_data` | 7 jours | Jamais si expérience explicitement protégée |
| `normalized_events` | 30 jours | Jamais si liés à preuve qualifiée ou expérience protégée |
| `observations` | 30 jours | Idem |
| `metric_results`, `evaluation_results` | Illimité par défaut | Jamais |
| `collector_cursors` | Supprimés après `finalized=True` | — |
| Rapports (HTML/JSON) | Illimité par défaut | — |
| Preuves de qualification (`docs/preuves/`) | Illimitées | Protégées |
| Checkpoints factory/instructor | Illimités | Protégés |

Distinctions obligatoires : rapport généré (calcul ponctuel) ≠ rapport archivé (conservé explicitement) ≠ expérience protégée (marquée pour conservation). Un rapport ordinaire n'entraîne pas la conservation illimitée de tous les événements associés. Vérifier les dépendances avant suppression.

**Quotas et seuils de pression :**
- Quota disque configurable pour l'ensemble des données d'observabilité.
- Seuil d'avertissement : à N% du quota → signalé dans `GET /api/resets/status` (endpoint LOT-05 réutilisé).
- Seuil critique : à M% → refus de nouvelles campagnes avec message explicite. Valeurs de N et M fixées selon mesures.

**Maintenance SQLite :**
SQLite en mode WAL : les pages libérées restent dans le fichier WAL jusqu'au checkpoint. Évaluer les mécanismes de maintenance disponibles avant d'imposer un VACUUM systématique :
- `PRAGMA wal_checkpoint(PASSIVE)` : nettoyage WAL sans campagne active, coût I/O faible.
- `PRAGMA incremental_vacuum(N)` : libération progressive des pages, coût étalé.
- VACUUM complet : crée une copie temporaire du fichier (espace requis ≥ 2× la taille actuelle). Déclencher uniquement si l'espace réellement disponible le permet et si les mécanismes ci-dessus se révèlent insuffisants selon les mesures réelles.

Quelle que soit la maintenance choisie :
- Ne pas déclencher pendant une campagne active ou un benchmark.
- Ne pas supposer qu'une opération de maintenance libère effectivement de l'espace disque : WAL checkpoint libère les pages WAL uniquement si aucun lecteur actif ne les retient ; incremental_vacuum libère les pages selon l'auto_vacuum configuré ; VACUUM crée une copie temporaire puis supprime l'original. Vérifier l'espace disponible et l'espace réellement libéré après l'opération, selon les mesures réelles.
- Vérifier l'espace disponible avant toute opération qui double temporairement la taille du fichier (VACUUM).
- Journaliser dans l'AuditLog avec taille avant/après mesurée.
- Vérifier la taille effective après l'opération.

**Fail-closed et disque plein :**

| Situation | Comportement |
|-----------|-------------|
| Perte d'un événement WAF non critique (`dropped > 0`) | `data_completeness=partial`, campagne continue, avertissement |
| Impossibilité de persister l'état du run (OperationalError sur table critique) | Run INTERRUPTED via signal en mémoire (pas d'écriture disque requise) |
| Protection critique défaillante | Mécanisme N1/N2 existant — indépendant du stockage |
| Disque plein + AuditLog plein + état run non persistable | Run INTERRUPTED via signal mémoire ; si état indéterminé, Watchdog N2 reçoit `FAILED` via le mécanisme existant |
| AuditLog seul plein | Comportement existant (`audit.py`) : avertissement loggué, mutation continue |

La mise en sécurité ne dépend jamais d'une écriture SQLite, AuditLog ou fichier sur un volume saturé. Les mécanismes N1/N2 restent indépendants du stockage.

`DEGRADED` n'est pas un état du contrat Watchdog existant (`HEALTHY`/`FAILED`). Pas de nouvel état introduit sans arbitrage. Si l'état du collecteur devient critique et risque l'intégrité du run → Watchdog N2 reçoit `FAILED` via le mécanisme existant.

**AuditLog et mutations sensibles :** le comportement existant (`audit.py` : avertissement, continuation) s'applique aux mutations non sensibles. Certaines mutations exigent une traçabilité obligatoire (ex. modification de configuration critique, actions de sécurité, purge de données). Pour ces mutations : si l'écriture AuditLog échoue, l'opération est rejetée (pas de continuation silencieuse). La liste des mutations à traçabilité obligatoire est définie explicitement dans le code (annotation ou constante). Les mutations non sensibles conservent le comportement existant.

**Tests TDD T-06-F :**
- `OperationalError` sur événement non critique → `data_completeness=partial`, campagne continue PASS.
- `OperationalError` sur persistance état run → INTERRUPTED sans écriture disque PASS.
- Disque plein + AuditLog plein : mise en sécurité sans écriture disque (mock SQLite + mock AuditLog) PASS.
- Quota atteint → avertissement dans `GET /api/resets/status` PASS.
- Seuil critique → refus nouvelle campagne PASS.
- Purge données expirées → données liées à expérience protégée conservées PASS.
- VACUUM hors campagne → fichier SQLite réduit, AuditLog tracé, taille vérifiée PASS.
- Récupération espace après purge + VACUUM → espace disponible augmenté (mesuré) PASS.
- Mutation à traçabilité obligatoire, AuditLog plein → rejet de l'opération, pas de continuation silencieuse PASS.
- Mutation non sensible, AuditLog plein → avertissement loggué, continuation (comportement existant) PASS.
- VACUUM déterminé inutile (WAL checkpoint suffisant selon mesures) → option VACUUM non déclenchée PASS.
- Espace disponible < 2× taille DB → VACUUM refusé, avertissement PASS.

---

## T-06-G — Rapports HTML et JSON (D-41, enrichi F75)

**Moteur** `src/core/services/report_generator.py` : indépendant de l'API et du `metrics_engine`. Lit les données consolidées via les repositories (pas de duplication de logique métier).

**Service partagé** `src/backend/services/run_evaluation.py` : regroupe `_evaluate_persisted_run`, `_completeness`, `_conditions`, `_events_for_run`, `_http_observations_for_run`. Paramètre `execution_path` : force `detection_status="not_applicable"` pour les chemins B et C. Utilisé par `observability.py` et `waf_config.py` (D-46) pour éviter les dépendances inter-routeurs.

**Format JSON — run (`schema_version: "1.0"`) :**
```json
{
  "schema_version": "1.0",
  "generated_at": "...",
  "run": { "id": "...", "snapshot": {} },
  "data_completeness": "complete|partial|incomplete|unknown",
  "metrics": {
    "detection": { "recall": {"value": 0.857, "numerator": 6, "denominator": 7, ...} },
    "prevention": {},
    "performance": {
      "latency_p99_ms_passed": {"value": 234.5, "sample_size": 10, "percentile_method": "linear", "low_sample": true},
      "latency_p99_ms_blocked": {}
    }
  },
  "verdicts": [ { "scenario_id": "WAF-SQLI-001", "verdict_det": "TP", "prevention_eligibility": "not_applicable" } ],
  "unknowns": { "count": 2, "reasons": ["waf_decision_unreadable"] },
  "coverage": { "evaluated": 13, "eligible": 15 },
  "comparability": "comparable_with_reservations",
  "comparability_factors": ["tls", "instrumentation"],
  "simulated_data_note": "2 observations avec impact_simulated=True, métriques séparées",
  "_simulated": false
}
```

**Format JSON — expérience (`schema_version: "2.0"`) :** généré par `build_experiment_report()`. Champs : `experiment_id`, `runs` (liste de runs avec metrics + verdicts + coverage chacun), `comparisons` (paires avec `comparability`, `comparability_factors`, `study_variable_differences`).

**Format HTML :**
- Fichier autonome : CSS dans constante `_REPORT_CSS` (un seul point de définition), pas de JS externe, pas de fonts externes.
- `<meta name="color-scheme" content="light">` + `background: #fff; color: #1a1a1a` : lisibilité garantie dans une iframe héritant d'un thème sombre parent.
- Contenu non fiable (noms, descriptions, valeurs issues des logs) : échappé via `html.escape()`.
- Résultats simulés identifiés visuellement et par `data-simulated="true"`.
- Lisible sans navigateur moderne (contenu principal sans JS).
- Structure run : en-tête + snapshot, métriques, verdicts, couverture, exclusions, événements non attribués.
- Structure expérience : section par run + tableau des comparaisons.

**Endpoints backend :**
- `GET /api/runs/{id}/reports/html` → `render_html(build_report(...))`
- `GET /api/runs/{id}/reports/json` → `render_json(build_report(...))`
- `GET /api/experiments/{id}/reports/html` → `render_experiment_html(build_experiment_report(...))`
- `GET /api/experiments/{id}/reports/json` → `render_json(build_experiment_report(...))`

**Tests TDD T-06-G :**
- Rapport JSON valide selon schéma versionné PASS.
- Rapport HTML : aucune URL externe dans le source (`http://`, `https://`, `//`) PASS.
- Contenu non fiable échappé : `<script>` dans nom scénario → `&lt;script&gt;` PASS.
- `data_completeness != "complete"` → mention explicite dans les 2 formats PASS.
- `comparability=not_comparable` → section de mise en garde dans les 2 formats PASS.
- Données simulées identifiées séparément PASS.
- `_REPORT_CSS` présent dans les 2 fonctions de rendu HTML PASS.

---

## T-06-H — Contrôles comportementaux VM (G19–G26)

Non-régression G1–G18 en tête de script (bloquant si FAIL).

| ID | Scénario | Bloquant C-06 |
|----|----------|--------------|
| G19 | Corrélation bout-en-bout sur run réel : X-Correlation-ID tracé de la requête runner jusqu'aux `normalized_events`, `provenance=OBSERVED`, `correlation_quality=direct` | Oui |
| G20 | Métriques sur run réel : recall_det calculé correspond aux verdicts manuellement vérifiables | Oui |
| G21 | Run en mode detection-only, attaque détectée non bloquée → TP_det + `prevention_eligibility=not_applicable` dans `/api/runs/{id}/metrics` (pas FN_prev) | Oui |
| G22 | Dénominateur zéro contrôlé : run avec 0 cas malveillants → recall_det `value=null` + `na_reason` | Oui |
| G23 | Disque plein pendant flush collecteur → `data_completeness=incomplete`, run INTERRUPTED sans écriture disque, Watchdog N2 `FAILED` si état indéterminé, protections maintenues | Oui |
| G24 | Rétention effective : événements expirés supprimés, liés à expérience protégée conservés, VACUUM exécuté hors campagne | Oui |
| G25 | Watchdog N1+N2 sous campagne active + défaillances contrôlées. Scénarios testés séparément : (a) collecteur arrêté mid-run, (b) saturation disque I/O simulée, (c) contention SQLite élevée, (d) défaillance de persistance état run, (e) perte d'une protection critique, (f) défaillance d'un Watchdog, (g) redémarrage backend mid-run + réconciliation. Pour chaque scénario : délai détection, délai réaction, délai mise en sécurité, état final mesuré et documenté. HEALTHY seul sous charge n'est pas suffisant. Profils Minimal et Recommandé. | Oui |
| G26 | Collecte partielle (rotation log WAF pendant run) → `data_completeness=partial`, métriques calculées avec avertissement de couverture | Oui |

---

## T-06-I — Tests TDD transversaux

TDD RED/GREEN/REFACTOR obligatoire sur T-06-A à T-06-G.

Non-régression : résultats réels de C-05 (référence, pas un nombre figé).

Tests sur VM réelle : G19–G26, profils Minimal et Recommandé. Documenter l'environnement requis. Ne pas simuler un résultat non exécuté.

---

## Critère C-06

| Critère | Bloquant |
|---------|---------|
| **T-06-A** Migration `normalized_events` : colonnes ajoutées, contraintes CHECK PASS | Oui |
| **T-06-A** Migration `metric_results` : `metric_value` nullable + CHECK, `na_reason`, `numerator`, `denominator`, `metric_category` PASS | Oui |
| **T-06-A** Migration sur base LOT-05 existante : données antérieures intactes PASS | Oui |
| **T-06-A** `collector_cursors` : curseur et événements persistés atomiquement, `finalized` conditionné PASS | Oui |
| **T-06-A** `observations` : persistance effective dans le handler existant PASS | Oui |
| **T-06-B** `events(cursor)` ModSecurity et Coraza : événements natifs retournés depuis curseur PASS | Oui |
| **T-06-B** `normalize(event)` : masquage dans `native_data`, distinctions absent/invalid/unknown/not_applicable PASS | Oui |
| **T-06-B** No-WAF `events()` → `UnsupportedOperationError` → `detection_status=unsupported` PASS | Oui |
| **T-06-B** Generic `events()` → itérateur vide → `detection_status=unknown` (pas `not_detected`) PASS | Oui |
| **T-06-C** Lecture volume + écriture groupée : N événements + curseur en 1 transaction PASS | Oui |
| **T-06-C** Reprise depuis curseur après redémarrage backend : aucun doublon PASS | Oui |
| **T-06-C** `dropped_count` persisté dans `collector_cursors` (survit aux redémarrages) PASS | Oui |
| **T-06-C** `dropped_count > 0` → `data_completeness=partial` PASS | Oui |
| **T-06-C** Finalisation impossible → `data_completeness=incomplete` PASS | Oui |
| **T-06-C** `UnsupportedOperationError` → `data_completeness=unknown` (pas `incomplete`) PASS | Oui |
| **T-06-C** `RotationDetectedError` → reprise + `drop_reason=rotation` si perte PASS | Oui |
| **T-06-C** Scan startup : curseur non finalisé sur run terminal → réconciliation bornée PASS | Oui |
| **T-06-C** Run orphelin (RUNNING, lease expirée) au démarrage → INTERRUPTED, arrêt effectif collecte PASS | Oui |
| **T-06-C** Run RUNNING avec lease valide → aucune interruption PASS | Oui |
| **T-06-C** Réconciliation échouée depuis `complete` → rétrogradation vers `incomplete` PASS | Oui |
| **T-06-C** Run CANCELLED → `finalized=True` sans réconciliation PASS | Oui |
| **T-06-C** Complétude `complete` uniquement si l'adaptateur peut garantir la complétude PASS | Oui |
| **T-06-D** Mode detection-only, attaque détectée non bloquée → TP_det + `prevention_eligibility=not_applicable` PASS | Oui |
| **T-06-D** Mode prevention, attaque détectée non bloquée → TP_det + FN_prev PASS | Oui |
| **T-06-D** Dénominateur zéro → `metric_value=NULL` + `na_reason` + numérateur/dénominateur exposés PASS | Oui |
| **T-06-D** 403 ≠ blocage WAF prouvé (`detection_status` indépendant du code HTTP) PASS | Oui |
| **T-06-D** Latences bloquées / passantes / erreur dans des métriques séparées PASS | Oui |
| **T-06-D** Comparaison A↔B runs sur snapshots incohérents → `comparability=not_comparable` PASS | Oui |
| **T-06-D** `unknown`, `ambiguous`, `error`, `incomplete` comptés séparément PASS | Oui |
| **T-06-D** Données `impact_simulated` séparées et identifiées PASS | Oui |
| **T-06-D** `detection_status=unknown` + `action=blocked` + `waf_mode=prevention` → TP_prev, non-éligible mat. det. PASS | Oui |
| **T-06-D** `waf_mode=unknown` → `prevention_eligibility=unknown` (pas `not_applicable`) PASS | Oui |
| **T-06-D** benign/detected/prevention/allowed → FP_det + TN_prev PASS | Oui |
| **T-06-E** `raw_data` absent de toutes les réponses API PASS | Oui |
| **T-06-E** Endpoints `/api/runs/{id}/metrics`, `/api/runs/{id}/verdicts`, `/api/runs/{id}/events`, `/api/experiments/{id}/metrics`, `/api/runs/{id}/completeness` opérationnels PASS | Oui |
| **T-06-F** `OperationalError` sur persistance état run → INTERRUPTED sans écriture disque PASS | Oui |
| **T-06-F** Disque plein + AuditLog plein : mise en sécurité sans écriture disque PASS | Oui |
| **T-06-F** Quota : avertissement + seuil critique → refus nouvelle campagne PASS | Oui |
| **T-06-F** Purge : données liées à expérience protégée conservées PASS | Oui |
| **T-06-F** VACUUM hors campagne : espace récupéré mesuré PASS | Oui |
| **T-06-F** Mutation à traçabilité obligatoire, AuditLog plein → opération rejetée PASS | Oui |
| **T-06-F** Espace disponible < 2× taille DB → VACUUM refusé, avertissement PASS | Oui |
| **T-06-G** Rapports HTML : autonomes, sans référence externe, contenu échappé, simulations identifiées PASS | Oui |
| **T-06-G** Rapports JSON : schéma versionné, `data_completeness` explicite, distinctions ratio/distribution PASS | Oui |
| **T-06-H** G19 à G26 PASS (non-régression G1–G18 incluse) | Oui |
| **T-06-H** G25 : délais de détection/réaction/mise en sécurité mesurés sur chaque défaillance contrôlée (collecteur, disque, SQLite, Watchdog, restart) PASS | Oui |
| Incompatibilité target-ASGI → collecteur vérifiée et résolue avant démarrage | Oui |
| **T-06-F / D-33** CPU, RAM RSS et I/O de N1 et N2 sur profils Minimal et Recommandé, preuves VM datées | Oui |
| Budgets ressources déduits des mesures réelles LOT-06 et des preuves de référence LOT-05 applicables, documentés | Oui |
| Non-régression : résultats réels de C-05 (référence) | Oui |
| Accord humain explicite | Oui |

---

## Gouvernance et prérequis

- C-05 accordé et clôturé avant le déploiement et la qualification VM. L’ouverture locale anticipée est limitée à T-06-D et T-06-G sur données synthétiques.
- DEV-001 : 1 seul agent actif à la fois sur le code.
- Accord humain requis avant implémentation LOT-06.
- Accord humain requis avant clôture LOT-06 (C-06).
- GOV-02 : aucune décision structurante sans accord humain.
- Avant tout ajout de table ou colonne : vérifier les entités LOT-02/LOT-05 existantes (D-35).

---

## Impact pédagogique

LOT-06 débloque **W-07 (Investigation et corrélation)** : PLANNED → READY quand corrélation bout-en-bout, verdicts et métriques sont qualifiés.

Enrichit progressivement :
- **W-06** (Faux positifs et faux négatifs) : matrices de confusion réelles + TP/TN/FP/FN calculés.
- **W-07** (Investigation et corrélation) : corrélation bout-en-bout, parcours HTTP, règles déclenchées.
- **W-09** (Expériences comparatives et benchmarks) : métriques A↔C, B↔C, A↔B, comparabilité documentée.

Les ateliers sont qualifiés uniquement après exécution réelle. Les données simulées sont identifiées et séparées.

---

## Références

- Spécifications observabilité : [`docs/features/OBSERVABILITY.md`](../../../features/OBSERVABILITY.md)
- Modèle de données existant : [`src/backend/infrastructure/db/models.py`](../../../../../src/backend/infrastructure/db/models.py)
- SDK adaptateur : T-04-C dans [`LOT-04/README.md`](../LOT-04/README.md)
- Runner (base) : T-05-E dans [`LOT-05/README.md`](../LOT-05/README.md)
- API backend : T-05-C dans [`LOT-05/README.md`](../LOT-05/README.md)
- Topologie réseau : [`NETWORK-TOPOLOGY-V1.md`](../../../security/NETWORK-TOPOLOGY-V1.md)
- Contrat d'interface agents : [`INTERFACE-CONTRACT.md`](../../../architecture/INTERFACE-CONTRACT.md)
- Décisions : [`DECISIONS.md`](../../../governance/DECISIONS.md) (D-40 à D-42)
- Sécurité : [`SECURITY.md`](../../../security/SECURITY.md)
- Développement : [`DEVELOPMENT.md`](../../DEVELOPMENT.md)
