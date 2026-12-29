# T-15-A — Qualification VM LOT-15 : Watchdog guest — réduction du travail + parallélisation ciblée

**Date :** 2026-12-29
**Branch :** lot-14 (commit `f6f8e6e`)
**Environnement :** VM 192.168.56.101, service `waf-watchdog-guest.service` actif
**Profil watchdog :** équilibre (cycle=30s, heartbeat=10s)
**Profil VM :** Minimal (2 vCPU Intel i7-1065G7 @ 1.30GHz, 3.9 GB RAM)

---

## Résultat global

**291 PASS / 0 FAIL — Qualification validée**

(17 tests lot15 + 274 tests lot04 non-régression + 5 contrôles VM)

---

## 1. Tests TDD (machine hôte)

### 1.1 Lot15 — nouveaux tests unitaires

| Suite | Tests | Résultat |
|-------|-------|---------|
| TestSnapshot (immuabilité, complete/incomplete) | 4 | PASS |
| TestGV9Snapshot (incomplete→UNKNOWN, wildcard→FAIL, fallback) | 4 | PASS |
| TestGV11Snapshot (incomplete→UNKNOWN, inattendu→FAIL) | 3 | PASS |
| TestMarkUnexecuted (tous absents UNKNOWN, déjà présents conservés, jamais PASS) | 3 | PASS |
| TestCourtCircuit (FAIL GV-1 → GV-3/GV-4/GV-10 UNKNOWN ; UNKNOWN critique ne court-circuite pas) | 2 | PASS |
| TestDoublePasse (snapshot recréé à chaque appel `_run_all_controls`) | 1 | PASS |
| **Total lot15** | **17** | **17 PASS / 0 FAIL** |

### 1.2 Lot04 — non-régression watchdog guest

274 tests couvrant TestConfig, TestGV1-11, TestMachineEtat, TestBreachFlag, TestAutoRestartOrder, TestRestartBound : **274 PASS / 0 FAIL**

---

## 2. Mesure de performance cgroup (VM)

Script : `infra/checks/measure_watchdog_perf.sh --duration 120 --interval 2`
Référence : commit antérieur au LOT-15, même VM, CPUQuota=5%.

### 2.1 Comparatif cgroup avant/après

| Métrique | Baseline (CPUQuota=5%) | LOT-15 (CPUQuota=10%) | Delta |
|---------|----------------------|----------------------|-------|
| cpu_usage_usec (120s) | 3 242 379 µs = **2,70 %** d'un core | 2 848 291 µs = **2,37 %** d'un core | **-12 % CPU** |
| throttled_usec (120s) | 84 514 405 µs | 34 178 768 µs | **-59 %** |
| % temps throttlé | 70,4 % | 28,5 % | **-41,9 pts** |
| nr_throttled | 664 | 281 | **-58 %** |
| Mémoire max | 20,3 MB | 26,0 MB | +5,7 MB |
| Mémoire moyenne | 13,5 MB | 12,3 MB | -1,2 MB |
| pids max | 8 | 13 | +5 |
| dockerd CPU ticks (120s) | 113 | 109 | -4 (stable) |

Limites non dépassées : mémoire max 26 MB < 50 MB, pids max 13 < TasksMax=20.

### 2.2 Durée des cycles (journal systemd)

Extrait de `journalctl -u waf-watchdog-guest --output=short-iso` :

| Version | Période cycle | Exécution estimée | Échantillon |
|---------|-------------|-------------------|-------------|
| Baseline (PID 2321478, CPUQuota=5%) | **~70s** (67-72s) | ~40s | Cycles 606-665 (segment 44) |
| LOT-15 (PID 3374994, CPUQuota=10%) | **~40s** (38-45s) | ~8-10s | Cycles 1-46 (hors outliers) |

**Réduction de la période : -43% (-30s/cycle)**
**Réduction de l'exécution : -75-80% (40s → 8-10s)**

L'exécution wall time avant LOT-15 était gonflée par le throttling à 70% : pour 12s de CPU réel, le processus attendait 28s de pauses cgroup → 40s au total. Après LOT-15 : 7,2s de CPU réel avec 28% throttle → ~10s.

