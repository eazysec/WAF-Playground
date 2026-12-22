# T-08-H — Qualification VM LOT-08

**Date :** 2026-12-22T00-06-22Z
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
| G41-no-waf | ✅ PASS | Adaptateur no-WAF : hot_reload non supporté, POST /api/waf/config → 422 "configuration modification not supported for this adapter" |
| G41-modsecurity | ⚠️ INDET | ModSecurity non déployé dans cette passe — hot_reload non qualifiable (D-47 non déclenché) |
| G41-coraza | ⚠️ INDET | Coraza non déployé dans cette passe — hot_reload non qualifiable (D-47 non déclenché) |
| G42 | ⚠️ INDET | Adaptateur actif: passthrough — test comportemental paranoia level 1→2 nécessite ModSecurity ou Coraza (D-47 conditionnel) |
| G43 | ✅ PASS | POST /api/waf/config pendant run RUNNING → HTTP 409 "Cannot modify WAF config: 1 run(s) in flight" |
| G43-config-unchanged | ✅ PASS | Config après tentative bloquée: mode=passthrough (inchangé, GET 200) |
| G44-api-409 | ✅ PASS | POST /api/waf/config avec TUNING_UNCERTAIN → HTTP 409 "Cannot modify WAF config: lab state is 'tuning_uncertain'" |
| G44-banner | ✅ PASS | BlockingBanner TUNING_UNCERTAIN visible sur /rule-lab: "État TUNING_UNCERTAIN — configuration effective indéterminée. Résolution manuell" |
| G44-apply-disabled | ✅ PASS | Bouton Appliquer désactivé en état TUNING_UNCERTAIN |
| G45-intent-blocks | ✅ PASS | INTENT non finalisé bloque nouvelle saga → HTTP 409 "A tuning operation (id=85bc8332-e5b9-4bf9-bd96-662cbb3622c0) is already in progress (INTENT)" |
| G45-intent-persists | ✅ PASS | WafTuningOperation INTENT persistée en DB (détectable au redémarrage): INTENT found: id=85bc8332-e5b9-4bf9-bd96-662cbb3622c0 |
| G45-startup-reconciliation | ⚠️ INDET | Startup reconciliation INTENT (redémarrage + vérification moteur) non implémentée dans main.py lifespan — à vérifier en T-08-G |
| G46 | ⚠️ INDET | Adaptateur actif: passthrough — test comportemental exclusion CRS nécessite ModSecurity ou Coraza |
| G47-endpoint | ✅ PASS | POST /api/waf/rollback sans snapshot → HTTP 404 "No applied tuning operation found to rollback" (endpoint opérationnel) |
| G47-behavioral | ⚠️ INDET | 0 snapshot disponible — rollback comportemental non testable (nécessite une application préalable réussie) |
| G48-schema | ⚠️ INDET | Schema Run : source_run_id=false, corpus=false — champs détectés: [] |
| G48-behavioral | ⚠️ INDET | Rejeu post-tuning non qualifiable sans les champs source_run_id/corpus_hash dans le schéma |
| G49-endpoint | ✅ PASS | GET /api/runs/{id_a}/compare/{id_b} → 404 (endpoint présent, runs inexistants attendus) |
| G49-compare | ⚠️ INDET | 0 run(s) COMPLETED trouvé(s) — comparaison D-46 nécessite 2 runs COMPLETED |

## Synthèse G40–G49

| Résultat | Valeur |
|----------|--------|
| PASS | 18 |
| FAIL | 0 |
| INDET | 9 |

## Erreurs JS

Aucune erreur JS.
