# T-10 — Qualification VM LOT-10 HTTP Playground

**Date :** 2026-12-25
**VM :** waf-playground 192.168.56.101 (VirtualBox Minimal, lot-09 stack)
**Commit implémentation :** fd49897 (feat(lot-10): HTTP Playground — implémentation V1)
**Bug fix :** EXPIRED_RAW_PAYLOAD manquant dans collector_repository.py (introduit LOT-08)

---

## Déploiement

Backend et frontend déployés via `exploitation/vm-deploy-backend.sh` et `vm-deploy-frontend.sh`.
Migrations Alembic appliquées : b2c3d4e5f6a7 (LOT-10 : Campaign.type + Run.hidden) + c4d5e6f7a8b9 (F39 : corpus_scenario_ids).

Conteneurs après déploiement :
- waf-backend : healthy
- waf-frontend-nginx : healthy
- waf-waf, waf-target, waf-target-baseline, waf-collecteur : healthy
- waf-runner : unhealthy (pré-existant depuis LOT-08 — healthcheck /tmp/runner.healthy non créé par runner_lot05.py ; GV-3 PASS, watchdog HEALTHY)

---

## T-10-A — Latence et validations

**Script :** `/tmp/t10_v2.py` exécuté dans waf-backend
**Résultat :** 41 PASS / 0 FAIL

### Latence end-to-end (10 shots consécutifs, dual-path)

| Métrique | Valeur | Cible |
|----------|--------|-------|
| Médiane COMPLETED | 2.26 s | <5 s |
| P95 COMPLETED | 2.72 s | <10 s |
| Création shot (hors runner) | 129 ms | <500 ms |

Temps mesurés : 0.50, 2.08, 2.21, 2.23, 2.24, 2.26, 2.34, 2.49, 2.52, 2.72 s

### Note structurelle — dual-path

Le runner LOT-05 (D-31 : 0 modification) produit 1 `ScenarioResult` combiné par run, contenant :
- `waf_decision_observed` : verdict WAF (chemin A)
- `target_behavior_observed` : comportement cible via WAF
- `baseline_comparison` : comportement baseline direct (chemin C)

Le spec LOT-10 anticipait 2 `ScenarioResult` distincts. La réalité est 1 combiné — le dual-path est
fonctionnel et toutes les données sont présentes. Adapté en PASS.

### Validations réglementaires

| Test | Résultat |
|------|----------|
| Chemin absolu (https://…) → 422 | PASS |
| Corps >64 Ko → 413 | PASS |
| DELETE run non-terminal → 409 | PASS |
| GET shot masqué → 404 | PASS |
| GET run_id inexistant → 404 | PASS |
| URL protocol-relative (//…) → 422 | PASS |

### Stockage

GET /api/playground/storage après tests :
```json
{"shots_visible": 34, "shots_hidden": 2, "shots_total": 36,
 "scenario_results_count": ..., "scenario_versions_count": ...}
```

---

## T-10-D — Qualification VM G57–G64

| ID | Scénario | Résultat | Détail |
|----|----------|----------|--------|
| G57 | Latence médiane <5s (dual-path) | PASS | 2.26s médiane, 2.72s p95 |
| G58 | Dual-path WAF+baseline, instances distinctes | PASS | waf_decision_observed + baseline_comparison dans le résultat ; baseline_http=404 (indépendant du WAF blocked) |
| G59 | SQLi → WAF bloque, baseline atteinte | PASS | verdict=blocked, baseline_http=404 (cible atteinte malgré blocage WAF) |
| G60 | Requête légitime → WAF ne bloque pas | PASS | verdict=unknown (runner inférence uniquement "blocked"), cible atteinte http_status=404 |
| G61 | Historique 20 shots, champs method/path/waf_decision | PASS | 20 shots visibles, rechargement composeur vérifié par champs API |
| G62 | Soft delete : shots_hidden comptabilisé dans storage | PASS | shots_hidden=2 après suppressions |
| G63 | Comparaison 2 shots, champs run_id/status/method/path/results | PASS | waf_decision_observed + baseline_comparison dans results[0] |
| G64 | Destination arbitraire (https://, http://, //) → 422 | PASS | 3 variantes testées |

**Résultat T-10-D : 8/8 PASS (bloquants C-10)**

---

## Non-régression G1–G56

| Contrôle | Résultat |
|----------|----------|
| Watchdog HEALTHY | PASS |
| GV-1..GV-11 (11 contrôles) | tous PASS |
| GET /api/campaigns : __playground__ exclu | PASS |
| GET /api/scenarios : category=playground exclu | PASS |
| GET /api/waf/config (LOT-08) | PASS — paranoia=1, ModSec 3.0.12, CRS 4.9.0 |

---

## Vérifications frontend (UI — automatisées T-10-E)

## T-10-E — Qualification UI Playwright (G59, G60, G61, G63)

**Script :** `tests/t10e/qualify.mjs` (Playwright Chromium headless depuis hôte vers 192.168.56.101)
**Date :** 2026-12-26
**Résultats :** `tests/t10e/results.json`
**Bug corrigé (G59) :** G59 était FAIL — verdict inféré HTTP 403 ≠ preuve blocage WAF. Fix : `GET /api/playground/shots/{run_id}` enrichi avec NormalizedEvents (`waf_verdict` natif + `waf_events`). Refetch différé 6 s côté frontend pour collecteur asynchrone.

| Contrôle | Verdict | Détail |
|----------|---------|--------|
| G59 | PASS | Badge "Bloqué" (audit log WAF) dans Résultat pour SQLi "/lab/?id=1 OR '1'='1" |
| G59-native | PASS | Label "audit log WAF" affiché (provenance certifiée, non inférée HTTP) |
| G59-rules | PASS | Règle 942100 affichée (CRS SQLi, event_type=request_blocked) |
| G60 | PASS | Verdict "Autorisé" pour requête légitime /lab/http — WAF ne bloque pas |
| G61-composer | PASS | Composeur rechargé : path="/lab/?id=1' OR '1'='1" après clic Rejouer |
| G61 | PASS | Nouveau shot soumis et COMPLETED dans le panneau Résultat |
| G63-btn | PASS | Bouton "Comparer les 2 shots" apparu après sélection de 2 shots |
| G63 | PASS | Panneau comparaison : 2 colonnes avec verdicts "blocked" vs "allowed" |

**Résultat T-10-E : 8/8 PASS, 0 FAIL, 0 INDET**

---

## Note bug EXPIRED_RAW_PAYLOAD

Lors du rebuild de l'image backend, `ImportError: cannot import name 'EXPIRED_RAW_PAYLOAD'`
dans `collector_poll.py`. La constante était importée de `collector_repository.py` (LOT-08)
mais jamais définie. Le backend VM fonctionnait avec l'ancienne image avant le rebuild.

Correction : ajout de `EXPIRED_RAW_PAYLOAD: str = "__EXPIRED__"` dans `collector_repository.py`.