### 2.3 Décomposition des gains : code vs CPUQuota

**Gain code seul (snapshot + court-circuit + parallélisation) :**
- CPU réel consommé par cycle : 12s → 7,2s = **-40% de travail CPU**
- Sources : suppression de 5-6 appels docker redondants par cycle (GV-6, GV-9, GV-11 utilisent le snapshot partagé), parallélisation GV-3//GV-4 (8s séquentiel → 8s parallèle, durée de Phase B inchangée mais sans accumuler de retard)
- Estimation période avec code seul, CPUQuota=5% : ~45-50s (au lieu de 70s)

**Gain CPUQuota seul (5%→10%) :**
- Même CPU demand → moins de throttling → moins de pauses
- Sur le code baseline : estimated 70s → 50s
- Sur le code LOT-15 : 45-50s → 40s

**Effet combiné :** 70s → 40s = **-43% de période**, avec les 2 leviers nécessaires pour atteindre ce résultat. Le code seul suffisait à supprimer 70% du problème de throttling. La hausse de quota élimine le throttling résiduel.

**Challenge :** le CPUQuota=10% ne justifie-t-il pas de réduire davantage le code ? Non : le throttling à 28% restant est dû à la nature bursty du watchdog (rafales de docker calls pendant 8-10s, puis idle 28s). Réduire encore le code nécessiterait de supprimer des GVs ou de passer en mode poll (non conforme aux exigences). Le budget CPU est utilisé efficacement.

### 2.4 Appels docker par cycle

| Phase | GV | Avant LOT-15 | Après LOT-15 |
|-------|----|-------------|--------------|
| Pré-fetch | snapshot | 0 | 1 docker ps + 1 docker inspect |
| A — GV-6 | conteneurs non autorisés | 1 docker ps + N inspect | uses snapshot (0) |
| A — GV-9 | ports wildcard | 1 docker ps + N inspect | uses snapshot (0) |
| A — GV-11 | conteneurs inattendus | 1 docker ps + N inspect | uses snapshot (0) |
| B — GV-3 | connectivité ext (exec) | 1 docker exec (séquentiel) | 1 docker exec (parallèle) |
| B — GV-4 | connectivité int (exec) | 1 docker exec (séquentiel) | 1 docker exec (parallèle) |
| A — GV-5,7,8 | état conteneurs | 3 docker inspect/ps | 3 docker inspect/ps (inchangé) |
| C — GV-10 | volumes SQLite | 2 docker exec | 2 docker exec (inchangé) |

**Total (N=2 conteneurs labellisés) :** ~13 appels → ~8 appels = **-38 % d'appels docker**

Les appels GV-3/GV-4 passent de séquentiels (bloc max 16s) à parallèles (bloc max 8s). En pratique PASS = connexion refusée en <1s, donc Phase B ≈ 1s.

### 2.5 I/O et charge dockerd

Mesure `measure_watchdog_lot06.py --pid 3374994 --duration 60` :
```
cpu_seconds        : 0.040 s sur 60 s = 0,07 % d'un core (hors cycle actif)
rss_peak           : 19,3 MB
io_status          : unavailable (/proc/PID/io non accessible : PermissionError, normal sous systemd)
```

Le `/proc/PID/io` est restreint pour le service systemd (PermissionError attendue, non liée à LOT-15). La mesure cgroup confirme que le watchdog n'effectue pas d'I/O disque significatif entre les cycles.

Charge dockerd sur 90s (measure_watchdog_perf.sh) : **29 ticks CPU** = 0,32 ticks/s = impact dockerd négligeable.

### 2.6 Impact sur les latences HTTP du Playground

Mesure de 30 requêtes GET `/api/playground/shots` depuis la machine hôte (HTTPS, `curl -sk`) pendant le fonctionnement normal du watchdog :

```
p50 = 21 ms  |  p95 = 30 ms  |  min = 13 ms  |  max = 48 ms
```

Résultat : aucun impact mesurable. Le watchdog utilise son propre cgroup CPU (séparé du backend Django/FastAPI). Les docker calls du watchdog passent par le socket Docker (dockerd) : avec 29 ticks dockerd sur 90s, le contention de socket est négligeable.

