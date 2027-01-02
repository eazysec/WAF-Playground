# T-08-H — Qualification VM LOT-08

**Date :** 2027-01-01T21-20-12Z
**VM :** 192.168.56.101
**URL :** https://192.168.56.101

## Non-régression G1–G39

| Résultat | Valeur |
|----------|--------|
| PASS | 23 |
| FAIL | 0 |
| INDET | 9 |

## G40–G49

| Contrôle | Verdict | Détail |
|----------|---------|--------|
| G40-fr-page | ✅ PASS | /fr: Rule Lab chargé (data-testid="rule-lab" présent) |
| G40-fr-paranoia | ✅ PASS | /fr: sélecteur paranoia level présent |
| G40-fr-monaco | ✅ PASS | /fr: éditeur exclusions (data-testid="exclusion-editor") présent |
| G40-fr-i18n | ✅ PASS | /fr: libellés "Atelier de règles" et "Appliquer" présents |
| G40-en-page | ✅ PASS | /en: Rule Lab chargé (data-testid="rule-lab" présent) |
| G40-en-paranoia | ✅ PASS | /en: sélecteur paranoia level présent |
| G40-en-monaco | ✅ PASS | /en: éditeur exclusions (data-testid="exclusion-editor") présent |
| G40-en-i18n | ✅ PASS | /en: libellés "Rule Lab" et "Apply" présents |
| G41-modsecurity | ❌ FAIL | Adaptateur modsecurity-crs, POST /api/waf/config → HTTP 500 (attendu 200): {"type":"https://waf-playground.local/errors/500","title":"Error","status":500,"detail":"WAF config_ |
| G41-coraza | ⚠️ INDET | Coraza non déployé dans cette passe — hot_reload non qualifiable (D-47 conditionnel). |
| G42 | ✅ PASS | Cycle comportemental PL1→PL2 confirmé sur ModSecurity-CRS. PL=1 : payload SQL "\|\|" → HTTP 404 (non bloqué). PL=2 : payload SQL "\|\|" → HTTP 403 (bloqué, règle 942120 active). WAF IP: 172.31.2.3. |
| G43 | ✅ PASS | POST /api/waf/config pendant run RUNNING → HTTP 409 "Cannot modify WAF config: 1 run(s) in flight" |
| G43-config-unchanged | ✅ PASS | Config après tentative bloquée: mode=unknown (inchangé, GET 200) |
| G44 | ⚠️ INDET | Erreur test G44: Python error (exit 1): Traceback (most recent call last):
  File "<stdin>", line 5, in <module>
ImportError: cannot import name 'EnvStatus' from 'backend.infrastructure.db.models' (/app/backend/infrastructure/db/models.py) |
| G45-intent-blocks | ✅ PASS | INTENT non finalisé bloque nouvelle saga → HTTP 409 "A tuning operation (id=d8b45d3b-862a-4702-af5f-437ff9bdd1b9) is already in progress (INTENT)" |
| G45-intent-persists | ✅ PASS | WafTuningOperation INTENT persistée en DB: INTENT found: id=d8b45d3b-862a-4702-af5f-437ff9bdd1b9 |
| G45 | ⚠️ INDET | Erreur test G45: Python error (exit 1): Traceback (most recent call last):
  File "<stdin>", line 5, in <module>
ImportError: cannot import name 'EnvStatus' from 'backend.infrastructure.db.models' (/app/backend/infrastructure/db/models.py) |
| G46 | ❌ FAIL | Exclusion inattendue : sans_excl→404 (attendu 403), avec_excl_942120→404 (attendu ≠403). WAF IP: 172.31.2.3. |
| G47-endpoint | ⚠️ INDET | POST /api/waf/rollback → HTTP 200: {"ok":true,"rollback_op_id":"41460453-fe10-4cfc-954a-c160a24ea8fe","restored_to":{"paranoia_level":2,"inbound_anomaly_threshold":5,"outbound_anomaly_threshold":4,"rule_engine":"blocking","product_version":"3.0.12","crs_version":"4.9.0","exclusions":["942120"]}} |
| G47-behavioral | ⚠️ INDET | Pré-rollback : payload "\|\|" → HTTP 404 (attendu 403 — rollback sans référence de blocage) |
| G48-schema | ✅ PASS | Schema Run contient source_run_id et un champ corpus — rejeu post-tuning implémenté |
| G48-behavioral | ✅ PASS | Source run (id=d843f0c8) corpus_hash=g48g49-qual-corpus…, status=COMPLETED. Replay run (id=0a711bed) : source_run_id=d843f0c8 ✓, corpus_hash identique ✓. Lien run→source tracé en DB conformément à UC-TUN-003 (T-08-D). |
| G49-endpoint | ✅ PASS | GET /api/runs/{id_a}/compare/{id_b} → 404 (endpoint présent, runs inexistants attendus) |
| G49-compare | ✅ PASS | GET /api/runs/d843f0c8/compare/0a711bed → 200. Structure D-46 complète (17 champs requis). comparability=not_comparable, fpCorrected=0, fnIntroduced=0. Métriques null/no_evaluation_result (aucun ScenarioResult — attendu sur runs injectés sans exécution réelle). |

## Synthèse G40–G49

| Résultat | Valeur |
|----------|--------|
| PASS | 17 |
| FAIL | 2 |
| INDET | 5 |

## Erreurs JS

Aucune erreur JS.
