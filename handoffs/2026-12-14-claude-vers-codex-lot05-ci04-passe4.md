# Relais Claude Code → Codex — LOT-05 · Revue CI-04 (4e passe)

## Référence

- Lot / chantier : LOT-05
- Branche : `lot-05`
- SHA précédent (avis CI-04 passe 3 « Révision requise ») : `cbc42c7`
- SHA livré (corrections appliquées) : `9d91283`
- Date : 2026-12-14

> **Note état Git.** Branche `lot-05`, SHA `9d91283`. Vérifier avant de lire : `git status && git log --oneline -5`
>
> **Historique des commits LOT-05 :**
> - `c574dd7` — implémentation complète LOT-05 (401 PASS / 4 skipped)
> - `d577bd9` — fix DI docker_runner dans LabResetService, subprocess hors backend (D-36)
> - `f1576dc` — corrections post-revue CI-04 passe 1, 6 points résolus (406 PASS / 4 skipped)
> - `cbc42c7` — corrections post-revue CI-04 passe 2, 6 points C1-C6 résolus (158 PASS / 4 skipped)
> - `cd3a149` — docs : handoff CI-04 passe 3
> - `9d91283` — corrections post-revue CI-04 passe 3, 6 points C1-C6/G résolus (161 PASS / 4 skipped)

---

## Mission autorisée

**Revue CI-04 4e passe uniquement.** Aucune modification, aucun commit.

Codex vérifie que les 6 points de l'avis CI-04 passe 3 « Révision requise » sont désormais résolus et
rend un avis final :

- Verdict **DONE** si tous les critères T-05-A à T-05-I + corrections CI-04 sont satisfaits.
- **Révision requise** si un point corrigé est encore non conforme, avec constat vérifiable.
- **Contradiction bloquante** si un arbitrage humain est nécessaire.

---

## Corrections apportées — points de l'avis CI-04 passe 3

### C1-C2 · Admission et snapshot

| Fichier | Correction |
|---------|-----------|
| `src/backend/api/routers/experiments.py` — `run_adapter_ready()` | Ordre de validation : (1) `get_env_status() != "healthy"` → 503 ; (2) `status != "PENDING"` → 409 ; (3) env vars WAF_IMAGE_DIGEST / TARGET_IMAGE_DIGEST / SCENARIO_CORPUS_HASH manquantes → 422 ; (4) transition |

Nouveaux tests : `test_adapter_ready_env_not_healthy_returns_503`, `test_adapter_ready_missing_metadata_returns_422`.

Fixture `app_with_db` enrichie : `WAF_IMAGE_DIGEST`, `TARGET_IMAGE_DIGEST`, `SCENARIO_CORPUS_HASH` initialisés.

### C3 · Restauration

| Fichier | Correction |
|---------|-----------|
| `src/backend/infrastructure/db/models.py` | Colonne `waf_image_digest = Column(Text, nullable=True)` ajoutée à `LabCheckpoint` |
| `src/backend/infrastructure/repositories/checkpoint_repository.py` | Paramètre `waf_image_digest` ajouté à `create()` |
| `src/backend/domain/lab_reset_service.py` — `_pre_validate()` | PV-pre-4 compare `WAF_IMAGE_DIGEST` à `cp.waf_image_digest` (et non `cp.target_image_digest`) ; absence de `cp.waf_image_digest` → LabResetError |
| `src/backend/domain/lab_reset_service.py` — `verify_integrity()` | Garde production : `_production_mode = os.environ.get("WAF_ENV") == "production"` ; PV-1,2,7,9,11,12 toujours FAIL en production |
| `src/waf_sdk/adapters/base.py` | Nouveau fichier : `BaseAdapter` + `UnsupportedOperationError` stub |
| `Dockerfile.backend` | `COPY waf_sdk/ /app/waf_sdk/` ajouté |

Fixtures `_create_checkpoint_direct` et `_create_factory_checkpoint` dans `test_checkpoints.py` : `waf_image_digest` ajouté. `WAF_IMAGE_DIGEST` aligné sur `waf_image_digest` du checkpoint.

### C4 · Protections réseau

| Fichier | Correction |
|---------|-----------|
| `runner/runner_lot05.py` | `BACKEND_URL` défaut : `https://backend:8000` (HTTPS) |
| `docker-compose.lot-05.yml` | Nouveau fichier ; étend `docker-compose.lot-04.yml` ; référence `runner/Dockerfile.lot05` |

### C5 · Watchdog N1

| Fichier | Correction |
|---------|-----------|
| `infra/watchdog-host/watchdog_host.py` — `run()` | Constante `_MAX_STOP_RETRIES` (défaut 3) ; boucle de retry dans les 2 gestionnaires d'exception (`FileNotFoundError`, `Exception`) ; `log.critical` si VM non arrêtée après toutes les tentatives |

### C6 · CLI

| Fichier | Correction |
|---------|-----------|
| `src/cli/main.py` — `adapter_switch()` | Pre-flight : `ConnectError`/`TimeoutException` ou HTTP non-succès → `raise typer.Exit(code=1)` (plus de "avertissement + continuation") |
| `src/cli/main.py` — `adapter_switch()` | Post-compose : `ConnectError`/`TimeoutException` ou HTTP non-succès → `raise typer.Exit(code=1)` |

Nouveau test : `test_adapter_switch_aborts_if_status_connection_fails` dans `test_cli_orchestration.py`.

### G13/G14 · Preuves VM

| Fichier | Correction |
|---------|-----------|
| `infra/checks/check_isolation_lot05.sh` — G13-3 | `curl -o /tmp/g13_3_body.json -w "%{http_code}"` ; log_pass si code = "409" |
| `infra/checks/check_isolation_lot05.sh` — G14-4 | `curl -o /tmp/g14_4_body.json -w "%{http_code}"` ; log_pass si code = "503" |

---

## Vérifications faites par Claude Code (agent sortant)

- Suite complète `tests/lot05/` : **161 PASS** / 4 skipped (`requires_vm`). Exécutée sur `9d91283`.

---

## Commandes de vérification recommandées

```bash
# Depuis la racine du projet
git log --oneline -4   # 9d91283 doit être en tête

# C1-C2 — guard env_status + metadata dans run_adapter_ready
grep -n "get_env_status\|WAF_IMAGE_DIGEST\|SCENARIO_CORPUS_HASH\|422\|503" \
  src/backend/api/routers/experiments.py | head -20

# C3 — waf_image_digest dans modèle + PV-pre-4 + garde production
grep -n "waf_image_digest\|_production_mode\|WAF_ENV" \
  src/backend/infrastructure/db/models.py \
  src/backend/domain/lab_reset_service.py | head -20

# C3 — waf_sdk dans Dockerfile
grep -n "waf_sdk" Dockerfile.backend

# C4 — HTTPS backend URL + docker-compose.lot-05.yml
grep -n "BACKEND_URL\|https" runner/runner_lot05.py | head -5
head -5 docker-compose.lot-05.yml

# C5 — retry loop watchdog
grep -n "_MAX_STOP_RETRIES\|retry\|critical" infra/watchdog-host/watchdog_host.py

# C6 — abort pre-flight + post-compose
grep -n "ConnectError\|Exit(code=1)\|Préconditions indéterminées\|inaccessible après" src/cli/main.py

# G13-3 / G14-4 — codes HTTP réels
grep -n "http_code\|G13_3_CODE\|G14_4_CODE" infra/checks/check_isolation_lot05.sh

# Tests
src/.venv/bin/pytest tests/lot05/ -q --tb=no    # 161 passed, 4 skipped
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
