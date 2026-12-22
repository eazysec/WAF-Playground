# T-08-H — Qualification VM LOT-08

**Date :** 2026-12-22T00-39-29Z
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
| G41-modsecurity | ⚠️ INDET | ModSecurity non déployé dans cette passe (waf-waf-1 introuvable) — hot_reload non qualifiable (D-47 non déclenché). |
| G41-coraza | ⚠️ INDET | Coraza non déployé dans cette passe (waf-waf-1 introuvable) — hot_reload non qualifiable (D-47 non déclenché). |
| G42 | ⚠️ INDET | Adaptateur actif: passthrough — test comportemental paranoia level 1→2 nécessite ModSecurity ou Coraza (D-47 conditionnel) |
| G43 | ✅ PASS | POST /api/waf/config pendant run RUNNING → HTTP 409 "Cannot modify WAF config: 1 run(s) in flight" |
| G43-config-unchanged | ✅ PASS | Config après tentative bloquée: mode=passthrough (inchangé, GET 200) |
| G44-api-409 | ✅ PASS | POST /api/waf/config avec TUNING_UNCERTAIN → HTTP 409 "Cannot modify WAF config: lab state is 'tuning_uncertain'" |
| G44-banner | ✅ PASS | BlockingBanner TUNING_UNCERTAIN visible sur /rule-lab: "État TUNING_UNCERTAIN — configuration effective indéterminée. Résolution manuell" |
| G44-apply-disabled | ✅ PASS | Bouton Appliquer désactivé en état TUNING_UNCERTAIN |
| G45-intent-blocks | ✅ PASS | INTENT non finalisé bloque nouvelle saga → HTTP 409 "A tuning operation (id=8bc4cd17-1203-4f46-91ca-df29ce035128) is already in progress (INTENT)" |
| G45-intent-persists | ✅ PASS | WafTuningOperation INTENT persistée en DB: INTENT found: id=8bc4cd17-1203-4f46-91ca-df29ce035128 |
| G45-startup-reconciliation | ✅ PASS | Lifespan détecte INTENT non finalisée au démarrage → env_status=tuning_uncertain (bloc actif) |
| G46 | ⚠️ INDET | Adaptateur actif: passthrough — test comportemental exclusion CRS nécessite ModSecurity ou Coraza |
| G47-endpoint | ✅ PASS | POST /api/waf/rollback sans snapshot → HTTP 404 "No applied tuning operation found to rollback" (endpoint opérationnel) |
| G47-behavioral | ⚠️ INDET | APPLIED injectée (id=aa5bb57d, PL 1→2). POST /api/waf/rollback → 500 FAILED_APPLICATION (reload_config non supporté par no-WAF — attendu). Snapshot listé (snapCount=1), endpoint fonctionnel. Vérification comportementale (config retour PL1 + WAF bloque différemment) requiert ModSecurity/Coraza. |
| G48-schema | ✅ PASS | Schema Run contient source_run_id et un champ corpus — rejeu post-tuning implémenté |
| G48-behavioral | ✅ PASS | Source run (id=70292aef) corpus_hash=g48g49-qual-corpus…, status=COMPLETED. Replay run (id=829dddae) : source_run_id=70292aef ✓, corpus_hash identique ✓. Lien run→source tracé en DB conformément à UC-TUN-003 (T-08-D). |
| G49-endpoint | ✅ PASS | GET /api/runs/{id_a}/compare/{id_b} → 404 (endpoint présent, runs inexistants attendus) |
| G49-compare | ✅ PASS | GET /api/runs/70292aef/compare/829dddae → 200. Structure D-46 complète (15 champs requis). comparability=comparable, fpCorrected=0, fnIntroduced=0. Métriques null/no_evaluation_result (aucun ScenarioResult — attendu sur runs injectés sans exécution réelle). |

## Synthèse G40–G49

| Résultat | Valeur |
|----------|--------|
| PASS | 22 |
| FAIL | 0 |
| INDET | 5 |

## Erreurs JS

Aucune erreur JS.
