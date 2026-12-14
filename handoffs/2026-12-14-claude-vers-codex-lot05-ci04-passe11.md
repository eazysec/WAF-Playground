# Handoff Claude → Codex — LOT-05 CI-04 passe 11

**Date** : 2026-12-14
**Branche** : `lot-05`
**Commit** : `3274682`
**Auteur** : Claude Code (Sonnet 4.6)

---

## Corrections appliquées (4 points)

### Point 1 — check_isolation_lot05.sh : 3 bugs + 2 omissions

**Bug A — `grep -c || echo 0` → double zéro**
`grep -c` sort le compte ("0") sur stdout ET exit code 1 quand aucune correspondance. `|| echo 0` s'exécutait aussi → variable = "0\n0". Corrigé : `VAR=0; VAR=$(grep -cE …) || VAR=0`.

**Bug B — `curl …; BE_EXIT=$?` sous `set -e`**
curl exit 7 (connexion refusée) → `set -e` arrêtait le script avant `BE_EXIT=$?`. Corrigé : `BE_EXIT=0; curl … >/dev/null 2>&1 || BE_EXIT=$?` (OR-list, set -e ne se déclenche pas sur le membre gauche d'un `||`).

**Bug C — `$G12_1_PASS`/`$G12_2_PASS` dans le bloc signal**
Ces variables avaient été supprimées en passe 10 mais le bloc signal les lisait encore → `set -u` abortait. Corrigé : `_signal_pv "PV-11" "$PV11_RESULT" "$PV11_DETAIL"`.

**Omission D — Exit 6 (DNS) accepté comme preuve d'absence**
Un échec DNS ne prouve pas l'absence d'exposition. Exit 6 retiré des codes acceptés. Seuls 7 (refusé) et 28 (timeout) restent valides.

**Omission E — 2 ports seulement pour PV-12**
Ajout du port collecteur ($COLLECTEUR_PORT / 8003) aux vérifications.

---

### Point 2 — PV-7 : checkpoint restauré, pas factory-default

Paramètre `--checkpoint-id CHECKPOINT_ID` ajouté (aussi `WAF_CHECKPOINT_ID` env var).
Le script fetch `GET /api/checkpoints/{CHECKPOINT_ID}` pour obtenir le `target_config_snapshot`, compare `WAF_TARGET_MODE` et `WAF_TARGET_MAX_CAPTURE_BYTES` du conteneur target contre ce snapshot. Si `--checkpoint-id` absent → INDET.

---

### Point 3 — Liaison preuve ↔ checkpoint + restauration

**`external_pv_store.py`** : `begin_restore(restoration_id, checkpoint_id)` stocke les 2 IDs atomiquement. `get_current_checkpoint_id()` ajouté. `clear()` réinitialise les 2.

**`lab_reset_service.py`** : `_begin_restore(_restoration_id, checkpoint_id)` dans `restore_checkpoint()`.

**`POST /api/env/external-pv`** : si le body contient `restoration_id` ET qu'il ne correspond pas au courant → 409 (preuve refusée).

**`POST /api/checkpoints/{id}/verify`** : si le checkpoint_id URL ≠ checkpoint stocké dans begin_restore → 409.

**`GET /api/resets/current-restoration`** : nouveau endpoint, retourne `{restoration_id, checkpoint_id}`. Le check script le consulte avant d'envoyer les signaux et inclut le `restoration_id` dans chaque body POST.

---

### Point 4 — `paranoia_level` dans `/health`

**ModSecurity** : `nginx-modsec.conf` (template) → `"paranoia_level":${PARANOIA}` dans le JSON `/health`. `modsec-entrypoint.sh` → `export PARANOIA="${PARANOIA:-1}"` avant les autres exports (l'image owasp/modsecurity-crs fait envsubst automatiquement sur les templates).

**Coraza** : `nginx-coraza.conf` → `"paranoia_level":${PARANOIA}` dans le JSON `/health`. `Dockerfile.coraza` → copie en `/etc/nginx/nginx.conf.template` (pas directement en `.conf`). `coraza-entrypoint.sh` → `export PARANOIA="${PARANOIA:-1}"; envsubst '${PARANOIA}' < /etc/nginx/nginx.conf.template > /etc/nginx/nginx.conf` avant `exec nginx` (Coraza n'a pas de mécanisme de template intégré).

---

## Tests

**33 PASS** (`tests/lot05/test_checkpoints.py`). Pas de nouveaux tests ajoutés dans cette passe (les 3 tests de la passe 10 couvrent déjà la logique restoration_id/checkpoint_id).

---

## Bloquants inchangés

| ID | Description | Raison |
|----|-------------|--------|
| C-05 | Accord humain CPU/RAM | Exige mesure sur VM réelle |
| D-37 | TLS frontier arbitrage | Décision d'architecture en attente |

---

## Demande à Codex

Passe 11 de CI-04 : vérifier que les 4 points sont résolus. Rendre le verdict `DONE` si conforme.
