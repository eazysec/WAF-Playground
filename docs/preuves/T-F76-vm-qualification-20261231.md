# T-F76 — Qualification VM — Sélection du moteur WAF (F76)

**Date :** 2026-12-31
**Branche :** `transversal/lot14-cloture`
**Commit :** `2c5b470` (feat(f76): sélection du moteur WAF depuis le dashboard)
**VM :** waf-user@192.168.56.101
**Backend image :** `waf-playground-backend:lot-13` + bind mounts F76
**Migration Alembic :** `b3c4d5e6f7a8_lot15_adapter_switch` (HEAD)

---

## Résumé

| Test | Libellé | Résultat |
|------|---------|---------|
| T1 | POST /api/adapters/switch-request → 201 (coraza-crs) | PASS |
| T2 | GET /api/adapters/switch-pending → pending=true, adapterType=coraza-crs | PASS |
| T3 | Doublon switch-request → 409 switch_in_progress | PASS |
| T4 | Shot pendant REQUESTED → autorisé (non bloqué par switch) | PASS |
| T5 | POST /api/adapters/switch-engage → 200, state=ENGAGING | PASS |
| T6 | GET /api/adapters → switchEngaged=true sur coraza-crs | PASS |
| T7 | Shot pendant ENGAGING → 409 switch-engaging | PASS |
| T8 | POST /api/adapters/switch-failed → 200, FAILED, tous inactive | PASS |
| T9 | Shot pendant FAILED → 409 switch-failed | PASS |
| T10 | POST /api/adapters/switch-cancel → 200, état propre | PASS |
| T12 | Bascule complète ModSec → Coraza (docker compose + activate) | PASS |
| T13 | Bascule retour Coraza → ModSec (docker compose + activate) | PASS |
| T-BUG-1 | POST /api/adapters/activate efface switch_failed (fix activate_by_type) | PASS |

**Total : 13/13 PASS**

---

## Détail des tests

### T1 — switch-request vers coraza-crs

```
POST /api/adapters/switch-request {"adapterType": "coraza-crs"}
→ 201 {"id": "...", "adapterType": "coraza-crs", "switchRequested": true, "switchRequestedAt": "..."}
```

### T2 — switch-pending

```
GET /api/adapters/switch-pending
→ {"pending": true, "adapterType": "coraza-crs", "adapterId": "...", "requestedAt": "..."}
```

### T3 — doublon switch-request → 409

```
POST /api/adapters/switch-request {"adapterType": "modsecurity-crs"}
→ 409 {"type": "...", "detail": "switch_in_progress"}
```

### T4 — shot pendant REQUESTED → autorisé

```
POST /api/shots {...}
→ 400 (champs manquants) — pas de 409 switch-en-cours
```
Comportement attendu : les shots ne sont bloqués qu'en état ENGAGING ou FAILED.

### T5 — switch-engage → ENGAGING

```
POST /api/adapters/switch-engage {"adapterType": "coraza-crs"}
→ 200 {"adapterType": "coraza-crs", "switchEngaged": true}
```

### T6 — GET /api/adapters pendant ENGAGING

```
→ coraza-crs: switchEngaged=true, modsecurity-crs: isActive=true
```

### T7 — shot pendant ENGAGING → 409

```
POST /api/shots {...}
→ 409 {"detail": "switch-engaging"}
```

### T8 — switch-failed → état FAILED

```
POST /api/adapters/switch-failed {"adapterType": "coraza-crs", "error": "test"}
→ 200
GET /api/adapters → coraza-crs: switchFailed=true, modsecurity-crs: isActive=false
```

### T9 — shot pendant FAILED → 409

```
POST /api/shots {...}
→ 409 {"detail": "switch-failed"}
```

### T10 — switch-cancel → état propre

```
POST /api/adapters/switch-cancel {"adapterType": "coraza-crs"}
→ 200
GET /api/adapters → modsecurity-crs: isActive=true, tous switch fields=false
```

