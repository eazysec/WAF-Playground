# Relais Claude Code → Codex — LOT-05 · Revue CI-04 (9e passe)

## Référence

- Lot / chantier : LOT-05
- Branche : `lot-05`
- SHA précédent (avis CI-04 passe 8 « Révision requise ») : `fb163c2`
- SHA livré (corrections appliquées) : `b0b8c4d`
- Date : 2026-12-14

> **Note état Git.** Branche `lot-05`, SHA `b0b8c4d`. Vérifier avant de lire : `git status && git log --oneline -5`
>
> **Historique des commits LOT-05 (récents) :**
> - `fb163c2` — corrections post-revue CI-04 passe 7 (169 PASS / 4 skipped)
> - `1661d77` — docs : handoff CI-04 passe 8
> - `b0b8c4d` — corrections post-revue CI-04 passe 8 (171 PASS / 4 skipped)

---

## Mission autorisée

**Revue CI-04 9e passe uniquement.** Aucune modification, aucun commit.

Codex vérifie que les 3 points de l'avis CI-04 passe 8 « Révision requise » sont désormais résolus et
rend un avis final :

- Verdict **DONE** si tous les critères T-05-A à T-05-I + corrections CI-04 sont satisfaits.
- **Révision requise** si un point corrigé est encore non conforme, avec constat vérifiable.
- **Contradiction bloquante** si un arbitrage humain est nécessaire.

---

## Corrections apportées — points de l'avis CI-04 passe 8

### C3 · Émission des preuves (check_isolation_lot05.sh)

| Fichier | Correction |
|---------|-----------|
| `infra/checks/check_isolation_lot05.sh` — variables | `G12_1_PASS=0; G12_2_PASS=0` initialisés avant G11, pour dériver PV-11 |
| `infra/checks/check_isolation_lot05.sh` — G12-1 | `G12_1_PASS=1` posé dans les 2 branches `log_pass` |
| `infra/checks/check_isolation_lot05.sh` — G12-2 | `G12_2_PASS=1` posé dans la branche `log_pass` |
| `infra/checks/check_isolation_lot05.sh` — PV-7 | Nouveau contrôle : `docker exec $TARGET_CTR env` → `WAF_TARGET_MODE` comparé à `${TARGET_MODE:-simulate}` |
| `infra/checks/check_isolation_lot05.sh` — PV-12 | Nouveau contrôle : sonde `http://127.0.0.1:$BACKEND_PORT` et `http://127.0.0.1:$TARGET_PORT` — FAIL si un port répond avec JSON valide |
| `infra/checks/check_isolation_lot05.sh` — bloc signal | Signal conditionné à `${EXTERNAL_CHECK_TOKEN:-}` (safe sous `set -u`) ; accusé HTTP vérifié (`"ok":true` dans la réponse) ; PV-11 dérivée de G12 ; PV-12 et PV-7 de leurs contrôles propres |

**PV-11** : PASS uniquement si G12_1_PASS=1 ET G12_2_PASS=1 (runner→target DNS et IP refusés).
**PV-12** : PASS si backend:$BACKEND_PORT et target:$TARGET_PORT ne répondent pas avec JSON depuis l'hôte.
**PV-7** : PASS si `WAF_TARGET_MODE` dans le conteneur target correspond à l'attendu.
**Plus de PASS hardcodé.** `FRONTEND_URL` supprimé (jamais défini, risque `set -u`).

### C3 · Validité après restauration

| Fichier | Correction |
|---------|-----------|
| `src/backend/infrastructure/external_pv_store.py` | Horodatage `ts` (time.monotonic()) ajouté à chaque entrée — `get_pv()` retourne `ts=0.0` si absent |
| `src/backend/domain/lab_reset_service.py` — `restore_checkpoint()` | `clear()` appelé en début de restauration, avant `set_env_status("restoring")` — toute preuve PV-7/11/12 antérieure est invalidée |
| `src/waf_sdk/adapters/modsecurity.py` — `config_apply()` | Vérification `paranoia_level` ajoutée si présent dans `/health` WAF et snapshot ; docstring clarifie que config est appliquée via compose up, cette méthode vérifie le résultat |
| `src/waf_sdk/adapters/coraza.py` — `config_apply()` | Même correction symétrique |

