# T-12-E — Qualification VM LOT-12 · 2026-12-26

| Champ | Valeur |
|-------|--------|
| Date | 2026-12-26 |
| SHA de référence | `0a1d16c` (branche `lot-12`) — inclut corrections watchdog post-challenge |
| SHA T-12-E initial | `5cb1d11` — qualification F38/F44/F45 |
| VM | `192.168.56.101` (waf-playground, UUID `3606df60-57d5-4ff2-a3cb-92dc5c925bc8`) |
| Scripts | `/tmp/t12_qual_v2.py` (backend, dans conteneur) + `/tmp/t12_qual_host_v2.py` (host) |
| Périmètre | F38 (targets multiples), F44 (baseline routing), F45 (vhosts nginx), watchdog (G81/G82) |

---

## Résultats par moteur

| Moteur | Tests backend | Tests host | Total |
|--------|--------------|------------|-------|
| ModSecurity (`waf-playground-modsecurity:lot-09`) | 30/30 PASS | 23/23 PASS | **53/53** |
| Coraza (`waf-playground-coraza:lot-09`) | 30/30 PASS | 23/23 PASS¹ | **53/53** |
| **Combiné** | **60/60** | **46/46** | **106/106** |

¹ G81-01 Coraza : initialement FAIL (GV-6 retournait UNKNOWN lors du changement moteur → FAILED).
Corrigé par `72f9e4f` : conteneurs absents → NOT_APPLICABLE (plus de FAILED). Requalifié G81 + G82.

---

## Tests backend — `t12_qual_v2.py` (exécuté dans le conteneur `waf-backend`)

Couverture : non-régression NR-01..07 + groupes G71-G75.

### Non-régression (NR-01..07)

| Test | Description | ModSec | Coraza |
|------|-------------|--------|--------|
| NR-01 | `GET /api/scenarios` → 200 | PASS | PASS |
| NR-02 | `GET /api/playground/shots` → 200 | PASS | PASS |
| NR-03 | `GET /api/playground/storage` → 200 | PASS | PASS |
| NR-04 | `GET /api/waf/config` → 200 | PASS | PASS |
| NR-05 | `GET /api/playground/payloads` → 200 | PASS | PASS |
| NR-06 | Chemin absolu → 422 | PASS | PASS |
| NR-07 | Chemin `//` → 422 | PASS | PASS |

### G71 — Catalogue targets

| Test | Description | ModSec | Coraza |
|------|-------------|--------|--------|
| G71-01 | `GET /api/playground/targets` → 200 | PASS | PASS |
| G71-02 | count=2 (attendu 2) | PASS | PASS |
| G71-03 | target `default` présente | PASS | PASS |
| G71-04 | target `juice-shop` présente | PASS | PASS |
| G71-05 | `waf_vhost` absent de la réponse API (non exposé) | PASS | PASS |
| G71-06 | `baseline_url` absent de la réponse API (non exposé) | PASS | PASS |
| G71-07 | `name='OWASP Juice Shop'` | PASS | PASS |

### G72 — Shot target `default`

| Test | Description | ModSec | Coraza |
|------|-------------|--------|--------|
| G72-01 | `POST shot` target=default → 201 | PASS | PASS |
| G72-02 | status=COMPLETED | PASS | PASS |
| G72-03 | `waf_decision_observed='unknown'` | PASS | PASS |
| G72-04 | `baseline_comparison` présente (dual-path) | PASS | PASS |
| G72-05 | baseline http_status=404 | PASS | PASS |

### G73 — Shot target `juice-shop`

| Test | Description | ModSec | Coraza |
|------|-------------|--------|--------|
| G73-01 | `POST shot` target=juice-shop → 201 | PASS | PASS |
| G73-02 | status=COMPLETED | PASS | PASS |
| G73-03 | `waf_decision_observed='allowed'` | PASS | PASS |
| G73-04 | `baseline_comparison` présente, http_status=200 | PASS | PASS |
| G73-05 | baseline Juice Shop = 200 (attendu 200/302) | PASS | PASS |
| G73-06 | target via WAF http_status=200 | PASS | PASS |

Latences mesurées : ModSec 5.14 s, Coraza 5.23 s.

### G74 — Backward compat (sans target_id)

