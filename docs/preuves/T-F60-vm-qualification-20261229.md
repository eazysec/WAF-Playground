# Qualification VM — F60 : UX cibles (niveaux déclaré / activé / on-demand / dernière observation)

**Date** : 2026-12-29
**Branche** : lot-14
**Commit** : 2f35041 (specs Playwright + preuve : à commiter)
**Moteur qualifié** : ModSecurity (actif), Coraza (G-CHECK-3 validé)
**VM** : waf-user@192.168.56.101

---

## Résultats

| Check | Description | Résultat | Détail |
|-------|-------------|----------|--------|
| G-CHECK-1 | Filtration Expérimentation | PASS | `PLAYGROUND_ACTIVE_TARGETS=juice-shop,dvwa` → retourne default+juice-shop+dvwa, activated=true pour les 3 |
| G-CHECK-2 | Administration complète (scope=all) | PASS | 4 targets : default/juice-shop/dvwa/webgoat. webgoat : enabled=true, activated=false |
| G-CHECK-3 (ModSec) | Probe cible activée — résultat qualifié | PASS | juice-shop up → waf_reachable=true, target_inferred=true, basis=http_success, HTTP 200 |
| G-CHECK-3 (Coraza) | Probe cible activée — Coraza | PASS | Même résultat : basis=http_success, HTTP 200 |
| G-CHECK-4+ | Probe cible non activée → 409 | PASS | webgoat non activée → HTTP 409 + message explicite |
| G-CHECK-4- | Probe target inconnue → 404 | PASS | nonexistent → HTTP 404 (handler global) |
| G-CHECK-5 | Probe cible activée, container down | PASS | dvwa arrêté → waf_reachable=true, target_inferred=false, basis=gateway_error, HTTP 502 |
| G-CHECK-6 | Absence de pollution étendue | PASS | 0 Run, 0 ScenarioResult, 0 normalized_events, 0 raw_waf_events créés. Entrée WAF native log : +1 (attendu, filtrable par UA). |
| G-CHECK-8 | Invalidation cache après POST /api/waf/config | PASS | checked_at différent après apply → probe relancée |
| G-CHECK-9 | Segmentation réseau préservée | PASS | check_target utilise uniquement WAF_URL+waf_vhost+default_path, aucun appel baseline_url ni waf_backend_url |

| G-CHECK-7 | Fraîcheur UI (Playwright) | PASS | 16/16 tests Playwright PASS : badge apparaît en < 10s, âge affiché (Xs/Xmin), spinner visible, A→B→A anti-stale, non-régression API. |

---

## Données brutes G-CHECK-1

```
default enabled=True activated=True
juice-shop enabled=True activated=True
dvwa enabled=True activated=True
```

## Données brutes G-CHECK-2 (scope=all)

```
default enabled=True activated=True
juice-shop enabled=True activated=True
dvwa enabled=True activated=True
webgoat enabled=True activated=False
```

## Données brutes G-CHECK-3

```json
{"target_id":"juice-shop","checked_at":"2026-12-26T02:11:50.652409+00:00","waf_reachable":true,"target_inferred":true,"basis":"http_success","waf_http_status":200}
```

## Données brutes G-CHECK-5

```json
{"target_id":"dvwa","checked_at":"2026-12-26T02:13:49.177471+00:00","waf_reachable":true,"target_inferred":false,"basis":"gateway_error","waf_http_status":502}
```

## Données brutes G-CHECK-6 (pollution étendue)

```
=== AVANT ===
runs: 637
scenario_results: 660
normalized_events: 251
raw_waf_events: 251
Entrées WAF log (UA: waf-playground-probe/1): 23

=== Invalidation cache : POST /api/waf/config → HTTP 200 ===
=== Probe fraîche juice-shop : waf_reachable=true, basis=http_success, HTTP 200 ===

=== APRÈS ===
runs: 637                  (delta=0)
scenario_results: 660      (delta=0)
normalized_events: 251     (delta=0)
raw_waf_events: 251        (delta=0)
Entrées WAF log: 24        (delta=+1 — attendu, probe atteint le WAF)

Dernières entrées WAF log (waf-playground-probe/1) :
172.31.2.2 - - [26/Dec/2026:02:26:51 +0000] "HEAD /login.php HTTP/1.1" 200 0 "-" "waf-playground-probe/1" "-"
172.31.2.2 - - [26/Dec/2026:02:27:27 +0000] "HEAD /lab/http HTTP/1.1" 307 0 "-" "waf-playground-probe/1"
172.31.2.2 - - [26/Dec/2026:02:43:14 +0000] "HEAD /rest/products/search?q= HTTP/1.1" 200 0 "-" "waf-playground-probe/1" "-"

Conclusion : zéro pollution DB (runs/scenario_results/normalized_events/raw_waf_events inchangés).
Les probes apparaissent dans les logs WAF natifs (comportement normal préservé, filtrable par UA).
```

## Données brutes G-CHECK-8

```
Probe 1 checked_at: 2026-12-26T02:14:44.917831+00:00
Apply POST /api/waf/config → HTTP 200 (APPLIED)
Probe 2 checked_at: 2026-12-26T02:14:48.096715+00:00
G-CHECK-8 PASS : cache invalidé (checked_at différent)
```

---

## Statut

**F60 QUALIFIÉ** — 10/10 checks PASS. G-CHECK-7 validé par 16/16 tests Playwright (badge fraîcheur, spinner, A→B→A anti-stale, non-régression API). G-CHECK-6 étendu : zéro pollution DB (normalized_events + raw_waf_events inchangés), logs WAF natifs préservés.
