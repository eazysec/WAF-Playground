# Relais Claude Code → Codex — LOT-05 · Revue CI-04 (6e passe)

## Référence

- Lot / chantier : LOT-05
- Branche : `lot-05`
- SHA précédent (avis CI-04 passe 5 « Révision requise ») : `f77e138`
- SHA livré (corrections appliquées) : `bed5b39`
- Date : 2026-12-14

> **Note état Git.** Branche `lot-05`, SHA `bed5b39`. Vérifier avant de lire : `git status && git log --oneline -5`
>
> **Historique des commits LOT-05 :**
> - `9d91283` — corrections post-revue CI-04 passe 3 (161 PASS / 4 skipped)
> - `f77e138` — corrections post-revue CI-04 passe 4 (164 PASS / 4 skipped)
> - `1fed371` — docs : handoff CI-04 passe 5
> - `bed5b39` — corrections post-revue CI-04 passe 5, 5 points résolus (167 PASS / 4 skipped)

---

## Mission autorisée

**Revue CI-04 6e passe uniquement.** Aucune modification, aucun commit.

Codex vérifie que les 5 points de l'avis CI-04 passe 5 « Révision requise » sont désormais résolus et
rend un avis final :

- Verdict **DONE** si tous les critères T-05-A à T-05-I + corrections CI-04 sont satisfaits.
- **Révision requise** si un point corrigé est encore non conforme, avec constat vérifiable.
- **Contradiction bloquante** si un arbitrage humain est nécessaire.

---

## Corrections apportées — points de l'avis CI-04 passe 5

### C1-C2 · Admission

| Fichier | Correction |
|---------|-----------|
| `src/backend/api/routers/experiments.py` — `run_adapter_ready()` | Bloc `except (ValueError, TypeError)` : retourne 503 (plus de `pass`) — timestamp illisible = preuve invalide |
| `src/backend/api/routers/experiments.py` — `poll_jobs()` | Remplace `get_env_status()` par `get_env_status_row()` + contrôle fraîcheur (`MAX_ENV_STATUS_AGE_SECONDS`) + 503 sur timestamp invalide |

Nouveaux tests : `test_adapter_ready_malformed_timestamp_returns_503`, `test_get_jobs_stale_env_status_returns_503`.

### C3 · Restauration

| Fichier | Correction |
|---------|-----------|
| `src/cli/main.py` — `checkpoint_save()` | `target_image_digest` ← `TARGET_IMAGE_DIGEST` (env var cible) ; `waf_image_digest` ← `WAF_IMAGE_DIGEST` (env var WAF) : 2 digests distincts |
| `src/waf_sdk/adapters/modsecurity.py` — `config_apply()` | Vérifie `snap_data.get("adapter_type")` contre `self.ADAPTER_TYPE` avant sonde `/health` |
| `src/waf_sdk/adapters/coraza.py` — `config_apply()` | Même correction |
| `src/backend/domain/lab_reset_service.py` — `verify_integrity()` | PV-2 : sonde HTTP réelle en production (`GET {TARGET_URL}/health` via httpx) |
| `src/backend/domain/lab_reset_service.py` — `verify_integrity()` | PV-7, PV-9, PV-11, PV-12 : env var autorisée en production (retrait du blocage systématique `_production_mode`) ; valeur par défaut reste FAIL |

### C4-C5 · Profil livré et alerte N1

| Fichier | Correction |
|---------|-----------|
| `docker-compose.lot-05.yml` | Service `backend` : `WATCHDOG_ALERT_TOKEN=${WATCHDOG_ALERT_TOKEN:-}` injecté |
| `docker-compose.lot-05.yml` | Service `backend` : réseau `waf-lab-ingress` ajouté — permet la sonde `GET {WAF_URL}/health` depuis le backend |
| `docker-compose.lot-05.yml` | Commentaire architecture : frontière TLS documentée (nginx termine TLS, proxy_pass HTTP interne vers `backend:8000`, déviation D-37 à valider humain) |
| `infra/watchdog-host/watchdog_host.py` — `run()` | `_notify_backend_stop_failed()` protégée par `try/except` dans les 2 handlers — `sys.exit(2)` garanti même si la notification lève une exception |

Nouveau test : `test_watchdog_pipe_not_found_exit2_even_if_notify_raises` — `sys.exit(2)` même si `_notify_backend_stop_failed` lève une exception.

### C6 · Bascule CLI

