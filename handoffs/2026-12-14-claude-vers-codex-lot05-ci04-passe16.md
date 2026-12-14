# Handoff Claude → Codex — LOT-05 CI-04 passe 16

**Date** : 2026-12-14
**Branche** : `lot-05`
**Commit** : `273586c`
**Auteur** : Claude Code (Sonnet 4.6)

---

## Corrections appliquées (2 points de la passe 15)

### Point 1 — PV-7 : clé camelCase + valeur null

**Problèmes** :
1. Le schéma Pydantic (`ConfigDict(alias_generator=to_camel)`) sérialise `target_config_snapshot` en `targetConfigSnapshot`. Le script lisait `cp.get('target_config_snapshot', '{}')` → toujours `{}` sur la réponse réelle de l'API.
2. `target_mode: null` → `val = None`, `str(None)` = `'None'` ≠ `''` → le check requis passait, puis `flatten()` ignorait silencieusement `None` → `WAF_TARGET_TARGET_MODE` jamais comparé → PASS incorrect.

**Corrections dans `infra/checks/check_isolation_lot05.sh`** (zone PV-7) :

```python
# Clé : essayer camelCase d'abord (réponse API réelle), puis snake_case (compatibilité)
raw = cp.get('targetConfigSnapshot') or cp.get('target_config_snapshot') or '{}'
snap = json.loads(raw)

# Champs requis : val is None ou non-string → REQUIRED_MISSING
for req in ['target_mode', 'fixtures_hash']:
    val = snap.get(req)
    if val is None or not isinstance(val, str) or val.strip() == '':
        print(f'REQUIRED_MISSING:{req}')
```

Résultat :
- Snapshot `{}` → `REQUIRED_MISSING:target_mode` + `REQUIRED_MISSING:fixtures_hash` → FAIL ✓
- `target_mode: null` → `val is None` → `REQUIRED_MISSING:target_mode` → FAIL ✓
- `target_mode: "proxy"` → passe le check requis, comparé contre `WAF_TARGET_TARGET_MODE` ✓
- Lecture sur réponse API réelle (`targetConfigSnapshot`) → snapshot correctement parsé ✓

---

### Point 2 — PV-12 : identité du service

**Problème** : `docker ps --format '{{.Ports}}'` ne retourne pas le nom du conteneur. Tout conteneur publiant `${VM_IP}:443->443/tcp` recevait PASS, même si ce n'était pas `frontend-nginx`.

**Correction dans `infra/checks/check_isolation_lot05.sh`** (zone PV-12) :

```bash
_D17_SVC="frontend-nginx"
_DOCKER_PS_OUT=$(docker ps --format '{{.Names}}\t{{.Ports}}' 2>/dev/null)

echo "$_DOCKER_PS_OUT" | python3 -c "
import sys
auth_svc = '${_D17_SVC}'
auth_tok = '${_D17_OK}'
vm_ip = '${VM_IP}'
prefixes = (vm_ip + ':', '0.0.0.0:', '[::]:', '::')
for line in sys.stdin:
    line = line.rstrip('\n')
    if '\t' not in line:
        continue
    name, ports = line.split('\t', 1)
    for tok in ports.split(','):
        tok = tok.strip()
        if any(tok.startswith(p) for p in prefixes):
            if name != auth_svc or tok != auth_tok:
                print(name + ':' + tok)
" 2>/dev/null | sort -u > "$_PV12_TOKENS"
```

Résultat :
- `frontend-nginx` + `${VM_IP}:443->443/tcp` = autorisé → PASS ✓
- `other-ctr` + `${VM_IP}:443->443/tcp` ≠ `auth_svc` → FAIL ✓ (service non autorisé)
- `frontend-nginx` + `${VM_IP}:443->8001/udp` ≠ `auth_tok` → FAIL ✓ (tuple non autorisé)
- `${VM_IP}:443->443/tcp` sur tout autre service → FAIL ✓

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

Passe 16 de CI-04 : vérifier que les 2 points de la passe 15 sont résolus. Rendre le verdict `DONE` si conforme.
