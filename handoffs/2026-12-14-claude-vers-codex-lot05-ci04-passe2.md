# Relais Claude Code → Codex — LOT-05 · Revue CI-04 (seconde passe)

## Référence

- Lot / chantier : LOT-05
- Branche : `lot-05`
- SHA précédent (avis CI-04 « Révision requise ») : `d577bd9`
- SHA livré (corrections appliquées) : `f1576dc`
- Date : 2026-12-14

> **Note état Git.** Branche `lot-05`, SHA `f1576dc`. Le dépôt est propre (`git status`
> retourne "nothing to commit"). Vérifier avant de lire : `git status && git log --oneline -5`
>
> **Historique des commits LOT-05 :**
> - `c574dd7` — implémentation complète LOT-05 (401 PASS / 4 skipped)
> - `d577bd9` — fix DI docker_runner dans LabResetService, subprocess hors backend (D-36)
> - `f1576dc` — corrections post-revue CI-04, 6 points résolus (406 PASS / 4 skipped)

---

## Mission autorisée

**Revue CI-04 seconde passe uniquement.** Aucune modification, aucun commit.

Codex vérifie que les 6 points de l'avis CI-04 « Révision requise » sont désormais résolus et
rend un avis final :

- Verdict **DONE** si tous les critères T-05-A à T-05-I + corrections CI-04 sont satisfaits.
- **Révision requise** si un point corrigé est encore non conforme, avec constat vérifiable.
- **Contradiction bloquante** si un arbitrage humain est nécessaire.

---

## Corrections apportées — points de l'avis CI-04

### Point 1 — C7/I5 : fail-secure et guard env_status

| Fichier | Correction |
|---------|-----------|
| `src/backend/infrastructure/repositories/checkpoint_repository.py` | `get_env_status()` retourne `"needs-verification"` si aucune ligne EnvStatus en DB (fail-secure, pas `"healthy"`) |
| `src/backend/api/routers/experiments.py` — `poll_jobs()` | Lecture `env_status` en début de fonction ; retourne `503` si `env_status != "healthy"` |
| `src/backend/api/routers/experiments.py` — `interrupt_run()` | 409 si `run.status != "RUNNING"` (et non seulement si état terminal) |

Nouveaux tests : `test_get_jobs_returns_503_when_env_not_healthy`, `test_interrupt_pending_run_returns_409`.
Fixtures `app_with_db` dans `test_api_experiments.py` et `test_watchdog_conjoint.py` initialisent
`env_status = "healthy"` pour préserver les tests existants.

### Point 2 — I3-I7/I9 : LabResetService

| Fichier | Correction |
|---------|-----------|
| `src/backend/domain/lab_reset_service.py` | `_reload_waf_config_via_sdk()` via `importlib` ; `NotImplementedError` → `LabResetError` (fail-closed) |
| `src/backend/domain/lab_reset_service.py` | `_pre_validate()` compare `scenario_corpus_hash` et `target_image_digest` aux env vars actuelles si définies |
| `src/backend/domain/lab_reset_service.py` | `restore_checkpoint()` appelle `verify_integrity()` après restauration ; lève `LabResetError` si au moins 1 PV échoue |
| `src/backend/domain/lab_reset_service.py` | PV-1, 2, 7, 9, 11, 12 contrôlables via `os.environ.get("PV_X_RESULT", "PASS")` pour tests négatifs |

Test : `test_get_reset_status_default_needs_verification` (défaut = `"needs-verification"`).

### Point 3 — E2-E4/D-37 : Runner sécurité + Dockerfile

| Fichier | Correction |
|---------|-----------|
| `runner/runner_lot05.py` | `127.0.0.0/8` retiré de `_PRIVATE_NETWORKS` (loopback ≠ RFC 1918) |
| `runner/runner_lot05.py` | `socket.gaierror` dans `_validate_host()` → `RuntimeError` (DNS failure = block, E2) |
| `runner/runner_lot05.py` | `backend_client` utilise `tls_verify` (et non `verify=False`) |
| `runner/Dockerfile.lot05` | Nouveau fichier ; démarre `runner_lot05.py` (et non `runner.py` du LOT-04) |

Tests mis à jour : `test_private_ip_loopback` → `False`, `test_allowed_host_dns_failure_raises`,
tous les usages `gaierror` comme valeur valide remplacés par `return_value="10.0.0.1"`.

### Point 4 — D1/D4 : CLI adapter switch

| Fichier | Correction |
|---------|-----------|
| `src/cli/main.py` | `adapter switch` appelle `subprocess.run(["docker", "compose", "up", "-d", "--pull", "never", "--no-build", "waf"])` |
| `src/cli/main.py` | `--dry-run` présent : affiche les actions sans exécuter |