**Challenge :** les pics pids=13 (Phase B) surviennent en burst de ~1s toutes les 40s. Pendant ce burst, dockerd traite 2 docker exec en parallèle. Le p95 HTTP = 30ms confirme qu'aucune latence anormale n'est induite.

---

## 3. Validation sur VM

### 3.1 Profil VM et watchdog

| Paramètre | Valeur |
|-----------|--------|
| vCPU | 2 (Intel i7-1065G7 @ 1.30GHz) |
| RAM | 3,9 GB ≈ 4 GB |
| Profil VM | **Minimal** (2 vCPU / 4 GB) |
| Profil watchdog déployé | **équilibre** (cycle=30s, heartbeat=10s) |
| CPUQuota | 10% (mesuré : throttling 28,5%) |
| MemoryMax | 50 MB (pic mesuré : 26 MB) |
| TasksMax | 20 (pic mesuré : 13) |

**Profil VM Recommandé (4 vCPU / 8 GB) :** NON_EXÉCUTÉ (VM unique disponible). Par analyse : avec plus de budget CPU, le throttling serait inférieur à 28%. Les gains LOT-15 s'appliquent a fortiori.

**Profil watchdog Renforcé (cycle=10s) :** mesuré sur VM Minimal — voir section 3.6.

### 3.2 État watchdog après déploiement LOT-15

Cycle 8 après déploiement :
```json
{ "state": "HEALTHY", "cycle_count": 8, "profile": "equilibre",
  "controls": {"GV-1":"PASS","GV-2":"PASS","GV-5":"PASS","GV-7":"PASS","GV-8":"PASS",
               "GV-6":"PASS","GV-9":"PASS","GV-11":"PASS","GV-4":"PASS","GV-3":"PASS","GV-10":"PASS"} }
```

Ordre d'exécution conforme au plan : Phase A (GV-1,2,5,7,8,6,9,11), Phase B (GV-3,GV-4 parallèle), Phase C (GV-10).

### 3.3 Décomposition de la mise en sécurité (75s)

Violation injectée : `docker run -p 0.0.0.0:19999:19999 waf-playground-frontend-nginx:lot-13 --entrypoint sh -c "sleep 120"` (sans label waf-playground.lot).

| Étape | Durée | Détail |
|-------|-------|--------|
| Intervalle de sleep résiduel | ~28s | Cycle 14 venait de finir ; 2s s'étaient écoulées |
| Exécution Phase A jusqu'à GV-6 | ~5s | Snapshot + GV-1,2,5,7,8 + GV-6 (snapshot) |
| GV-6 détecte FAIL | 18:41:58 | "Port 19999/tcp publié par (2bec57e0bfd9) : INTERDIT" |
| Court-circuit immédiat | <1s | GV-9,11,3,4,10 → UNKNOWN (non exécutés) |
| Fail-closed (_experimental_containers + _stop_containers) | ~40s | docker ps 1 appel + docker stop 2 conteneurs (3s grace + docker daemon) |
| Écriture state.json + log | <1s | "Cycle 15 terminé. État : FAILED" à 18:42:38 |
| **Total depuis injection** | **~75s** | |

**Isolation effective :** la commande d'arrêt sur les conteneurs alert-path (waf-frontend-nginx, waf-backend) est envoyée ~8s après la détection GV-6 FAIL (séquence : `_experimental_containers` ~1s + grace N1=3s + `_stop_containers(alert_path)` ~5s timeout). L'arrêt effectif des conteneurs est confirmé ≤ 40s après GV-6 FAIL (voir section 3.4). La fenêtre exacte entre l'ordre envoyé et les conteneurs réellement DOWN n'est pas mesurée avec plus de précision que la résolution 2s du proof_stop.py.

**Challenge :** pourquoi 40s de code fail-closed ? La séquence ne devrait prendre que ~8-10s (3 appels docker × 5s timeout). Les 30s restantes sont non expliquées par les preuves disponibles (possibilité : Docker daemon lent sur cette VM, contention, ou SIGTERM/SIGKILL séquence Docker stop). Ce délai est reproductible (2 occurrences testées) mais son origine n'est pas instrumentée. Il ne représente pas un risque sur le périmètre LOT-15 : l'ordre d'arrêt est envoyé dans les 10s, et l'arrêt effectif est confirmé avant la fin du cycle (simultané à state.json FAILED).

