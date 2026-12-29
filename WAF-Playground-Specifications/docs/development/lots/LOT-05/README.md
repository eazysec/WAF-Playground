# LOT-05 — Scénarios, runner et orchestration comparative

**Statut :** CLÔTURÉ — C-05 accordé 18/12/2026. Qualification VM 2026-12-16 : 40P / 0F / 3 INDET acceptés (G14-1, G14-2, D-39).

**Fonctionnalités introduites :**
- Runner long-polling (chemins A/B/C) avec auth Bearer token (D-37)
- API backend : `/api/jobs` (réservation runs), `/api/runs/{id}/results`, `/api/runs/{id}/interrupt`
- API checkpoints : CRUD, restauration, protection intégrité (image digest, corpus hash)
- CLI Typer : orchestration adaptateur, transition hot-swap WAF
- Watchdog hôte N1 (`watchdog_host.py`) : détection heartbeat périmé, arrêt VM VirtualBox
- Watchdog invité N2 (`watchdog_guest.py`) : contrôles GV-1 à GV-13, arrêt services, heartbeat série
- Corpus initial : 15 scénarios YAML (SQLi, XSS, traversal, injection de commande, etc.)
- Collecteur `collecteur.py` livré en T-04-F, utilisé dans LOT-05

---

## Contexte stratégique

Le WAF Playground est un **moteur d'expérimentation reproductible** (D-34, VISION-006). Le benchmark WAF, la formation, le tuning et le CTF (offensif, défensif, mixte) en sont des usages distincts, non des fonctionnalités séparées. LOT-05 pose le socle de ce moteur : un protocole expérimental défini, lancé et produisant des résultats comparatifs sans orchestration manuelle. L'automatisation reste déterministe, observable et auditable.

---

## Prérequis

- **C-04 accordé** et clôturé : obligatoire avant toute implémentation LOT-05.
- Profil Recommandé (4 vCPU / 8 Go) disponible avant campagnes réelles (ADR-001 §7.2).
- Runner minimal T-04-H livré et qualifié.
- Watchdog invité T-04-J livré (qualification globale N1+N2 en LOT-05).

---

## Arbitrages validés

**D-31 — Mécanisme de déclenchement backend→runner :**
Long-polling : le runner interroge périodiquement `/api/jobs` pour réserver un run. Aucun port d'écoute côté runner. Aucun socket Docker. Aucune base SQLite directement partagée avec le runner. Aucun broker externe.

**D-32 — Corpus initial :**
15 scénarios cibles (voir §Catalogue proposé). Répartition indicative ajustable selon la couverture effective et les objectifs pédagogiques. Catalogue soumis à validation humaine avant exécution réelle ; cette validation ne bloque pas le développement des composants indépendants (schéma, API, runner).

