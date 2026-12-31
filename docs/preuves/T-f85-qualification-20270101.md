# Preuve de qualification — F85 Play with conf WAF

**Date :** 2027-01-01
**Branche :** `transversal/lot14-cloture`
**VM :** 192.168.56.101
**Script :** `exploitation/qualify-f85-vm.sh`

## Résultats

9 PASS / 0 FAIL / 0 INDET

| ID | Description | Résultat |
|----|-------------|---------|
| F85-01 | GET /api/waf/config/effective retourne config + ack | PASS |
| F85-02 | config contient paranoia_level + rule_engine + inbound_anomaly_threshold | PASS |
| F85-03 | ack.in_sync présent dans la réponse effective | PASS |
| F85-04 | POST custom_fragment valide → APPLIED | PASS |
| F85-05 | in_sync=true après application fragment valide | PASS |
| F85-06 | POST custom_fragment avec SecAuditLog → rejeté | PASS |
| F85-07 | POST audit_engine=On → APPLIED | PASS |
| F85-08 | POST audit_engine=All (invalide) → rejeté | PASS |
| F85-09 | config.custom_fragment présent dans /api/waf/config/effective après application | PASS |

## Tests unitaires

- `tests/unit/test_waf_config_f85.py` : 33/33 PASS
- `src/frontend/src/test/t-f85.test.tsx` : 11/11 PASS

## Périmètre qualifié

**Phase A — Lecture config effective :**
- `GET /api/waf/config/effective` expose `config` (overlay config-request.json + env-vars) et `ack` (applied_at + in_sync).
- `in_sync` : compare SHA256 de config-request.json avec config_hash dans config-ack.json.
- `config_read()` overlay depuis disque sur `modsecurity.py` et `coraza.py`.

**Phase B — Fragment natif (z-93-custom.conf) :**
- Backend accepte `custom_fragment` ≤ 10 000 chars sans patterns interdits.
- Patterns interdits (`SecAuditLog`, `exec:`, `@inspectFile`, `x-waf-`, `x-request-id`, `Include`, `IncludeOptional`) : refusés en 422 par le backend.
- Watcher vérifie également les patterns interdits + IDs CRS réservés (900000-999999, 1000000+) → ack success=false si violé.
- Fragments valides : watcher écrit z-93-custom.conf, nginx rechargé, ack success=true.

**Phase C — Paramètre guidé audit_engine :**
- `audit_engine` accepté pour Off / RelevantOnly / On → watcher écrit z-95-audit.conf, nginx rechargé.
- Valeur inconnue (`All`) : rejetée en 422 par le backend.

## Composants modifiés

| Fichier | Modification |
|---------|-------------|
| `src/waf_sdk/adapters/modsecurity.py` | `config_read()` overlay + `reload_config()` custom_fragment/audit_engine |
| `src/waf_sdk/adapters/coraza.py` | Idem ModSecurity |
| `src/backend/api/routers/waf_config.py` | `_ALLOWED_PARAMS` étendu, validation custom_fragment + audit_engine, `_compute_effective_response()`, `GET /api/waf/config/effective` |
| `waf/modsec-watcher.sh` | `validate_custom_fragment()`, `validate_audit_engine()`, z-93-custom.conf, z-95-audit.conf |
| `waf/coraza-watcher.sh` | Idem ModSecurity |
| `src/frontend/src/routes/RuleLab.tsx` | Phase A panel, Phase B textarea, Phase C select |
| `src/frontend/src/i18n/locales/en/ui.json` | 14 nouvelles clés `rule_lab` |
| `src/frontend/src/i18n/locales/fr/ui.json` | 14 nouvelles clés `rule_lab` |
| `src/frontend/src/fixtures/index.ts` | `simulatedWafConfig` étendu, `simulatedWafConfigEffective` ajouté |