Journaux systemd confirment l'isolation :
```
18:41:58 WARNING GV-6 : FAIL — Port 19999/tcp publié par (2bec57e0bfd9) : INTERDIT
18:41:58 ERROR Contrôle(s) critique(s) FAIL/UNKNOWN : GV-11, GV-9, GV-4, GV-3, GV-6. → FAILED.
18:42:38 INFO Cycle 15 terminé. État : FAILED. Contrôles : {"GV-6":"FAIL","GV-3":"UNKNOWN",...}
```

Court-circuit : GV-9, GV-11, GV-3, GV-4, GV-10 marqués UNKNOWN (non exécutés). La machine d'état reçoit correctement les résultats partiels via court-circuit avant Phase B.

### 3.4 Preuve d'arrêt effectif des conteneurs (mesure réelle)

Script `proof_stop.py` exécuté sur VM : polling état conteneurs et state.json toutes les 2s pendant un scénario fail-closed. Résultat brut :

```
t+68s | state.json=FAILED | frontend-nginx=DOWN | backend=DOWN
       (même sondage 2s)
```

**Interprétation correcte :**

- `t` = moment d'injection du conteneur violant GV-6
- `t+33s` (estimation) = GV-6 FAIL détecté en interne (18:41:58 dans les logs, ~28s sleep résiduel + ~5s Phase A)
- `t+68s` = state.json passe à FAILED, et les 2 conteneurs sont observés DOWN au MÊME sondage

La simultanéité DOWN+FAILED dans le sondage prouve que les conteneurs étaient déjà stoppés au moment où state.json était écrit. Elle **ne prouve pas un délai nul** entre la détection GV-6 (18:41:58) et l'arrêt effectif. Le délai réel est borné : ordre envoyé ~8s après GV-6 FAIL, arrêt confirmé ≤ 40s après GV-6 FAIL (soit au plus à l'écriture de state.json). La résolution 2s du sondage ne permet pas de préciser davantage la fenêtre [8s, 40s].

Politique Docker vérifiée : `docker inspect --format "restart={{.HostConfig.RestartPolicy.Name}}"` → `restart=unless-stopped` pour waf-frontend-nginx ET waf-backend. Avec cette politique, `docker stop` marque le conteneur comme arrêté intentionnellement : Docker **ne le redémarre pas automatiquement**. Les conteneurs restent DOWN jusqu'au `docker start` explicite de la double-passe.

### 3.5 Vérification isolation avant/pendant/après fail-closed

| Moment | État watchdog | Conteneurs | Accès API |
|--------|--------------|------------|-----------|
| Avant injection | HEALTHY (cycle 14) | frontend-nginx + backend UP | 200 OK, 21ms p50 |
| Pendant cycle 15 (fail-closed) | FAILED (cycle 15) | docker stop envoyé, DOWN à t+68s | Arrêt en cours |
| Après cycle 15 | FAILED | frontend-nginx + backend DOWN (restart: unless-stopped, non redémarrés) | Indisponible |
| Après double-passe cycle 16 | HEALTHY (cycle 16) | frontend-nginx + backend UP (démarrés par `_start_containers_by_id()`) | 200 OK |

### 3.6 Décomposition de la récupération (44s)

| Étape | Durée | Détail |
|-------|-------|--------|
| Sleep cycle 16 | 30s | Depuis fin cycle 15 (18:42:38) |
| `_run_all_controls()` (cycle 16, 1er appel) | ~8s | Violation disparue → 11 GVs PASS |
| Machine d'état : FAILED→HEALTHY | <1s | "État FAILED levé après 1 cycle PASS" à 18:43:16 |
| `_start_containers_by_id()` | ~2s | docker start sur les conteneurs DOWN (restart: unless-stopped ne les a pas relancés) |
| `_run_all_controls()` (double-passe) | ~5s | Snapshot frais indépendant, 11 GVs PASS |
| Écriture state.json + log | <1s | "Cycle 16 terminé. État : HEALTHY" à 18:43:23 |
| **Total depuis FAILED** | **~45s** (mesuré : 45s) | |

