# LOT-12 — Targets multiples Playground (F38)

**Statut :** CLÔTURÉ — C-12 accordé 26/12/2026. Qualification VM 2026-12-26 : 106/106 PASS + 74 tests locaux. (Mise à jour rétroactive 2026-12-29.)
**Fonctionnalités introduites :** Targets multiples Playground, watchdog GV-6 amélioré (label-based, bornage restart)

Commits clés : `442288f` (F38 implémentation), `72f9e4f` (watchdog GV-6 + breach.flag), `0a1d16c` (cfg.protected_targets + auto-restart), `6403807` (GV-6 générique label-based + récupération unifiée + double-passe), `8797741` (round 4 : 1 cycle PASS, `_failed_pass_cycles` supprimé, `degraded_n` découplé), `e3b9ba8` (round 5 : bornage restart D-57, `_recovery_attempted`). Qualification T-12-E : 53/53 PASS ModSecurity + 53/53 PASS Coraza + G83 11/11 + G84 9/9. Preuve : `docs/preuves/T-12-E-vm-qualification-20261226.md`.

---

## Contexte

LOT-11 a livré le Fuzzer, l'Encoder/Decoder, la Librairie payloads et la comparaison Paranoia Level. Toutes ces fonctions ciblaient le même backend (`target-baseline` + `target`). LOT-12 ajoute la capacité d'envoyer des shots vers des applications tierces réalistes, à commencer par OWASP Juice Shop, afin que l'apprenant puisse tester le WAF sur une cible qui ressemble à une vraie application vulnérable.

---

## Périmètre

| Composant | Contenu fonctionnel |
|-----------|---------------------|
| `targets.yml` | Catalogue déclaratif des targets. Format : `targets: [{id, name, waf_vhost, baseline_url, description, tags}]`. Chargé par `TargetCatalogue` au démarrage du backend. |
| Backend — `TargetCatalogue` | Classe chargée depuis `WAF_TARGETS_FILE` (défaut `/app/targets.yml`). Méthodes : `list()`, `get(id)`, `validate_id(id)`. Lève `ValueError` sur id invalide ou inconnu. |
| Backend — `GET /api/playground/targets` | Retourne la liste des targets avec leurs métadonnées (sans `baseline_url` interne). |
| Backend — `POST /api/playground/shots` | Champ `target_id` optionnel (défaut `"default"`). Valide l'id contre le catalogue. Stocke `target_snapshot: {id, name, waf_vhost, baseline_url}` dans `payload_data`. |
| Backend — `GET /api/jobs` | Extrait `waf_vhost` et `baseline_url` depuis `payload_data.target_snapshot` et les injecte au niveau `snapshot` (lu par le runner via `snapshot.get("waf_vhost")`). |
| Runner — routing multi-target | `job_waf_vhost = snapshot.get("waf_vhost")` et `job_baseline_url = snapshot.get("baseline_url")`. Si présents, remplacent le `Host` header WAF et l'URL baseline par défaut. `WAF_ALLOWED_BASELINES` env var étend la frozenset `ALLOWED_HOSTS` avec les hosts des URLs baseline autorisées. |
| WAF — vhost juice-shop | `waf/conf.d/vhosts/vhost-juice-shop-modsec.conf` (ModSecurity) et `vhost-juice-shop-coraza.conf` (Coraza) : `server_name juice-shop;` → `proxy_pass https://juice-shop-protected:3000`. Générés par `scripts/generate-waf-configs.py`. |
| `docker-compose.target-juice-shop.yml` | Ajoute les conteneurs `juice-shop-protected` et `juice-shop-baseline` (image `bkimminich/juice-shop:v17.1.1`). Réseaux isolés : `waf-lab-backend-juice-shop` (Internal=true, joint par WAF) et `waf-lab-baseline-juice-shop` (Internal=true, joint par runner). |
| `docker-compose.lot-12.yml` | Override backend : image `waf-playground-backend:lot-12`, bind mounts `targets.yml` et `backend-experiments.py`. Override waf : bind mount `nginx-coraza.conf` → `/etc/nginx/nginx.conf.template`. |
| `start-v1.sh` | Option `--targets juice-shop` : inclut `docker-compose.target-juice-shop.yml` et `--profile juice-shop`. Exemple : `./start-v1.sh --waf modsecurity --targets juice-shop`. |

**Hors périmètre V1 :**
- Ajout dynamique de targets (interface admin).
- Targets non-HTTP (services TCP bruts).
- Métriques de performance comparées par target.

---

## Architecture — routing multi-target