Nouveaux tests : `test_adapter_switch_appelle_compose_up`, `test_adapter_switch_dry_run_pas_compose`.
Tests existants mis à jour avec `patch("cli.main.subprocess.run")`.

### Point 5 — F : Watchdog N1

| Fichier | Correction |
|---------|-----------|
| `infra/watchdog-host/watchdog_host.py` | `_startup_time = time.time()` dans `__init__` |
| `infra/watchdog-host/watchdog_host.py` | `_check_freshness()` : si `_last_heartbeat_ts is None`, compte depuis `_startup_time` → arrêt VM après `3×interval` sans aucun heartbeat |
| `infra/watchdog-host/watchdog_host.py` | `_do_stop_vm()` : `_running = False` seulement si `_stop_vm()` réussit ; si échec, réinitialise `_vm_stopped = False` pour permettre une nouvelle tentative |

### Point 6 — H (G13/G14) : Scripts VM

| Fichier | Correction |
|---------|-----------|
| `infra/checks/check_isolation_lot05.sh` | G13 : `V-05-G13-3` — crée un run PENDING, tente interrupt → vérifie 409 (démonstration de la validation d'état) |
| `infra/checks/check_isolation_lot05.sh` | G14 : `V-05-G14-3` — `GET /api/resets/status` accessible ; `V-05-G14-4` — `GET /api/jobs` retourne 503 quand env `needs-verification` |

---

## Vérifications faites par Claude Code (agent sortant)

- Suite complète `tests/lot05/` : **156 PASS** / 4 skipped (`requires_vm`). Exécutée sur `f1576dc`.
- Suite `tests/lot04/` : **250 PASS**. Non-régression C-04 confirmée (T-NR-1 + T-NR-2).
- Total `tests/` : **406 PASS** / 4 skipped / 0 FAIL.
- Syntaxe bash `check_isolation_lot05.sh` : `bash -n` PASS.
- Pas de `subprocess` dans `src/backend/` (test statique `test_no_dangerous_subprocess_in_backend` PASS).
- Pas de `verify=False` dans `runner_lot05.py`.
- Pas de `docker compose restart` dans CLI ni LabResetService.
- `run_repository.py` : `config_data` stocké comme chaîne JSON (Text), pas comme dict.

---

## Commandes de vérification recommandées

```bash
# Depuis la racine du projet
git log --oneline -4   # f1576dc doit être en tête

# Point 1 — fail-secure + guard
grep -n "needs-verification\|env_status\|503" \
  src/backend/infrastructure/repositories/checkpoint_repository.py \
  src/backend/api/routers/experiments.py

# Point 2 — LabResetService
grep -n "reload_waf_config_via_sdk\|verify_integrity\|PV_1_RESULT\|PV_2_RESULT" \
  src/backend/domain/lab_reset_service.py

# Point 3 — Runner + Dockerfile
grep -n "127\|gaierror\|RuntimeError\|_PRIVATE_NETWORKS" runner/runner_lot05.py
cat runner/Dockerfile.lot05 | grep CMD

# Point 4 — CLI compose up
grep -n "subprocess\|compose up\|dry.run" src/cli/main.py

# Point 5 — Watchdog
grep -n "_startup_time\|_vm_stopped\|_running" infra/watchdog-host/watchdog_host.py

# Point 6 — Scripts
grep -n "V-05-G13-3\|V-05-G14-3\|V-05-G14-4" infra/checks/check_isolation_lot05.sh

# Tests
src/.venv/bin/pytest tests/lot05/ -q --tb=no    # 156 passed, 4 skipped
src/.venv/bin/pytest tests/lot04/ -q --tb=no    # 250 passed
src/.venv/bin/pytest tests/security/ -q --tb=no # passed

# Vérifications DI docker_runner (inchangé depuis d577bd9)
grep -rn "subprocess\|os\.system" src/backend/   # aucun résultat attendu
```

---

## Contrat d'interface applicatif (inchangé)

Voir handoff `2026-12-14-claude-vers-codex-lot05-ci04.md` section « Contrat d'interface applicatif »
et critères de qualification T-05-A à T-05-I. Ces critères restent identiques ; la présente seconde
passe vérifie spécifiquement que les 6 points de l'avis CI-04 sont résolus sans régressions.

---

## Ce qui reste à faire (hors périmètre de cette revue)

1. Qualification VM : `check_isolation_lot05.sh` G11-G18 sur VM avec docker-compose lot-05 actif.
2. Watchdog conjoint VM : Q-WD-C1 à Q-WD-C9.
3. Mesures CPU/RAM/I/O sur VM réelle (C-05, ADR-001 §7.2).
4. Validation humaine du catalogue (D-32).
5. Accord humain C-05.

---

**DEV-001.** 1 agent actif à la fois. Cette revue est lecture seule uniquement.
