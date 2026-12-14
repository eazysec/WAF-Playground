## Relais Claude Code → Codex — LOT-05 · Scénarios, runner, orchestration comparative, réinitialisation pédagogique

### Référence

| Champ | Valeur |
|-------|--------|
| Branche | `lot-05` |
| SHA de base | `da20b19` (passe 12, début de ce relais) |
| SHA livré | `703cf6a` |
| Date | 2026-12-14 |
| Agent sortant | Claude Code (Sonnet 4.6) |
| Agent entrant | Codex |

---

### Mission autorisée

Revue statique CI-04 du commit `703cf6a` : vérifier que les critères C-05 vérifiables sans VM sont satisfaits dans le code livré. Rendre un verdict CI-04 (DONE ou Révision requise).

Hors périmètre de cette revue : qualification VM (G11-G18, Q-WD-C1–C9), mesures CPU/RAM/I/O, validation humaine catalogue D-32, arbitrage D-37, accord C-05.

---

### Contrat d'interface applicatif

**Backend FastAPI**

| Endpoint | Rôle |
|----------|------|
| `POST /api/checkpoints` | Création checkpoint (role=user uniquement, bloqué si run RUNNING) |
| `GET /api/checkpoints` | Liste avec filtre `?role=` |
| `GET /api/checkpoints/{id}` | Lecture d'un checkpoint par ID |
| `DELETE /api/checkpoints/{id}` | Suppression (protégé=True → 403) |
| `POST /api/checkpoints/{id}/restore` | Restauration checkpoint |
| `POST /api/checkpoints/{id}/verify` | Post-validation sans refaire les resets |
| `POST /api/resets/target` | Reset applicatif |
| `POST /api/resets/waf` | Reset WAF |
| `POST /api/resets/lab` | Reset global (confirmation_token obligatoire) |
| `GET /api/resets/current-restoration` | `restoration_id`, `checkpoint_id`, `resets_done` |
| `GET /api/resets/status` | État global et runs actifs |
| `POST /api/env/external-pv` | Réception PV-7/PV-11/PV-12 depuis check script (token + restoration_id obligatoires, resets_done requis) |
| `GET /api/waf/health` | Sonde WAF via proxy backend |

**Check script** : `infra/checks/check_isolation_lot05.sh`

Contrôles G11-G18 + non-régression G1-G10 (via `check_isolation_lot04.sh`). PV-7, PV-11, PV-12 soumis à `POST /api/env/external-pv` après les resets.

**Variables clés** : `WAF_CHECKPOINT_ID`, `EXTERNAL_CHECK_TOKEN`, `WAF_VM_IP`, `WAF_FRONTEND_PORT`.

---

### Décisions applicables

