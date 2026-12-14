# Relais Claude Code → Codex — LOT-05 · Revue CI-04 (7e passe)

## Référence

- Lot / chantier : LOT-05
- Branche : `lot-05`
- SHA précédent (avis CI-04 passe 6 « Révision requise ») : `bed5b39`
- SHA livré (corrections appliquées) : `de8cdb0`
- Date : 2026-12-14

> **Note état Git.** Branche `lot-05`, SHA `de8cdb0`. Vérifier avant de lire : `git status && git log --oneline -5`
>
> **Historique des commits LOT-05 (récents) :**
> - `bed5b39` — corrections post-revue CI-04 passe 5 (167 PASS / 4 skipped)
> - `8d79b72` — docs : handoff CI-04 passe 6
> - `de8cdb0` — corrections post-revue CI-04 passe 6 (167 PASS / 4 skipped)

---

## Mission autorisée

**Revue CI-04 7e passe uniquement.** Aucune modification, aucun commit.

Codex vérifie que les 4 points de l'avis CI-04 passe 6 « Révision requise » sont désormais résolus et
rend un avis final :

- Verdict **DONE** si tous les critères T-05-A à T-05-I + corrections CI-04 sont satisfaits.
- **Révision requise** si un point corrigé est encore non conforme, avec constat vérifiable.
- **Contradiction bloquante** si un arbitrage humain est nécessaire.

---

## Corrections apportées — points de l'avis CI-04 passe 6

### C1-C2 · Fraîcheur dans le long-polling

| Fichier | Correction |
|---------|-----------|
| `src/backend/api/routers/experiments.py` — boucle long-polling | Chaque itération lit `get_env_status_row()` + contrôle âge (`MAX_ENV_STATUS_AGE_SECONDS`) + 503 si timestamp invalide ou expiré |

La fraîcheur est maintenant vérifiée à chaque itération de la boucle (et non seulement à l'entrée de la fonction).

### C3 · Restauration

| Fichier | Correction |
|---------|-----------|
| `src/backend/domain/lab_reset_service.py` — PV-9 | Comparaison réelle : `TARGET_IMAGE_DIGEST` env var vs `cp.target_image_digest` (même patron que PV-8 / WAF digest) |
| `src/backend/domain/lab_reset_service.py` — PV-7/11/12 | Révision : `FAIL` en production (`external-check-required`) ; env var autorisée uniquement en mode test (`WAF_ENV` ≠ `production`) |
| `docker-compose.lot-05.yml` | Service `backend` : réseau `waf-lab-baseline` ajouté — permet la sonde PV-2 vers `target-baseline:8001` |

**Note architecture PV-7/11/12 en production :** ces PVs (config cible par module, isolation réseau, ports non autorisés) ne peuvent pas être sondées depuis le backend Python. Elles restent `FAIL` en production et sont couvertes par `check_isolation_lot05.sh` G11-G14 au niveau VM. C-05 est bloqué par ces PVs jusqu'à ce qu'un mécanisme de signal externe (endpoint dédié ou volume partagé) soit implémenté.

### C4-C5 · RUNNER_API_TOKEN manquant

| Fichier | Correction |
|---------|-----------|
| `docker-compose.lot-05.yml` | Service `backend` : `WAF_RUNNER_API_TOKEN=${RUNNER_API_TOKEN}` ajouté — préfixe `WAF_` requis par `env_prefix="WAF_"` dans `Settings` (settings.py L24) |

### C6 · Identité adaptateur

| Fichier | Correction |
|---------|-----------|
| `src/backend/api/routers/checkpoints.py` — `GET /api/waf/health` | Retourne 503 si `WAF_ADAPTER_TYPE` est vide (identité non attestée) ; retourne `adapter_type` uniquement si présent |
| `src/cli/main.py` — `adapter_switch()` | Rejette `adapter_type` vide (503 propagé → Exit(1)) et `adapter_type` ≠ adaptateur demandé |
| `tests/lot05/test_cli_orchestration.py` | `test_adapter_switch_appelle_compose_up` : mock local retournant `adapter_type: "coraza-crs"` (conforme à l'adaptateur invoqué) |

**Note architecture `/api/waf/health` :** `adapter_type` vient de `WAF_ADAPTER_TYPE` (env var backend), positionné par Compose depuis `.waf-adapter.env`. Cette variable est identique à celle qui configure le conteneur WAF (même fichier source). Le WAF n'expose pas son identité directement dans sa réponse `/health` — implémentation d'une sonde WAF auto-reportante différée.

---

## Point en suspens pour arbitrage humain (inchangé)

### Frontière TLS (D-37)

D-37 prescrit un cert serveur côté backend. L'implémentation actuelle termine TLS au `frontend-nginx` et relaie en HTTP interne sur `waf-lab-management`. Documenté dans `docker-compose.lot-05.yml` (L8-14). Déviation à arbitrer explicitement avant C-05.

---

## Vérifications faites par Claude Code (agent sortant)

- Suite complète `tests/lot05/` : **167 PASS** / 4 skipped (`requires_vm`). Exécutée sur `de8cdb0`.

---

## Commandes de vérification recommandées

```bash
# Depuis la racine du projet
git log --oneline -4   # de8cdb0 doit être en tête

# C1-C2 — fraîcheur dans la boucle long-polling
grep -n "_loop_row\|get_env_status_row\|_MAX_ENV_AGE_JOBS" \
  src/backend/api/routers/experiments.py | head -15

# C3 — PV-9 comparaison réelle, PV-7/11/12 production FAIL
grep -n "PV-9\|PV-7\|PV-11\|PV-12\|TARGET_IMAGE_DIGEST\|external-check-required" \
  src/backend/domain/lab_reset_service.py | head -15

# C3 — waf-lab-baseline backend
grep -n "waf-lab-baseline\|WAF_RUNNER_API_TOKEN" docker-compose.lot-05.yml

# C4-C5 — WAF_RUNNER_API_TOKEN
grep -n "WAF_RUNNER_API_TOKEN\|runner_api_token" \
  docker-compose.lot-05.yml src/backend/config/settings.py

# C6 — 503 si adapter_type vide + rejet empty CLI
grep -n "adapter_type\|WAF_ADAPTER_TYPE\|not waf_active\|absent" \
  src/backend/api/routers/checkpoints.py \
  src/cli/main.py | head -15

# Tests
src/.venv/bin/pytest tests/lot05/ -q --tb=no    # 167 passed, 4 skipped
```

---

## Ce qui reste à faire (hors périmètre de cette revue)

1. Qualification VM : `check_isolation_lot05.sh` G11-G18 sur VM avec docker-compose lot-05 actif.
2. Watchdog conjoint VM : Q-WD-C1 à Q-WD-C9.
3. Mesures CPU/RAM/I/O sur VM réelle (C-05, ADR-001 §7.2).
4. Validation humaine du catalogue (D-32).
5. Accord humain C-05 (dont arbitrage frontière TLS D-37).
6. Mécanisme signal externe pour PV-7/11/12 en production (endpoint ou volume partagé).

---

**DEV-001.** 1 agent actif à la fois. Cette revue est lecture seule uniquement.
