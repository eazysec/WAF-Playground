## Relais Claude Code → Codex — LOT-05 · Qualification VM préalable à C-05

### Référence

| Champ | Valeur |
|-------|--------|
| Branche | `lot-05` |
| SHA de base (CI-04 DONE) | `703cf6a` |
| SHA livré (à qualifier) | `5c64ab9` |
| Delta `703cf6a` → `5c64ab9` | 1 commit : correction de 3 bugs détectés en qualification VM dans `infra/checks/check_isolation_lot05.sh` (bash -n PASS confirmé) |
| Date | 2026-12-14 |
| Agent sortant | Claude Code (Sonnet 4.6) |
| Agent entrant | Codex |

---

### Mission autorisée

Qualification fonctionnelle indépendante LOT-05 sur VM réelle, préalable à C-05 :

1. Contrôles comportementaux G11-G18 (`check_isolation_lot05.sh`) + non-régression G1-G10.
2. Watchdog conjoint N1+N2 : Q-WD-C1 à Q-WD-C9.
3. Vérification du catalogue de scénarios D-32 (15 scénarios, qualification qualitative — validation humaine finale hors portée Codex).
4. Mesures CPU/RAM/I/O sur profils Minimal (2 vCPU / 3,8 Go) et Recommandé (4 vCPU / 8 Go).
5. Qualification UC prioritaires LOT-05 : UC-ISOL, UC-WD, UC-CKPT, UC-SCN, UC-CAMP (protocole FQ-01 à FQ-10 — première application opérationnelle de F26).
6. Non-régression LOT-00 à LOT-04.

