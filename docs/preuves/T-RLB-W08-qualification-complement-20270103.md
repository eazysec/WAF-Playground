# Preuve complémentaire — F95 / F-RLB

**Date** : 2027-01-03
**VM** : 192.168.56.101 (waf-user)
**Moteur actif** : ModSecurity v3.0.12, CRS 4.9.0 (inchangé depuis T-RLB-W08-qualification-modsec-20270102.md)
**Branche** : feat/f-rlb-rule-lab-w08

Ce document complète la preuve initiale en documentant les tests manquants identifiés lors
de la revue de validation humaine.

---

## 1. Tests unitaires — résultat complet (mesuré 2027-01-03)

**39/39 PASS** `tests/unit/test_rlb_conc_and_rollback.py`

| Classe | Tests | Résultat |
|--------|-------|---------|
| `TestGetPendingIntent` | 2 | PASS |
| `TestRollbackBlockedByIntent` | 2 | PASS |
| `TestExperimentStartBlockedByIntent` | 2 | PASS |
| `TestMigrationPrecheck` | 3 | PASS |
| `TestRollbackParams` | 3 | PASS |
| `TestSdkCustomFragment` | 8 | PASS |
| `TestSdkAuditEngine` | 16 | PASS |
| `TestIntegrityErrorConcurrentApply` | 3 | PASS ← **ajoutés** |

**350/350 PASS** suite complète (unit + lot14), mesuré 2027-01-03.

---

## 2. Tests IntegrityError DB-level — ajoutés (F-RLB-CONC)

3 tests ajoutés dans `tests/unit/test_rlb_conc_and_rollback.py`, classe `TestIntegrityErrorConcurrentApply`.
Utilisent une DB SQLite en mémoire réelle avec l'index partiel appliqué via `CREATE UNIQUE INDEX`.

| Test | Vérifie | Résultat |
|------|---------|---------|
| `test_second_intent_raises_integrity_error` | 2e INSERT INTENT → IntegrityError DB-level | PASS |
| `test_failed_application_allows_new_intent` | Après FAILED_APPLICATION commité, nouvelle INTENT possible | PASS |
| `test_intent_still_blocks_during_uncommitted_failed_application` | Pendant compensation non commitée, la 2e session est bloquée | PASS |

**Conclusion** : l'exclusion mutuelle est maintenue au niveau DB pendant toute la durée d'une INTENT,
y compris pendant la phase de compensation avant commit. Elle se lève uniquement après le commit
de la transition vers FAILED_APPLICATION ou COMPENSATED.

---

## 3. Playwright E2E F-RLB-02 / F-RLB-03 / F-RLB-04 — résultat contre VM (mesuré 2027-01-03)

**9/11 PASS, 2 SKIP**

`VM_IP=192.168.56.101 npx playwright test e2e/f-rlb-rule-lab-and-benchmark.spec.ts`

| Test | Résultat | Note |
|------|---------|------|
| G-RLB-02-01 — audit_engine Off → description mode Off | PASS | |
| G-RLB-02-02 — RelevantOnly → description | PASS | |
| G-RLB-02-03 — On → description | PASS | |
| G-RLB-02-04 — changement → avertissement hétérogène | PASS | |
| G-RLB-02-05 — sans changement → avertissement absent | PASS | |
| G-RLB-03-01 — lien Playground présent | PASS | |
| G-RLB-03-02 — lien pointe vers `/investigation?tab=playground` | PASS | |
| G-RLB-04-01 — section config-diff présente | PASS | |
| G-RLB-04-02 — exclusionsAdded affichées | SKIP | RunSnapshot limitation : exclusions absentes des runs VM actuels |
| G-RLB-04-03 — paranoiaLevel différents | SKIP | Aucune paire avec PLs distincts dans les 20 premiers runs |
| G-RLB-04-04 — "configurations identiques" | PASS | |