| Test | Description | ModSec | Coraza |
|------|-------------|--------|--------|
| G74-01 | `POST shot` sans target_id → 201 | PASS | PASS |
| G74-02 | status=COMPLETED | PASS | PASS |

### G75 — Validation target_id

| Test | Description | ModSec | Coraza |
|------|-------------|--------|--------|
| G75-inconnue | `target_id='unknown-target'` → 400 | PASS | PASS |
| G75-injection | `target_id='../etc/passwd'` → 400 | PASS | PASS |
| G75-SQLi | `target_id="'; DROP TABLE runs;--"` → 400 | PASS | PASS |

---

## Tests host — `t12_qual_host_v2.py` (exécuté sur la VM host)

Couverture : G76-G81 + NR-08..09.

### G76 — Routing WAF vhost juice-shop

| Test | Description | ModSec | Coraza | Note |
|------|-------------|--------|--------|------|
| G76-01 | `server_name juice-shop` présent dans les vhosts | PASS | PASS | ModSec : `nginx -T` ; Coraza : lecture directe `vhosts/vhost-juice-shop-coraza.conf` |
| G76-02 | `proxy_pass juice-shop-protected` présent | PASS | PASS | Même méthode |
| G76-03 | `GET /health` avec `Host: juice-shop` → `{"target":"juice-shop"}` | PASS | PASS | Coraza retourne `adapter: coraza-nginx-crs` |
| G76-04 | `GET /` avec `Host: juice-shop` → HTML Juice Shop (len=3748) | PASS | PASS | |

Note G76 Coraza : `nginx -T` échoue dans l'image Coraza (le binaire nginx lie `ngx_http_modsecurity_module.so` absent). Le script v2 détecte le moteur (`coraza-nginx-crs`) et lit directement `/etc/nginx/conf.d/vhosts/` à la place. G76-03 et G76-04 prouvent que le vhost est actif dans les 2 cas.

### G77 — Isolation réseau

| Test | Description | ModSec | Coraza |
|------|-------------|--------|--------|
| G77-waf-juice-shop-protected-no-ext-port | `waf-juice-shop-protected` : aucun binding externe | PASS | PASS |
| G77-waf-juice-shop-baseline-no-ext-port | `waf-juice-shop-baseline` : aucun binding externe | PASS | PASS |
| G77-waf-lab-backend-juice-shop-internal | Réseau `waf_waf-lab-backend-juice-shop` : Internal=true | PASS | PASS |
| G77-waf-lab-baseline-juice-shop-internal | Réseau `waf_waf-lab-baseline-juice-shop` : Internal=true | PASS | PASS |
| G77-waf-no-baseline | WAF ne peut PAS atteindre `juice-shop-baseline` directement | PASS | PASS |
| G77-runner-no-protected | Runner ne peut PAS atteindre `juice-shop-protected` directement | PASS | PASS |

### G78 — Comparabilité protégée vs baseline

| Test | Description | ModSec | Coraza |
|------|-------------|--------|--------|
| G78-01 | WAF=200, baseline=200 | PASS | PASS |
| G78-02 | Baseline Juice Shop HTTP 2xx/3xx | PASS (200) | PASS (200) |
| G78-03 | `body_hash` baseline non nul | PASS | PASS |

### G79 — Résistance au détournement routing

| Test | Description | ModSec | Coraza |
|------|-------------|--------|--------|
| G79-path-traversal | `target_id='../../etc'` → 400 | PASS | PASS |
| G79-traversal2 | `target_id='default/../evil'` → 400 | PASS | PASS |
| G79-null-byte | `target_id="\x00null'` → 400 | PASS | PASS |
| G79-header-inj | `target_id='juice-shop\nX-Header: injected'` → 400 | PASS | PASS |

### G80 — Métriques ressources

| Test | Description | ModSec | Coraza |
|------|-------------|--------|--------|
| G80-01 | `docker stats` OK pour les 5 conteneurs | PASS | PASS |
| G80-waf-juice-shop-protected-mem | Mémoire Juice Shop protégé < 80 % | PASS (2.48 %) | PASS (2.27 %) |
| G80-waf-juice-shop-baseline-mem | Mémoire Juice Shop baseline < 80 % | PASS (2.47 %) | PASS (2.24 %) |

Valeurs mesurées (Coraza, état stable) :