**Hors portée :**
- Validation humaine catalogue D-32 (appartient à l'utilisateur).
- Accord C-05 (appartient à l'utilisateur).
- Toute modification de critère C-05.
- Toute modification de code ou de spécification sans brief de retour (CI-03 → Claude).

---

### Contrat d'interface applicatif

Identique au relais précédent (`2026-12-14-claude-vers-codex-lot05-ci04-done.md`). Points critiques pour cette qualification :

**Endpoints utilisés par les scripts de qualification :**

| Endpoint | Rôle |
|----------|------|
| `POST /api/checkpoints/{id}/restore` | Restauration checkpoint (prérequis G11-2, G13-3, G14, G18) |
| `GET /api/resets/current-restoration` | Vérification `restoration_id` + `resets_done` |
| `POST /api/env/external-pv` | Envoi PV-7, PV-11, PV-12 (token + restoration_id requis) |
| `GET /api/jobs` | Long-polling runner (G11, G18) |
| `POST /api/jobs/{id}/heartbeat` | Heartbeat runner (Q-WD-C1-C2) |
| `POST /api/jobs/{id}/results` | Résultats runner (G11, G13) |
| `POST /api/experiments` / `POST /api/experiments/{id}/start` | Expérience comparative (G17, UC-CAMP-003) |
| `POST /api/runs/{id}/adapter-ready` | CLI orchestration (G17) |
| `GET /api/waf/health` | Sonde WAF (G14, G15) |

**Variables d'environnement requises sur la VM :**

```
WAF_VM_IP           # IP host-only VM (ex. 192.168.56.101)
WAF_FRONTEND_PORT   # Port frontend-nginx (ex. 443)
WAF_COMPOSE_PROJECT # Nom projet Compose (ex. waf)
WAF_CA_CERT         # Chemin CA locale (ex. /tmp/waf-ca.crt)
RUNNER_API_TOKEN    # Token runner (défini dans .env)
EXTERNAL_CHECK_TOKEN # Token PV-7/PV-11/PV-12 (défini dans .env)
WAF_TARGET_VERSION  # Étiquette image target (doit être défini dans waf-target ET waf-target-baseline)
```

---

### Prérequis de qualification — vérifier avant tout test

**Scripts à embarquer (tous versionnés sur `lot-05`) :**
```bash
ls infra/checks/check_isolation_lot0{3,4,5}.sh infra/checks/check_isolation_{host,vm}.sh
# Attendu : 5 fichiers présents
```

**État de l'environnement :**
```bash
# 1. Backend en état healthy (non needs-verification)
curl -s http://localhost:8000/api/resets/status | python3 -c "import sys,json; d=json.load(sys.stdin); print(d['status'])"
# Attendu : "healthy"

# 2. Checkpoint restauré (restoration_id disponible)
curl -s http://localhost:8000/api/resets/current-restoration | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('restoration_id'), d.get('resets_done'))"
# Attendu : UUID non-null + True

# 3. Watchdog N1 actif sur la VM hôte
pgrep -f watchdog_host
# Attendu : PID présent

# 4. Watchdog N2 actif dans le conteneur
docker exec waf-target test -f /var/run/waf-watchdog-guest/state.json && echo "PRESENT" || echo "ABSENT"
# Attendu : PRESENT

# 5. Fichier .waf-adapter.env présent
test -f .waf-adapter.env && grep -q WAF_ADAPTER_NAME .waf-adapter.env && echo "OK" || echo "MANQUANT"
```

Si un de ces prérequis n'est pas satisfait : **documenter la cause, ne pas lancer les tests**, escalader à l'utilisateur si blocage structurel.

---

### Ordonnancement de qualification — sécurité d'abord

**Règle absolue :** les protections critiques sont qualifiées AVANT toute campagne expérimentale réelle.

```
Phase 1 — Isolation et protections (bloquant pour tout le reste)
  → G14 (run sans protections refusé)
  → G15 (fail-closed Watchdog pendant run)
  → G18 (bearer token runner→backend)
  → UC-ISOL-001, UC-ISOL-002, UC-WD-001 à UC-WD-004
  → Q-WD-C1 à Q-WD-C9 (qualification conjointe N1+N2)

Phase 2 — Checkpoint et restauration
  → PV-1 à PV-12 (post-validation effective via check_isolation_lot05.sh)
  → UC-CKPT-001 à UC-CKPT-007

Phase 3 — Orchestration et runner
  → G11 (long-polling)
  → G12 (destination interdite refusée)
  → G13 (annulation effective)
  → G16 (comparabilité baseline)
  → G17 (CLI orchestration adaptateur)
  → Non-régression G1-G10

Phase 4 — Catalogue et campagnes (seulement si Phase 1 + 2 PASS)
  → UC-SCN (catalogue D-32)
  → UC-CAMP-001 à UC-CAMP-007

Phase 5 — Mesures ressources
  → CPU/RAM/I/O sur Minimal puis Recommandé
  → Latence runner→WAF→target (chemins A, B, C)
  → Occupation disque après 10 checkpoints

Phase 6 — Non-régression LOT-00 à LOT-04
  → check_isolation_host.sh, check_isolation_vm.sh (via chaîne lot03→lot04→lot05)
```

---

### Bloc A — Isolation et protections (Phase 1)

#### G14 — Run sans protections → lancement refusé

**Quoi :** vérifier que le backend rejette tout démarrage de run/expérience si Watchdog non HEALTHY ou isolation non qualifiée.

**Quand :** premier test, avant tout autre.

**Comment :**
```bash
# Arrêter N1 sur l'hôte
kill $(pgrep -f watchdog_host)
# Tenter de créer et démarrer une expérience via CLI ou API
# Attendu : refus avec message explicatif
waf experiment start <id>
# Puis redémarrer N1 et vérifier que le refus disparaît
```

**Environnement :** VM réelle, services up, N1 intentionnellement arrêté.

**Résultat attendu :** refus immédiat (HTTP 4xx ou message CLI) quand N1 absent. Lancement autorisé après redémarrage N1 + état HEALTHY.

**Preuve :** capture sortie commande + timestamp + SHA `5c64ab9`.

---

#### G15 — Fail-closed Watchdog pendant run

**Quoi :** N2 envoie signal FAILED pendant un run RUNNING → run passe INTERRUPTED, N1 arrête la VM (ou les conteneurs).

**Quand :** après G14 PASS.

**Comment :**
```bash
# Démarrer un run via API (run RUNNING confirmé)
# Simuler FAILED depuis N2 (écriture état FAILED dans /var/run/waf-watchdog-guest/state.json)
docker exec waf-target sh -c 'echo "{\"status\":\"FAILED\"}" > /var/run/waf-watchdog-guest/state.json'
# Vérifier depuis l'hôte : N1 détecte, arrête les conteneurs ou la VM
# Vérifier état du run via API
curl -s http://localhost:8000/api/runs/<id> | python3 -c "import sys,json; print(json.load(sys.stdin)['status'])"
# Attendu : "INTERRUPTED"
```

**Environnement :** VM réelle, N1 actif, run RUNNING actif.

**Résultats attendus :** état run = INTERRUPTED ; résultats partiels conservés ; reprise automatique non déclenchée.

**Preuves :** sortie API run + log N1 + timestamp.

---

#### G18 — Bearer token runner→backend

**Quoi :** G18-1 : runner sans token → 401. G18-2 : runner avec token invalide → 401. G18-3 : runner avec token valide → 200.

**Quand :** avant G11.

**Comment :**
```bash
# Sans token
curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/api/jobs
# Attendu : 401

# Token invalide
curl -s -o /dev/null -w "%{http_code}" -H "Authorization: Bearer invalid_token" http://localhost:8000/api/jobs
# Attendu : 401

# Token valide
curl -s -o /dev/null -w "%{http_code}" -H "Authorization: Bearer ${RUNNER_API_TOKEN}" http://localhost:8000/api/jobs
# Attendu : 200 ou 204 (aucun run disponible)
```

**Environnement :** services up, backend en état healthy.

**Preuves :** 3 codes HTTP + timestamp + SHA.

---

#### UC-ISOL-001 / UC-ISOL-002 — Isolation hôte et VM

**Quoi :** check_isolation_host.sh (G1-G5) + check_isolation_vm.sh (G6-G10).

**Comment :** via la chaîne `check_isolation_lot05.sh` (appelle lot04 → lot03 → host/vm).

**Résultats attendus :** RC = 0 (PASS) ou RC = 2 (INDET, acceptable pour lot03 dans contexte lot05 — voir D-39 et remarque non-régression). RC = 1 (FAIL) bloquant.

---

#### UC-WD-001 à UC-WD-004 — Watchdog

**Quoi :** qualification UC via niveaux 1+2 (pytest + CLI) pour UC-WD-001 (démarrer), UC-WD-002 (état), UC-WD-003 (détection rupture), UC-WD-004 (mise en sécurité).

**Comment :**
```bash
# Niveau 1 — tests pytest unitaires
pytest tests/lot05/ -k "watchdog" -v

# Niveau 2 — CLI
waf env status
# UC-WD-001 : vérifier que N1 est démarrable et son état observable
# UC-WD-003 + UC-WD-004 : couverts par Q-WD-C1 à Q-WD-C4 (voir Bloc A suite)
```

---

#### Q-WD-C1 à Q-WD-C9 — Watchdog conjoint N1+N2

**Quoi :** 9 scénarios de qualification conjointe. Q-WD-C7 nécessite VBoxManage (arrêt VM indépendant depuis l'hôte).

**Quand :** après UC-WD PASS.

**Environnement :** VM réelle, N1 actif sur hôte, N2 actif dans conteneur, run RUNNING pour C1/C4/C5/C6/C8.

**Tableau des scénarios :**

| ID | Mécanisme de simulation | Vérification attendue |
|----|------------------------|-----------------------|
| Q-WD-C1 | N2 envoie heartbeat FAILED explicitement | N1 détecte → arrêt VM. Délai détection + arrêt mesuré. |
| Q-WD-C2 | Kill N2 (absence heartbeat) | N1 traite comme FAILED après 3×intervalle → arrêt VM. Délai total mesuré. |
| Q-WD-C3 | Heartbeat avec CRC incorrect | N1 rejette, compteur péremption → FAILED. |
| Q-WD-C4 | GV-1 FAIL pendant run RUNNING | Run → INTERRUPTED, résultats partiels conservés. |
| Q-WD-C5 | `docker stop` tous conteneurs dans VM | N2 FAILED → N1 détecte → arrêt VM. |
| Q-WD-C6 | Conteneur bloqué (`docker stop` échoue) | N2 escalade → N1 arrête VM. Délai escalade mesuré. |
| Q-WD-C7 | Arrêt indépendant VM par N1 | Vérifier depuis hôte : `VBoxManage showvminfo <vm> \| grep State`. |
| Q-WD-C8 | Annulation run mid-exécution + incident sécurité | Résultats partiels conservés, pas de reprise auto. |
| Q-WD-C9 | État post-arrêt : N1 ne relance pas la VM | `VBoxManage showvminfo <vm> \| grep State` → reste arrêtée. |

**Mesures à relever (sur profil Minimal ET Recommandé) :**
- CPU/RAM RSS de N1 (hôte) et N2 (invité) en régime nominal.
- Délai N1 : détection → décision → VM arrêtée (C1 et C2).
- Délai escalade (C6).

**Preuves :** pour chaque scénario : date, SHA `5c64ab9`, commande simulant la défaillance, sortie `VBoxManage` ou état API run, délai mesuré.

---

### Bloc B — Checkpoint et restauration (Phase 2)

#### PV-1 à PV-12 — Post-validation effective

**Quoi :** les 12 vérifications nommées de `verify_integrity`, déclenchées automatiquement après `restore_checkpoint`.

**Comment :**
```bash
# Restaurer le checkpoint instructor via CLI
waf checkpoint restore instructor --dry-run   # vérifier d'abord
waf checkpoint restore instructor

# Vérifier que le script a soumis PV-7, PV-11, PV-12
curl -s http://localhost:8000/api/resets/current-restoration
# Attendu : resets_done=true, restoration_id présent

# Exécuter check_isolation_lot05.sh pour obtenir les résultats PV
export WAF_VM_IP=<ip> WAF_FRONTEND_PORT=443 WAF_COMPOSE_PROJECT=waf \
       WAF_CA_CERT=/tmp/waf-ca.crt EXTERNAL_CHECK_TOKEN=<token>
bash infra/checks/check_isolation_lot05.sh
# Attendu : G11-G18 PASS (ou INDET pour lot03 — acceptable), G1-G10 PASS
```

**Points critiques :**
- PV-7 : `target_mode` non-null, `target_config_snapshot` non-null/non-array, hash fixtures cohérent.
- PV-12 : seul `frontend-nginx` publie sur host-only avec le tuple exact.
- Tout échec PV → environnement `needs-verification` → runs bloqués (documenter la cause).

#### UC-CKPT-001 à UC-CKPT-007

**Niveaux 1+2 (pytest + CLI) :**
```bash
pytest tests/lot05/test_checkpoints.py -v
# Attendu : 37 PASS minimum (résultats CI-04 sur 703cf6a)

# CLI niveau 2
waf checkpoint save test-codex-$(date +%Y%m%d) --role user
waf checkpoint list
waf checkpoint restore test-codex-<date>
waf reset target --dry-run
waf reset waf --dry-run
waf reset lab --dry-run
```

**UC critiques à tester négativement :**
- UC-CKPT-006 : suppression `factory` → rejet 403.
- UC-CKPT-007 : corpus hash incohérent → restauration bloquée (message explicatif).

---

### Bloc C — Orchestration et runner (Phase 3)

#### G11 — Runner long-polling

**Quoi :** le runner obtient un run, l'exécute, reporte les résultats via `/api`.

**Comment :**
```bash
# Créer une expérience simple (1 run, chemin A, 1 scénario)
waf experiment start <id-experience>
# Vérifier que le runner poll /api/jobs, réserve et complète le run
curl -s http://localhost:8000/api/experiments/<id> | python3 -c "import sys,json; print(json.load(sys.stdin)['status'])"
# Attendu : COMPLETED
```

**Preuves :** log runner + état API expérience COMPLETED + timestamp.

#### G12 — Destination interdite refusée mid-run

**Quoi :** runner tente de joindre `target:8001` directement (chemin non autorisé hors config) → refus.

**Résultat attendu :** connexion refusée (nftables ou code applicatif), log runner traçant le refus.

#### G13 — Annulation effective

**Quoi :** run RUNNING annulé → runner s'arrête dans le délai borné, résultats partiels lisibles.

**Comment :**
```bash
# Démarrer un run, puis annuler pendant RUNNING
waf experiment start <id> &
sleep 2
curl -s -X POST http://localhost:8000/api/experiments/<id>/cancel
# Vérifier état + résultats partiels
curl -s http://localhost:8000/api/experiments/<id>/results
```

**Résultats attendus :** état = CANCELLED, résultats partiels non vides, arrêt runner < 1 cycle poll.

#### G16 — Comparabilité baseline

**Quoi :** même image, même version, même mode, même runtime pour `waf-target` et `waf-target-baseline` au moment du run.

**Comment :** vérifier depuis PV-9 (digest image) et `WAF_TARGET_VERSION` dans les 2 conteneurs :
```bash
docker inspect waf-target --format '{{.Config.Image}}'
docker inspect waf-target-baseline --format '{{.Config.Image}}'
docker inspect waf-target --format '{{index .Config.Labels "version"}}'
docker inspect waf-target-baseline --format '{{index .Config.Labels "version"}}'
# Attendu : identiques pour chaque champ
```

#### G17 — CLI orchestration adaptateur

**Quoi :** bascule adaptateur via `.waf-adapter.env` + recréation conteneur WAF (`docker compose up -d`), capacités vérifiées avant adapter-ready.

**Comment :**
```bash
# Via waf experiment start : observer les logs CLI lors de la bascule
waf experiment start <id-experience-multi-runs> 2>&1 | tee /tmp/orchestration.log
# Vérifier : .waf-adapter.env écrit, docker compose up -d exécuté, adapter-ready signalé
grep -E "adapter-ready|docker compose|healthcheck|capacités" /tmp/orchestration.log
```

**Preuves :** log orchestration complet + état API expérience + timestamp.

#### Non-régression G1-G10

Couverts via la chaîne `check_isolation_lot05.sh → lot04 → lot03 → host/vm`. Un exit 2 (INDET) de lot03 dans le contexte lot05 est acceptable (D-39) ; exit 1 (FAIL) est bloquant.

---

### Bloc D — Catalogue de scénarios D-32 (Phase 4)

#### UC-SCN-001 à UC-SCN-006

**Quoi :** qualification du catalogue de 15 scénarios YAML : validation schéma, cohérence, absence de destination libre.

**Comment :**
```bash
# Niveau 1 — validation schéma pytest (T-05-A)
pytest tests/lot05/test_scenario_validator.py -v
# Attendu : PASS sur les 15 scénarios

# Niveau 2 — CLI consultation catalogue
waf scenario list
# Attendu : 15 scénarios (WAF-NORM-001/002/003, WAF-SQLI-001/002/003, WAF-XSS-001/002,
#            WAF-PATH-001/002, WAF-BENIGN-001/002/003, WAF-AMBIG-001/002)

# UC-SCN-005 — aucun scénario avec destination réseau libre
pytest tests/lot05/test_scenario_validator.py -k "destination" -v
```

**UC-SCN-006 — cohérence corpus D-32 :**
- Vérifier que les 15 IDs correspondent exactement au catalogue proposé dans LOT-05/README.md.
- `WAF-SQLI-003` : `expected_waf_behavior` = `unknown` pour profil detection (légitimement non-déterministe).
- Chaque scénario a `request.path` relatif, pas d'URL absolue, pas de code exécutable dans `fixture`.

**Note :** Codex peut évaluer la qualité du catalogue (couverture OWASP, cohérence catégories/classifications) et signaler tout gap dans son brief de retour. La **validation humaine finale** (D-32) reste hors portée Codex.

#### UC-CAMP-001 à UC-CAMP-007

**Niveaux 1+2 (après Phase 1 et Phase 2 PASS) :**
```bash
pytest tests/lot05/ -k "campaign or experiment" -v

# UC-CAMP-003 — expérience comparative complète (chemins A, B, C)
# Niveau 3 (VM réelle) : lancer une expérience sur 1 scénario bénin (WAF-BENIGN-001)
# et vérifier que les 3 résultats (A, B, C) sont présents et distincts
waf experiment start <id-experience-abc>
curl -s http://localhost:8000/api/experiments/<id>/results | \
  python3 -c "import sys,json; r=json.load(sys.stdin); print([x['path'] for x in r.get('runs',[])])"
# Attendu : ['A', 'B', 'C'] présents, comparaisons A↔C B↔C A↔B disponibles

# UC-CAMP-007 — authentification runner
# Couvert par G18 (Phase 1)
```

---

### Bloc E — Mesures de ressources (Phase 5)

**D-33 : les 2 profils sont obligatoires pour C-05.**

#### Protocole de mesure

```bash
# Profil Minimal (2 vCPU / 3,8 Go) — mesures en régime nominal (run RUNNING)
watch -n 1 "ps aux | grep watchdog_host | grep -v grep | awk '{print \$3, \$4, \$6}'"
# CPU%, MEM%, RSS(kB) de N1 — noter min/max/moyen sur 60s

docker stats waf-target waf-runner waf-waf --no-stream --format \
  "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.BlockIO}}"
# Snapshot I/O pendant run

# Latence chemin C (baseline) et chemin A (via WAF actif) — 1 scénario bénin
# Reporter : P50, P95, P99 sur 20 requêtes
```

**Mesures à documenter par profil :**

| Métrique | Chemin | Profil Minimal | Profil Recommandé |
|----------|--------|---------------|-------------------|
| CPU N1 (hôte) % moyen | — | mesurer | mesurer |
| RAM RSS N1 (hôte) | — | mesurer | mesurer |
| CPU N2 (conteneur) % | — | mesurer | mesurer |
| RAM RSS N2 (conteneur) | — | mesurer | mesurer |
| Latence P50 requête chemin A | A | mesurer | mesurer |
| Latence P50 requête chemin C | C | mesurer | mesurer |
| Delta latence A-C (effet WAF) | — | calculer | calculer |
| Délai détection N1 (Q-WD-C1) | — | mesurer | mesurer |
| Délai total arrêt VM (Q-WD-C2) | — | mesurer | mesurer |
| Occupation disque 10 checkpoints | — | mesurer | — |

**Preuves :** pour chaque mesure : date, SHA, profil VM, commande de mesure, valeur observée.

---

### Bloc F — Non-régression LOT-00 à LOT-04 (Phase 6)

```bash
# Non-régression complète via chaîne check_isolation
bash infra/checks/check_isolation_lot05.sh
# La chaîne appelle : lot04 → lot03 → check_isolation_host.sh + check_isolation_vm.sh
# RC attendu : 0 (PASS) ou 2 (INDET pour lot03 dans contexte lot05 — acceptable)
# RC = 1 (FAIL) : bloquant, créer une issue GitHub

# Non-régression tests pytest
pytest tests/ -v --tb=short 2>&1 | tail -20
# Référence : C-04 (54 PASS / 4 INDET sur 703cf6a). Un FAIL nouveau par rapport à C-04 est bloquant.
```

**Domaines UC à non-régressionner :**
- LOT-00 : UC-OFFLINE, UC-INST, UC-LIFECYCLE (via check_isolation_host.sh)
- LOT-02 : UC-ISOL via check_isolation_vm.sh
- LOT-04 : UC-WD partiellement (N2 seul — G1-G10)

---

### Application F26 — Protocole FQ-01 à FQ-10

**Première application opérationnelle de la gouvernance F26.**

#### FQ-02 — Pour chaque UC Criticité Critique ou Haute

Concevoir au minimum : 1 test nominal + 1 test alternatif + 1 test négatif.

| UC | Criticité | Niveau requis | Hors VM |
|----|-----------|--------------|---------|
| UC-ISOL-001 | Critique | 1+2+3 | N1+2 (statique) |
| UC-ISOL-002 | Critique | 1+2+3 | N1+2 (statique) |
| UC-WD-003 | Critique | 1+2+3 | Q-WD-C1-C4 |
| UC-WD-004 | Critique | 1+2+3 | Q-WD-C1, C7 |
| UC-CKPT-002 | Haute | 1+2+3 | PV-1 à PV-12 |
| UC-CKPT-007 | Haute | 1+2 | Hash incohérent → blocage |
| UC-CAMP-003 | Haute | 1+2+3 | G11, G17 |
| UC-CAMP-007 | Haute | 1+2 | G18 |
| UC-SCN-005 | Haute | 1+2 | Validation YAML destination |

#### FQ-03 — Niveaux d'exécution

- **Niveau 1** (pytest local) : tous les UC du tableau ci-dessus.
- **Niveau 2** (CLI/API) : UC-CKPT, UC-CAMP, UC-WD-001/002, UC-SCN.
- **Niveau 3** (VM réelle) : UC-ISOL, UC-WD-003/004, UC-CAMP-003, G11-G18, Q-WD-C1-C9.

#### FQ-04 — Statuts officiels à utiliser

`PASS` / `FAIL` / `BLOQUÉ(cause)` / `NON_EXÉCUTÉ` / `INDÉTERMINÉ`.

**Interdit :** assimiler NON_EXÉCUTÉ, BLOQUÉ ou SIMULÉ à PASS.

#### FQ-05 — Gestion des anomalies

Pour toute anomalie détectée :
1. Vérifier d'abord si une issue équivalente existe : `gh issue list --label functional-test`.
2. Consolider les échecs de même cause racine dans 1 seule issue.
3. Labels obligatoires : `functional-test`, `lot-05` + type (`bug`, `regression`, `spec-gap`), criticité.
4. Contenu minimal : UC référencé, SHA testé, procédure de reproduction, résultat attendu vs observé, critères de résolution.

**Offline GitHub :** si GitHub indisponible, consigner dans `docs/preuves/anomalies-lot-05-20261214.md` (même format), synchroniser dès reconnexion.

#### FQ-06 — Brief de retour (CI-03 Codex → Claude)

À l'issue de la qualification, produire un brief au format CI-03 avec section qualification fonctionnelle :
- Périmètre et SHA testés.
- Résultats par statut (PASS / FAIL / BLOQUÉ / NON_EXÉCUTÉ).
- Couverture fonctionnelle atteinte par criticité.
- Anomalies bloquantes (numéros issues GitHub).
- Conditions de requalification (ce que Claude doit corriger pour rejouer).

#### FQ-08 — Gate C-05

Conditions minimales pour que Codex déclare la qualification suffisante :

| UC Criticité | Condition |
|-------------|-----------|
| Critique | Tous PASS ou BLOQUÉ(cause documentée) · aucun FAIL ouvert |
| Haute | Tous PASS, BLOQUÉ(cause) ou NON_APPLICABLE · FAIL planifiés avec issue ouverte |
| Normale / Faible | NON_EXÉCUTÉ accepté si justifié · FAIL avec issue ouverte |

---

### Hors périmètre — ne pas toucher ni décider seul

- Validation humaine catalogue D-32 : réserver à l'utilisateur, ne pas déclarer D-32 validé.
- Accord C-05 : appartient à l'utilisateur, ne pas déclarer C-05 accordé.
- Modification des critères C-05 dans LOT-05/README.md.
- Modification du code source ou des specs — brief CI-03 → Claude si correction nécessaire.
- Fusion `lot-05` → `main`.
- LOT-06 (F25) : hors portée, ne pas démarrer.

---

### Questions ouvertes — escalader si elles émergent

- Toute anomalie bloquante sur UC Criticité Critique sans workaround : créer l'issue et signaler immédiatement dans le brief de retour.
- Q-WD-C7 : nécessite VBoxManage (l'hôte doit avoir VirtualBox). Si absent, documenter BLOQUÉ(VBoxManage absent) et signaler à l'utilisateur.
- Si un résultat reste INDÉTERMINÉ après 2 tentatives : documenter l'état ambigu, ne pas déduire PASS.

---

### Résumé de ce que Codex doit produire

1. Brief CI-03 de retour avec résultats de qualification (statuts UC + issues GitHub pour FAIL).
2. Mesures CPU/RAM/I/O et latences sur profils Minimal et Recommandé (fichier `docs/preuves/mesures-lot05-<date>.md`).
3. Évaluation qualitative du catalogue D-32 (points à soumettre à la validation humaine).
4. Issues GitHub pour toute anomalie fonctionnelle (labels `functional-test`, `lot-05`).

**Ne pas déclarer C-05 accordé.** Le verdict Codex sera DONE (qualification suffisante) ou Révision requise (anomalies bloquantes ouvertes). L'accord C-05 est une décision humaine.
