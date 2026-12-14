# Relais Claude Code → Codex — LOT-05 · Revue CI-04 (5e passe)

## Référence

- Lot / chantier : LOT-05
- Branche : `lot-05`
- SHA précédent (avis CI-04 passe 4 « Révision requise ») : `9d91283`
- SHA livré (corrections appliquées) : `f77e138`
- Date : 2026-12-14

> **Note état Git.** Branche `lot-05`, SHA `f77e138`. Vérifier avant de lire : `git status && git log --oneline -5`
>
> **Historique des commits LOT-05 :**
> - `c574dd7` — implémentation complète LOT-05 (401 PASS / 4 skipped)
> - `d577bd9` — fix DI docker_runner dans LabResetService, subprocess hors backend (D-36)
> - `f1576dc` — corrections post-revue CI-04 passe 1, 6 points résolus (406 PASS / 4 skipped)
> - `cbc42c7` — corrections post-revue CI-04 passe 2, 6 points C1-C6 résolus (158 PASS / 4 skipped)
> - `9d91283` — corrections post-revue CI-04 passe 3, 6 points C1-C6/G résolus (161 PASS / 4 skipped)
> - `f77e138` — corrections post-revue CI-04 passe 4, 6 points C1-C6/G résolus (164 PASS / 4 skipped)

---

## Mission autorisée

**Revue CI-04 5e passe uniquement.** Aucune modification, aucun commit.

Codex vérifie que les 6 points de l'avis CI-04 passe 4 « Révision requise » sont désormais résolus et
rend un avis final :

- Verdict **DONE** si tous les critères T-05-A à T-05-I + corrections CI-04 sont satisfaits.
- **Révision requise** si un point corrigé est encore non conforme, avec constat vérifiable.
- **Contradiction bloquante** si un arbitrage humain est nécessaire.

---

## Corrections apportées — points de l'avis CI-04 passe 4

### C1-C2 · Admission et snapshot

| Fichier | Correction |
|---------|-----------|
| `src/backend/api/routers/experiments.py` — `run_adapter_ready()` | Freshness check : `env_row.updated_at` parsé, âge comparé à `MAX_ENV_STATUS_AGE_SECONDS` (défaut 300 s) → 503 si trop vieux |
| `src/backend/api/routers/experiments.py` — `run_adapter_ready()` | 6 vars requises : `WAF_IMAGE_DIGEST`, `TARGET_IMAGE_DIGEST`, `SCENARIO_CORPUS_HASH`, `WAF_ADAPTER_VERSION`, `WAF_CRS_VERSION`, `RUNTIME_PROFILE` → 422 si l'une manque |
| `src/backend/api/routers/experiments.py` | Nouveau endpoint `POST /api/watchdog/alert` : valide `X-Watchdog-Token`, pose `env_status = "needs-verification"` |
| `src/backend/infrastructure/repositories/checkpoint_repository.py` | Méthode `get_env_status_row()` retourne l'objet `EnvStatus` complet (None si absent) |
| `src/backend/infrastructure/repositories/checkpoint_repository.py` | Méthode `get_active_run_count()` : compte les runs RUNNING + ADAPTER_READY |
| `src/backend/api/schemas/checkpoints.py` | `EnvStatusResponse.active_runs: int = 0` ajouté |

Nouveaux tests : `test_adapter_ready_stale_env_status_returns_503`, fixture `app_with_db` enrichie avec `WAF_ADAPTER_VERSION`, `WAF_CRS_VERSION`, `RUNTIME_PROFILE`.

### C3 · SDK config_apply et PV-1 réel

| Fichier | Correction |
|---------|-----------|
| `src/waf_sdk/adapters/modsecurity.py` | `config_apply()` : sonde `GET {base_url}/health` via httpx ; `RuntimeError` si WAF injoignable |
| `src/waf_sdk/adapters/coraza.py` | `config_apply()` : même pattern que modsecurity |
| `src/backend/domain/lab_reset_service.py` — `verify_integrity()` | PV-1 : en mode production (`WAF_ENV=production`), sonde HTTP réelle `GET {WAF_URL}/health` via httpx au lieu de lire env var |
| `src/backend/domain/lab_reset_service.py` — `reset_waf()` | Utilise `cp.waf_image_digest` (pas `cp.target_image_digest`) ; lève `LabResetError` si absent |
| `src/backend/domain/lab_reset_service.py` — PV-8 | Utilise `cp.waf_image_digest or cp.target_image_digest` (compatibilité ascendante) |

### C4 · docker-compose.lot-05.yml