### T12 — bascule complète ModSec → Coraza

```bash
# switch-request → switch-engage → docker compose up waf (image coraza:lot-09) → switch-activate
POST /api/adapters/switch-request {"adapterType": "coraza-crs"} → 201
POST /api/adapters/switch-engage  {"adapterType": "coraza-crs"} → 200
docker compose -p waf ... -f docker-compose.lot-09.coraza.yml up -d waf
# Coraza container démarré (waf-playground-coraza:lot-09)
POST /api/adapters/activate {"adapterType": "coraza-crs"} → 204
GET /api/waf/health → {"adapter_type": "coraza-crs", "waf_adapter": "coraza-nginx-crs", "status": "healthy"}
GET /api/adapters → coraza-crs: isActive=true, tous switch fields=false
```

### T13 — bascule retour Coraza → ModSec

```bash
POST /api/adapters/switch-request {"adapterType": "modsecurity-crs"} → 201
POST /api/adapters/switch-engage  {"adapterType": "modsecurity-crs"} → 200
VM_IP=192.168.56.101 docker compose -p waf ... (sans coraza overlay) up -d waf
# ModSecurity container démarré (waf-playground-modsecurity:lot-14)
POST /api/adapters/activate {"adapterType": "modsecurity-crs"} → 204
GET /api/waf/health → {"adapter_type": "modsecurity-crs", "waf_adapter": "modsecurity-nginx-crs", "status": "healthy"}
GET /api/adapters → modsecurity-crs: isActive=true, coraza-crs: isActive=false, tous switch fields=false
```

### T-BUG-1 — activate nettoie switch_failed (fix)

```bash
# Simuler FAILED sur coraza-crs
POST /api/adapters/switch-request {"adapterType": "coraza-crs"} → 201
POST /api/adapters/switch-engage  {"adapterType": "coraza-crs"} → 200
POST /api/adapters/switch-failed  {"adapterType": "coraza-crs", "error": "test"} → 200
# État FAILED : coraza-crs: switchFailed=true, modsecurity-crs: isActive=false
POST /api/adapters/activate {"adapterType": "modsecurity-crs"} → 204
# Après fix : coraza-crs: switchFailed=false, modsecurity-crs: isActive=true
```

Correction : `activate_and_clear_switch` utilisé dans tous les cas (suppression de la branche conditionnelle qui appelait `activate_by_type`).

---

## Composants F76 qualifiés

### Backend

- Migration Alembic `b3c4d5e6f7a8` : 4 colonnes `switch_*` sur `AdapterModel` ✓
- 5 endpoints : `switch-request`, `switch-pending`, `switch-engage`, `switch-failed`, `switch-cancel` ✓
- Endpoint `activate` : nettoie l'état switch dans tous les cas ✓
- Blocage shots pendant ENGAGING/FAILED ✓
- `adapter_repository.py` : méthodes switch state machine ✓

### Auto-orchestrate

- `waf-auto-orchestrate.py` : priorité bascule avant expériences ✓
- Support certificat CA auto-signé (`WAF_CA_FILE` + `_SSL_CTX`) ✓
- Flux REQUESTED → ENGAGING → CLI → activate (ou switch-failed) ✓

### Frontend

- Page `/adapters` renommée "Moteur WAF" : polling adaptatif 2s ENGAGING / 10s sinon ✓
- Badge état : ACTIVE (vert) / REQUESTED (bleu) / ENGAGING (jaune, animé) / FAILED (rouge) ✓
- Bouton "Activer" : désactivé pendant ENGAGING/FAILED ✓
- `WafActiveIndicator` : composant compact réutilisable (Playground/Fuzzer/Rule Lab) ✓
- Frontend déployé sur VM (docker cp + nginx reload) ✓

---

## Tests locaux

- 17/17 pytest (tests/lot15/test_tdd_lot15_f76.py) PASS

---

## Statut

**QUALIFIED** — En attente acceptation humaine.