### C6 · TLS_CA manquant dans le backend

| Fichier | Correction |
|---------|-----------|
| `docker-compose.lot-05.yml` — service `backend` | `TLS_CA=/etc/waf-tls/ca/ca.crt` ajouté dans environment |
| `docker-compose.lot-05.yml` — service `backend` | Volume `waf-tls-lot04:/etc/waf-tls:ro` monté sur le backend (CA labo pour sonde HTTPS `GET /api/waf/health`) |

---

## Point en suspens pour arbitrage humain (inchangé)

### Frontière TLS (D-37)

D-37 prescrit un cert serveur côté backend. L'implémentation actuelle termine TLS au `frontend-nginx` et relaie en HTTP interne sur `waf-lab-management`. Documenté dans `docker-compose.lot-05.yml` (L8-14). Déviation à arbitrer explicitement avant C-05.

---

## Vérifications faites par Claude Code (agent sortant)

- Suite complète `tests/lot05/` : **171 PASS** / 4 skipped (`requires_vm`). Exécutée sur `b0b8c4d`.
- 2 nouveaux tests : `test_external_pv_store_entry_has_timestamp`, `test_restore_checkpoint_clears_external_pv_store`.

---

## Commandes de vérification recommandées

```bash
# Depuis la racine du projet
git log --oneline -4   # b0b8c4d doit être en tête

# C3 — signaux PV dérivés des résultats réels (plus de PASS hardcodé)
grep -n "G12_1_PASS\|G12_2_PASS\|PV7_RESULT\|PV12_RESULT\|_signal_pv\|EXTERNAL_CHECK_TOKEN" \
  infra/checks/check_isolation_lot05.sh | head -20

# C3 — PV-7 contrôle WAF_TARGET_MODE
grep -n "WAF_TARGET_MODE\|ACTUAL_MODE\|EXPECTED_MODE" \
  infra/checks/check_isolation_lot05.sh | head -10

# C3 — PV-12 contrôle ports
grep -n "BACKEND_PORT\|TARGET_PORT\|BE_PROBE\|TGT_PROBE" \
  infra/checks/check_isolation_lot05.sh | head -10

# C3 — accusé HTTP vérifié
grep -n "acquitté\|python3.*json.*ok" \
  infra/checks/check_isolation_lot05.sh | head -5

# C3 — horodatage external_pv_store
grep -n "ts.*monotonic\|ts.*0.0" \
  src/backend/infrastructure/external_pv_store.py

# C3 — clear() en début de restore_checkpoint
grep -n "_clear_ext_pvs\|clear.*ext" \
  src/backend/domain/lab_reset_service.py | head -5

# C3 — paranoia_level dans config_apply
grep -n "paranoia_level\|snap_pl\|waf_reported_pl" \
  src/waf_sdk/adapters/modsecurity.py \
  src/waf_sdk/adapters/coraza.py | head -15

# C6 — TLS_CA et volume backend
grep -n "TLS_CA\|waf-tls-lot04" \
  docker-compose.lot-05.yml

# Tests
src/.venv/bin/pytest tests/lot05/ -q --tb=no    # 171 passed, 4 skipped
```

---

## Ce qui reste à faire (hors périmètre de cette revue)

1. Qualification VM : `check_isolation_lot05.sh` G11-G18 sur VM avec docker-compose lot-05 actif.
2. Watchdog conjoint VM : Q-WD-C1 à Q-WD-C9.
3. Mesures CPU/RAM/I/O sur VM réelle (C-05, ADR-001 §7.2).
4. Validation humaine du catalogue (D-32).
5. Accord humain C-05 (dont arbitrage frontière TLS D-37).

---

**DEV-001.** 1 agent actif à la fois. Cette revue est lecture seule uniquement.
