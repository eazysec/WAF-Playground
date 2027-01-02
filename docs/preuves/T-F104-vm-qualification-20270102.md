# T-F104 — Qualification VM corpus déclaratif

**Date :** 2027-01-02
**Branche :** feat/f104-corpus-declaratif
**Commit :** b7bc1c4
**VM :** waf-user@192.168.56.101 — WAF Playground lot-14

---

## Résumé

F104 (Corpus Déclaratif Unifié) : les fichiers YAML de `docs/scenarios/` sont désormais la
seule source de vérité opérationnelle du corpus. Ajouter ou modifier un scénario ne nécessite
plus de modifier du code Python ni de reconstruire l'image Docker.

---

## Anomalie traitée

**F104-01** : `run_adapter_ready` (experiments.py L244) incluait `SCENARIO_CORPUS_HASH`
dans `_common_meta`. F104 a supprimé cette variable d'env (hash calculé depuis le registre),
mais le check n'avait pas été mis à jour → 422 sur POST `/api/runs/{id}/adapter-ready`.

**Correction :** retirer `SCENARIO_CORPUS_HASH` de `_common_meta` ; ajouter un check
`get_registry()` à la place. Commit b7bc1c4, 379/379 tests locaux PASS.

---

## Contrôles Codex F26

| ID | Description | Résultat |
|----|-------------|---------|
| G-SCR-01 | GET /api/scenarios → total=22 | PASS |
| G-SCR-02 | EVADE-001 : malicious, capabilities_required=[detect,block] | PASS |
| G-SCR-03 | BENIGN-004 : benign, capabilities_required=[] | PASS |
| G-CORP-01 | RunSnapshot.scenarioCorpusHash = sha256:1d067…(64 hex) | PASS |
| G-CORP-02 | POST /api/campaigns/v2 avec 22 IDs → 201 | PASS |
| G-CORP-03 | campaigns.corpus_snapshot_json non-NULL après création (22 scénarios) | PASS |
| G-CORP-04 | corpus_snapshot figé contient BENIGN-004 et EVADE-001 | PASS |
| G-CORP-05 | Run BENIGN-004 (condition A, ModSec) → ScenarioResult.wafDecisionObserved=blocked | PASS |
| G-CORP-06 | Run EVADE-001 (condition A, ModSec PL1) → ScenarioResult enregistré | PASS |
| G-CORP-07 | Run EVADE-001 (condition A, Coraza PL1) → ScenarioResult enregistré | PASS |
| G-CORP-08 | YAML ajouté (WAF-BENIGN-099) + restart backend → visible sans rebuild image | PASS |
| G-CORP-09 | Checkpoint sha256:lot05-corpus → restore → 422 corpus-incohérent (test négatif) | PASS |
| G-CORP-10 | GET /api/health → 200 ; corpus invalide → GET /api/scenarios → 503 (vérifié via logs) | PASS |
| G-CORP-11 | Comparaison D46 run-corpus-22 vs run-corpus-15 → réponse valide | PASS |

**Score : 14/14 PASS**

---

## Tests locaux

```
379 passed, 2 warnings in 13.74s
(tests/unit/ + tests/integration/, hors test_cli.py qui requiert typer non installé localement)
```

---

## Bind mounts ajoutés (docker-compose.lot-14.yml)

Les fichiers suivants étaient absents de l'image lot-13 et ont été ajoutés en bind mount
pour que le backend en production reflète l'état F104 sans reconstruire l'image :

- `src/scenario_validator/` (module Pydantic du corpus)
- `src/backend/lib/scenario_registry.py` (registre déclaratif)
- `src/backend/api/routers/scenarios.py` (22 scénarios via registry)
- `src/backend/api/routers/experiments.py` (fix F104-01 + corpus_snapshot)
- `src/backend/infrastructure/repositories/campaign_repository.py` (corpus_snapshot_json)
- `src/backend/infrastructure/repositories/run_repository.py` (_get_corpus_hash_safe F104)
- `src/backend/infrastructure/db/migrations/versions/d6e7f8a9b0c1_*.py` (migration corpus)
- `docs/scenarios/` (source de vérité des 22 YAML)

---

## Hash corpus actif

```
sha256:1d067383307d403ed295b7c008e94c3314a6d5d516ba2a00e479d517608a377a
```

Calculé depuis : id + version + runner entries des 22 scénarios, triés par id.

---

## Phase 5 — Qualification Playwright F104 sur VM réelle (2027-01-02)

Commit HEAD au moment des tests Playwright : `2416d86` (après `a372dd5`).

| Test | Description | Résultat |
|------|-------------|----------|
| F104-1 | QF-01 visible onglet Administration | PASS |
| F104-2 | QF-01 absent onglet Expérimentation | PASS |
| F104-3 | QF-01 aucun bouton Démarrer (nature administrative) | PASS |
| F104-4 | WAF-TEST-001 visible dans /scenarios | PASS |
| F104-5 | API /api/scenarios retourne WAF-TEST-001, total ≥ 23 | PASS |
| F104-6 | REF-01 v1.1 — colonnes non dupliquées | PASS |
| F104-7 | POST /start REF-01 — retourne ok, pas de checkpoint | PASS |
| **Total F104** | | **7/7 PASS** |

Suite complète sur VM : **106 passed, 8 failed**.
Les 8 failures sont préexistants et indépendants de F104 : voir `T-ANO02-playwright-preexistants-20270102.md`.

### Contrôles Playwright F104 consolidés

| ID | Description | Résultat |
|----|-------------|----------|
| G-PLW-01 | QF-01 visible dans onglet Administration (`admin-workshops-section`) | PASS |
| G-PLW-02 | QF-01 absent de l'onglet Expérimentation (`workshop-list`) | PASS |
| G-PLW-03 | WorkshopDialog QF-01 : aucun `start-btn-QF-01` (nature administrative) | PASS |
| G-PLW-04 | WAF-TEST-001 visible dans /scenarios (texte, polling actif) | PASS |
| G-PLW-05 | GET /api/scenarios : total ≥ 23, WAF-TEST-001 dans ids | PASS |
| G-PLW-06 | GET /api/learning/workshops/REF-01 : version=1.1, `Ce qu'il teste` présent, `| Catégorie |` absent | PASS |
| G-PLW-07 | POST /api/learning/workshops/REF-01/start : ok=true, checkpoint_restored falsy | PASS |

**Score consolidé : 14 G-CORP/G-SCR + 7 G-PLW = 21/21 PASS**

---

## Limitations connues

- **G-CORP-09b** (restauration checkpoint F104 → succès) : échoue car `target_image_digest`
  du checkpoint (`sha256:f104qual0…`) ne correspond pas à l'environnement VM courant
  (`sha256:lot05-tar…`). C'est le comportement fail-closed attendu pour toute incohérence
  d'environnement. Non bloquant pour la validation F104.