```
POST /api/playground/shots  {target_id: "juice-shop"}
         │
         ▼
   TargetCatalogue.get("juice-shop")
         │  → {waf_vhost: "juice-shop", baseline_url: "http://juice-shop-baseline:3000"}
         ▼
   payload_data.target_snapshot = {id, name, waf_vhost, baseline_url}
         │
         ▼
   GET /api/jobs  (runner poll)
         │  snapshot.waf_vhost = "juice-shop"
         │  snapshot.baseline_url = "http://juice-shop-baseline:3000"
         ▼
   runner_lot05.py : execute_run()
         │  Host: juice-shop  →  WAF nginx vhost juice-shop
         │                        → proxy_pass juice-shop-protected:3000
         │  baseline req  →  http://juice-shop-baseline:3000/
         ▼
   résultat : {waf: HTTP 200, baseline: HTTP 200, body_hash: ...}
```

---

## Qualification T-12-E

Résultats complets dans `docs/preuves/T-12-E-vm-qualification-20261226.md`.

| Groupe | Description | ModSec | Coraza |
|--------|-------------|--------|--------|
| NR-01..07 | Non-régression API Playground | 7/7 | 7/7 |
| G71 | Catalogue targets | 3/3 | 3/3 |
| G72 | Routing target default | 3/3 | 3/3 |
| G73 | Routing target juice-shop | 5/5 | 5/5 |
| G74 | Validation target_id | 2/2 | 2/2 |
| G75 | Champs snapshot dans job | 2/2 | 2/2 |
| G76 | Routing WAF vhost juice-shop | 4/4 | 4/4 |
| G77 | Isolation réseau | 6/6 | 6/6 |
| G78 | Comparabilité protégée vs baseline | 3/3 | 3/3 |
| G79 | Résistance au détournement routing | 4/4 | 4/4 |
| G80 | Métriques ressources | 3/3 | 3/3 |
| G81 | Watchdog non-intrusif | 7/7 | 7/7 |
| G82 | Corrections watchdog post-challenge | 4/4 | 4/4 |
| NR-08..09 | Non-régression finale | 2/2 | 2/2 |
| **Total** | | **53/53** | **53/53** |

---

## Décisions

| Décision | Contenu |
|---------|---------|
| D-50 | `waf_vhost` et `baseline_url` transmis au niveau `snapshot` (pas `scenario`) : un job peut avoir plusieurs scénarios mais 1 seule target. |
| D-51 | `WAF_ALLOWED_BASELINES` remplace l'hardcoding de `target-baseline` dans le runner : toute URL baseline déclarée dans le catalogue est autorisée. |
| D-52 | Coraza utilise `/tmp/nginx.conf` (généré par `coraza-entrypoint.sh`) au lieu de `/etc/nginx/nginx.conf`. La vérification G76 doit lire les fichiers vhost directement, pas `nginx -T`. |
| D-53 | GV-6 utilise `docker ps --filter label=waf-playground.lot` + `_ALLOWED_TO_PUBLISH = frozenset({"frontend-nginx"})`. Toute nouvelle target F38 est couverte sans modification du code. Suppression de `cfg.protected_targets`. |
| D-54 | Récupération FAILED unifiée : breach-confirmé et UNKNOWN-seul déclenchent tous les deux la recovery après 1 cycle PASS. Le `breach.flag` est effacé par `_do_cycle()` après double-passe de vérification avec conteneurs redémarrés, jamais par script externe. |
| D-55 | Double-passe dans `_do_cycle()` : après FAILED→HEALTHY avec conteneurs arrêtés, restart puis second run GV dans le même cycle. HEALTHY n'est publié qu'après vérification effective. `_stopped_by_failclosed` est session-scoped (redémarrage watchdog → apprenant relance `start-v1.sh`). |
| D-56 | Recovery FAILED = 1 cycle PASS (seuil codé en dur, indépendant de `degraded_n`). `_failed_pass_cycles` supprimé. `degraded_n` contrôle uniquement le seuil DEGRADED (GV-10 non-critique). Argument KISS : un N > 1 ne teste que des conteneurs arrêtés (GV retourne PASS/NOT_APPLICABLE sans valeur diagnostique) ; la double-passe est la vérification réelle. |
| D-57 | Bornage des redémarrages automatiques : `_recovery_attempted: bool` (session-scoped) borne à 1 la double-passe par épisode d'incident. Après 1 tentative échouée, le watchdog ne redémarre plus les conteneurs jusqu'à la prochaine session (watchdog restart). Réinitialisé après transition FAILED→HEALTHY. Argument : une boucle temporisée (1/30s) sur incident persistant est un redémarrage répétitif, pas une garantie de récupération ; l'apprenant doit intervenir via `vm-watchdog-recover.sh`. |
