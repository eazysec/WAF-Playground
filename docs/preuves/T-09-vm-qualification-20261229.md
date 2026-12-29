# T-09-G — Qualification VM LOT-09

**Date :** 2026-12-29T22-55-49Z
**VM :** 192.168.56.101
**URL :** https://192.168.56.101

## Non-régression G1–G49

| Résultat | Valeur |
|----------|--------|
| PASS | 23 |
| FAIL | 0 |
| INDET | 9 |

## G50–G56

| Contrôle | Verdict | Détail |
|----------|---------|--------|
| G50-vm-isolation | ✅ PASS | check_isolation_vm.sh → exit 0, 14 PASS, 0 FAIL |
| G50-host-isolation | ⚠️ INDET | check_isolation_host.sh → exit 2, 11 PASS, 0 FAIL, 0 INDET |
| G51-watchdog-active | ✅ PASS | waf-watchdog-guest.service actif. API /api/health → HTTP 200, watchdog=unknown. Port série configuré: false |
| G51-dashboard-healthy | ⚠️ INDET | Dashboard chargé mais HEALTHY non visible dans le texte. watchdog-status: "" |
| G52-blocking-banner | ⚠️ INDET | WATCHDOG_STATUS=FAILED injecté. BlockingBanner data-testid non trouvée mais mots-clés watchdog/failed dans page: false. bannerText="" |
| G53-deploy | ✅ PASS | Conteneur waf-waf utilise l'image Coraza: waf-playground-coraza:lot-09 |
| G53-watcher | ✅ PASS | Logs Coraza WAF: [coraza-watcher] Démarrage. Répertoire config: /var/waf-config
[coraza-watcher] Config trouvée au démarrage — application (réconciliation)
2026/12/26  |
| G53-behavioral-pl | ⚠️ INDET | POST PL=1 Coraza → HTTP 409: {"type":"https://waf-playground.local/errors/409","title":"Error","status":409," |
| G53-behavioral-excl | ⚠️ INDET | PL=1 non applicable — test exclusion sauté |
| G54-studio-timeline | ⚠️ INDET | Timeline non trouvée — Studio chargé: true |
| G54-studio-graph | ⚠️ INDET | Graphe causal non trouvé dans la page |
| G54-g33-row | ⚠️ INDET | data-testid="recall-det" absent sur /benchmark. Métriques recall présentes: false |
| G54-g32-passthrough | ⚠️ INDET | Aucun run no-waf COMPLETED — G32 passthrough non qualifiable |
| G54-g34-partial | ⚠️ INDET | Aucun run COMPLETED avec data_completeness=partial — G34 non qualifiable dans cette passe (nécessite dropped_count > 0) |
| G55-workshops-list | ✅ PASS | GET /api/learning/workshops → HTTP 200, 8 ateliers, W-09 trouvé (status=READY, lot_minimum=undefined) |
| G55-start-w09 | ✅ PASS | POST /api/learning/workshops/W-09/start → 200 ok. checkpoint_id=, instructions_md: absentes (1 checkpoint(s) factory/instructor) |
| G55-ui-workshop | ✅ PASS | Page /learning chargée, W-09/benchmark visible: true |
| G56-benchmark-runs | ✅ PASS | 30 runs ModSecurity + 3 runs Coraza COMPLETED disponibles |
| G56-compare-d46 | ✅ PASS | GET compare ModSec/7346a4c7 vs Coraza/540f1fd2 → 200. Structure D-46 complète (15 champs). comparability=comparable_with_reservations, ModSec=unknown, Coraza=unknown |

## Synthèse G50–G56

| Résultat | Valeur |
|----------|--------|
| PASS | 9 |
| FAIL | 0 |
| INDET | 10 |

## Erreurs JS

Aucune erreur JS.
