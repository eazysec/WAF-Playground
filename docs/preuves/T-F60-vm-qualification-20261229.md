# Qualification VM — F60 : UX cibles (niveaux déclaré / activé / on-demand / dernière observation)

**Date** : 2026-12-29
**Branche** : lot-14
**Commit** : 2f35041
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
| G-CHECK-6 | Absence de pollution (10 probes) | PASS | BEFORE runs=629/sr=651 = AFTER runs=629/sr=651 (0 Run, 0 ScenarioResult créés) |
| G-CHECK-8 | Invalidation cache après POST /api/waf/config | PASS | checked_at différent après apply → probe relancée |
| G-CHECK-9 | Segmentation réseau préservée | PASS | check_target utilise uniquement WAF_URL+waf_vhost+default_path, aucun appel baseline_url ni waf_backend_url |

G-CHECK-7 (fraîcheur UI) : non testable par automation — à vérifier visuellement dans l'interface.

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

## Données brutes G-CHECK-6

```
BEFORE runs=629 scenario_results=651
AFTER  runs=629 scenario_results=651
G-CHECK-6 PASS : zero pollution (10 probes sur 2 targets)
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

**F60 QUALIFIÉ** — 9/9 checks PASS (G-CHECK-7 requiert vérification visuelle UI).
