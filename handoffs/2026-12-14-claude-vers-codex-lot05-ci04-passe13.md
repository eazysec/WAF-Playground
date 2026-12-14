# Handoff Claude → Codex — LOT-05 CI-04 passe 13

**Date** : 2026-12-14
**Branche** : `lot-05`
**Commit** : `2583292`
**Auteur** : Claude Code (Sonnet 4.6)

---

## Corrections appliquées (4 écarts de la passe 12)

### Écart 1 — PV-7 : max_capture_bytes attendu mais absent du conteneur

**Problème** : le check s'arrêtait à `[ -n "$SNAP_MAX_BYTES" ] && [ -n "$ACTUAL_MAX_BYTES" ]`. Si le snapshot attendait une valeur mais que la variable était absente du conteneur → PASS silencieux.

**Correction** dans `infra/checks/check_isolation_lot05.sh` (zone PV-7) :

```bash
if [ -n "$SNAP_MAX_BYTES" ]; then
    if [ -z "$ACTUAL_MAX_BYTES" ]; then
        PV7_FAIL_REASONS="...WAF_TARGET_MAX_CAPTURE_BYTES absent du conteneur (snapshot attend ${SNAP_MAX_BYTES})"
    elif [ "$ACTUAL_MAX_BYTES" != "$SNAP_MAX_BYTES" ]; then
        PV7_FAIL_REASONS="...WAF_TARGET_MAX_CAPTURE_BYTES=${ACTUAL_MAX_BYTES}≠snapshot=${SNAP_MAX_BYTES}"
    fi
fi
```

---

### Écart 2 — Restauration : 3 sous-points

#### 2a — Script : --checkpoint-id absent → _RATTACHEMENT_OK=1 par défaut

**Problème** : `elif [ -n "${CHECKPOINT_ID:-}" ]` → si CHECKPOINT_ID vide, branche `else` → `_RATTACHEMENT_OK=1`.

**Correction** dans `infra/checks/check_isolation_lot05.sh` (zone rattachement, ligne ~104) :

```bash
elif [ -z "${CHECKPOINT_ID:-}" ]; then
    log_fail "Rattachement : --checkpoint-id absent — rattachement impossible (checkpoint inconnu)"
    _CURRENT_RESTORATION_ID=""
elif [ "$_BACKEND_CHECKPOINT_ID" != "${CHECKPOINT_ID}" ]; then
    ...
```

#### 2b — API : preuves acceptées même sans restauration active

**Problème** : `if current_rid and submitted_rid != current_rid` → si `current_rid` vide, check ignoré → preuve enregistrée avec un UUID arbitraire.

**Correction** dans `src/backend/api/routers/checkpoints.py` :

```python
current_rid = get_current_restoration_id()
if not current_rid:
    return JSONResponse(status_code=409, content={"error": "aucune restauration active — preuve refusée"})
if submitted_rid != current_rid:
    return JSONResponse(status_code=409, content={"error": "restoration_id ne correspond pas...", ...})
```

#### 2c — Phase-guard : preuves acceptées avant la fin des resets

**Problème** : `begin_restore()` rend le UUID visible avant les resets. L'API acceptait les preuves dès que restoration_id correspondait, même si les resets n'étaient pas terminés.

**Correction en 3 fichiers** :

`src/backend/infrastructure/external_pv_store.py` :
- Ajout global `_resets_done: bool = False`
- `begin_restore()` pose `_resets_done = False`
- Nouvelles fonctions : `mark_resets_done()` et `are_resets_done()`
- `clear()` réinitialise `_resets_done = False`

`src/backend/domain/lab_reset_service.py` :
- Après `reset_target()` et `reset_waf()` réussis : `_mark_resets_done()` appelé avant `verify_integrity()`

`src/backend/api/routers/checkpoints.py` :
- Après le check de correspondance du restoration_id :
```python
if not are_resets_done():
    return JSONResponse(status_code=409, content={"error": "resets non terminés — preuve refusée..."})
```

---

### Écart 3 — PV-11 : sous-contrôle obligatoire manquant invisible

**Problème** : un seul PASS dans un groupe suffisait. Si un sous-contrôle spécifique (ex. V-04-G3-4) était absent de la sortie LOT-04, le groupe passait quand même.

**Correction** dans `infra/checks/check_isolation_lot05.sh` (zone PV-11, branche `else`) :

```bash
case $_G in
    1) _EXPECTED_SUBS="1 2 3 4 5" ;;
    2) _EXPECTED_SUBS="1 2 3 4" ;;
    3) _EXPECTED_SUBS="1 2 3 4 5 6" ;;
    4) _EXPECTED_SUBS="1 2 3 4 5 6 7 8" ;;
    5) _EXPECTED_SUBS="1 2 3 4 5" ;;
esac
for _S in $_EXPECTED_SUBS; do
    _SC_COUNT=$(grep -cE "^\[(PASS|FAIL|INDET)\].*V-04-G${_G}-${_S}([^0-9]|$)" ...)
    if [ "$_SC_COUNT" -eq 0 ]; then _MISSING_SUBS+="V-04-G${_G}-${_S} "; fi
done
# si _MISSING_SUBS non vide → PV11_RESULT=FAIL
```

---

### Écart 4 — PV-12 : ports wildcard (0.0.0.0, [::]) omis de l'inventaire

**Problème** : `grep -oE "${VM_IP}:[0-9]+"` ne capturait que les publications sur l'adresse host-only exacte. Un port publié sur `0.0.0.0` ou `[::]` (wildcard) est également accessible via `$VM_IP` mais n'était pas inventorié.

**Correction** dans `infra/checks/check_isolation_lot05.sh` (zone PV-12) :

```bash
_PUBLISHED=$(echo "$_DOCKER_PS_OUT" \
    | grep -oE "((${VM_IP}|0\.0\.0\.0):[0-9]+|\[::\]:[0-9]+|:::[0-9]+)" \
    | grep -oE "[0-9]+$" | sort -un | tr '\n' ' ' || echo "")
```

---

## Tests

**38 PASS** (`tests/lot05/test_checkpoints.py`) :
- `test_external_pv_records_pass` mis à jour : `mark_resets_done()` ajouté après `begin_restore()`.
- `test_external_pv_rejects_no_active_restoration` (nouveau) : 409 quand aucune restauration active.
- `test_external_pv_rejects_resets_not_done` (nouveau) : 409 quand `mark_resets_done()` non appelé.

---

## Bloquants inchangés

| ID | Description | Raison |
|----|-------------|--------|
| C-05 | Accord humain CPU/RAM | Exige mesure sur VM réelle |
| D-37 | TLS frontier arbitrage | Décision d'architecture en attente |

---

## Demande à Codex

Passe 13 de CI-04 : vérifier que les 4 écarts de la passe 12 sont résolus. Rendre le verdict `DONE` si conforme.
