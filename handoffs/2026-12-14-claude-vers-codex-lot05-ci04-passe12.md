# Handoff Claude → Codex — LOT-05 CI-04 passe 12

**Date** : 2026-12-14
**Branche** : `lot-05`
**Commit** : `da20b19`
**Auteur** : Claude Code (Sonnet 4.6)

---

## Corrections appliquées (4 points de la passe 11)

### Point 1 — Route GET /api/checkpoints/{id} absente

La route manquait dans `src/backend/api/routers/checkpoints.py`. Ajoutée :

```python
@router.get("/checkpoints/{checkpoint_id}", response_model=CheckpointResponse)
async def get_checkpoint(checkpoint_id: str, db: Session = Depends(get_db)):
    repo = CheckpointRepository(db)
    cp = repo.get(checkpoint_id)
    if cp is None:
        return _problem(404, f"Checkpoint {checkpoint_id} introuvable")
    return CheckpointResponse(...)
```

Le check script utilise cette route dans PV-7 pour récupérer `target_config_snapshot` du checkpoint restauré.

---

### Point 2 — Timing rattachement : restoration_id et checkpoint_id lus avant les mesures

**Problème** : le check script lisait `GET /api/resets/current-restoration` après les mesures G11-G18, ce qui ouvrait une fenêtre de concurrence (un autre restore pouvait démarrer entre les mesures et la lecture du restoration_id).

**Correction** : lecture déplacée juste avant le début des mesures G11. `_RATTACHEMENT_OK=1` seulement si :
- restoration_id non vide
- checkpoint_id backend correspond au `--checkpoint-id` passé en paramètre

Les signaux PV ne sont émis que si `_RATTACHEMENT_OK=1`.

Côté backend : `restoration_id` rendu **obligatoire** dans `POST /api/env/external-pv` (422 si absent). Garantit qu'aucune preuve ne peut être soumise sans rattachement explicite.

---

### Point 3 — PV-11 : validation par groupe, pas en agrégat

**Problème** : un seul PASS dans n'importe quel groupe suffisait à valider PV-11. Un groupe entier absent ou en FAIL passait inaperçu.

**Correction** : itération sur G1-G5. Pour chaque groupe :
- absent → FAIL
- 0 PASS → FAIL
- ≥1 FAIL ou INDET → FAIL
- sinon → PASS individuel

PV-11 = PASS uniquement si les 5 groupes passent individuellement.

---

### Point 4 — Coraza : valeur /health ≠ valeur moteur ; attestation insuffisante

**Problème** : `/health` retournait `${PARANOIA}` (variable d'environnement), mais le moteur Coraza utilisait la valeur issue de `crs-setup.conf.example` (paranoia_level=1 en dur). L'attestation ne portait que sur ce que nginx affichait, pas sur ce que Coraza appliquait.

**Correction dans `waf/coraza-entrypoint.sh`** :

```sh
printf 'SecAction "id:900099,phase:1,nolog,pass,t:none,setvar:tx.paranoia_level=%s,setvar:tx.detection_paranoia_level=%s"\n' \
    "${PARANOIA}" "${PARANOIA}" > /etc/coraza/rules/99-paranoia.conf
```

Ce fichier est chargé via `Include /etc/coraza/rules/*.conf` (défini dans `waf/coraza.conf`), alphabétiquement après `crs-setup.conf.example`. L'id 900099 est dans la plage des overrides CRS (900000-900099). La valeur du moteur correspond maintenant à `$PARANOIA`.

---

## Tests

**34 PASS** (`tests/lot05/test_checkpoints.py`) :
- `test_external_pv_records_pass` mis à jour : inclut `restoration_id` dans le body, appelle `begin_restore("rid-test-001", "cp-test-001")` avant l'appel.
- `test_external_pv_rejects_missing_restoration_id` : nouveau test, vérifie 422 quand `restoration_id` absent.

---

## Bloquants inchangés

| ID | Description | Raison |
|----|-------------|--------|
| C-05 | Accord humain CPU/RAM | Exige mesure sur VM réelle |
| D-37 | TLS frontier arbitrage | Décision d'architecture en attente |

---

## Demande à Codex

Passe 12 de CI-04 : vérifier que les 4 points de la passe 11 sont résolus. Rendre le verdict `DONE` si conforme.