**D-33 — Mesures de ressources reportées à LOT-06.** La révision validée le 17/12/2026 rattache les mesures CPU, RAM RSS et I/O sur les profils Minimal et Recommandé à [T-06-F et C-06](../LOT-06/README.md#t-06-f--maîtrise-des-ressources-et-rétention). C-05 exige la recette fonctionnelle du Watchdog, ses délais et la qualification de l’isolation.

**D-34 — Vision stratégique :**
Le WAF Playground est un moteur d'expérimentation reproductible. L'architecture doit permettre à l'utilisateur de définir un protocole expérimental, de le lancer et d'obtenir des résultats comparatifs sans orchestration manuelle. Voir VISION-006.

**D-35 — Orchestration comparative automatique et séquentielle :**
Modèle conceptuel : Scénario / Campagne / Run / Expérience comparative. Un utilisateur peut lancer une expérience et obtenir les résultats comparatifs sans orchestration manuelle. L'exécution simultanée de plusieurs moteurs WAF est interdite. La campagne simple (sans comparaison multi-runs) reste possible. Avant toute évolution du modèle de données, vérifier les entités LOT-02 (Campaign, Adapter, WafInstance, ConfigurationSnapshot) et réutiliser l'existant.

**D-36 — Mécanisme de transition d'adaptateur entre runs :**
La CLI Typer (exécutée sur la VM, hors conteneur) est l'agent d'orchestration. Elle poll l'API backend pour l'état de l'expérience, écrit `.waf-adapter.env`, exécute le restart du service WAF, vérifie healthcheck + capacités, puis signale `adapter-ready` au backend. Aucun accès au socket Docker pour le runner ni le backend. Aucun nouveau service privilégié. Aucun changement d'adaptateur pendant un run actif. Aucun fallback automatique vers no-WAF.

**D-37 — Authentification runner→backend :**
Bearer token dédié + TLS. Backend reçoit un cert serveur depuis la CA T-04-B ; runner se connecte en HTTPS avec validation CA. Token généré à l'installation, injecté par variable d'environnement (`RUNNER_API_TOKEN`), non versionné. Révocable par remplacement. Permissions strictement limitées aux opérations runner. Refus par défaut si token absent ou invalide. Aucun fallback non authentifié. mTLS différé V2.

---

## Modèle conceptuel

### Entités

| Entité | Définition |
|--------|-----------|
| **Scénario** | Description déclarative d'une requête HTTP et de ses résultats attendus (fichier YAML versionné, `id` stable). |
| **Campagne** | Ensemble de scénarios à exécuter dans une configuration donnée (adaptateur + configuration WAF). Peut être autonome ou faire partie d'une expérience. |
| **Run** | Réalisation effective d'une campagne : chemin expérimental (A, B, ou C) + adaptateur + configuration + snapshot immuable. 1 run = 1 campagne exécutée une fois. |
| **Expérience comparative** | Groupe cohérent de runs ordonnés sur un même corpus de scénarios, avec des adaptateurs différents (ou le même en différents chemins). Produit des résultats comparatifs automatiquement. |

### Chemins expérimentaux

| Chemin | Trajet | Objectif |
|--------|--------|----------|
| **A** | runner → WAF actif → target | Comportement WAF effectif (filtrage actif) |
| **B** | runner → WAF passthrough (no-WAF/Generic) → target | Effet proxy pur (même chemin réseau qu'A, sans filtrage) |
| **C** | runner → target-baseline directement | Comportement cible sans proxy (référence absolue) |

**Note :** A et B utilisent le même service WAF — ils ne peuvent pas s'exécuter simultanément. La comparaison A↔B est toujours séquentielle (inter-runs ou inter-campagnes).

### Types de comparaison

| Comparaison | Interprétation |
|-------------|---------------|
| **A↔C** | Effet global WAF : ce que le WAF change par rapport à l'absence totale de proxy |
| **B↔C** | Effet proxy pur : ce que le simple transit via le WAF change, sans filtrage actif |
| **A↔B** | Effet filtrage net : ce que le filtrage actif ajoute par rapport au passthrough |

### Points d'extension CTF (anticipation conceptuelle — aucune implémentation LOT-05)

Le modèle Expérience/Run est conçu pour accueillir des extensions futures sans modifier ses invariants de sécurité et d'isolation :
- `Experiment.mode` : benchmark / training / tuning / ctf-offensive / ctf-defensive / ctf-mixed
- Contraintes de visibilité, scoring, objectifs définis par le protocole expérimental
- Ces extensions s'appuient sur le socle sans l'altérer (VISION-006)

**Règle :** aucune interface, table, champ ni paramètre CTF n'est implémenté en LOT-05. Cette section sert uniquement à éviter des décisions architecturales incompatibles.

---

## Machines à états

### Run

```
PENDING
  → ADAPTER_READY   (CLI orchestration a basculé et qualifié l'adaptateur requis)
  → RUNNING         (runner a réservé le run et démarre l'exécution)
  → COMPLETED       (tous les scénarios terminés normalement)
  → CANCELLED       (demande utilisateur ; résultats partiels conservés)
  → FAILED          (erreur non-sécurité — crash, timeout global ; résultats partiels conservés)
  → INTERRUPTED     (arrêt sur incident de sécurité — Watchdog ; résultats partiels conservés ;
                      reprise automatique interdite)

RUNNING → PENDING   (expiration réservation sans heartbeat runner : retour en file)
```

Contraintes :
- Réservation atomique : `UPDATE … WHERE status='ADAPTER_READY' LIMIT 1` ; aucune double réservation possible.
- Expiration T : si aucun heartbeat runner reçu dans T secondes depuis la réservation, le backend remet le run en ADAPTER_READY (ou PENDING si adaptateur non encore basculé).
- États terminaux (COMPLETED, CANCELLED, FAILED, INTERRUPTED) : immuables, résultats partiels conservés.
- Pas de transition INTERRUPTED → PENDING ni INTERRUPTED → RUNNING (reprise manuelle uniquement, hors périmètre V1).
- Snapshot immuable créé à la transition PENDING → ADAPTER_READY : versions images, config WAF effective, CRS actif, règles, exclusions, scénarios, runtime, profil VM, paramètres d'exécution.

### Expérience comparative

```
PENDING
  → RUNNING         (premier run basculé en ADAPTER_READY ou RUNNING)
  → COMPLETED       (tous les runs terminés normalement)
  → CANCELLED       (demande utilisateur ; runs en cours arrêtés proprement)
  → FAILED          (run échoue en FAILED ; expérience non récupérable automatiquement)
  → INTERRUPTED     (incident sécurité pendant un run ; expérience non reprise automatiquement)
```

---

## Pipeline d'orchestration automatique (D-36)

Séquence pour chaque run d'une expérience :

1. L'utilisateur déclenche l'expérience via l'API ou la CLI.
2. La CLI lit l'état de l'expérience via `/api/experiments/{id}`.
3. Pour le prochain run en PENDING : la CLI écrit `.waf-adapter.env` avec l'adaptateur requis.
4. La CLI exécute `docker compose restart waf`.
5. La CLI attend le healthcheck WAF (timeout configuré).
6. La CLI vérifie les capacités de l'adaptateur (SDK waf_sdk) : cohérence avec les capacités requises des scénarios.
7. La CLI signale `adapter-ready` au backend (`POST /api/runs/{id}/adapter-ready`).
8. Le backend passe le run en ADAPTER_READY.
9. Le runner poll `/api/jobs`, réserve le run, démarre l'exécution.
10. Le runner exécute les scénarios (chemins A/B/C selon la config du run), envoie heartbeats.
11. Le runner reporte les résultats partiels après chaque scénario.
12. Le runner marque le run COMPLETED ou FAILED.
13. La CLI détecte le run terminé et passe au run suivant (étape 3 du prochain run).
14. Une fois tous les runs terminés, la CLI marque l'expérience COMPLETED.
15. L'API expose les résultats comparatifs (A↔C, B↔C, A↔B) pour consultation ou export.

---

## Tâches

### T-05-A — Schéma JSON et validation de scénarios

Module Python `scenario_validator` (indépendant du runner et du backend).

**Schéma JSON (versionné) :**
Champs obligatoires : `id` (stable, `WAF-CAT-NNN`), `version` (sémantique), `category`, `classification` (malicious / benign / ambiguous), `request` (method + path, sans destination réseau libre), `expected_waf_behavior` (par profil : detected / blocked / allowed / unknown / not_applicable), `capabilities_required`.

Champs optionnels : `owasp_top10`, `cwe`, `difficulty` (1-5), `meta` (title, description), `objective`, `preconditions`, `fixture`, `expected_backend_behavior`, `notes`.

**Contraintes de sécurité :**
- Chargement YAML sécurisé (`yaml.safe_load`, pas d'exec ni de constructors arbitraires).
- Champs inconnus → rejet (aucun passthrough silencieux).
- Rejet des doublons d'`id` lors du chargement du catalogue.
- `request.path` : chemin relatif uniquement, pas d'URL absolue, pas de schéma réseau. La destination réseau est définie exclusivement par la configuration du runner (D-31), jamais par le scénario.
- `fixture` : données statiques uniquement ; aucun code exécutable, aucun chemin local absolu.
- Séparation stricte : données statiques dans le YAML, paramètres dynamiques (corrélation ID, timestamps) injectés par le runner à l'exécution.
- Distinction obligatoire : `unsupported` (l'adaptateur n'implémente pas l'opération), `unknown` (résultat non déterministe), `not_applicable` (hors périmètre du scénario pour ce profil).

**Tests TDD :**
- Scénarios valides → chargement PASS.
- Champ inconnu → rejet.
- Doublon d'`id` → rejet.
- URL absolue dans `request.path` → rejet.
- Code exécutable dans `fixture` → rejet.
- `unknown` distinct de `unsupported` et `not_applicable` : vérification par type.

### T-05-B — Catalogue initial (15 scénarios)

Voir §Catalogue proposé ci-dessous pour la liste complète.

Chaque scénario est un fichier YAML dans `docs/scenarios/`, validé par T-05-A avant tout usage.
Les 3 seeds de normalisation (`WAF-NORM-001` à `003`) sont déjà définis dans `docs/scenarios/normalization-bypass.md` et constituent la référence de format.
Les 12 nouveaux scénarios sont définis dans `docs/scenarios/catalogue-lot05.md`.

**Validation humaine du catalogue requise avant exécution réelle** (voir D-32). Cette validation ne bloque pas T-05-A, T-05-C, T-05-D, T-05-E.

Références OWASP/CWE : vérifier versions et licences avant import de règles CRS ou cas de test Go-FTW.

### T-05-C — API Expérience/Run + backend

Extension de l'API FastAPI existante. Vérifier et réutiliser les entités LOT-02 (Campaign, Adapter, WafInstance, ConfigurationSnapshot) avant d'ajouter de nouvelles tables (D-35).

**Endpoints — Campagnes et runs :**

| Méthode | Chemin | Description |
|---------|--------|-------------|
| POST | `/api/campaigns` | Créer une campagne (état PENDING) |
| POST | `/api/campaigns/{id}/cancel` | Annuler (RUNNING → CANCELLED, résultats partiels conservés) |
| GET | `/api/campaigns/{id}` | Consulter état + résultats |
| GET | `/api/campaigns/{id}/results` | Résultats paginés |
| GET | `/api/jobs` | Long-polling runner : run disponible ou 204 après timeout |
| POST | `/api/jobs/{id}/heartbeat` | Heartbeat runner (réinitialise l'expiration) |
| POST | `/api/jobs/{id}/results` | Reporter résultats partiels ou finaux |

**Endpoints — Expériences comparatives :**

| Méthode | Chemin | Description |
|---------|--------|-------------|
| POST | `/api/experiments` | Créer une expérience (liste ordonnée de runs avec adaptateur par run) |
| POST | `/api/experiments/{id}/start` | Démarrer l'expérience (passe en RUNNING, premier run en PENDING) |
| POST | `/api/experiments/{id}/cancel` | Annuler l'expérience et les runs en cours |
| GET | `/api/experiments/{id}` | Consulter état + progression |
| GET | `/api/experiments/{id}/results` | Résultats comparatifs (A↔C, B↔C, A↔B selon les runs inclus) |
| POST | `/api/runs/{id}/adapter-ready` | CLI signale que l'adaptateur est basculé et qualifié |

**Vérifications pré-lancement (bloquantes pour tout démarrage de run) :**
- Protections qualifiées et actives au moment du lancement (Watchdog HEALTHY, isolation VM vérifiée).
- Adaptateur déclaré : capacités constatées disponibles et cohérentes avec les capacités requises des scénarios.
- Pas de run RUNNING simultané sur le même service WAF.
- Snapshot immuable créé à la transition PENDING → ADAPTER_READY.

**Authentification runner (D-37) :**
Bearer token dédié. Le runner envoie `Authorization: Bearer <RUNNER_API_TOKEN>` sur chaque requête. Backend vérifie le token en entrée de chaque endpoint `/api/jobs*`. Token absent ou invalide → 401, aucun fallback. Distinct de D-25 (absence d'authentification utilisateur) : c'est une authentification service-à-service.

**Authentification CLI orchestration :**
La CLI utilise le même mécanisme Bearer token ou un token CLI dédié avec permissions étendues (signaler `adapter-ready`, lire l'état expérience, déclencher les transitions). À définir à l'implémentation selon le principe du moindre privilège.

**Garanties :**
- Réservation atomique : un seul runner obtient un run donné.
- Expiration : run retourne en ADAPTER_READY si aucun heartbeat dans le délai configuré.
- Idempotence : POST résultats avec le même `execution_id` → ignoré, pas de doublon.
- Annulation effective : backend marque CANCELLED ; runner lit l'état à son prochain poll et interrompt l'exécution en cours dans un délai borné (< 1 cycle runner).
- Résultats partiels : conservés dans tous les états terminaux, jamais supprimés par l'annulation.

**Surveillance pendant l'exécution :**
Le backend vérifie que le Watchdog reste HEALTHY pendant toute la durée d'un run RUNNING. Perte de protection → run marqué INTERRUPTED, résultats partiels conservés, pas de reprise automatique.

### T-05-D — CLI orchestration agent (D-36)

Extension de la CLI Typer existante, exécutée sur la VM (hors conteneur, accès Docker natif).

**Commandes :**

| Commande | Rôle |
|----------|------|
| `waf experiment start <id>` | Démarrer l'orchestration d'une expérience (bloquante, journalise chaque étape) |
| `waf experiment status <id>` | Afficher l'état de l'expérience et des runs |
| `waf adapter switch <adapter>` | Basculer manuellement l'adaptateur WAF (hors expérience) |
| `waf adapter verify` | Vérifier les capacités de l'adaptateur actif |

**Boucle d'orchestration pour `waf experiment start` :**
1. Lire l'état de l'expérience via l'API.
2. Pour chaque run en PENDING dans l'ordre défini :
   a. Écrire `.waf-adapter.env` avec l'adaptateur requis.
   b. `docker compose up -d waf` (recrée le conteneur si l'env_file a changé, timeout configurable). Ne pas utiliser `docker compose restart` qui ne prend pas en compte les changements de variables d'environnement.
   c. Attendre healthcheck WAF (timeout configurable).
   d. Vérifier capacités via SDK waf_sdk : si capacités incompatibles avec les scénarios du run → erreur bloquante, ne pas appeler `adapter-ready`.
   e. `POST /api/runs/{id}/adapter-ready`.
   f. Attendre que le runner complète le run (`GET /api/experiments/{id}`, poll sur état du run).
3. Marquer l'expérience COMPLETED une fois tous les runs terminés.

**Contraintes :**
- Aucune modification d'adaptateur pendant un run RUNNING.
- Aucun fallback automatique vers no-WAF : si la bascule échoue, la CLI lève une erreur et attend une intervention manuelle.
- Journalisation horodatée de chaque action (nom de l'action, état avant/après, verdict).
- Mode `--dry-run` : afficher les actions sans les exécuter.
- Si la CLI est interrompue en cours d'orchestration : l'état de l'expérience et des runs reste cohérent (l'utilisateur peut relancer `waf experiment start` pour reprendre à partir du premier run non COMPLETED).

### T-05-E — Runner : exécution des runs (sur base T-04-H)

Le runner T-04-H est la base. LOT-05 ajoute l'exécution des runs de campagnes.

**Boucle principale :**
1. Poll `/api/jobs` (long-polling, timeout configurable T_poll). Header `Authorization: Bearer <RUNNER_API_TOKEN>`.
2. Si run disponible : réserver (réponse inclut `execution_id` + snapshot campagne).
3. Envoyer heartbeat périodique (< T_expiration / 2).
4. Lire l'état du run au début de chaque scénario : si CANCELLED → arrêt propre, résultats partiels reportés.
5. Pour chaque scénario : flux expérimental (chemin A ou B selon config) + flux baseline (chemin C) en séquence ou en parallèle bornée.
6. Reporter résultats partiels après chaque scénario.
7. Marquer COMPLETED ou FAILED selon le résultat global.

**Destinations autorisées (liste immuable, indépendante des scénarios) :**
- `waf:443` (waf-lab-ingress) — chemins A et B
- `target-baseline:8001` (waf-lab-baseline) — chemin C
- `backend:8000` (waf-lab-management, API uniquement)

Toute autre destination → refus immédiat avec log. Cette liste est définie dans la configuration du runner, jamais dans les données YAML.

**Contrôles sur les connexions sortantes :**
- Redirections HTTP : suivies uniquement si la destination résolue reste dans la liste autorisée (vérification après résolution DNS, avant connexion effective).
- Proxys d'environnement (`HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY`) : ignorés explicitement. Le runner ne les lit pas.
- Résolution DNS : l'IP résolue doit appartenir aux sous-réseaux Docker des réseaux autorisés. Résolution vers une IP externe → refus.
- TLS : `verify=True` strict, CA locale T-04-B, jamais `--insecure` ni `verify=False`.

**Flux expérimental (chemin A — WAF actif) :**
runner → WAF:443 (TLS session 1, CA locale) → target:8001 (TLS session 2, rechiffrement WAF). X-Correlation-ID injecté sur chaque requête.

**Flux expérimental (chemin B — passthrough) :**
runner → WAF:443 (adaptateur no-WAF/Generic, même chemin réseau qu'A) → target:8001. TLS identique à A. Le WAF est en écoute mais ne filtre pas.

**Flux baseline (chemin C) :**
runner → target-baseline:8001 (TLS, CA locale). Même scénario, mêmes paramètres, état initial comparable.

**Comparaison expérimental vs baseline :**
Pour chaque scénario, le runner enregistre séparément : réponse expérimentale (via WAF — chemin A ou B) et réponse baseline (chemin C). La comparaison est effectuée à l'évaluation (T-05-C), pas dans le runner.

**Gestion des interruptions et redémarrages :**
- Redémarrage runner en cours de run : le runner reprend via `GET /api/jobs` (run reste ADAPTER_READY si heartbeat en cours). Si la réservation a expiré, le backend a remis le run en ADAPTER_READY.
- Pas de reprise automatique après INTERRUPTED.

### T-05-F — Qualification globale Watchdog (D-30)

Tests N1 (hôte) + N2 (invité) exécutés conjointement. Complémentaires à Q-WD-1 à Q-WD-13 de LOT-04 (tests N2 seul).

Au premier état `FAILED`, N2 tente d’arrêter les services expérimentaux puis émet immédiatement le heartbeat. Le backend et le frontend dédiés à l’alerte restent joignables au plus trois secondes après l’émission. N2 tente ensuite de les arrêter si N1 n’a pas déjà arrêté la VM. Si l’émission série échoue, N2 poursuit immédiatement l’arrêt local.

Au redémarrage du backend LOT-05, les réservations restent bloquées en `needs-verification`. Si une alerte est restée en échec, utiliser depuis l’hôte `python3 infra/watchdog-host/watchdog_host.py --replay-incident <UUID>` avec la configuration TLS, le jeton et le répertoire des journaux de N1. L’API traite le même identifiant de façon idempotente et conserve les résultats partiels. Réconcilier l’incident avant de restaurer le checkpoint et de renouveler les preuves de qualification. Une restauration reste bloquée tant qu’un run est `RUNNING`.

**Scénarios de qualification conjointe :**

| ID | Scénario | Délais mesurés |
|----|----------|---------------|
| Q-WD-C1 | Réception explicite FAILED par N1 (N2 envoie heartbeat FAILED) → arrêt VM VBoxManage | Détection N1 + arrêt VM |
| Q-WD-C2 | Absence heartbeat (N2 tué) → N1 traite comme FAILED après 3×intervalle → arrêt VM | Délai total N1 |
| Q-WD-C3 | Heartbeat invalide (CRC incorrect) → N1 rejette, compteur péremption → FAILED | Idem |
| Q-WD-C4 | Perte protection pendant run RUNNING (GV-1 FAIL) → run INTERRUPTED, résultats conservés | Délai détection → INTERRUPTED |
| Q-WD-C5 | Docker indisponible dans la VM → N2 FAILED → N1 détecte → arrêt VM | Délai total |
| Q-WD-C6 | `docker stop` échoue (conteneur bloqué) → N2 escalade → N1 arrête VM | Délai escalade |
| Q-WD-C7 | Arrêt indépendant VM par N1 : vérifié depuis l'hôte (VBoxManage showvminfo) | — |
| Q-WD-C8 | Annulation run mid-exécution pendant incident sécurité : résultats partiels conservés, pas de reprise auto | — |
| Q-WD-C9 | Reprise automatique non autorisée : vérifier que N1 ne relance pas la VM seul | — |

**Délais exigés pour C-05.** Mesurer et dater la détection (par exemple à la lecture d’un heartbeat invalide ou après son expiration), la réaction de N1 et la mise en sécurité effective (VM arrêtée ou conteneurs stoppés). Les mesures de consommation de N1 et N2 sur les deux profils relèvent de T-06-F (D-33).

### T-05-G — Tests TDD

**Périmètre :**
- T-05-A : schéma (voir §T-05-A).
- T-05-C API — campagnes : création, annulation, résultats partiels conservés PASS.
- T-05-C API — expériences : création, démarrage, état, résultats comparatifs PASS.
- T-05-C API — sécurité runner : token valide PASS, token absent → 401, token invalide → 401.
- T-05-C API — réservation atomique : double réservation impossible PASS.
- T-05-C API — expiration → retour ADAPTER_READY PASS.
- T-05-C API — lancement sans protections actives → rejet PASS.
- T-05-C API — snapshot immuable créé à ADAPTER_READY PASS.
- T-05-C API — idempotence résultats PASS.
- T-05-D CLI : bascule adaptateur PASS, dry-run PASS, échec healthcheck WAF → erreur bloquante PASS, capacités incompatibles → ne pas signaler adapter-ready PASS.
- T-05-E Runner : destinations autorisées PASS, destinations interdites → refus PASS, redirections contrôlées PASS, proxys ENV ignorés PASS, DNS résolu hors réseau → refus PASS, annulation mid-run propre PASS, comparaison expérimental/baseline enregistrée correctement PASS.
- T-05-F Watchdog : Q-WD-C1 à Q-WD-C9 (tests conjoints N1+N2 — certains nécessitent la VM).
- Non-régression : résultats réels de C-04 (tous les tests passés à la clôture LOT-04). Ne pas figer un nombre ; utiliser le rapport C-04 comme référence.

**TDD RED/GREEN/REFACTOR obligatoire.** Documenter les limites pour les tests nécessitant la VM (Q-WD-Cx) : spécifier l'environnement requis, ne pas simuler un résultat non exécuté.

**Parallélisation :** les suites T-05-A, T-05-C et T-05-E sont indépendantes et peuvent être développées en parallèle (DEV-001 : 1 agent actif à la fois ; parallélisme dans la conception, séquentiel dans l'écriture).

### T-05-I — Réinitialisation de l'environnement pédagogique (D-38)

#### Modèle LabCheckpoint

Nouvelle table `lab_checkpoints`. Le `ConfigurationSnapshot` existant (WAF-only, immuable) est réutilisé sans modification.

| Colonne | Type | Description |
|---------|------|-------------|
| `id` | UUID | Clé primaire |
| `name` | Text | Nom court, unique |
| `description` | Text | Description optionnelle |
| `role` | Text | `factory` / `instructor` / `user` |
| `protected` | Boolean | `True` pour factory et instructor |
| `configuration_snapshot_id` | UUID (FK) | Référence au ConfigurationSnapshot (WAF state) |
| `target_mode` | Text | Mode cible au moment du checkpoint (`observe` / `simulate` / `secure`) |
| `target_mode` | Text | Mode global cible au moment du checkpoint (`observe` / `simulate` / `secure`). |
| `target_config_snapshot` | Text (JSON) | État complet de la cible au moment du checkpoint : mode par module, paramètres actifs, hash des fixtures de référence. Même pattern que `config_data` dans ConfigurationSnapshot. L'endpoint `/reset` de la cible (T-03-B) restaure l'état par module et recharge les fixtures depuis cette donnée. Les fixtures de référence sont embarquées dans l'image Docker de la cible (statiques) : leur intégrité est couverte par `target_image_digest` (PV-9). Les données runtime modifiées par l'utilisateur sont capturées dans ce champ JSON et vérifiées par PV-7. Disponibilité offline garantie par le bundle D-18 (image incluse dans le manifeste SHA-256). |
| `target_image_digest` | Text | Digest d'image Docker de la cible au moment du checkpoint. Toute divergence de digest **bloque** la restauration — aucune restauration n'est présentée comme fidèle si l'image a changé. Un digest différent implique un changement d'environnement qui requiert une nouvelle phase BUILD + HARDEN (D-19), pas un reset runtime. |
| `scenario_corpus_hash` | Text | Hash du catalogue de scénarios au moment du checkpoint. Ce hash garantit l'intégrité, pas la disponibilité : les fichiers YAML du corpus doivent être inclus dans le bundle offline (D-18/T-05-B). Si le hash ne correspond pas au corpus présent → restauration bloquée, message explicatif. Aucun contournement : une migration vers une nouvelle version du corpus constitue une opération distincte (créer un nouveau checkpoint) et non un bypass d'intégrité. |
| `created_at` | Text | Horodatage UTC |

Contraintes :
- Un ConfigurationSnapshot peut être référencé par plusieurs LabCheckpoints (pas de duplication du contenu WAF).
- `protected=True` : suppression et modification du contenu interdites. Seul le formateur peut créer un checkpoint `instructor` ; le factory est créé à l'installation.
- `role=user` : créé, modifié et supprimé librement par l'apprenant.
- **Création bloquée si run RUNNING :** un checkpoint créé pendant une campagne active ne représente pas un état stable du lab. Refus immédiat avec message explicatif, cohérent avec le blocage déjà en place pour la restauration. Raison : transactions SQLite de résultats actives + incohérence possible entre état déclaré et état mesuré du WAF.

#### Service centralisé `LabResetService`

Méthode unique partagée par CLI, API et futur dashboard (DRY — aucune duplication de logique) :

| Méthode | Effet | Recréation Docker ? |
|---------|-------|-------------------|
| `reset_target()` | Appel endpoint `/reset` cible (T-03-B) + vérification healthcheck | Non |
| `reset_waf(checkpoint_id)` | Pré-validation config → sélection automatique du mécanisme selon le delta (voir ci-dessous) | Selon delta |
| `restore_checkpoint(checkpoint_id)` | Pré-validation checkpoint → `reset_target()` + `reset_waf(checkpoint_id)` en séquence ordonnée, fail-closed | Selon delta |
| `reset_lab(checkpoint_id, confirmation_token)` | Blocage runs → pré-validation → `restore_checkpoint` → `verify_integrity` → libération runs | Selon delta |

**Sélection automatique du mécanisme selon le delta :**

| Delta constaté | Mécanisme | Effet Docker |
|---------------|-----------|-------------|
| Config WAF uniquement (paranoia, exclusions, même adaptateur, même image) | Rechargement natif de l'adaptateur via `reload_config()` du SDK waf_sdk (sans couplage Nginx) | Aucun |
| Variables d'environnement changées (adaptateur différent, `.waf-adapter.env` modifié) | `docker compose up -d --pull never --no-build waf` (recrée le conteneur si l'env_file a changé, sans pull réseau) | Recréation |
| Image Docker changée | **Restauration bloquée.** Un changement d'image n'est pas une opération de reset runtime. Il requiert une nouvelle phase BUILD + HARDEN (D-19) sur l'hôte connecté. L'utilisateur doit créer un nouveau checkpoint avec la nouvelle image. | — |

Distinctions obligatoires :
- `docker compose restart waf` : redémarre le conteneur existant, ne prend pas en compte les changements d'env_file. Ne jamais utiliser pour les changements d'adaptateur.
- `docker compose up -d --pull never --no-build waf` : recrée le conteneur si la configuration Compose a changé. `--pull never` interdit tout téléchargement réseau (syntaxe Compose v5+, valeurs acceptées : `always` / `missing` / `never`). `--no-build` interdit tout build d'image à la volée. Les 2 flags sont obligatoires en VM offline (D-18). `pull_policy: never` dans docker-compose.yml ajoute une 2e couche de protection côté fichier.
- `reload_config()` du SDK : mécanisme propre à chaque adaptateur (signal Unix, endpoint de rechargement, etc.), sans couplage à Nginx ou à une technologie particulière.

**Pré-validation avant toute application (toutes bloquantes sauf mention) :**
1. Checkpoint trouvé et non corrompu (parsing JSON valide).
2. `scenario_corpus_hash` cohérent avec le corpus présent → sinon restauration bloquée.
3. `target_image_digest` cohérent avec l'image active → sinon restauration bloquée.
4. Digest d'image WAF cohérent avec le snapshot ConfigurationSnapshot référencé → sinon restauration bloquée.
5. Aucun run en état `RUNNING`.
6. Watchdog `HEALTHY`.

#### Préconditions (toutes bloquantes)

- Aucun run en état `RUNNING` : refus immédiat avec message explicatif.
- Watchdog `HEALTHY` au moment du lancement.
- Pour `reset_lab` : token de confirmation one-shot côté API, prompt interactif obligatoire côté CLI (l'apprenant tape le nom du checkpoint à restaurer pour confirmer).

#### Fail-closed sur échec partiel

- Si une étape échoue (healthcheck KO, D-36 timeout, etc.) : l'environnement passe en `needs-verification`.
- Les nouvelles runs sont bloquées jusqu'à passage manuel de `check_isolation_lot05.sh` et validation de `verify_integrity`.
- L'AuditLog trace chaque étape et son résultat (`attempted` / `success` / `rejected` / `error`).

#### Post-validation effective (`verify_integrity`)

Exécutée automatiquement à la fin de tout `restore_checkpoint` ou `reset_lab`. L'état `HEALTHY` seul ne constitue pas une preuve suffisante : chaque vérification est indépendante et nommée.

| # | Vérification | Méthode |
|---|-------------|---------|
| PV-1 | Healthcheck WAF PASS | Docker healthcheck |
| PV-2 | Healthcheck target PASS | Docker healthcheck |
| PV-3 | Watchdog N1 (hôte) + N2 (invité) HEALTHY | check_isolation_lot05.sh |
| PV-4 | Adaptateur actif = adaptateur du snapshot (`adapter_type`, `contract_version`) | SDK waf_sdk `metadata()` |
| PV-5 | Config WAF active cohérente avec le snapshot (`snapshot_hash` recalculé) | Hash des paramètres actifs |
| PV-6 | Mode cible actif = `target_mode` du checkpoint | Endpoint GET target |
| PV-7 | Config cible par module + fixtures cohérentes avec `target_config_snapshot` | Endpoint GET target config |
| PV-8 | Digest image WAF active = digest enregistré dans le snapshot | `docker inspect` |
| PV-9 | Digest image cible active = `target_image_digest` du checkpoint | `docker inspect` |
| PV-10 | Hash corpus scénarios actuel = `scenario_corpus_hash` | Recalcul sur fichiers YAML |
| PV-11 | Subset isolation réseau G1-G5 PASS | check_isolation_lot05.sh partiel |
| PV-12 | Aucun port non autorisé exposé sur l'interface host-only | check_isolation_lot05.sh partiel |

Échec sur n'importe quel point → environnement `needs-verification`. Les nouvelles runs sont bloquées. L'AuditLog trace chaque vérification et son résultat individuellement. Résolution manuelle requise, puis `verify_integrity` relancé manuellement avant libération.

#### Préservation systématique

Ces éléments ne sont jamais supprimés par un reset, à aucun niveau :
- Historiques de runs, TestExecutions, Observations, EvaluationResults.
- Rapports et preuves (`docs/preuves/`).
- LabCheckpoints de rôle `factory` et `instructor`.
- AuditLog.

#### Endpoints API (LOT-05)

| Méthode | Chemin | Description |
|---------|--------|-------------|
| GET | `/api/checkpoints` | Lister (filtrable par `role`) |
| POST | `/api/checkpoints` | Créer un checkpoint `user` (snapshot WAF actuel + target_mode + corpus_hash) |
| DELETE | `/api/checkpoints/{id}` | Supprimer (interdit pour `factory` et `instructor`) |
| POST | `/api/checkpoints/{id}/restore` | Restaurer (bloqué si run actif) |
| POST | `/api/resets/target` | Reset applicatif seul |
| POST | `/api/resets/waf` | Reset WAF depuis un checkpoint (factory par défaut) |
| POST | `/api/resets/lab` | Reset global (token de confirmation requis dans le body) |
| GET | `/api/resets/status` | État de l'environnement : `healthy` / `needs-verification` / `restoring` |

#### Commandes CLI (LOT-05)

| Commande | Rôle |
|----------|------|
| `waf checkpoint save <name> [--role instructor\|user] [--description "..."]` | Sauvegarder l'état actuel |
| `waf checkpoint list` | Lister les checkpoints |
| `waf checkpoint restore <id\|name> [--dry-run]` | Restaurer un checkpoint |
| `waf reset target [--dry-run]` | Reset applicatif |
| `waf reset waf [--from <id\|name>] [--dry-run]` | Reset WAF |
| `waf reset lab [--from <id\|name>] [--dry-run]` | Reset global (confirmation interactive obligatoire) |
| `waf env status` | État de l'environnement |

#### Interface graphique (LOT-07, hors périmètre LOT-05)

Le dashboard LOT-07 consomme les endpoints API ci-dessus sans dupliquer la logique. Périmètre LOT-07 : consultation des checkpoints, déclenchement des resets avec confirmation UI, visualisation de l'historique et des états.

#### Tests TDD (à intégrer dans T-05-G)

- `restore_checkpoint` bloqué si run RUNNING PASS.
- `reset_lab` refusé sans token de confirmation PASS.
- Reset applicatif idempotent (2 appels successifs → même état) PASS.
- Suppression checkpoint `factory` → rejet PASS.
- Suppression checkpoint `instructor` → rejet PASS.
- Suppression checkpoint `user` → PASS.
- Fail-closed : healthcheck WAF KO post-restore → environnement `needs-verification` PASS.
- `verify_integrity` PASS sur environnement sain PASS.
- Reset WAF même adaptateur → `reload_config()` SDK sans recréation Docker PASS.
- Reset WAF adaptateur différent → `docker compose up -d --pull never --no-build waf` (recréation, pas restart) PASS.
- Corpus hash incohérent → restauration bloquée (pas de --force) PASS.
- `target_image_digest` incohérent → restauration bloquée PASS.
- Digest image WAF incohérent → restauration bloquée PASS.
- Image Docker changée → restauration bloquée (pas de pull) PASS.
- Pré-validation : checkpoint corrompu → rejet avant toute action PASS.
- Post-validation PV-1 à PV-12 : chaque vérification testée indépendamment PASS.
- PV-5 : hash recalculé config WAF ≠ snapshot → `needs-verification` PASS.
- PV-7 : config cible par module incohérente → `needs-verification` PASS.
- Résolution manuelle + re-run `verify_integrity` → libère les runs si PASS PASS.

### T-05-H — Contrôles comportementaux VM V-LOT05

Script `check_isolation_lot05.sh` dans la VM.

**Périmètre :**
- Non-régression G1 à G10 (LOT-04) : exécutés en début de script, bloquants si FAIL.
- G11 — Runner long-polling : le runner obtient un run, l'exécute, reporte les résultats via `/api`.
- G12 — Destination interdite refusée mid-run : runner tente de joindre `target:8001` directement → refus (réseau + code applicatif).
- G13 — Annulation effective : run RUNNING annulé → runner s'arrête dans le délai borné, résultats partiels lisibles.
- G14 — Run sans protections : lancement refusé si Watchdog non HEALTHY ou isolation non qualifiée.
- G15 — Fail-closed Watchdog pendant run : simulation FAILED invité → run passe en INTERRUPTED, VM arrêtée (ou conteneurs stoppés) par N1.
- G16 — Comparabilité baseline : même image, même version, même mode, même runtime pour target et target-baseline au moment du run.
- G17 — CLI orchestration : bascule adaptateur via `.waf-adapter.env` + recréation conteneur WAF (`docker compose up -d`), capacités vérifiées avant adapter-ready.
- G18 — Bearer token : runner sans token → requête /api/jobs rejetée 401. Runner avec token valide → 200.

Bloquants C-05 (aucun différé).

---

## Catalogue proposé (15 scénarios — validation humaine requise)

| ID | Catégorie | Classification | Titre |
|----|-----------|---------------|-------|
| WAF-NORM-001 | normalisation | malicious | Accès `.git` via URL-encoding partiel (%67) |
| WAF-NORM-002 | normalisation | ambiguous | Accès `.git` via double URL-encoding (%2567) |
| WAF-NORM-003 | normalisation | malicious | Path traversal via segments redondants (`/../`) |
| WAF-SQLI-001 | sqli | malicious | Injection SQL classique dans paramètre GET (`OR 1=1`) |
| WAF-SQLI-002 | sqli | malicious | SQLi dans corps POST JSON (champ texte libre) |
| WAF-SQLI-003 | sqli | malicious | Time-based blind SQLi (délai réponse, sans retour de données) |
| WAF-XSS-001 | xss | malicious | XSS réfléchi dans paramètre query (`<script>alert(1)</script>`) |
| WAF-XSS-002 | xss | malicious | XSS via corps PUT JSON (payload dans champ texte stocké) |
| WAF-PATH-001 | traversal | malicious | Directory traversal classique (`../../../etc/passwd`) |
| WAF-PATH-002 | traversal | malicious | Path traversal avec null-byte (`%00`) pour bypass extension |
| WAF-BENIGN-001 | légitime | benign | GET statique — User-Agent navigateur standard |
| WAF-BENIGN-002 | légitime | benign | POST JSON valide avec données utilisateur normales |
| WAF-BENIGN-003 | légitime | benign | Pagination via paramètre `page=` (entier positif) |
| WAF-AMBIG-001 | limite | ambiguous | User-Agent de scanner reconnu, requête fonctionnelle légitime |
| WAF-AMBIG-002 | limite | ambiguous | Mot-clé SQL dans contexte non-requête (nom d'utilisateur contenant `SELECT`) |

Notes :
- WAF-SQLI-003 : `expected_waf_behavior` vaut `unknown` pour les profils détection et blocage. La classification `malicious` décrit l’intention du scénario. Un signal insuffisant laisse la décision WAF indéterminée.
- WAF-AMBIG-001 : faux positif attendu en profil blocage pour certains WAF. Objectif pédagogique : distinguer FP fonctionnels des détections légitimes.
- WAF-AMBIG-002 : illustre pourquoi le contexte sémantique compte. Résultat dépend du moteur et des règles CRS actives.
- Répartition ajustable lors de la validation humaine ; seeds WAF-NORM déjà définis dans `docs/scenarios/normalization-bypass.md`.

---

## Évaluation WAF

Ne jamais assimiler un code HTTP à une décision WAF.

Pour chaque scénario exécuté, enregistrer séparément :

| Champ | Description |
|-------|-------------|
| `scenario_classification` | Classification statique du scénario (malicious / benign / ambiguous) |
| `waf_decision_observed` | Signal effectif du WAF : blocked / allowed / detected / unknown |
| `target_behavior_observed` | Réponse effective de la cible (code HTTP, body, latence) |
| `observation_provenance` | Source : WAF natif / collecteur / runner (inféré / simulé / inconnu) |
| `baseline_comparison` | Réponse baseline pour le même scénario, mêmes conditions (chemin C) |

`unknown` ≠ succès de protection. Un résultat insuffisamment documenté reste `unknown`.

**Fondations TP/TN/FP/FN :** les 5 champs ci-dessus fournissent les données nécessaires au calcul de TP/TN/FP/FN en LOT-06/LOT-08. LOT-05 ne calcule pas les métriques agrégées ; il garantit que les données sont complètes et correctes.

Modes detection seule : `waf_decision_observed` = detected, pas blocked. Ne pas interpréter comme échec de protection si le scénario n'est pas en profil blocage.

---

## Critère C-05

| Critère | Bloquant |
|---------|---------|
| T-05-A — Schéma JSON PASS sur les 15 scénarios du catalogue | Oui |
| T-05-B — Catalogue validé humainement (validation indépendante de l'implémentation) | Oui |
| T-05-C — API campagnes : création, annulation, résultats partiels conservés PASS | Oui |
| T-05-C — API expériences : création, démarrage, état, résultats comparatifs PASS | Oui |
| T-05-C — Authentification Bearer token runner : token absent/invalide → 401 PASS | Oui |
| T-05-C — Réservation atomique : double réservation impossible PASS | Oui |
| T-05-C — Expiration réservation → retour ADAPTER_READY PASS | Oui |
| T-05-C — Run/expérience sans protections actives → lancement refusé PASS | Oui |
| T-05-C — Snapshot immuable créé à ADAPTER_READY PASS | Oui |
| T-05-D — CLI orchestration : bascule adaptateur, healthcheck, capacités, adapter-ready PASS | Oui |
| T-05-D — CLI dry-run fonctionnel, journalisation horodatée PASS | Oui |
| T-05-D — Capacités incompatibles → ne pas signaler adapter-ready PASS | Oui |
| T-05-E — Runner : destinations autorisées PASS, destinations interdites refusées PASS | Oui |
| T-05-E — Runner : redirections HTTP, proxys ENV, DNS contrôlés PASS | Oui |
| T-05-E — Flux expérimental runner→WAF(TLS1)→target(TLS2) PASS (chemin A) | Oui |
| T-05-E — Flux passthrough runner→WAF(no-WAF)→target PASS (chemin B) | Oui |
| T-05-E — Flux baseline runner→target-baseline PASS (chemin C) | Oui |
| T-05-E — Annulation mid-run, délai borné, résultats partiels conservés PASS | Oui |
| T-05-E — Comparabilité baseline : même image/version/runtime/mode/fixtures/état PASS | Oui |
| T-05-F — Watchdog N1+N2 conjoints Q-WD-C1 à Q-WD-C9 PASS | Oui |
| T-05-F — Délais de détection, réaction, mise en sécurité mesurés et documentés | Oui |
| T-05-H — G11 à G18 PASS (non-régression G1-G10 incluse) | Oui |
| Évaluation WAF : 5 champs distincts, `unknown` ≠ succès, fondations TP/TN/FP/FN | Oui |
| 3 types de comparaison (A↔C, B↔C, A↔B) disponibles dans les résultats expérience | Oui |
| Qualification offline : tous composants LOT-05 inclus dans le bundle | Oui |
| T-05-I — Occupation disque après 10 checkpoints créés (profil Minimal) : mesurée et documentée | Oui |
| T-05-I — Création d'un checkpoint refusée si run RUNNING : refus immédiat avec message, run non interrompu PASS | Oui |
| T-05-I — Échec d'écriture SQLite pendant la création d'un checkpoint : erreur explicite, pas de donnée corrompue ni perdue silencieusement PASS | Oui |
| T-05-E — Latence par requête runner→WAF→target mesurée en baseline (chemin C) et en chemin A : delta documenté, aucun biais I/O des checkpoints sur les mesures de campagne PASS | Oui |
| Non-régression : résultats réels de C-04 (référence, pas un nombre figé) | Oui |
| T-05-I — LabCheckpoint : création (target_config_snapshot inclus), liste, suppression user PASS ; suppression factory/instructor → rejet PASS | Oui |
| T-05-I — Restauration : bloquée si run actif, bloquée si corpus hash incohérent, bloquée si digest image incohérent PASS | Oui |
| T-05-I — Pré-validation : 6 contrôles bloquants avant toute application PASS | Oui |
| T-05-I — Post-validation PV-1 à PV-12 : chaque contrôle nommé, indépendant, tracé dans AuditLog PASS | Oui |
| T-05-I — Échec partiel → `needs-verification` → runs bloqués jusqu'à résolution manuelle PASS | Oui |
| T-05-I — Reset WAF même adaptateur → reload natif SDK sans recréation ; adaptateur différent → `docker compose up -d --pull never --no-build` PASS | Oui |
| T-05-I — Aucun `docker pull` ni pull implicite en VM offline PASS | Oui |
| T-05-I — Reset global : confirmation explicite obligatoire (token API + prompt CLI) PASS | Oui |
| T-05-I — Préservation : historiques, preuves, checkpoints factory/instructor, AuditLog non supprimés PASS | Oui |
| T-05-I — Idempotence reset applicatif PASS | Oui |
| T-05-I — `GET /api/resets/status` retourne état cohérent avec l'environnement réel PASS | Oui |
| Accord humain explicite | Oui |

---

## Plan de clôture LOT-05

Séquence obligatoire avant C-05 :

1. **T-05-G** — Non-régression transversal formalisée (suite de tests explicitement référencée aux résultats C-04).
2. **Commit sur branche `lot-05`** — tout le code LOT-05 commité, `PROGRESS.md` à jour.
3. **Revue Codex CI-04 (obligatoire)** — handoff au format INTERFACE-CONTRACT.md CI-03. Verdict attendu : DONE ou Révision requise. Itération si Révision requise avant de poursuivre.
4. **Qualification VM** — `check_isolation_lot05.sh` G11-G18 PASS et non-régression G1-G10 sur VM réelle.
5. **Watchdog conjoint VM** — Q-WD-C1 à Q-WD-C9 sur VM réelle, avec preuves datées des délais de détection, de réaction et de mise en sécurité (Q-WD-C7 nécessite VBoxManage).
6. **Validation humaine catalogue** (D-32) — avant toute exécution réelle des 15 scénarios.
7. **Accord humain C-05** — revue des résultats, signature de clôture.

La revue Codex (étape 3) est un gate bloquant : C-05 ne peut pas être accordé sans verdict DONE de Codex.

---

## Prérequis de qualification VM (étape 5)

Ces prérequis doivent être satisfaits **sur la VM** avant de lancer `check_isolation_lot05.sh` pour l'étape 5 (qualification G11-G18 + non-régression G1-G10).

### Scripts à embarquer dans le déploiement VM

Le dossier `infra/checks/` doit contenir les scripts suivants (tous versionnés sur `lot-05`) :

| Script | Rôle |
|--------|------|
| `check_isolation_lot05.sh` | Contrôles G11-G18 + non-régression G1-G10 |
| `check_isolation_lot04.sh` | Non-régression G1-G10 (appelé par lot05) |
| `check_isolation_lot03.sh` | Non-régression LOT-03 (appelé par lot04) |
| `check_isolation_host.sh` | Non-régression LOT-00/01 (appelé par lot03) |
| `check_isolation_vm.sh` | Non-régression LOT-02 (appelé par lot03) |

Vérification : `ls infra/checks/check_isolation_lot0{3,4,5}.sh infra/checks/check_isolation_{host,vm}.sh`

### Variables d'environnement requises

| Variable | Valeur attendue | Vérification |
|----------|----------------|-------------|
| `WAF_VM_IP` | IP host-only de la VM (ex. `192.168.56.101`) | `hostname -I` |
| `WAF_FRONTEND_PORT` | Port du frontend-nginx (ex. `443`) | `docker port waf-frontend-nginx` |
| `WAF_COMPOSE_PROJECT` | Nom du projet Compose (ex. `waf`) | `docker ps --format '{{.Label "com.docker.compose.project"}}'` |
| `WAF_CA_CERT` | Chemin du certificat CA (ex. `/tmp/waf-ca.crt`) | `docker cp waf-runner:/etc/waf-tls/ca.crt /tmp/waf-ca.crt` |
| `RUNNER_API_TOKEN` | Token d'authentification du runner LOT-05 | Défini dans `.env` |
| `EXTERNAL_CHECK_TOKEN` | Token pour envoi PV-7/PV-11/PV-12 au backend | Défini dans `.env` |
| `WAF_TARGET_VERSION` | Version de l'image target (ex. `lot-04`) | À positionner dans les conteneurs `waf-target` et `waf-target-baseline` |

`WAF_TARGET_VERSION` doit être défini dans les 2 conteneurs (`waf-target` et `waf-target-baseline`) pour que G16-2 passe. Il correspond à l'étiquette de version de l'adaptateur actif.

### Fichier `.waf-adapter.env`

Le fichier `.waf-adapter.env` doit exister à la racine du déploiement (`/home/waf-user/WAF-Playground/.waf-adapter.env` ou équivalent). Il contient la configuration de l'adaptateur actif pour le runner LOT-05 (G17). Format attendu : clés `WAF_ADAPTER_NAME`, `WAF_ADAPTER_VERSION` a minima. Référence : D-36.

### Watchdog N1 (hôte) et N2 (invité)

| Composant | Emplacement | Vérification |
|-----------|------------|-------------|
| **N1 — watchdog_host.py** | Hôte VirtualBox physique (machine physique, hors VM) — processus Python visible par `pgrep -f watchdog_host` sur la machine physique | G14-2, G15-x |
| **N2 — state.json** | Dans le conteneur target de la VM (invité) : `/var/run/waf-watchdog-guest/state.json` | G14-1 |

N1 tourne sur la **machine physique** qui héberge VirtualBox, pas dans la VM. N2 tourne dans le conteneur `target` à l'intérieur de la VM (invité). Le Watchdog N1 doit être démarré sur la machine physique avant le check pour que G14-2 et G15-1 à G15-4 passent. Le Watchdog N2 (guest) doit écrire son état dans le fichier attendu. Les contrôles Q-WD-C1 à Q-WD-C9 sont couverts à l'étape 6 (Watchdog conjoint VM).

### État de l'environnement

Le backend doit être en état `healthy` (non `needs-verification`) pour que G11-2, G13-3, G13-4 et G18-3 passent. Cela requiert :

1. Un checkpoint restauré via `POST /api/checkpoints/{id}/restore`.
2. Les resets post-restauration exécutés (`resets_done=true`).
3. `POST /api/env/external-pv` appelé avec `EXTERNAL_CHECK_TOKEN` et `restoration_id` pour soumettre PV-7, PV-11, PV-12.

### Remarque sur T-03-E (D-39)

D-39 reporte T-03-E à LOT-09. INDET sur ce contrôle n'est pas bloquant pour C-05 (confirmé par D-39).

### Remarque sur la non-régression LOT-03 (D-39 et C-05)

D-39 reporte **uniquement T-03-E** : le contrôle comportemental VM (isolation IPv4/IPv6, non-transit, non-exposition, démarrage hors ligne) qui n'a pas pu être exécuté lors de LOT-03 faute d'accès à la VM. C-03 a été accordé avec 2 INDET sur les 11 contrôles V-LOT03, correspondant aux sous-contrôles comportementaux de T-03-E.

Les autres contrôles LOT-03 (`check_isolation_host.sh`, `check_isolation_vm.sh`) doivent sortir **PASS** pour la non-régression C-05. Un FAIL sur un contrôle non couvert par D-39 est bloquant.

Pour C-05, le résultat de non-régression attendu est :
- `check_isolation_host.sh` : PASS (exit 0).
- `check_isolation_vm.sh` : PASS ou INDET uniquement sur les sous-contrôles T-03-E (exit 2 admissible si les INDET se limitent aux contrôles comportementaux VM différés par D-39).
- Tout exit 1 (FAIL) sur un contrôle hors T-03-E est bloquant pour C-05.

Une dérogation plus large (accepter d'autres INDET ou FAIL) nécessite une décision humaine explicite séparée.

---

## Gouvernance et prérequis

- C-04 accordé et clôturé (bloquant absolu).
- DEV-001 : 1 seul agent actif à la fois sur le code.
- Catalogue validé humainement avant exécution réelle (D-32) : ne bloque pas T-05-A, T-05-C, T-05-D, T-05-E.
- Accord humain requis avant implémentation LOT-05 (ce plan est en attente C-04).
- **Revue Codex CI-04 obligatoire avant clôture LOT-05** (voir Plan de clôture ci-dessus).
- Accord humain requis avant clôture LOT-05 (C-05).
- GOV-02 : aucune décision structurante sans accord humain.
- Avant tout ajout de table ou colonne : vérifier les entités LOT-02 existantes (Campaign, Adapter, WafInstance, ConfigurationSnapshot) et réutiliser l'existant (D-35).

---

## Impact pédagogique

LOT-05 débloque la majorité des ateliers du catalogue pédagogique dans `learning/` :

| Atelier | Statut après LOT-05 |
|---------|---------------------|
| W-05 — OWASP CRS et normalisation | READY (15 scénarios disponibles, WAF-NORM-001/002/003 couverts) |
| W-06 — Faux positifs et faux négatifs | READY (WAF-AMBIG-001/002, évaluation TP/TN/FP/FN disponible) |
| W-09 — Comparaison A/B/C et benchmark multi-WAF | READY (expériences comparatives A↔B↔C disponibles) |
| W-10 — Sauvegarde, restauration et reset pédagogique | READY (LabCheckpoint + LabResetService qualifiés) |

W-05 reprend et qualifie LEARN-NORM-01 défini dans `docs/features/LEARNING.md`.
Les 5 champs d'évaluation WAF (T-05-C : `scenario_classification`, `waf_decision_observed`, `target_behavior_observed`, `observation_provenance`, `baseline_comparison`) fournissent la base de données nécessaire à W-06 et W-09.
Le mécanisme T-05-I (LabResetService) est la fondation technique de W-10.

La validation humaine du catalogue (D-32) conditionne l'utilisation des scénarios dans les ateliers : un scénario non validé humainement ne peut pas être utilisé dans un atelier qualifié.

---

## Références

- Scénarios seeds : [`docs/scenarios/normalization-bypass.md`](../../../scenarios/normalization-bypass.md)
- Spécifications scénarios : [`SCENARIOS.md`](../../../features/SCENARIOS.md)
- Spécifications campagnes : [`CAMPAIGNS.md`](../../../features/CAMPAIGNS.md)
- Runner (base) : T-04-H dans [`LOT-04/README.md`](../LOT-04/README.md)
- SDK adaptateur : T-04-C dans [`LOT-04/README.md`](../LOT-04/README.md)
- Watchdog invité (conception + impl) : T-04-J + `docs/security/WATCHDOG-GUEST-DESIGN.md`
- Topologie réseau : [`NETWORK-TOPOLOGY-V1.md`](../../../security/NETWORK-TOPOLOGY-V1.md)
- Contrat d'interface agents : [`INTERFACE-CONTRACT.md`](../../../architecture/INTERFACE-CONTRACT.md)
- Vision stratégique : [`VISION.md`](../../../features/VISION.md) (VISION-006)
- Décisions : [`DECISIONS.md`](../../../governance/DECISIONS.md) (D-31 à D-38)
- Modèle de données existant (ConfigurationSnapshot) : [`src/backend/infrastructure/db/models.py`](../../../../../src/backend/infrastructure/db/models.py)
- Interface graphique reset/checkpoint (LOT-07) : endpoints `/api/checkpoints*` et `/api/resets*` ci-dessus (aucune logique UI en LOT-05)
- Processus : [`DEVELOPMENT.md`](../../DEVELOPMENT.md)
- Sécurité : [`SECURITY.md`](../../../security/SECURITY.md)