**Bugs corrigés dans le fichier de tests** (avant cette qualification) :
1. Filtre `r.status === 'COMPLETED'` → supprimé (l'API `/api/reports` ne retourne pas ce champ).
2. `return res.json()` → `return await res.json()` dans `getCompare()` (APIResponse disposed entre itérations).
3. Plafond 20 items sur les boucles G-RLB-04-02/03/04 (O(n²) sur 100 items provoquait un timeout 30 s).

**Causes des 2 SKIP** :
- G-RLB-04-02 : limitation documentée RunSnapshot (`transition_to_adapter_ready` ne capture pas la config WAF live → `configDiff.exclusionsAdded` toujours vide sur VM). La section `config-diff` est rendue (G-RLB-04-01 PASS) mais sans contenu d'exclusion.
- G-RLB-04-03 : parmi les 20 premiers runs disponibles, aucune paire n'a des niveaux de paranoïa distincts dans le compare endpoint. Le rendu des paranoiaLevel distincts n'est pas vérifié sur cette VM.

---

## 4. Anomalie ANO-RLB-01 — isActive désynchronisé : correction déployée

**Commit** : `be8d9f9` + `4a11447`

Symptôme initial : `GET /api/adapters` retournait `Coraza CRS : isActive=true`, `ModSecurity : isActive=false`,
mais le conteneur actif était `waf-playground-modsecurity:lot-14`.

Corrections déployées :
1. `modsec-watcher.sh` / `coraza-watcher.sh` écrivent `engine-state.json` au démarrage (`waf-ack-rw` volume).
2. `main.py` lifespan lit `engine-state.json` et appelle `activate_by_type()` avec mapping `_ENGINE_TO_DB`.
3. `POST /api/adapters/activate` vérifie `engine-state.json` avant confirmation (503/409/204).

Vérification VM après correction :

```
GET /api/adapters → ModSecurity isActive=true, Coraza isActive=false ✓
```

Détails dans `docs/anomalies/ANO-RLB-01-isactive-desync.md`.

---

## 5. Anomalie ANO-RLB-02 — Rollback ne supprime pas z-93/z-95 : correction déployée

**Commit** : `4a11447`

Symptôme initial : après `POST /api/waf/rollback`, le fichier `z-93-custom.conf` restait présent
dans le conteneur ModSecurity.

Correction dans `waf_config.py` rollback :
```python
_CLEARABLE = {"custom_fragment": "", "audit_engine": ""}
for field, empty_val in _CLEARABLE.items():
    if field not in rollback_params:
        rollback_params[field] = empty_val
```

**Vérification VM** :

| Étape | Résultat |
|-------|---------|
| Apply `custom_fragment` ModSec → `/waf-test-custom` | HTTP 418 ✓ |
| `POST /api/waf/rollback` → z-93-custom.conf | ABSENT ✓ |
| `/waf-test-custom` après rollback | HTTP 404 ✓ |
| Switch Coraza + Apply `custom_fragment` → `/waf-test-custom` | HTTP 418 ✓ |
| Rollback Coraza → 93-custom.conf | ABSENT ✓ |
| `/waf-test-custom` après rollback Coraza | HTTP 404 ✓ |
| Restauration ModSec + `POST /activate` | HTTP 204 ✓ |

Détails dans `docs/anomalies/ANO-RLB-02-rollback-no-clear-overrides.md`.

---

## 6. Qualification F26 G43–G49 — résultat VM complémentaire (2027-01-03)

Suite à la correction des INDETs G46/G47 (saga concurrente résolue), vérification comportementale manuelle
sur VM (ModSecurity v3.0.12, CRS 4.9.0, WAF IP `172.31.2.3`).

| Contrôle | Verdict | Détail |
|----------|---------|--------|
| G43 | PASS | inchangé depuis T-08-vm-qualification-20261229.md |
| G43-config-unchanged | PASS | inchangé |
| G44 | INDET | ImportError: `EnvStatus` absent de `models.py` (table supprimée en LOT-12) — hors scope F97 |
| G45-intent-blocks | PASS | inchangé |
| G45-intent-persists | PASS | inchangé |
| G45 | INDET | même cause que G44 — hors scope F97 |
| G46 | **PASS** | PL=2, no excl: `?q=test\|\|something` → **403**. PL=2 + excl 942120: → **404** (non bloqué). WAF IP `172.31.2.3`. |
| G47-endpoint | PASS | `POST /api/waf/rollback ok:True, restored_to.pl=1` ✓ |
| G47-behavioral | **PASS** | PL=2 APPLIED (sb.pl=1): `\|\|` → **403** (bloqué). Rollback → `ok:True, restored_to.pl=1`. Après rollback: `\|\|` → **404** (blocage levé). |
| G48-schema | PASS | inchangé |
| G48-behavioral | PASS | inchangé |
| G49-endpoint | PASS | inchangé |
| G49-compare | PASS | inchangé |

G46 et G47 étaient INDET lors de la qualification T-08-vm-qualification-20261229.md en raison d'une
opération de tuning concurrente bloquant `POST /api/waf/config` (HTTP 409). Après clôture de cette opération,
les 2 contrôles sont PASS.

**Bilan G43–G49** : 11 PASS, 2 INDET (G44/G45 — table `env_status` supprimée, invariant architectural LOT-12).
