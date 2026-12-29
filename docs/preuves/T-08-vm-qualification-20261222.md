# T-08-H — Qualification VM LOT-08

**Date :** 2026-12-22T22-35-37Z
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
| G41-modsecurity | ✅ PASS | Adaptateur modsecurity-crs : hot_reload supporté. POST /api/waf/config → 200 (pl=2). z-99 présent (TX.blocking_paranoia_level). |
| G41-coraza | ⚠️ INDET | Coraza non déployé dans cette passe — hot_reload non qualifiable (D-47 conditionnel). |
| G42 | ✅ PASS | Cycle comportemental PL1→PL2 confirmé sur ModSecurity-CRS. PL=1 : payload SQL "\|\|" → HTTP 404 (non bloqué). PL=2 : payload SQL "\|\|" → HTTP 403 (bloqué, règle 942120 active). WAF IP: 172.31.2.3. |
| G43 | ✅ PASS | POST /api/waf/config pendant run RUNNING → HTTP 409 "Cannot modify WAF config: 1 run(s) in flight" |
| G43-config-unchanged | ✅ PASS | Config après tentative bloquée: mode=unknown (inchangé, GET 200) |
| G44-api-409 | ✅ PASS | POST /api/waf/config avec TUNING_UNCERTAIN → HTTP 409 "Cannot modify WAF config: lab state is 'tuning_uncertain'" |
| G44-banner | ✅ PASS | BlockingBanner TUNING_UNCERTAIN visible sur /rule-lab: "État TUNING_UNCERTAIN — configuration effective indéterminée. Résolution manuell" |
| G44-apply-disabled | ✅ PASS | Bouton Appliquer désactivé en état TUNING_UNCERTAIN |
| G45-intent-blocks | ✅ PASS | INTENT non finalisé bloque nouvelle saga → HTTP 409 "A tuning operation (id=b329f89d-f5ee-4afb-83d8-34166218b7d1) is already in progress (INTENT)" |
| G45-intent-persists | ✅ PASS | WafTuningOperation INTENT persistée en DB: INTENT found: id=b329f89d-f5ee-4afb-83d8-34166218b7d1 |
| G45-startup-reconciliation | ✅ PASS | Lifespan détecte INTENT non finalisée au démarrage → env_status=tuning_uncertain (bloc actif) |
| G46 | ✅ PASS | Exclusion CRS confirmée sur ModSecurity-CRS (SecRuleRemoveById). PL=2 sans exclusion : payload "\|\|" → HTTP 403 (bloqué). PL=2 + exclusion rule 942120 : payload "\|\|" → HTTP 404 (non bloqué). WAF IP: 172.31.2.3. |
| G47-endpoint | ⚠️ INDET | POST /api/waf/rollback → HTTP 200: {"ok":true,"rollback_op_id":"fb6f9337-2e7d-4e4a-b896-802d5a5ca052","restored_to":{"paranoia_level":1,"inbound_anomaly_threshold":5,"outbound_anomaly_threshold":4,"product_version":"3.0.12","crs_version":"4.9.0"}} |
| G47-behavioral | ✅ PASS | Rollback ModSecurity-CRS confirmé. PL=2 APPLIED (op=3c048792) : payload "\|\|" → 403 (bloqué). POST /api/waf/rollback → 200 (ROLLBACK_APPLIED, restauré vers: {"paranoia_level":1,"inbound_anomaly_threshold":5,"outbound_anomaly_threshold":4). Après rollback : payload "\|\|" → 404 (blocage levé). WAF IP: 172.31.2.3. |
| G48-schema | ✅ PASS | Schema Run contient source_run_id et un champ corpus — rejeu post-tuning implémenté |
| G48-behavioral | ✅ PASS | Source run (id=7ff90127) corpus_hash=g48g49-qual-corpus…, status=COMPLETED. Replay run (id=edcb5f27) : source_run_id=7ff90127 ✓, corpus_hash identique ✓. Lien run→source tracé en DB conformément à UC-TUN-003 (T-08-D). |
| G49-endpoint | ✅ PASS | GET /api/runs/{id_a}/compare/{id_b} → 404 (endpoint présent, runs inexistants attendus) |
| G49-compare | ✅ PASS | GET /api/runs/7ff90127/compare/edcb5f27 → 200. Structure D-46 complète (15 champs requis). comparability=comparable, fpCorrected=0, fnIntroduced=0. Métriques null/no_evaluation_result (aucun ScenarioResult — attendu sur runs injectés sans exécution réelle). |

## Synthèse G40–G49

| Résultat | Valeur |
|----------|--------|
| PASS | 24 |
| FAIL | 0 |
| INDET | 2 |

## Erreurs JS

Aucune erreur JS.
