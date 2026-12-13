# Relais Claude Code → Codex — LOT-05 · Revue CI-04

## Référence

- Issue GitHub : aucune issue ouverte spécifiquement pour ce relais (relais local)
- Lot / chantier : LOT-05
- Branche : `lot-05`
- SHA de base (point de départ de ce relais) : `5f88547` (C-04 accordé, dernier commit LOT-04)
- SHA livré (dernier commit de l'agent sortant) : `d577bd9`
- Date : 2026-12-14

> **Note état Git.** Branche `lot-05`, SHA `d577bd9`. Le dépôt est propre (`git status` retourne
> "nothing to commit"). Vérifier avant de lire : `git status && git log --oneline -3`
>
> **Historique des commits LOT-05 :**
> - `c574dd7` — implémentation complète LOT-05 (401 PASS / 4 skipped)
> - `d577bd9` — fix DI docker_runner dans LabResetService, subprocess hors backend (D-36)

---

## Mission autorisée

**Revue CI-04 uniquement.** Aucune modification, aucun commit.

Codex relit le code LOT-05 livré sur SHA `c574dd7` et rend un avis CI-04 :
- Verdict **DONE** si tous les critères de qualification T-05-A à T-05-I sont satisfaits par
  lecture statique.
- **Révision requise** si un point est non conforme, avec constat vérifiable et condition de
  résolution.
- **Contradiction bloquante** si un point nécessite arbitrage humain avant de poursuivre.

La revue est **bloquante** : C-05 ne peut pas être accordé sans verdict DONE de Codex.

---

## Fichiers à examiner

| Fichier | Tâche |
|---------|-------|
| `src/scenario_validator/models.py` | T-05-A — modèles Pydantic, contraintes ID, path, fixture |
| `src/scenario_validator/validator.py` | T-05-A — `load_scenario`, `load_catalogue`, erreurs |
| `src/scenario_validator/__init__.py` | T-05-A — exports publics |
| `tests/lot05/test_scenario_validator.py` | T-05-A — 13 tests TDD |
| `docs/scenarios/*.yaml` (15 fichiers) | T-05-B — catalogue complet |
| `tests/lot05/test_catalogue.py` | T-05-B — 7 tests catalogue |
| `src/backend/infrastructure/db/models.py` | T-05-C/I — tables Run, Experiment, RunSnapshot, ScenarioResult, LabCheckpoint, EnvStatus |
| `src/backend/infrastructure/db/migrations/versions/d5e6f7a8b9c0_lot05_runs_experiments.py` | T-05-C — migration runs/experiments |
| `src/backend/infrastructure/db/migrations/versions/e6f7a8b9c0d1_lot05_checkpoints.py` | T-05-I — migration checkpoints |
| `src/backend/api/routers/experiments.py` | T-05-C — endpoints expériences, runs, jobs, interrupt |
| `src/backend/api/schemas/experiments.py` | T-05-C — schémas Pydantic API |
| `src/backend/infrastructure/repositories/experiment_repository.py` | T-05-C — repository runs/experiments |
| `src/backend/infrastructure/repositories/run_repository.py` | T-05-C — repository runs |
| `tests/lot05/test_api_experiments.py` | T-05-C — tests API |
| `src/cli/main.py` (groupes `experiment`, `adapter`, `checkpoint`, `reset`, `env`) | T-05-D — CLI orchestration |
| `tests/lot05/test_cli_orchestration.py` | T-05-D — tests CLI |
| `runner/runner_lot05.py` | T-05-E — runner sécurisé |
| `tests/lot05/test_runner_lot05.py` | T-05-E — tests runner |
| `infra/watchdog-host/watchdog_host.py` | T-05-F — watchdog N1 hôte |
| `tests/lot05/test_watchdog_conjoint.py` | T-05-F — 28 tests statiques + 4 requires_vm |
| `tests/lot05/test_lot05_scripts.py` | T-05-H — syntaxe bash |
| `infra/checks/check_isolation_lot05.sh` | T-05-H — G11-G18 |
| `src/backend/domain/lab_reset_service.py` | T-05-I — LabResetService |
| `src/backend/api/routers/checkpoints.py` | T-05-I — endpoints checkpoint/reset |
| `src/backend/api/schemas/checkpoints.py` | T-05-I — schémas checkpoint |
| `src/backend/infrastructure/repositories/checkpoint_repository.py` | T-05-I — repository checkpoints |
| `tests/lot05/test_checkpoints.py` | T-05-I — 26 tests |
| `tests/lot05/test_non_regression_lot04.py` | T-05-G — non-régression C-04 |
| `src/backend/config/settings.py` | runner_api_token, heartbeat_expiry_seconds |

---

## Contrat d'interface applicatif

### Endpoints expériences / runs (T-05-C)

**Authentification Bearer** : `Authorization: Bearer <RUNNER_API_TOKEN>` obligatoire sur :
- `GET /api/jobs` (long-polling, réservation atomique)
- `POST /api/runs/{id}/adapter-ready`
- `POST /api/runs/{id}/interrupt`

Réponse sans token ou token invalide : `401 Unauthorized`.

**Machine d'état Run :**
```
PENDING → ADAPTER_READY → RUNNING → COMPLETED
                                  ↘ FAILED
                                  ↘ CANCELLED
                                  ↘ INTERRUPTED   (non reprisable automatiquement)
```

**Réservation atomique** : `GET /api/jobs` retourne exactement 1 run en `ADAPTER_READY` ou `204`.
Pattern : `UPDATE WHERE status='ADAPTER_READY' LIMIT 1`. Double réservation impossible.

**Idempotence résultats** : `UniqueConstraint(run_id, execution_id)` sur `ScenarioResult`.
Deuxième POST avec le même `execution_id` → `409 Conflict` ou no-op (pas de duplication).

**Snapshot immuable** : `RunSnapshot` créé à la transition `PENDING→ADAPTER_READY`.
Champs : `adapter_type`, `adapter_version`, `crs_version`, `waf_image_digest`,
`target_image_digest`, `scenario_corpus_hash`, `runtime_profile`, `config_data`.

**Interrupt** : `POST /api/runs/{id}/interrupt` (Bearer requis).
- Run `RUNNING` → `INTERRUPTED`. `ScenarioResult` partiels conservés.
- Run déjà terminal (`COMPLETED`, `FAILED`, `CANCELLED`, `INTERRUPTED`) → `409 Conflict`.

**Expiration réservation** : un run `ADAPTER_READY` non passé à `RUNNING` dans le délai
`heartbeat_expiry_seconds` retourne automatiquement à `ADAPTER_READY` (ou `PENDING`).

### Endpoints checkpoints / reset (T-05-I)

- `POST /api/checkpoints` — crée un checkpoint (refusé si run `RUNNING`)
- `GET /api/checkpoints` — liste
- `DELETE /api/checkpoints/{id}` — suppression : `factory`/`instructor` → `403`, `user` → `200`
- `POST /api/checkpoints/{id}/restore` — 6 pré-validations bloquantes + 12 PV post
- `POST /api/resets/target` / `/waf` / `/lab`
- `GET /api/resets/status` — état cohérent avec environnement réel

**Fail-closed** : tout échec de PV-1 à PV-12 → `EnvStatus.status = 'needs-verification'`.
Nouveaux runs bloqués jusqu'à résolution manuelle + `verify_integrity` PASS.

### CLI adapter switch (T-05-D)

```bash
waf-playground adapter switch <adapter_type>
# → docker compose up -d --pull never --no-build waf
# JAMAIS docker compose restart
```

Raison : `restart` ignore les changements de `env_file`/`.waf-adapter.env`.

---

## Décisions applicables

| ID | Contenu |
|----|---------|
| D-31 | Runner LOT-05 : basé sur T-04-H, ajout Bearer token + idempotence résultats |
| D-32 | Catalogue validé humainement avant exécution réelle (ne bloque pas T-05-A/C/D/E) |
| D-33 | Machine d'état Run : INTERRUPTED non reprisable automatiquement |
| D-34 | Watchdog N1+N2 conjoints : N1 arrête VM sur FAILED, jamais de redémarrage auto |
| D-35 | Pas de réutilisation des tables LOT-02 (Campaign, Adapter…) si contrat différent |
| D-36 | CLI orchestration : `docker compose up -d --pull never --no-build waf` pour bascule adaptateur |
| D-37 | Bearer token `RUNNER_API_TOKEN` sur tous les endpoints runner-only |
| D-38 | LabResetService : 3 rôles, fail-closed PV-1 à PV-12, `needs-verification` sur échec |

---

## Contraintes non négociables

1. **Sécurité runner (T-05-E).** `ALLOWED_HOSTS` whitelist. DNS résolu uniquement vers IP
   privées (RFC 1918). Variables `HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY` explicitement ignorées
   avant chaque requête. TLS : `verify=CA_BUNDLE` strict, jamais `verify=False`.

2. **Offline strict.** Aucun `docker pull` ni pull implicite dans le code LOT-05.
   CLI et LabResetService utilisent `--pull never --no-build`.

3. **Watchdog : jamais de redémarrage automatique VM.** `should_stop_vm(state)` retourne `True`
   uniquement pour `FAILED`. `_stop_vm()` arrête, ne redémarre jamais.

4. **Trame heartbeat (T-05-F).** 26 octets. Magic `WAF` (3 octets). CRC-16/CCITT sur les 23
   premiers octets. Toute trame invalide (taille, magic, CRC) → rejet immédiat.

5. **Fail-closed (T-05-I).** Tout échec de post-validation → `needs-verification`. Pas de mode
   dégradé, pas de `--force`, pas de bypass.

6. **TDD RED/GREEN/REFACTOR.** Tests `requires_vm` marqués explicitement. Pas de simulation d'un
   résultat non exécuté. Les 4 tests `requires_vm` (Q-WD-C1/C2/C5/C7) sont skippés en CI.

7. **DEV-001.** 1 agent actif à la fois. Cette revue est lecture seule uniquement.

---

## Hors périmètre — ne pas toucher ni décider seul

- `AGENTS.md`, `CLAUDE.md`, `PROGRESS.md`, `INTERFACE-CONTRACT.md`
- `WAF-Playground-Specifications/docs/governance/*`
- Tout le code LOT-04 (`tests/lot04/`, `waf/`, `collecteur/`)
- Frontend (`src/frontend/`, `Dockerfile.frontend-nginx`)
- Tables LOT-02 : `Campaign`, `CampaignRun`, `Adapter`, `WafInstance`, `ConfigurationSnapshot`
- `learning/` (ateliers pédagogiques)
- `offline/` (bundles, npm-cache)

---

## Questions ouvertes — escalader si elles émergent

1. Si Codex identifie une divergence entre l'implémentation et une décision D-31 à D-38 : signaler
   dans l'avis CI-04 (Révision requise) avant de proposer une correction.
2. Si un critère C-05 est non couvert par les tests statiques mais nécessite la VM : le noter dans
   "Ce qui n'a pas été vérifié" de l'avis CI-04. Ne pas bloquer le verdict DONE pour les critères
   VM-only déjà marqués `requires_vm`.

---

## Vérifications faites par Claude Code (agent sortant)

- Suite complète `tests/` : 566 PASS / 4 skipped / 0 FAIL. Exécutée sur `d577bd9`.
- Suite `tests/lot05/` : 151 PASS / 4 skipped (`requires_vm`).
- Suite `tests/lot04/` : 250 PASS. Non-régression C-04 confirmée (T-05-G / T-NR-1 + T-NR-2).
- `tests/security/test_security.py` : PASS complet (dont `test_no_dangerous_subprocess_in_backend`).
- Syntaxe bash `check_isolation_lot05.sh` : `bash -n` PASS.
- `PROGRESS.md` mis à jour avec résumé complet LOT-05.
- Pas de secrets dans les fichiers commités (tokens, clés, mots de passe).
- Pas de `--pull` / `docker pull` dans le code LOT-05.
- Pas de `verify=False` dans `runner_lot05.py`.
- Pas de `docker compose restart` dans CLI ni dans `lab_reset_service.py`.
- Pas de `subprocess` dans `src/backend/` (vérifié par grep et par test statique PASS).
- `LabResetService.__init__` accepte `docker_runner=None` ; comportement fail-closed vérifié manuellement.

---

## Ce qui reste à faire (hors périmètre de cette revue)

Les points suivants sont postérieurs à la revue Codex et ne font pas partie de sa mission :

1. Mesures CPU/RAM/I/O sur VM réelle — profil Minimal (2 vCPU / 3,8 Go) et Recommandé
   (4 vCPU / 8 Go). Ces mesures alimentent C-05 ET ADR-001 §7.2 (recommandations ressources
   dans le guide d'installation, visibles par l'apprenant).
2. Qualification VM : exécution `check_isolation_lot05.sh` G11-G18 sur VM avec
   docker-compose lot-05 actif.
3. Watchdog conjoint VM : Q-WD-C1 à Q-WD-C9 (Q-WD-C7 nécessite `VBoxManage showvminfo`).
4. Validation humaine du catalogue (D-32) — avant toute exécution réelle des 15 scénarios.
5. Accord humain C-05.

---

## Critères de qualification — ce que la revue doit vérifier

### T-05-A — Validateur scénarios

| # | Critère | Vérifiable par |
|---|---------|----------------|
| A1 | ID regex `^WAF-[A-Z]+-[0-9]+$` appliqué, ID invalide → `ScenarioValidationError` | `models.py` field_validator |
| A2 | `extra='forbid'` sur tous les modèles Pydantic | `models.py` Config |
| A3 | `yaml.safe_load` uniquement (jamais `yaml.load`) | `validator.py` |
| A4 | `request.path` : refus si `://` présent, refus si ne commence pas par `/` | `models.py` |
| A5 | Fixture : détection `exec(`, `eval(`, `__import__`, `subprocess.`, `os.system(` | `models.py` `_check_fixture_values` |
| A6 | Doublon IDs → `CatalogueDuplicateIdError` | `validator.py` `load_catalogue` |
| A7 | `ResultEnum` accepte exactement : `detected`, `blocked`, `allowed`, `unknown`, `not_applicable`, `unsupported` | `models.py` |
| A8 | 13 tests TDD couvrant les cas positifs et négatifs ci-dessus | `test_scenario_validator.py` |

### T-05-B — Catalogue 15 scénarios

| # | Critère | Vérifiable par |
|---|---------|----------------|
| B1 | 15 fichiers présents : WAF-NORM-001/002/003, WAF-SQLI-001/002/003, WAF-XSS-001/002, WAF-PATH-001/002, WAF-BENIGN-001/002/003, WAF-AMBIG-001/002 | `ls docs/scenarios/` |
| B2 | Chaque fichier passe `load_scenario()` sans erreur | `test_catalogue.py` T-CAT-1 |
| B3 | Pas d'URL absolue dans `request.path` | `test_catalogue.py` T-CAT-5 |
| B4 | WAF-SQLI-003 : au moins 1 profil avec `result: unknown` | `test_catalogue.py` T-CAT-6 |
| B5 | WAF-BENIGN-001/002/003 : tous les profils avec `result: allowed` | `test_catalogue.py` T-CAT-7 |
| B6 | Classifications `malicious`, `benign`, `ambiguous` toutes présentes | `test_catalogue.py` T-CAT-4 |

### T-05-C — API Experiments/Runs

| # | Critère | Vérifiable par |
|---|---------|----------------|
| C1 | Bearer token `RUNNER_API_TOKEN` appliqué sur `/api/jobs`, `/api/runs/{id}/adapter-ready`, `/api/runs/{id}/interrupt` | `experiments.py` |
| C2 | Token absent ou invalide → `401` | `test_api_experiments.py` |
| C3 | Réservation atomique `GET /api/jobs` : double réservation impossible | `experiment_repository.py` ou `experiments.py` |
| C4 | `UniqueConstraint(run_id, execution_id)` sur `ScenarioResult` | `models.py` |
| C5 | `POST /api/runs/{id}/interrupt` : RUNNING → INTERRUPTED, résultats partiels conservés, 409 sur état terminal | `experiments.py` |
| C6 | `RunSnapshot` créé à `ADAPTER_READY`, champs obligatoires présents | `models.py` + `experiments.py` |
| C7 | Lancement run sans Watchdog HEALTHY ou isolation non qualifiée → rejet | `experiments.py` |
| C8 | Expiration réservation → retour ADAPTER_READY | `experiments.py` ou settings |

### T-05-D — CLI orchestration

| # | Critère | Vérifiable par |
|---|---------|----------------|
| D1 | `adapter switch` utilise `docker compose up -d --pull never --no-build waf` | `cli/main.py` |
| D2 | Pas de `docker compose restart` dans CLI | grep `cli/main.py` |
| D3 | Mode `--dry-run` présent | `cli/main.py` |
| D4 | Tests CLI couvrent dry-run et échec healthcheck WAF → erreur bloquante | `test_cli_orchestration.py` |

### T-05-E — Runner

| # | Critère | Vérifiable par |
|---|---------|----------------|
| E1 | `ALLOWED_HOSTS` whitelist présente | `runner_lot05.py` |
| E2 | DNS IP validé : uniquement RFC 1918 | `runner_lot05.py` |
| E3 | `HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY` explicitement ignorés | `runner_lot05.py` |
| E4 | TLS `verify=CA_BUNDLE` strict, jamais `verify=False` | `runner_lot05.py` |
| E5 | `infer_waf_decision()` : 403/406→blocked, 200→allowed, sinon unknown | `runner_lot05.py` |
| E6 | Tests destinations interdites → refus ; proxys ENV ignorés ; DNS hors réseau → refus | `test_runner_lot05.py` |

### T-05-F — Watchdog N1

| # | Critère | Vérifiable par |
|---|---------|----------------|
| F1 | `parse_heartbeat_frame(data)` : valide magic `WAF`, taille 26, CRC-16/CCITT | `watchdog_host.py` |
| F2 | Trame invalide → rejet (taille, magic, CRC) | `test_watchdog_conjoint.py` |
| F3 | `check_heartbeat_freshness` : `multiplier=3` par défaut | `watchdog_host.py` |
| F4 | `should_stop_vm(state)` : True uniquement pour `FAILED` | `watchdog_host.py` |
| F5 | `_stop_vm()` : arrête uniquement, jamais de redémarrage | `watchdog_host.py` |
| F6 | 28 tests statiques PASS ; 4 `@pytest.mark.requires_vm` skipped | `test_watchdog_conjoint.py` |

### T-05-H — Scripts VM

| # | Critère | Vérifiable par |
|---|---------|----------------|
| H1 | `check_isolation_lot05.sh` : contrôles G11 à G18 présents | lecture script |
| H2 | Syntaxe bash `bash -n` PASS | `test_lot05_scripts.py` |
| H3 | Structure `log_pass`/`log_fail`/`log_indet` cohérente avec LOT-04 | grep script |

### T-05-I — LabCheckpoint + LabResetService

| # | Critère | Vérifiable par |
|---|---------|----------------|
| I1 | 3 rôles : `factory`, `instructor`, `user` | `models.py` LabCheckpoint |
| I2 | `protected=True` bloque la suppression de `factory` et `instructor` | `lab_reset_service.py` ou `checkpoints.py` |
| I3 | 6 pré-validations bloquantes avant toute action | `lab_reset_service.py` |
| I4 | 12 post-validations PV-1 à PV-12 nommées et indépendantes | `lab_reset_service.py` |
| I5 | Échec PV → `EnvStatus = needs-verification`, nouveaux runs bloqués | `lab_reset_service.py` |
| I6 | Reset WAF même adaptateur → `reload_config()` SDK | `lab_reset_service.py` |
| I7 | Reset WAF adaptateur différent → `docker compose up -d --pull never --no-build waf` via `docker_runner` injecté (D-36 : CLI orchestre, pas l'API backend) | `lab_reset_service.py` |
| I7b | `LabResetService(docker_runner=None)` : hors dry-run + changement adaptateur → `LabResetError` (fail-closed, pas de subprocess) | `lab_reset_service.py` |
| I7c | Aucun `import subprocess` ni `subprocess.run` dans `src/backend/` | test statique + grep |
| I8 | Pas de `docker pull` ni pull implicite | grep `lab_reset_service.py` |
| I9 | Corpus hash incohérent → restauration bloquée | `lab_reset_service.py` |
| I10 | 26 tests couvrant les critères ci-dessus | `test_checkpoints.py` |

### T-05-G — Non-régression

| # | Critère | Vérifiable par |
|---|---------|----------------|
| G1 | Suite LOT-04 : returncode 0 (T-NR-1) | `test_non_regression_lot04.py` |
| G2 | PASS LOT-04 >= 250, référence C-04 explicite | `test_non_regression_lot04.py` constantes |

### Vérifications additionnelles — DI docker_runner (commit d577bd9)

La correction d577bd9 introduit l'injection de dépendances pour les opérations Docker dans `LabResetService`. Codex vérifie les points suivants lors de sa relecture :

| # | Critère | Vérifiable par |
|---|---------|----------------|
| S1 | D-36 respecté : aucune exécution directe ou indirecte de commandes Docker depuis l'API backend (`src/backend/`) | grep récursif `subprocess`, `os.system`, `docker` dans `src/backend/` |
| S2 | Pas de Docker socket ni de privilèges Docker équivalents accessibles au backend (pas de `/var/run/docker.sock` dans le code backend) | grep `docker.sock` dans `src/backend/` |
| S3 | Pas de contournement du test statique par déplacement ou encapsulation : la suppression de `subprocess` est structurelle (DI), pas cosmétique | lire `lab_reset_service.py` en entier |
| S4 | Fail-closed : `LabResetService(docker_runner=None)` hors dry-run + adaptateur différent → `LabResetError`, pas de poursuite silencieuse | `lab_reset_service.py` branche `if self._docker_runner is None` |
| S5 | Validation des opérations Docker autorisées par la CLI : `adapter switch` utilise uniquement `docker compose up -d --pull never --no-build waf` — aucun argument issu de l'entrée utilisateur injecté dans la commande | `cli/main.py` construction de la liste de commande |
| S6 | Pas d'injection de commandes : la liste `cmd` passée à `docker_runner` est toujours une liste de littéraux, jamais construite par interpolation de chaîne sur des données utilisateur | `lab_reset_service.py` + `cli/main.py` |
| S7 | Pas de reset partiel ou de mutation incohérente lorsque `LabResetError` est levée dans `restore_checkpoint` : `EnvStatus` passe à `needs-verification` et aucune donnée incohérente n'est persistée | `lab_reset_service.py` bloc `except` de `restore_checkpoint` |
| S8 | Garanties D-38 intactes : 6 pré-validations bloquantes, 12 PV post, `needs-verification` sur échec, runs bloqués jusqu'à résolution | `lab_reset_service.py` `_pre_validate` + `verify_integrity` |
| S9 | Non-régression mécanismes sécurité/isolation : `test_no_dangerous_subprocess_in_backend` PASS, `test_security.py` complet PASS | `tests/security/test_security.py` |
| S10 | Fonctionnalités de reset opérationnelles via les interfaces autorisées : `reset_target`, `reset_waf` (même adaptateur), `restore_checkpoint`, `reset_lab`, `verify_integrity` PASS en dry-run | `tests/lot05/test_checkpoints.py` (27 tests PASS) |
| S11 | 4 tests skipped identifiés et justifiés : Q-WD-C1, Q-WD-C2, Q-WD-C5, Q-WD-C7 — marqués `@pytest.mark.requires_vm`, nécessitent VBoxManage ou Docker réel sur VM | `tests/lot05/test_watchdog_conjoint.py` |

---

**Commandes de vérification recommandées :**

```bash
# Depuis la racine du projet
git log --oneline -3                   # doit afficher d577bd9 en tête
git diff --stat HEAD~1                 # 1 fichier, lab_reset_service.py

# Validateur
grep -n "extra.*forbid\|safe_load\|ALLOWED_HOSTS\|verify=False\|_check_fixture\|CRC" \
  src/scenario_validator/models.py \
  src/scenario_validator/validator.py \
  runner/runner_lot05.py \
  infra/watchdog-host/watchdog_host.py

# Contrats non négociables
grep -rn "docker.*restart" src/cli/main.py src/backend/domain/lab_reset_service.py
grep -rn "verify=False\|--pull\|docker pull" runner/runner_lot05.py src/backend/domain/lab_reset_service.py src/cli/main.py
grep -n "HTTP_PROXY\|HTTPS_PROXY\|ALL_PROXY" runner/runner_lot05.py

# Bearer token
grep -n "RUNNER_API_TOKEN\|Bearer\|401" src/backend/api/routers/experiments.py

# Catalogue
ls docs/scenarios/ | wc -l                           # doit afficher 15
grep -l "result: unknown" docs/scenarios/*.yaml       # au moins WAF-SQLI-003, WAF-AMBIG-*
grep "result: allowed" docs/scenarios/WAF-BENIGN-*.yaml | wc -l  # 3 × nb de profils

# Tests
src/.venv/bin/pytest tests/lot05/ -q --tb=no          # 151 passed, 4 skipped
src/.venv/bin/pytest tests/lot04/ -q --tb=no          # 250 passed
src/.venv/bin/pytest tests/security/ -q --tb=no       # passed (dont test_no_dangerous_subprocess_in_backend)
src/.venv/bin/pytest tests/ -q --tb=no                # 566 passed, 4 skipped

# Vérifications DI docker_runner (commit d577bd9)
grep -rn "subprocess\|os\.system" src/backend/        # aucun résultat attendu
grep -n "docker_runner" src/backend/domain/lab_reset_service.py  # doit apparaître dans __init__ et reset_waf
grep -n "docker\.sock\|/var/run/docker" src/backend/  # aucun résultat attendu
```
