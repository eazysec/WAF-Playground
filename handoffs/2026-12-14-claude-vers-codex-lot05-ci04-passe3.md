# Relais Claude Code → Codex — LOT-05 · Revue CI-04 (3e passe)

## Référence

- Lot / chantier : LOT-05
- Branche : `lot-05`
- SHA précédent (avis CI-04 passe 2 « Révision requise ») : `f1576dc`
- SHA livré (corrections appliquées) : `cbc42c7`
- Date : 2026-12-14

> **Note état Git.** Branche `lot-05`, SHA `cbc42c7`. Le dépôt est propre (`git status`
> retourne "nothing to commit"). Vérifier avant de lire : `git status && git log --oneline -5`
>
> **Historique des commits LOT-05 :**
> - `c574dd7` — implémentation complète LOT-05 (401 PASS / 4 skipped)
> - `d577bd9` — fix DI docker_runner dans LabResetService, subprocess hors backend (D-36)
> - `f1576dc` — corrections post-revue CI-04 passe 1, 6 points résolus (406 PASS / 4 skipped)
> - `cbc42c7` — corrections post-revue CI-04 passe 2, 6 points résolus (158 PASS lot05 / 4 skipped)

---

## Mission autorisée

**Revue CI-04 3e passe uniquement.** Aucune modification, aucun commit.

Codex vérifie que les 6 points de l'avis CI-04 passe 2 « Révision requise » sont désormais résolus et
rend un avis final :

- Verdict **DONE** si tous les critères T-05-A à T-05-I + corrections CI-04 sont satisfaits.
- **Révision requise** si un point corrigé est encore non conforme, avec constat vérifiable.
- **Contradiction bloquante** si un arbitrage humain est nécessaire.

---

## Corrections apportées — points de l'avis CI-04 passe 2

### Point C1 — adapter-ready : rejet PENDING uniquement

| Fichier | Correction |
|---------|-----------|
| `src/backend/api/routers/experiments.py` — `run_adapter_ready()` | `if current.status != "PENDING": return 409` — tout état non-PENDING est rejeté, pas seulement les états terminaux |

Nouveau test : `test_adapter_ready_non_pending_returns_409` dans `test_api_experiments.py` — appelle adapter-ready une 2e fois quand le run est déjà `ADAPTER_READY` → 409.

### Point C2 — poll_jobs : re-vérification env_status par itération

| Fichier | Correction |
|---------|-----------|
| `src/backend/api/routers/experiments.py` — `poll_jobs()` | `env_status` re-lu depuis la DB à chaque tour de la boucle long-poll (`while True:`), pas seulement à l'entrée de la fonction |

### Point C3 — LabResetService : UnsupportedOperationError, fail-closed, PV defaults FAIL

| Fichier | Correction |
|---------|-----------|
| `src/backend/domain/lab_reset_service.py` — `_reload_waf_config_via_sdk()` | Catch `Exception` + vérifier `type(exc).__name__ in ("NotImplementedError", "UnsupportedOperationError")` |
| `src/backend/domain/lab_reset_service.py` — `_pre_validate()` | `SCENARIO_CORPUS_HASH`, `TARGET_IMAGE_DIGEST` et `WAF_IMAGE_DIGEST` requis ; absence → `LabResetError` (fail-closed) |
| `src/backend/domain/lab_reset_service.py` — `verify_integrity()` | PV-1, 2, 7, 9, 11, 12 : `os.environ.get("PV_X_RESULT", "FAIL")` — défaut FAIL (fail-secure) |

Tests mis à jour : `test_restore_checkpoint_ok`, `test_reset_lab_correct_token`, `test_verify_integrity_pass_on_healthy_env`, `test_verify_integrity_resolution_liberates`, `test_restore_blocked_if_running` — ajout des 3 env vars pré-validate + PV env vars dans les fixtures.

### Point C4 — Runner : trust_env=False

| Fichier | Correction |
|---------|-----------|
| `runner/runner_lot05.py` — `_make_secure_client()` | `httpx.Client(..., trust_env=False)` — bloque la lecture des proxies depuis les variables d'environnement |

### Point C5 — Watchdog : FileNotFoundError et Exception générique

| Fichier | Correction |
|---------|-----------|
| `infra/watchdog-host/watchdog_host.py` — `run()` | `FileNotFoundError` → `self._do_stop_vm("pipe-indisponible")` au lieu d'un simple log |
| `infra/watchdog-host/watchdog_host.py` — `run()` | `except Exception` générique → `self._do_stop_vm("erreur-fatale-boucle")` |

### Point C6 — CLI : pre-flight + healthcheck post-compose

| Fichier | Correction |
|---------|-----------|
| `src/cli/main.py` — `adapter_switch()` | Avant toute mutation : `GET /api/resets/status` → abort avec exit code 1 si `status != "healthy"` |
| `src/cli/main.py` — `adapter_switch()` | Après `docker compose up` : `GET /api/adapters` pour vérifier que le WAF est accessible |

Nouveau test : `test_adapter_switch_bloque_si_env_needs_verification` dans `test_cli_orchestration.py` — mock `/api/resets/status` → "needs-verification" → exit_code != 0, subprocess non appelé.

Tests mis à jour : `test_adapter_switch_cree_fichier`, `test_adapter_switch_met_a_jour_fichier`, `test_adapter_switch_appelle_compose_up` — ajout du mock `httpx.get` pour `/api/resets/status` (retourne "healthy").

---

## Vérifications faites par Claude Code (agent sortant)

- Suite complète `tests/lot05/` : **158 PASS** / 4 skipped (`requires_vm`). Exécutée sur `cbc42c7`.
- Total confirmé par subprocess isolé.

---

## Commandes de vérification recommandées

```bash
# Depuis la racine du projet
git log --oneline -4   # cbc42c7 doit être en tête

# Point C1 — adapter-ready PENDING only
grep -n "PENDING\|status.*!=\|409" src/backend/api/routers/experiments.py | head -20

# Point C2 — re-check env_status dans boucle poll_jobs
grep -n "env_status\|get_env_status\|while True" src/backend/api/routers/experiments.py

# Point C3 — UnsupportedOperationError, fail-closed, PV defaults FAIL
grep -n "UnsupportedOperationError\|SCENARIO_CORPUS_HASH\|WAF_IMAGE_DIGEST\|PV_1_RESULT.*FAIL" \
  src/backend/domain/lab_reset_service.py

# Point C4 — trust_env=False
grep -n "trust_env" runner/runner_lot05.py

# Point C5 — FileNotFoundError + Exception générique → _do_stop_vm
grep -n "FileNotFoundError\|erreur-fatale-boucle\|pipe-indisponible" infra/watchdog-host/watchdog_host.py

# Point C6 — pre-flight CLI
grep -n "resets/status\|needs-verification\|api/adapters" src/cli/main.py

# Tests
src/.venv/bin/pytest tests/lot05/ -q --tb=no    # 158 passed, 4 skipped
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