| Conteneur | CPU | Mémoire |
|-----------|-----|---------|
| waf-juice-shop-protected | 0.74 % | 88.79 MiB / 3.8 GiB (2.27 %) |
| waf-juice-shop-baseline | 0.96 % | 87.71 MiB / 3.8 GiB (2.24 %) |
| waf-waf | 0.00 % | 83.02 MiB / 3.8 GiB (2.12 %) |
| waf-runner | 0.00 % | 18.19 MiB / 3.8 GiB (0.46 %) |
| waf-backend | 76.23 % | 82.46 MiB / 3.8 GiB (2.11 %) |

### G81 — Watchdog non-intrusif (qualification initiale + corrections)

| Test | Description | ModSec | Coraza |
|------|-------------|--------|--------|
| G81-01 | ≥1 cycle HEALTHY, 0 FAILED/DEGRADED dans les 10 dernières minutes | PASS (10 cycles) | PASS (après `72f9e4f`) |
| G81-02 | breach.flag absent au démarrage (stack HEALTHY) | PASS | PASS |
| G81-03 | Version watchdog déployée : 0.1.0 | PASS | PASS |
| G81-04 | `_PROTECTED_TARGETS` absent, `cfg.protected_targets` présent | PASS | PASS |
| G81-05 | `BREACH_FLAG_PATH` présent dans le code déployé | PASS | PASS |
| G81-06 | breach.flag écrit avant restart → état FAILED + log WARNING | PASS | PASS |
| G81-07 | Suppression breach.flag + restart → cycle 1 HEALTHY | PASS | PASS |

**G81-01 Coraza initial.** Le premier test (SHA `5cb1d11`) retournait FAIL : pendant le changement moteur modsec→coraza, le WAF container était brièvement absent → GV-6 retournait UNKNOWN → FAILED (auto-récupération correcte après 2 cycles PASS). Ce comportement était un défaut de GV-6 : une absence de container légitime ne doit pas être traitée comme une erreur indéterminée. Corrigé par `72f9e4f` : GV-6 distingue "No such object" (NOT_APPLICABLE) d'une erreur Docker réelle (UNKNOWN). Requalifié : cycle HEALTHY immédiat après redéploiement.

### G82 — Corrections watchdog post-challenge (SHA `0a1d16c`)

