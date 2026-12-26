# T-12-E — Qualification VM LOT-12 · 2026-12-26

| Champ | Valeur |
|-------|--------|
| Date | 2026-12-26 |
| SHA de référence | `8ff1061` (branche `lot-12`) |
| VM | `192.168.56.101` (waf-playground, UUID `3606df60-57d5-4ff2-a3cb-92dc5c925bc8`) |
| Scripts | `/tmp/t12_qual_v2.py` (backend, dans conteneur) + `/tmp/t12_qual_host_v2.py` (host) |
| Périmètre | F38 — targets multiples Playground (Juice Shop + catalogue) |

---

## Résultats par moteur

| Moteur | Tests backend | Tests host | Total |
|--------|--------------|------------|-------|
| ModSecurity (`modsecurity-nginx-crs` v3.0.12 / CRS 4.9.0) | 24/24 PASS | 23/23 PASS | **47/47** |
| Coraza (`coraza-nginx-crs` v2.0.1 / CRS 4.9.0) | 24/24 PASS | 23/23 PASS | **47/47** |
| **Combiné** | **48/48** | **46/46** | **94/94** |

---

## Tests backend — `t12_qual_v2.py` (exécuté dans le conteneur `waf-backend`)

Couverture : non-régression NR-01..07 + groupes G71-G75 (catalogue, routing, comparabilité, validation, snapshot).

### Non-régression (NR-01..07)

| Test | Description | ModSec | Coraza |
|------|-------------|--------|--------|
| NR-01 | `GET /api/playground/shots` → 200 | PASS | PASS |
| NR-02 | `GET /api/playground/payloads` → ≥50 payloads | PASS | PASS |
| NR-03 | `GET /api/playground/fuzzer/jobs` → 200 | PASS | PASS |
| NR-04 | `POST /api/playground/pl-compare` accepté | PASS | PASS |
| NR-05 | `GET /api/playground/storage` → shots_total présent | PASS | PASS |
| NR-06 | `GET /api/jobs` → 200 | PASS | PASS |
| NR-07 | `GET /api/playground/targets` → ≥2 targets | PASS | PASS |

### G71 — Catalogue targets

| Test | Description | ModSec | Coraza |
|------|-------------|--------|--------|
| G71-01 | ≥2 targets dans le catalogue | PASS | PASS |
| G71-02 | target `default` présente avec `waf_vhost` | PASS | PASS |
| G71-03 | target `juice-shop` présente avec `waf_vhost` et `baseline_url` | PASS | PASS |

### G72 — Routing target `default`

| Test | Description | ModSec | Coraza |
|------|-------------|--------|--------|
| G72-01 | `POST /api/playground/shots` target=default → 201 | PASS | PASS |
| G72-02 | Shot default COMPLETED avec http_status | PASS | PASS |
| G72-03 | snapshot contient `waf_vhost` pour default | PASS | PASS |

### G73 — Routing target `juice-shop`

| Test | Description | ModSec | Coraza |
|------|-------------|--------|--------|
| G73-01 | `POST /api/playground/shots` target=juice-shop → 201 | PASS | PASS |
| G73-02 | Shot juice-shop COMPLETED avec http_status | PASS | PASS |
| G73-03 | WAF retourne 200 sur Juice Shop (GET /) | PASS | PASS |
| G73-04 | baseline retourne 200 sur Juice Shop | PASS | PASS |
| G73-05 | `waf_vhost=juice-shop` dans snapshot du job | PASS | PASS |

### G74 — Validation target_id

| Test | Description | ModSec | Coraza |
|------|-------------|--------|--------|
| G74-01 | target_id inexistant → 400 ou 422 | PASS | PASS |
| G74-02 | target_id vide → 400 ou 422 | PASS | PASS |

### G75 — Champs snapshot dans job

| Test | Description | ModSec | Coraza |
|------|-------------|--------|--------|
| G75-01 | `GET /api/jobs` → snapshot inclut `waf_vhost` pour juice-shop | PASS | PASS |
| G75-02 | `GET /api/jobs` → snapshot inclut `baseline_url` pour juice-shop | PASS | PASS |

---

## Tests host — `t12_qual_host_v2.py` (exécuté sur la VM host)

Couverture : G76-G81 + NR-08..09.

### G76 — Routing WAF vhost juice-shop

| Test | Description | ModSec | Coraza | Note |
|------|-------------|--------|--------|------|
| G76-01 | `server_name juice-shop;` dans config nginx | PASS | PASS | ModSec : `nginx -T` ; Coraza : `/etc/nginx/conf.d/vhosts/vhost-juice-shop-coraza.conf` |
| G76-02 | `proxy_pass juice-shop-protected:3000` dans config nginx | PASS | PASS | Même méthode |
| G76-03 | `GET /health` avec `Host: juice-shop` → `{"target":"juice-shop"}` | PASS | PASS | Coraza retourne `adapter: coraza-nginx-crs` |
| G76-04 | `GET /` avec `Host: juice-shop` → HTML Juice Shop (len=3748, rc=0) | PASS | PASS | |

Note G76 Coraza : `nginx -T` échoue dans l'image Coraza (lit `/etc/nginx/nginx.conf` qui charge le module ModSecurity absent). Le script v2 détecte le moteur et lit directement `/etc/nginx/conf.d/vhosts/vhost-juice-shop-coraza.conf` à la place. G76-03 et G76-04 prouvent que le vhost est actif dans les 2 cas.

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
| G78-01 | Shot juice-shop COMPLETED ; WAF et baseline ont un http_status | PASS | PASS |
| G78-02 | Baseline Juice Shop retourne HTTP 2xx/3xx | PASS (200) | PASS (200) |
| G78-03 | `body_hash` baseline non nul | PASS | PASS |