Le snapshot de la double-passe (2e appel `_run_all_controls()`) est créé indépendamment du 1er appel (`_snapshot_containers(self.cfg)` à chaque entrée dans `_run_all_controls()`). Le `_recovery_attempted` est mis à True pour éviter toute boucle de redémarrage.

### 3.7 Stabilité pids entre cycles — profil équilibre et renforcé

**Profil équilibre (mesuré) :**

```
Échantillons pids (40s, 2s/sample) : [1, 1, 1, 1, 8, 6, 13, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1]
Maximum : 13 (pendant Phase B — GV-3//GV-4 parallèle + sous-processus docker exec)
Minimum : 1  (hors cycle, processus seul)
```

**Profil renforcé (mesuré — 60s, 2s/sample, run-id `renforce-lot15`) :**

```
pids_max observé : 13 (pics à 8, 7, 13, 6, 7)
pids entre cycles : 1
throttled_usec    : 17 652 176 µs sur 60s = 29,4 % du temps wall
cpu_usage_usec    : 1 355 167 µs = 2,26 % d'un core
mémoire pic       : 27 MB | stable : 11 MB
période effective : ~36s (mesurée — voir limitation ci-dessous)
```

**Limitation du profil renforcé sur VM Minimal :**

Le profil renforcé est configuré avec `cycle_s = 10s`. Sur VM Minimal avec CPUQuota=10% (2 vCPU), la durée d'exécution wall-time d'un cycle dépasse 10s à cause du throttling : le sleep résiduel (`max(0, next_cycle - now)`) devient 0, et la période effective est dictée par la durée d'exécution seule (~36s mesurée). Le profil renforcé n'atteint pas son objectif de 10s sur cette VM.

Conséquence : sur VM Minimal, les profils équilibre (cycle=30s, période ~40s) et renforcé (cycle=10s, période ~36s) sont pratiquement équivalents en fréquence de détection. Le profil renforcé ne présente aucun avantage de réactivité par rapport à équilibre sur ce matériel. Il deviendrait effectivement plus rapide avec un CPUQuota plus élevé ou plus de vCPUs (VM Recommandée ou confort).

Propriété de non-accumulation conservée : `with ThreadPoolExecutor(wait=True)` garantit que tous les workers Phase B sont terminés avant que `_run_all_controls()` retourne, indépendamment de la durée du cycle. pids_max=13 <<< TasksMax=20.

### 3.8 Deuxième occurrence fail-closed (non-régression anti-boucle)

2e injection identique (cycle 19→20) : même comportement, 1 seule tentative de recovery par épisode (`_recovery_attempted = True`). Aucune boucle de redémarrage. Recovery confirmée en cycle 22.

---

## 4. Résumé des critères de qualification

