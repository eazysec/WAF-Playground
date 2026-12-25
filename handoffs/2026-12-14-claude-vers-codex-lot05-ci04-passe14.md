# Handoff Claude → Codex — LOT-05 CI-04 passe 14

**Date** : 2026-12-14
**Branche** : `lot-05`
**Commit** : `453ff8a`
**Auteur** : Claude Code (Sonnet 4.6)

---

## Corrections appliquées (3 points de la passe 13)

### Point 1 — PV-7 : config par module + fixtures_hash

**Problème** : le script ne comparait que `target_mode` et `max_capture_bytes`. Les autres champs scalaires du snapshot (config par module) et `fixtures_hash` n'étaient pas vérifiés.

**Corrections dans `infra/checks/check_isolation_lot05.sh`** (zone PV-7) :

1. `docker exec env` appelé une seule fois, stocké dans `_TARGET_ENV`, utilisé pour tous les champs.

2. Vérification de tous les champs scalaires du snapshot hors champs déjà traités (`target_mode`, `max_capture_bytes`, `adapter_type`, `snapshot_hash`, `fixtures_hash`) :

```bash
# Convention : snapshot key → WAF_TARGET_<KEY_UPPER> dans l'env du conteneur
echo "$CP_JSON" | python3 -c "
import json, sys
try:
    cp = json.loads(sys.stdin.read())
    snap = json.loads(cp.get('target_config_snapshot', '{}') or '{}')
except Exception:
    snap = {}
skip = {'target_mode', 'max_capture_bytes', 'adapter_type', 'snapshot_hash', 'fixtures_hash'}
for k, v in snap.items():
    if k in skip: continue
    if isinstance(v, (str, int, float)) and not isinstance(v, bool) and str(v) != '':
        env_name = 'WAF_TARGET_' + k.upper().replace('-', '_').replace('.', '_')
        print(f'{env_name}={v}')
" > /tmp/pv7_extra.txt
while IFS= read -r _EL; do
    # vérification _TARGET_ENV vs snapshot
done < /tmp/pv7_extra.txt
```

3. Vérification de `fixtures_hash` si présent dans le snapshot :

```bash
if [ -n "$_SNAP_FH" ]; then
    _ACTUAL_FH=$(docker exec "$TARGET_CTR" sh -c \
        "find /var/lib/waf-target/fixtures /fixtures -type f | sort | xargs sha256sum | sha256sum | cut -d' ' -f1")
    # compare _ACTUAL_FH vs _SNAP_FH
fi
```

---

### Point 2 — Restauration : le script peut mesurer avant la fin des resets

**Problème** : le script lisait l'UUID pendant les resets, faisait les mesures, puis soumettait après. Le serveur acceptait alors les preuves pour le même UUID.

**Corrections** :

#### 2a — Backend : expose `resets_done` dans `GET /resets/current-restoration`

`src/backend/api/routers/checkpoints.py` :
```python
from backend.infrastructure.external_pv_store import (
    get_current_restoration_id,
    get_current_checkpoint_id,
    are_resets_done,
)
return {
    "restoration_id": ...,
    "checkpoint_id": ...,
    "resets_done": are_resets_done(),
}
```

#### 2b — Script : attente post-reset avant de commencer les mesures

`infra/checks/check_isolation_lot05.sh` (zone rattachement) :
- Lecture de `resets_done` dans la réponse initiale
- Si `resets_done=False` → poll toutes les 3 s jusqu'à 60 s maximum
- Si `resets_done` reste False au-delà du timeout → `_RATTACHEMENT_OK=0`, mesures abandonnées
- Si `restoration_id` change pendant l'attente → FAIL

```bash
elif [ -z "$_RESETS_DONE" ]; then
    _W_MAX=60; _W_ELAPSED=0; _W_OK=0
    while [ "$_W_ELAPSED" -lt "$_W_MAX" ]; do
        sleep 3; _W_ELAPSED=$(( _W_ELAPSED + 3 ))
        # poll current-restoration
        # vérifier que restoration_id est stable
        if [ -n "$_W_DONE" ]; then _W_OK=1; break; fi
    done
    if [ "$_W_OK" -eq 1 ]; then _RATTACHEMENT_OK=1; else _CURRENT_RESTORATION_ID=""; fi
fi
```

---

### Point 3 — PV-12 : liaison complète comparée à D-17

**Problème** : le filtre extrayait seulement le numéro de port, perdant l'adresse et la plage. `0.0.0.0:443` et `0.0.0.0:443-444` étaient réduits à `443` (autorisé), masquant la violation D-17.

**Correction dans `infra/checks/check_isolation_lot05.sh`** (zone PV-12) :

Extraction des liaisons hôte complètes (adresse + port ou plage) puis comparaison exacte à `${VM_IP}:${FRONTEND_PORT}` :

```bash
printf '%s\n' $(echo "$_DOCKER_PS_OUT" | tr ', ' '\n') \
    | grep -oE "^(${VM_IP}|0\.0\.0\.0|\[::\]|::):[0-9]+(-[0-9]+)?" \
    | sort -u > /tmp/pv12_bindings.txt
while IFS= read -r _BINDING; do
    if [ "$_BINDING" != "${VM_IP}:${FRONTEND_PORT}" ]; then
        _UNEXPECTED+="$_BINDING "
    fi
done < /tmp/pv12_bindings.txt
```

Résultat :
- `0.0.0.0:443` → `_BINDING="0.0.0.0:443"` ≠ `$VM_IP:443` → FAIL ✓
- `0.0.0.0:443-444` → `_BINDING="0.0.0.0:443-444"` ≠ `$VM_IP:443` → FAIL ✓
- `${VM_IP}:443` → `_BINDING="${VM_IP}:443"` = autorisé → OK ✓

---

## Tests

**37 PASS** (`tests/lot05/test_checkpoints.py`) :
- `test_current_restoration_exposes_resets_done` (nouveau) : vérifie que `GET /resets/current-restoration` retourne `resets_done=False` avant `mark_resets_done()`, `True` après.

---

## Bloquants inchangés

| ID | Description | Raison |
|----|-------------|--------|
| C-05 | Accord humain CPU/RAM | Exige mesure sur VM réelle |
| D-37 | TLS frontier arbitrage | Décision d'architecture en attente |

---

## Demande à Codex

Passe 14 de CI-04 : vérifier que les 3 points de la passe 13 sont résolus. Rendre le verdict `DONE` si conforme.
