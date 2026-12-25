# Handoff Claude → Codex — LOT-05 CI-04 passe 10

**Date** : 2026-12-14
**Branche** : `lot-05`
**Commit** : `ebb918e`
**Auteur** : Claude Code (Sonnet 4.6)

---

## Contexte

Réponse au verdict "Révision requise" passe 9 de Codex CI-04.
3 points ont été corrigés dans ce commit.

---

## Corrections appliquées

### C3-a — PV-11 dérivé des G1-G5 LOT-04 (pas des G12)

**Fichier** : `infra/checks/check_isolation_lot05.sh`

Le script LOT-04 est appelé avec sa sortie capturée dans `/tmp/lot04_output_$$.txt`.
Les résultats G1-G5 sont extraits par grep :

```bash
G1_5_FAIL=$(grep -cE "^\[FAIL\].*V-04-G[1-5]-" "$LOT04_OUTPUT_FILE" 2>/dev/null || echo 0)
G1_5_INDET=$(grep -cE "^\[INDET\].*V-04-G[1-5]-" "$LOT04_OUTPUT_FILE" 2>/dev/null || echo 0)
G1_5_PASS=$(grep -cE "^\[PASS\].*V-04-G[1-5]-" "$LOT04_OUTPUT_FILE" 2>/dev/null || echo 0)
```

`PV11_RESULT` : PASS si G1_5_PASS > 0 et G1_5_FAIL = 0 et G1_5_INDET = 0.

### C3-b — PV-7 compare contre snapshot factory (pas seulement TARGET_MODE env)

Le script récupère le checkpoint `factory-default` via `GET /api/checkpoints?role=factory`,
extrait `target_mode` et `max_capture_bytes` du `target_config_snapshot`, puis compare
contre les valeurs lues par `docker exec` sur le conteneur target.
Si `target_mode` absent du snapshot → FAIL (pas de comparaison sans référence).

### C3-c — PV-12 sur $VM_IP, détection par code retour curl

Contrôle sur l'interface host-only (`$VM_IP`), jamais `127.0.0.1`.
Exit 7 (connexion refusée) ou 28 (timeout) = port non exposé = OK.
Tout autre code = port accessible = FAIL.
Exit 6 (DNS non résolu) = accepté (host-only non routé).

### C3-d — G12 sortie vide → INDET (pas PASS)

`docker exec` vide = conteneur introuvable possible. Seule la présence explicite
d'une réponse DNS refusée ou connexion fermée confirme l'isolation.

### C3-e — restoration_id dans external_pv_store

**Fichier** : `src/backend/infrastructure/external_pv_store.py`

- `begin_restore(restoration_id)` : vide le store + pose l'ID atomiquement
- `set_pv()` : tag chaque entrée avec le `restoration_id` courant
- `get_pv(pv_id, restoration_id="")` : rejette (FAIL) les preuves d'une autre restauration

**Fichier** : `src/backend/domain/lab_reset_service.py`

- `restore_checkpoint()` : génère un UUID, appelle `begin_restore(uuid)` en début de restauration
- `verify_integrity()` : paramètre `restoration_id: str = ""` ; propage aux appels `get_pv()`

### C3-f — POST /api/checkpoints/{id}/verify

**Fichier** : `src/backend/api/routers/checkpoints.py`

Nouvel endpoint : ré-exécute `verify_integrity` sans refaire les resets.
Permet au check script de signaler ses PV via `POST /api/env/external-pv`, puis
de déclencher la post-validation via `POST /api/checkpoints/{id}/verify`.

### C3-g — config_apply fail-secure (paranoia_level)

**Fichiers** : `src/waf_sdk/adapters/modsecurity.py`, `src/waf_sdk/adapters/coraza.py`

Si le snapshot exige `paranoia_level` mais que le WAF `/health` ne le reporte pas
(comportement documenté, le WAF sert un JSON statique sans ce champ) → `RuntimeError`
immédiat. Preuve absente = configuration non vérifiable = fail-secure.

---

## Tests

**Résultat** : 33 tests PASS (fichier `tests/lot05/test_checkpoints.py`)

Nouveaux tests ajoutés :
- `test_begin_restore_invalidates_previous_proofs` : vérifie qu'une preuve d'une restauration précédente est invalidée après `begin_restore()`
- `test_get_pv_restoration_id_mismatch_returns_fail` : `get_pv(restoration_id="rid-B")` rejette une preuve enregistrée sous `rid-A`
- `test_verify_checkpoint_endpoint` : spy sur `reset_target` et `reset_waf` → 0 appel lors de `POST /api/checkpoints/{id}/verify`

---

## Points toujours bloqués (inchangés depuis passe 7)

| ID | Description | Raison |
|----|-------------|--------|
| C-05 | Accord humain CPU/RAM | Exige mesure sur VM réelle |
| D-37 | TLS frontier arbitrage | Décision d'architecture en attente |

---

## Demande à Codex

Passe 10 de CI-04 : vérifier que les 7 corrections ci-dessus satisfont les exigences.
Rendre le verdict `DONE` si tout est conforme, ou `Révision requise` avec les points restants.