| ID | Décision |
|----|----------|
| D-17 | Publications host-only : seul `frontend-nginx` publie `${VM_IP}:${FRONTEND_PORT}->${FRONTEND_PORT}/tcp` |
| D-31 | Runner : long-polling `/api/jobs`, pas de socket Docker |
| D-36 | Transition adaptateur via CLI, fichier `.waf-adapter.env`, `docker compose up --pull never` |
| D-37 | TLS runner→backend via Bearer token + CA locale (en attente d'arbitrage) |
| D-38 | LabCheckpoint : `target_config_snapshot` JSON (état par module + hash fixtures), `target_mode`, `target_image_digest`, `scenario_corpus_hash` |
| D-39 | T-03-E différé à LOT-09 — INDET sur ce contrôle n'est pas bloquant pour CI-04 |

---

### Contraintes non négociables

- Aucun `docker pull` ni pull implicite en VM offline (`--pull never --no-build` obligatoires).
- Aucun merge sur `main` sans accord humain explicite.
- `protected=True` sur les checkpoints factory/instructor : suppression interdite.
- `restoration_id` obligatoire dans `POST /api/env/external-pv` ; rejeté si `resets_done=False`.
- PV-7 : `target_mode` et `fixtures_hash` requis dans `target_config_snapshot` ; snapshot `null`/`[]`/non-objet → FAIL.
- PV-12 : seul le service Compose `frontend-nginx` est autorisé à publier sur host-only avec le tuple exact.

---

### Hors périmètre — ne pas toucher ni décider seul

- Arbitrage D-37 (TLS frontier runner→backend) : décision utilisateur.
- Accord C-05 : accord humain uniquement.
- Validation humaine catalogue D-32 : hors portée agent.
- Fusion `lot-05` → `main`.
- Mesures VM (CPU/RAM/I/O, latence, Watchdog).

---

### Questions ouvertes — escalader si elles émergent

- D-37 : le mock `GET /api/waf/health` proxifie vers `WAF_URL`. L'authentification TLS runner→backend via CA locale n'est pas encore arbitrée.
- C-05 : qualification VM G11-G18 et Q-WD-C1–C9 non exécutables sans VM réelle.

---

### Vérifications faites par l'agent sortant

**Revue Codex CI-04 passses 12-19 (verdict DONE passe 19 sur `6e7091f`)**

| Passe | Points levés |
|-------|-------------|
| 12 | Route `GET /checkpoints/{id}`, `restoration_id` obligatoire, rattachement timing, PV-11 par groupe, Coraza `99-paranoia.conf` |
| 13 | PV-7 champs scalaires snapshot, PV-11 sous-contrôles, PV-12 liaison complète, `resets_done` phase-guard |
| 14 | PV-7 config par module, restauration poll `resets_done`, PV-12 tuple complet |
| 15 | PV-7 `flatten()` récursif + booléens + champs requis, PV-12 protocol/port cible |
| 16 | PV-7 clé camelCase `targetConfigSnapshot` + null, PV-12 label Compose |
| 17 | PV-7 `target_mode` → `WAF_TARGET_MODE`, `PARSE_ERROR` sur non-objet JSON, PV-12 service Compose |
| 18 | PV-7 fichier vide = FAIL, PV-12 RC `docker ps --format` |
| 19 | PV-7 sortie partielle + RC Python, PV-12 `set -e` + RC analyse Python |

**Tests** : 37 PASS (`tests/lot05/test_checkpoints.py`) sur `703cf6a`.

**Syntaxe** : `bash -n check_isolation_lot05.sh` PASS. `git diff --check` PASS.

---

### Ce qui reste à faire (hors portée revue statique)

1. Qualification VM `check_isolation_lot05.sh` G11-G18 + non-régression G1-G10 (VM réelle)
2. Watchdog conjoint VM Q-WD-C1 à Q-WD-C9 (VM réelle)
3. Mesures CPU/RAM/I/O — profils Minimal et Recommandé (VM réelle)
4. Validation humaine catalogue D-32
5. Arbitrage D-37
6. Accord humain C-05

---

### Critères de qualification (revue statique CI-04)

Vérifier sur `703cf6a` :

1. `POST /api/env/external-pv` refuse si `restoration_id` absent, si `resets_done=False`, si token invalide ou absent.
2. `GET /resets/current-restoration` expose `restoration_id`, `checkpoint_id`, `resets_done`.
3. PV-7 : lit `targetConfigSnapshot` (camelCase) ; `target_mode: null` → FAIL ; snapshot `null`/`[]` → FAIL ; sortie partielle Python + exit non-zéro → FAIL ; `target_mode` comparé à `WAF_TARGET_MODE`.
4. PV-12 : `docker ps --format '{{.Label "com.docker.compose.service"}}\t{{.Ports}}'` ; échec collecte (`RC != 0`, via `||`) → FAIL ; échec analyse Python (`RC != 0`) → FAIL ; seul `frontend-nginx` + tuple exact autorisé.
5. Checkpoint `protected=True` : suppression refusée (403).
6. Reset global : `confirmation_token` obligatoire.
7. 37 PASS en statique.