| Fichier | Correction |
|---------|-----------|
| `docker-compose.lot-05.yml` | `build.context: .` (racine du dépôt, non `runner/`) : permet `COPY offline/python-wheels/` |
| `docker-compose.lot-05.yml` | `BACKEND_URL=https://frontend-nginx:443` : runner → nginx TLS → backend (D-37) |
| `docker-compose.lot-05.yml` | Réseaux `waf-lab-management`, `waf-lab-ingress`, `waf-lab-baseline` + volume `waf-tls-lot04` |

### C5 · Watchdog N1

| Fichier | Correction |
|---------|-----------|
| `infra/watchdog-host/watchdog_host.py` | `_WATCHDOG_BACKEND_URL` / `_WATCHDOG_ALERT_TOKEN` : lus depuis env |
| `infra/watchdog-host/watchdog_host.py` — `_notify_backend_stop_failed()` | Appelle `POST {WATCHDOG_BACKEND_URL}/api/watchdog/alert` via urllib ; best-effort |
| `infra/watchdog-host/watchdog_host.py` — `run()` | Après toutes les tentatives épuisées : `log.critical(...)`, `_notify_backend_stop_failed(...)`, `sys.exit(2)` |

Nouveau test : `test_watchdog_run_pipe_not_found_all_retries_fail_exits` vérifie `SystemExit(2)`.

### C6 · CLI

| Fichier | Correction |
|---------|-----------|
| `src/cli/main.py` — `adapter_switch()` | Pré-vol : vérifie `active_runs == 0` depuis `/api/resets/status` ; abort Exit(1) si > 0 |
| `src/cli/main.py` — `adapter_switch()` | Post-compose : appelle `GET /api/waf/health` (et non `/api/adapters`) ; abort Exit(1) si échec |
| `src/backend/api/routers/checkpoints.py` | Nouveau endpoint `GET /api/waf/health` : proxy vers `{WAF_URL}/health` via httpx |

Nouveau test : `test_adapter_switch_bloque_si_runs_actifs`.

### G13-4 · Nouvelle preuve VM

| Fichier | Correction |
|---------|-----------|
| `infra/checks/check_isolation_lot05.sh` | V-05-G13-4 : transition run → RUNNING, `GET /api/jobs` retourne le run, interruption → HTTP 200 |

---

## Vérifications faites par Claude Code (agent sortant)

- Suite complète `tests/lot05/` : **164 PASS** / 4 skipped (`requires_vm`). Exécutée sur `f77e138`.

---

## Commandes de vérification recommandées

```bash
# Depuis la racine du projet
git log --oneline -4   # f77e138 doit être en tête

# C1-C2 — freshness + 6 vars requises
grep -n "MAX_ENV_STATUS_AGE\|WAF_ADAPTER_VERSION\|WAF_CRS_VERSION\|RUNTIME_PROFILE\|watchdog/alert" \
  src/backend/api/routers/experiments.py | head -20

# C1-C2 — get_env_status_row + get_active_run_count
grep -n "get_env_status_row\|get_active_run_count" \
  src/backend/infrastructure/repositories/checkpoint_repository.py

# C3 — config_apply dans modsecurity + coraza
grep -n "config_apply\|/health" \
  src/waf_sdk/adapters/modsecurity.py \
  src/waf_sdk/adapters/coraza.py | head -15

# C3 — PV-1 HTTP réel en production
grep -n "WAF_ENV\|production\|httpx\|WAF_URL.*health" \
  src/backend/domain/lab_reset_service.py | head -15

# C4 — context build + BACKEND_URL nginx
grep -n "context\|BACKEND_URL\|frontend-nginx" docker-compose.lot-05.yml

# C5 — notify + sys.exit(2)
grep -n "notify_backend\|sys.exit\|WATCHDOG_BACKEND_URL\|WATCHDOG_ALERT_TOKEN" \
  infra/watchdog-host/watchdog_host.py | head -15

# C6 — active_runs + /api/waf/health
grep -n "active_runs\|waf/health\|Exit(code=1)" src/cli/main.py | head -15

# G13-4 — nouvelle preuve
grep -n "G13-4\|G13_4\|RUNNING\|interrupt" infra/checks/check_isolation_lot05.sh | head -10

# Tests
src/.venv/bin/pytest tests/lot05/ -q --tb=no    # 164 passed, 4 skipped
```

---

## Ce qui reste à faire (hors périmètre de cette revue)

1. Qualification VM : `check_isolation_lot05.sh` G11-G18 sur VM avec docker-compose lot-05 actif.
2. Watchdog conjoint VM : Q-WD-C1 à Q-WD-C9.
3. Mesures CPU/RAM/I/O sur VM réelle (C-05, ADR-001 §7.2).
4. Validation humaine du catalogue (D-32).
5. Accord humain C-05.

---

**DEV-001.** 1 agent actif à la fois. Cette revue est lecture seule uniquement.
