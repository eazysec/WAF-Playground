# Relais Claude Code → Codex — LOT-05 · Revue CI-04 (8e passe)

## Référence

- Lot / chantier : LOT-05
- Branche : `lot-05`
- SHA précédent (avis CI-04 passe 7 « Révision requise ») : `de8cdb0`
- SHA livré (corrections appliquées) : `fb163c2`
- Date : 2026-12-14

> **Note état Git.** Branche `lot-05`, SHA `fb163c2`. Vérifier avant de lire : `git status && git log --oneline -5`
>
> **Historique des commits LOT-05 (récents) :**
> - `de8cdb0` — corrections post-revue CI-04 passe 6 (167 PASS / 4 skipped)
> - `f3e215a` — docs : handoff CI-04 passe 7
> - `fb163c2` — corrections post-revue CI-04 passe 7 (169 PASS / 4 skipped)

---

## Mission autorisée

**Revue CI-04 8e passe uniquement.** Aucune modification, aucun commit.

Codex vérifie que les 2 bloquants de l'avis CI-04 passe 7 « Révision requise » sont désormais résolus et
rend un avis final :

- Verdict **DONE** si tous les critères T-05-A à T-05-I + corrections CI-04 sont satisfaits.
- **Révision requise** si un point corrigé est encore non conforme, avec constat vérifiable.
- **Contradiction bloquante** si un arbitrage humain est nécessaire.

---

## Corrections apportées — points de l'avis CI-04 passe 7

### C3 · Restauration / PV externe

| Fichier | Correction |
|---------|-----------|
| `src/backend/infrastructure/external_pv_store.py` (nouveau) | Stockage en mémoire thread-safe des résultats PV-7/11/12 : `set_pv(pv_id, result, detail)`, `get_pv(pv_id)`, `clear()` |
| `src/backend/api/routers/checkpoints.py` — `POST /api/env/external-pv` | Endpoint backend : valide `X-External-Check-Token`, accepte `pv_id` ∈ {PV-7, PV-11, PV-12}, stocke via `external_pv_store.set_pv()` |
| `src/backend/domain/lab_reset_service.py` — `verify_integrity()` | PV-7/11/12 : lues depuis `external_pv_store` en mode production (`WAF_ENV == production`) ; FAIL par défaut jusqu'au signal du check script |
| `src/backend/domain/lab_reset_service.py` — `verify_integrity()` | PV-9 fail-closed : FAIL si `TARGET_IMAGE_DIGEST` absent (pas de PASS trivial) |
| `src/backend/domain/lab_reset_service.py` — `_reload_waf_config_via_sdk` | Alias noms complets WAF ajoutés : `modsecurity-nginx-crs` → ModSecurityAdapter, `coraza-nginx-crs` → CorazaAdapter |
| `src/waf_sdk/adapters/modsecurity.py` + `coraza.py` — `config_apply()` | Vérifie `adapter` et `crs` auto-reportés par le WAF contre le snapshot ; lève RuntimeError si mismatch |
| `infra/checks/check_isolation_lot05.sh` | Après G14 : signal `POST /api/env/external-pv` pour PV-11 et PV-12 |
| `docker-compose.lot-05.yml` | Backend : `WAF_ADAPTER_TYPE=${WAF_ADAPTER_TYPE:-}` et `EXTERNAL_CHECK_TOKEN=${EXTERNAL_CHECK_TOKEN:-}` ajoutés |

**Note PV-7/11/12 en production :** ces PVs (config cible par module, isolation réseau, ports non autorisés) ne peuvent pas être sondées depuis le backend Python. Le mécanisme de signal est maintenant en place : `check_isolation_lot05.sh` G14+ envoie `POST /api/env/external-pv` après validation VM. Les PVs restent FAIL jusqu'au signal.

**Note PV-9 :** FAIL si `TARGET_IMAGE_DIGEST` absent de l'environnement (fail-closed). PASS uniquement si la variable est présente ET égale à `cp.target_image_digest`.

### C6 · Identité adaptateur WAF (auto-reportée)

| Fichier | Correction |
|---------|-----------|
| `src/backend/api/routers/checkpoints.py` — `GET /api/waf/health` | Extrait `adapter` depuis la réponse `/health` du WAF (auto-reportée) ; normalise via `_WAF_ID_TO_CLI` ; retourne 503 si absent |
| `src/backend/api/routers/checkpoints.py` — `_WAF_ID_TO_CLI` | Mapping : `modsecurity-nginx-crs` → `modsecurity-crs`, `coraza-nginx-crs` → `coraza-crs` |

**Note architecture `GET /api/waf/health` :** l'identité `adapter_type` retournée vient désormais de la réponse `/health` du conteneur WAF (champ `adapter`), pas de la variable d'environnement backend. Le backend est sur `waf-lab-ingress` depuis LOT-05.

---

## Point en suspens pour arbitrage humain (inchangé)

### Frontière TLS (D-37)

D-37 prescrit un cert serveur côté backend. L'implémentation actuelle termine TLS au `frontend-nginx` et relaie en HTTP interne sur `waf-lab-management`. Documenté dans `docker-compose.lot-05.yml` (L8-14). Déviation à arbitrer explicitement avant C-05.

---

## Vérifications faites par Claude Code (agent sortant)

- Suite complète `tests/lot05/` : **169 PASS** / 4 skipped (`requires_vm`). Exécutée sur `fb163c2`.

---

## Commandes de vérification recommandées

```bash
# Depuis la racine du projet
git log --oneline -4   # fb163c2 doit être en tête

# C3 — external_pv_store + endpoint
grep -n "external_pv_store\|external-pv\|set_pv\|get_pv" \
  src/backend/infrastructure/external_pv_store.py \
  src/backend/api/routers/checkpoints.py | head -20

# C3 — PV-9 fail-closed
grep -n "PV-9\|TARGET_IMAGE_DIGEST\|absent" \
  src/backend/domain/lab_reset_service.py | head -10

# C3 — PV-7/11/12 external store en production
grep -n "PV-7\|PV-11\|PV-12\|external_pv_store\|external-check-required" \
  src/backend/domain/lab_reset_service.py | head -15

# C3 — alias noms complets WAF
grep -n "modsecurity-nginx-crs\|coraza-nginx-crs\|_ADAPTER_MODULES" \
  src/backend/domain/lab_reset_service.py | head -10

# C3 — config_apply vérification adapter + crs
grep -n "waf_reported_adapter\|waf_reported_crs\|ADAPTER_TYPE" \
  src/waf_sdk/adapters/modsecurity.py \
  src/waf_sdk/adapters/coraza.py | head -15

# C6 — WAF auto-reportée + _WAF_ID_TO_CLI
grep -n "_WAF_ID_TO_CLI\|waf_reported\|adapter_type\|waf_body.get" \
  src/backend/api/routers/checkpoints.py | head -15

# C3 — signal check script
grep -n "external-pv\|PV-11\|PV-12" \
  infra/checks/check_isolation_lot05.sh | head -10

# Tests
src/.venv/bin/pytest tests/lot05/ -q --tb=no    # 169 passed, 4 skipped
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