| Fichier | Correction |
|---------|-----------|
| `src/cli/main.py` — `adapter_switch()` | Lit `activeRuns` (camelCase, conforme au `alias_generator=to_camel` du schéma) |
| `src/cli/main.py` — `adapter_switch()` | Bloque si champ `activeRuns` absent (au lieu de défaut 0) |
| `src/backend/api/routers/checkpoints.py` — `GET /api/waf/health` | Inclut `adapter_type: os.environ.get("WAF_ADAPTER_TYPE", "")` dans la réponse |
| `src/cli/main.py` — `adapter_switch()` | Vérifie post-compose : `adapter_type` retourné par `/api/waf/health` = adaptateur demandé |
| `tests/lot05/test_cli_orchestration.py` | Mocks corrigés : `active_runs` → `activeRuns` |

### G13-4 · Preuve d'interruption

| Fichier | Correction |
|---------|-----------|
| `infra/checks/check_isolation_lot05.sh` | Après GET /api/jobs : vérifie que `run_id` retourné = `G13_RUN_ID` (run témoin) |
| `infra/checks/check_isolation_lot05.sh` | Après interrupt : vérifie que la réponse contient `status=INTERRUPTED` |
| `infra/checks/check_isolation_lot05.sh` | log_pass uniquement si `run_id` + `status=INTERRUPTED` confirmés sur le même run |

---

## Vérifications faites par Claude Code (agent sortant)

- Suite complète `tests/lot05/` : **167 PASS** / 4 skipped (`requires_vm`). Exécutée sur `bed5b39`.

---

## Commandes de vérification recommandées

```bash
# Depuis la racine du projet
git log --oneline -4   # bed5b39 doit être en tête

# C1-C2 — except bloquant + fraîcheur dans poll_jobs
grep -n "ValueError, TypeError\|_MAX_ENV_AGE_JOBS\|get_env_status_row" \
  src/backend/api/routers/experiments.py | head -15

# C3 — checkpoint_save : 2 digests distincts
grep -n "target_image_digest\|waf_image_digest\|TARGET_IMAGE_DIGEST\|WAF_IMAGE_DIGEST" \
  src/cli/main.py | head -10

# C3 — config_apply : vérification snap_data.adapter_type
grep -n "expected_adapter\|ADAPTER_TYPE\|snap_adapter_verified" \
  src/waf_sdk/adapters/modsecurity.py \
  src/waf_sdk/adapters/coraza.py | head -10

# C3 — PV-2 sonde réelle, PV-7/9/11/12 débloqués
grep -n "_target_url\|_httpx2\|PV_7_RESULT\|PV_9_RESULT\|PV_11_RESULT\|PV_12_RESULT" \
  src/backend/domain/lab_reset_service.py | head -15

# C4-C5 — WATCHDOG_ALERT_TOKEN + waf-lab-ingress dans backend
grep -n "WATCHDOG_ALERT_TOKEN\|waf-lab-ingress\|TLS" docker-compose.lot-05.yml | head -10

# C5 — _notify_backend_stop_failed protégée
grep -n "notify_backend\|try\|except\|sys.exit" \
  infra/watchdog-host/watchdog_host.py | tail -20

# C6 — activeRuns + adapter_type dans /api/waf/health
grep -n "activeRuns\|active_runs\|adapter_type" \
  src/cli/main.py \
  src/backend/api/routers/checkpoints.py | head -15

# G13-4 — vérification run_id + INTERRUPTED
grep -n "G13_4_JOB_ID\|INTERRUPTED\|run témoin" \
  infra/checks/check_isolation_lot05.sh | head -10

# Tests
src/.venv/bin/pytest tests/lot05/ -q --tb=no    # 167 passed, 4 skipped
```

---

## Points ouverts signalés pour validation humaine

### Frontière TLS (D-37)

D-37 prescrit un cert serveur côté backend. L'implémentation actuelle :
- nginx-frontend termine TLS (port 443, cert frontend)
- nginx → backend : HTTP interne sur `waf-lab-management` (Docker bridge isolé)

Cette déviation est documentée dans `docker-compose.lot-05.yml` (commentaire) et dans `infra/frontend-nginx/nginx.conf.template` (L73-74). Le réseau interne Docker atténue le risque mais ne satisfait pas littéralement D-37.

**Action requise :** validation humaine (C-05 ou ADR dédié) sur cette frontière.

---

## Ce qui reste à faire (hors périmètre de cette revue)

1. Qualification VM : `check_isolation_lot05.sh` G11-G18 sur VM avec docker-compose lot-05 actif.
2. Watchdog conjoint VM : Q-WD-C1 à Q-WD-C9.
3. Mesures CPU/RAM/I/O sur VM réelle (C-05, ADR-001 §7.2).
4. Validation humaine du catalogue (D-32).
5. Accord humain C-05 (dont validation frontière TLS D-37).

---

**DEV-001.** 1 agent actif à la fois. Cette revue est lecture seule uniquement.