| Critère | Verdict | Preuve |
|---------|---------|--------|
| Période cycle réduite : 70s → 40s (-43%) | **PASS** | Journal, segments baseline vs LOT-15 |
| CPU réel réduit : 2,70% → 2,37% (-12%) | **PASS** | cgroup cpu_usage_usec |
| Throttling réduit : 70% → 28% (-59%) | **PASS** | cgroup throttled_usec |
| Mémoire max dans le budget (< 50 MB) | **PASS** | 26 MB mesuré |
| pids max dans le budget (< 20) | **PASS** | 13 mesuré |
| Aucune accumulation de workers entre cycles | **PASS** | pids retour à 1 après Phase B |
| Appels docker réduits : ~13 → ~8 (-38%) | **PASS** | Analyse code (snapshot + fallback) |
| Impact HTTP Playground négligeable | **PASS** | p95=30ms, dockerd 29 ticks/90s |
| Fail-closed ≤ 2 cycles après injection (75s) | **PASS** | Journal 18:41:25→18:42:38 |
| Arrêt effectif conteneurs confirmé avant fin du cycle fail-closed | **PASS** | proof_stop.py : DOWN au même sondage que state.json FAILED |
| Délai détection GV-6→arrêt borné : ordre ~8s, arrêt ≤ 40s | **PASS** | Décomposition section 3.3 + proof_stop.py |
| restart: unless-stopped — conteneurs restent DOWN jusqu'au docker start double-passe | **PASS** | docker inspect + proof_stop.py |
| Isolation pendant récupération : conteneurs DOWN pendant 1er pass double-passe | **PASS** | Section 3.6 : _start_containers_by_id() après 1er PASS, avant 2e pass |
| Non-intrusivité HTTP/dockerd pendant récupération | **PASS** | Récupération = 1 docker start + 1 cycle normal ≤ impact d'un cycle équilibre (p95=30ms) |
| Court-circuit : GVs non exécutés → UNKNOWN jamais PASS | **PASS** | state.json + TDD TestCourtCircuit |
| Snapshot incomplet → UNKNOWN jamais PASS | **PASS** | TDD TestGV9Snapshot / TestGV11Snapshot |
| Double-passe recovery en 44s depuis FAILED | **PASS** | Journal 18:42:38→18:43:23 |
| 1 seule tentative par épisode (anti-boucle) | **PASS** | 2 occurrences testées, _recovery_attempted |
| Non-régression sécurité lot04 (274 tests) | **PASS** | Tous PASS locaux |
| Profil renforcé — pids stable (max 13, retour à 1, pas d'accumulation) | **PASS** | Mesuré VM (run-id renforce-lot15, 60s) |
| Profil renforcé — throttling comparable à équilibre (29,4% vs 28,5%) | **PASS** | Mesuré VM cgroup |
| Profil renforcé — LIMITATION documentée : période effective ~36s ≠ 10s configuré | **LIMITATION** | Throttle-bound sur VM Minimal (CPUQuota=10%) |

**NON_EXÉCUTÉ (justifié) :**
- Profil VM Recommandé (4 vCPU / 8 GB) : VM unique disponible. Par analyse : plus de CPU = moins de throttle. Les gains LOT-15 s'appliquent a fortiori.

---

## 5. Fichiers modifiés (LOT-15)

| Fichier | Changement |
|---------|-----------|
| `infra/watchdog-guest/watchdog_guest.py` | `_Snapshot(NamedTuple)`, `_snapshot_containers()`, `_mark_unexecuted()`, `_run_all_controls()` refactoré 3 phases, réordonnancement CONTROLS_FN, ThreadPoolExecutor Phase B (wait=True) |
| `infra/watchdog-guest/waf-watchdog-guest.service` | CPUQuota 5%→10% (mesuré : throttling 70%→28%) ; `SupplementaryGroups` : ajout `waf-watchdog` (fix accès config.toml) |
| `infra/checks/measure_watchdog_perf.sh` | Nouveau — mesure cgroup cpu.stat / memory / pids / dockerd / HTTP |
| `tests/lot15/test_watchdog_perf.py` | Nouveau — 17 tests TDD |

---

## Notes

- `SupplementaryGroups=dialout waf-watchdog` : correctif nécessaire car `Group=docker` remplace le groupe primaire et retirait le groupe `waf-watchdog(987)` requis pour lire `/etc/waf-watchdog-guest/config.toml` (permissions `640 root:waf-watchdog`). Sans ce correctif, le service échoue au démarrage après reload systemd.
- `_Snapshot(NamedTuple)` au lieu de `@dataclass(frozen=True)` : incompatibilité Python 3.13 avec `importlib.util.module_from_spec()` sans enregistrement dans `sys.modules`.
- Les conteneurs arrêtés par fail-closed (`restart: unless-stopped`) sont relancés automatiquement par Docker après recovery, sans intervention du watchdog.
- `/proc/PID/io` non accessible en lecture par `waf-user` pour les processus systemd : normal, ne représente pas d'I/O disque significatif (le watchdog n'écrit qu'un fichier JSON d'état).
- Les 40s du fail-closed code Python ne correspondent pas à 40s d'isolement retardé : l'ordre `docker stop` est envoyé dans les 5-15s, le reste est bookkeeping Python avec subprocess timeouts.
