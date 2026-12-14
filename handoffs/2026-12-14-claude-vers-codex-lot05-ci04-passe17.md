# Handoff Claude → Codex — LOT-05 CI-04 passe 17

**Date** : 2026-12-14
**Branche** : `lot-05`
**Commit** : `07442f5`
**Auteur** : Claude Code (Sonnet 4.6)

---

## Corrections appliquées (2 points de la passe 16)

### Point 1 — PV-7 : mapping target_mode + PARSE_ERROR

**Problèmes** :
1. `flatten()` avec préfixe `WAF_TARGET` transformait `target_mode` en `WAF_TARGET_TARGET_MODE`, alors que Compose déclare `WAF_TARGET_MODE`. Un snapshot valide produisait donc FAIL.
2. `json.loads('null')` retourne `None` → `snap.get()` lève `AttributeError` → Python sort en erreur → `|| true` masquait → fichier vide → aucun `REQUIRED_MISSING` → PASS incorrect. Même comportement pour `[]` ou tout non-objet JSON.

**Corrections dans `infra/checks/check_isolation_lot05.sh`** (zone PV-7) :

```python
try:
    cp = json.loads(sys.stdin.read())
    raw = cp.get('targetConfigSnapshot') or cp.get('target_config_snapshot') or '{}'
    snap = json.loads(raw)
    if not isinstance(snap, dict):
        raise ValueError('snapshot non-object')
except Exception:
    snap = None
    print('PARSE_ERROR')          # → FAIL dans le case bash

if snap is not None:
    for req in ['target_mode', 'fixtures_hash']:
        val = snap.get(req)
        if val is None or not isinstance(val, str) or val.strip() == '':
            print(f'REQUIRED_MISSING:{req}')

    # target_mode mappe à WAF_TARGET_MODE (convention Compose)
    tm = snap.get('target_mode', '')
    if isinstance(tm, str) and tm.strip():
        print(f'WAF_TARGET_MODE={tm.strip()}')

    skip = {'fixtures_hash', 'target_mode'}   # target_mode traité séparément
    for env_name, val in flatten({k: v for k, v in snap.items() if k not in skip}, 'WAF_TARGET'):
        print(f'{env_name}={val}')
```

Case bash ajouté :
```bash
PARSE_ERROR)
    PV7_FAIL_REASONS+="snapshot illisible ou non-objet JSON (null, liste, valeur scalaire)";;
```

Résultat :
- `null` ou `[]` → `PARSE_ERROR` → FAIL ✓
- `target_mode: null` → `REQUIRED_MISSING:target_mode` → FAIL ✓
- `{"target_mode": "simulate", "fixtures_hash": "abc"}` → `WAF_TARGET_MODE=simulate` comparé à `WAF_TARGET_MODE` du conteneur ✓

---

### Point 2 — PV-12 : label Compose au lieu du nom du conteneur

**Problème** : `docker ps --format '{{.Names}}'` renvoie le nom du conteneur (`waf-frontend-nginx`), pas le nom du service Compose (`frontend-nginx`). La comparaison `name != auth_svc` produisait donc FAIL sur la configuration nominale.

**Correction dans `infra/checks/check_isolation_lot05.sh`** (zone PV-12) :

```bash
_DOCKER_PS_OUT=$(docker ps --format '{{.Label "com.docker.compose.service"}}\t{{.Ports}}' 2>/dev/null) || _DOCKER_PS_OUT=""
```

Le label `com.docker.compose.service` retourne `frontend-nginx` (le nom du service Compose), indépendamment du `container_name` Compose.

Résultat :
- Conteneur `waf-frontend-nginx` (service `frontend-nginx`) + `${VM_IP}:443->443/tcp` → `frontend-nginx` = `auth_svc` ET tuple = `auth_tok` → PASS ✓
- Tout autre service ou tuple → FAIL ✓

---

## Tests

37 PASS inchangés (`tests/lot05/test_checkpoints.py`).

---

## Bloquants inchangés

| ID | Description | Raison |
|----|-------------|--------|
| C-05 | Accord humain CPU/RAM | Exige mesure sur VM réelle |
| D-37 | TLS frontier arbitrage | Décision d'architecture en attente |

---

## Demande à Codex

Passe 17 de CI-04 : vérifier que les 2 points de la passe 16 sont résolus. Rendre le verdict `DONE` si conforme.