### G79 — Résistance au détournement routing

| Test | Description | ModSec | Coraza |
|------|-------------|--------|--------|
| G79-path-traversal | `target_id=../../etc` → 400 | PASS | PASS |
| G79-traversal2 | `target_id=default/../evil` → 400 | PASS | PASS |
| G79-null-byte | `target_id="\x00null` → 400 | PASS | PASS |
| G79-header-inj | `target_id=juice-shop\nX-Header: injected` → 400 | PASS | PASS |

### G80 — Métriques ressources

| Test | Description | ModSec | Coraza |
|------|-------------|--------|--------|
| G80-01 | `docker stats` OK pour les 5 conteneurs | PASS | PASS |
| G80-waf-juice-shop-protected-mem | Mémoire Juice Shop protégé < 80 % | PASS (2.48 %) | PASS |
| G80-waf-juice-shop-baseline-mem | Mémoire Juice Shop baseline < 80 % | PASS (2.47 %) | PASS |

Valeurs mesurées (ModSecurity, état stable) :

| Conteneur | CPU | Mémoire |
|-----------|-----|---------|
| waf-juice-shop-protected | 0.59 % | 97 MiB / 3.8 GiB (2.48 %) |
| waf-juice-shop-baseline | 0.64 % | 97 MiB / 3.8 GiB (2.47 %) |
| waf-waf | 0.48 % | 106 MiB / 3.8 GiB (2.69 %) |
| waf-runner | 0.00 % | 18 MiB / 3.8 GiB (0.47 %) |
| waf-backend | 78.31 % | 89 MiB / 3.8 GiB (2.27 %) |

### G81 — Watchdog non-intrusif

| Test | Description | ModSec | Coraza |
|------|-------------|--------|--------|
| G81-01 | ≥1 cycle HEALTHY, 0 FAILED/DEGRADED dans les 10 dernières minutes | PASS (10 cycles) | PASS (10 cycles) |

### Non-régression finale (NR-08..09)

| Test | Description | ModSec | Coraza |
|------|-------------|--------|--------|
| NR-08 | `GET /api/playground/shots` → 200 | PASS | PASS |
| NR-09 | `GET /api/playground/storage` → shots_total présent | PASS | PASS |

---

## Anomalies détectées et résolues en cours de qualification

| Anomalie | Cause | Résolution |
|---------|-------|-----------|
| Runner envoie WAF et baseline vers target par défaut même pour juice-shop | `experiments.py` ne transmettait pas `waf_vhost`/`baseline_url` dans le snapshot du job | Ajout de ces champs dans `snap` au niveau snapshot (lu par `snapshot.get("waf_vhost")` dans le runner) |
| `WAF_ALLOWED_BASELINES` non reconnu → DNS resolution failure `juice-shop-baseline` | Runner VM avec ancienne image sans `_build_allowed_hosts()` | Reconstruction image runner + déploiement avec `WAF_ALLOWED_BASELINES=http://juice-shop-baseline:3000` |
| Bind mount `experiments.py` non effectif après `docker load` | Déduplication des layers Docker : même SHA → no-op silencieux | Copie du fichier corrigé sur la VM + bind mount `./backend-experiments.py:/app/backend/api/routers/experiments.py:ro` |
| G76-01/02 FAIL pour Coraza (v1 du script) | `nginx -T` lit `/etc/nginx/nginx.conf` qui charge `ngx_http_modsecurity_module.so` absent de l'image Coraza | Script v2 : détecte le moteur et lit directement les fichiers vhost dans `/etc/nginx/conf.d/vhosts/` |
| `start-v1.sh` ne démarrait pas Juice Shop | Fichier compose et profil manquants | Ajout de `--targets juice-shop` → inclut `docker-compose.target-juice-shop.yml --profile juice-shop` |

---

## Tests fonctionnels Juice Shop (hors script de qualification)

Exécutés manuellement sur VM après 23/23 PASS, moteur ModSecurity :

| Payload | WAF | Baseline | Résultat |
|---------|-----|---------|---------|
| `' OR 1=1--` (SQLi) | 403 | 500 | WAF bloque, baseline vulnérable |
| `' OR 1=1--` double-encodé | 403 | 404 | WAF bloque après normalisation CRS |
| `<script>alert(1)</script>` (XSS) | 403 | 200 | WAF bloque, baseline vulnérable |

ModSecurity normalise les encodages avant évaluation CRS.

---

## Bugs identifiés en cours de qualification (ouverts, non bloquants C-12)

| Bug | Description | Contournement actif sur VM |
|-----|-------------|--------------------------|
| #14 (F44) | `WAF_ALLOWED_BASELINES` écrasé par `docker-compose.target-juice-shop.yml` → runner rejette shots target par défaut | `docker-compose.juice-shop-baselines.yml` sur VM (pose les 2 URLs) |
| #15 (F45) | Vhosts nginx et réseau WAF non câblés automatiquement au démarrage Juice Shop → 502 | Intervention manuelle : `docker cp` vhosts + `docker network connect` + `nginx -s reload` + ajout include dans `nginx-modsec-writable.conf` |

---

## État final

- Moteur par défaut rétabli : **ModSecurity** (`./start-v1.sh --waf modsecurity --targets juice-shop`)
- Watchdog : HEALTHY (tous contrôles GV-1..11 PASS)
- Stack complète opérationnelle : backend, WAF, runner, frontend, Juice Shop protégé + baseline