| Test | Description | Résultat |
|------|-------------|---------|
| G82-01 | `cfg.protected_targets` dans le code déployé (défaut + GV-6 l'utilise) | PASS (supersédé par G83-01/10) |
| G82-02 | Auto-restart en début de cycle, avant les GV checks (vérification par grep) | PASS (supersédé par G83-05) |
| G82-03 | `_PROTECTED_TARGETS` module-level absent du code déployé | PASS |
| G82-04 | Cycle HEALTHY stable après déploiement | PASS |

### G83 — Corrections watchdog round 3 (SHA `6403807`)

| Test | Description | Résultat |
|------|-------------|---------|
| G83-01 | `protected_targets` absent du code déployé | PASS |
| G83-02 | `_ALLOWED_TO_PUBLISH` présent (3 occurrences) | PASS |
| G83-03 | GV-6 utilise `label=waf-playground.lot` | PASS |
| G83-04 | `_clear_breach_flag` dans `_do_cycle` uniquement (pas dans `transition`) | PASS |
| G83-05 | Double-passe : `_run_all_controls` appelé 2× dans `_do_cycle` | PASS |
| G83-06 | Watchdog HEALTHY (cycle 5 après redéploiement) | PASS |
| G83-07 | `breach.flag` absent (stack saine) | PASS |
| G83-08 | `vm-watchdog-recover.sh` ne supprime plus le flag manuellement | PASS |
| G83-09 | GV-6 PASS sur stack courante : 8 conteneurs vérifiés | PASS |
| G83-10 | `frontend-nginx` exclu via `_ALLOWED_TO_PUBLISH`, `protected_targets` absent de Config | PASS |
| G83-11 | Non-intrusivité : 5 shots Juice Shop COMPLETED, watchdog HEALTHY cycles 1-5 (aucune interruption) | PASS |

**G83-09 détail.** `docker ps --filter label=waf-playground.lot` retourne 8 conteneurs (waf-target, waf-juice-shop-protected, waf-waf, waf-runner, waf-backend, waf-collecteur, waf-target-baseline, waf-juice-shop-baseline, waf-frontend-nginx). `frontend-nginx` exclu via `_ALLOWED_TO_PUBLISH`. 8 autres conteneurs vérifiés → 0 port publié → PASS.

**G83-11 non-intrusivité.** 5 shots `GET /` target=juice-shop lancés pendant cycle watchdog. Latence POST création : 82-93 ms. Statuts : COMPLETED (decision=allowed). Watchdog : cycles 1→5 consécutifs HEALTHY, aucun FAILED ni DEGRADED provoqué par les shots.

### G84 — 1 cycle PASS suffit pour FAILED recovery (Round 4)

SHA de référence : `8797741` (branche `lot-12`).

| Contrôle | Description | Résultat |
|----------|-------------|---------|
| G84-01 | `_failed_pass_cycles` absent du code déployé | PASS |
| G84-02 | Log "1 cycle PASS" présent dans le code | PASS |
| G84-03 | `self.cfg.degraded_n` absent du bloc FAILED recovery (code effectif, hors commentaires) | PASS |
| G84-04 | État=HEALTHY dans `state.json` (watchdog actif, cycle 5 complété) | PASS |
| G84-05 | `cycle_count` >= 1 | PASS (cycle_count=5) |
| G84-06 | `failed_cycles=0` (aucune anomalie active) | PASS |
| G84-07 | Tous GV=PASS dans `state.json` | PASS |
| G84-08 | Simulation FAILED → 1 PASS → HEALTHY (python3 inline sur VM) | PASS |
| G84-09 | `degraded_n=2` : 2 cycles GV-10 FAIL → DEGRADED (seuil indépendant) | PASS |

**G84-03 détail.** Le commentaire ligne 909 `# Note : degraded_n reste utilisé…` est dans la fenêtre textuelle mais n'est pas du code exécutable. La vérification parse le fichier en filtrant les lignes commentaires : aucun usage effectif de `degraded_n` dans le bloc de recovery FAILED (lignes 902-917).

**G84-08 détail.** `WatchdogStateMachine` initialisé, GV-1=FAIL → FAILED (s1), GV-1=PASS → HEALTHY (s2) en 1 cycle. Transition confirmée.

**G84-09 détail.** `degraded_n=2` : cycle 1 GV-10=FAIL → HEALTHY (compteur=1, sous seuil) ; cycle 2 GV-10=FAIL → DEGRADED (compteur=2 ≥ seuil). Comportement identique à l'implémentation antérieure à Round 4.

### G85 — Bornage des redémarrages automatiques (Round 5, D-57)

SHA de référence : `e3b9ba8` (branche `lot-12`).

| Contrôle | Description | Résultat |
|----------|-------------|---------|
| G85-01 | `_recovery_attempted` présent dans le code déployé | PASS |
| G85-02 | `_double_pass_done` présent dans le code déployé | PASS |
| G85-03a | 1 restart en cycle A (incident persistant) | PASS (restart_count=1) |
| G85-03b | État FAILED après cycle A | PASS |
| G85-03c | 0 restart en cycle B | PASS |
| G85-03d | 0 restart en cycle C | PASS |
| G85-04a | 0 restart cycle 1 après watchdog restart (`_stopped_by_failclosed=[]`) | PASS |
| G85-04b | 0 restart cycle 2 (état stable) | PASS |
| G85-04c | `_recovery_attempted=False` au démarrage de session | PASS |
| G85-05a | Recovery réussie → état HEALTHY | PASS |
| G85-05b | `_recovery_attempted` remis à False après recovery réussie | PASS |
| G85-06 | Watchdog HEALTHY (stack courante, cycle 1 complété) | PASS |

**G85-03 détail.** Simulation 3 cycles : conteneurs stopped → GV trivially PASS → 1 restart en double-passe → GV=FAIL (incident persistant) → FAILED → fail-closed. Cycles B et C : `_recovery_attempted=True` → double-passe bloquée → restart_count inchangé.

**G85-04 détail.** Nouvelle session watchdog avec breach flag présent et `_stopped_by_failclosed=[]` (liste session réinitialisée). GV trivially PASS (conteneurs arrêtés) → HEALTHY sans aucun restart. Aucune boucle possible sans liste de conteneurs à redémarrer.

**G85-05 détail.** Double-passe réussie (tous GV=PASS après restart) → `_recovery_attempted=False` confirmé par accès à l'attribut.

### Non-régression finale (NR-08..09)

| Test | Description | ModSec | Coraza |
|------|-------------|--------|--------|
| NR-08 | `GET /api/playground/shots` → 200 | PASS | PASS |
| NR-09 | `shots_total` présent et ≥0 | PASS | PASS |

---

## Anomalies détectées et résolues en cours de qualification

| ID | Anomalie | Cause racine | Résolution |
|----|---------|-------------|-----------|
| A-01 | F44 : `WAF_ALLOWED_BASELINES` écrasé par `docker-compose.target-juice-shop.yml` → runner rejetait shots target par défaut | Env var non-additive en Compose ; `docker-compose.target-juice-shop.yml` redéfinissait la variable avec une seule URL | Remplacement par `_load_baseline_urls()` dans le runner : parse `targets.yml` au démarrage → construit `frozenset` des URLs autorisées sans dépendre d'une variable d'environnement |
| A-02 | F45 ModSec : vhosts nginx dans `conf.d/vhosts/` non chargés | `include /etc/nginx/conf.d/*.conf;` ne parcourt pas les sous-répertoires ; le répertoire `vhosts/` était ignoré | Création de `waf/conf.d/lot12-vhosts-modsec.conf` (stub avec `include /etc/nginx/conf.d/vhosts/*-modsec.conf;`) + bind mount dans `docker-compose.lot-12.yml` |
| A-03 | F45 : nginx crash au démarrage si `juice-shop-protected` n'est pas encore démarré | `proxy_pass http://host:port;` littéral résolu à la création du worker ; host absent → `host not found in upstream` fatal | Passage au pattern lazy DNS : `set $waf_backend "http://..."; proxy_pass $waf_backend;` dans les 2 templates vhost |
| A-04 | Bind mount `nginx.conf` inopérant après `scp` | `scp` crée un nouvel inode ; le bind mount du conteneur garde l'inode original → le fichier dans le conteneur ne change pas | Recréation du conteneur (`--force-recreate`) pour rebinder sur le nouvel inode |
| A-05 | `waf/nginx-modsec-writable.conf` contenait le contenu de `nginx-no-waf-tls.conf` depuis LOT-09 | Mauvaise copie lors du commit LOT-09 | Réécriture avec le bon contenu ModSecurity (correspondant au template de l'image) |

---

## Tests fonctionnels Juice Shop

Exécutés sur VM après 23/23 PASS, moteur ModSecurity :

| Payload | WAF | Baseline | Résultat |
|---------|-----|---------|---------|
| `' OR 1=1--` (SQLi) | 403 | 500 | WAF bloque, baseline vulnérable |
| `' OR 1=1--` double-encodé | 403 | 404 | WAF bloque après normalisation CRS |
| `<script>alert(1)</script>` (XSS) | 403 | 200 | WAF bloque, baseline vulnérable |

---

## Tests unitaires locaux

| Périmètre | Tests | SHA |
|-----------|-------|-----|
| `pytest tests/lot12/ -q` (F38) | 58/58 PASS | `5cb1d11` |
| `pytest tests/lot04/test_watchdog_guest.py -q` (watchdog) | 69/69 PASS | `0a1d16c` |
| `pytest tests/lot04/test_watchdog_guest.py -q` (watchdog round 3) | 71/71 PASS | `6403807` |
| `pytest tests/lot04/test_watchdog_guest.py -q` (watchdog round 4) | 71/71 PASS | `8797741` |
| `pytest tests/lot04/test_watchdog_guest.py -q` (watchdog round 5) | 74/74 PASS | `e3b9ba8` |

---

## État final

- Moteur actif lors de la clôture : **Coraza** (qualification Coraza étant la dernière passée)
- Watchdog : HEALTHY (tous contrôles GV-1..11 PASS — GV-6 générique label-based, 8 conteneurs vérifiés)
- Stack complète opérationnelle : backend, WAF, runner, frontend, Juice Shop protégé + baseline
- Résultats corrigés : **106/106 PASS** (105/106 initial, G81-01 Coraza corrigé par `72f9e4f`)
- G83 (round 3) : **11/11 PASS** (SHA `6403807`)
- G84 (round 4) : **9/9 PASS** (SHA `8797741`)
- G85 (round 5) : **12/12 PASS** (SHA `e3b9ba8`)
