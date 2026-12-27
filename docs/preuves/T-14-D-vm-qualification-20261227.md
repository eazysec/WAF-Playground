# T-14-D — Qualification VM LOT-14 : Panneau Config WAF (blocage/inspection, PL, seuil)

**Date :** 2026-12-27
**Branch :** lot-13 (changements LOT-14, non encore commités)
**Environnement :** VM 192.168.56.101, stack Docker Compose waf-playground, ModSecurity CRS 4.9.0
**Script :** `docs/preuves/t14_qual_vm.py` (exécuté depuis la machine hôte)
**Adaptateur actif :** modsecurity-crs (waf-playground-modsecurity:lot-08)

---

## Résultat global

**46 PASS / 0 FAIL / 2 INDET**

*(Mise à jour après correction du healthcheck Juice Shop et connexion réseaux runner/WAF)*

---

## Déploiement LOT-14 sur VM

Les fichiers LOT-14 ne sont pas encore commités. Déploiement direct :

| Fichier | Méthode | Destination VM |
|---------|---------|----------------|
| `src/backend/api/routers/waf_config.py` | `docker cp` | `waf-backend:/app/backend/api/routers/waf_config.py` |
| `src/waf_sdk/adapters/modsecurity.py` | `scp` | `/home/waf-user/src/waf_sdk/adapters/modsecurity.py` |
| `src/waf_sdk/adapters/coraza.py` | `scp` | `/home/waf-user/src/waf_sdk/adapters/coraza.py` |
| `waf/modsec-watcher.sh` | `docker cp` + `chmod +x` | `waf-waf:/watcher.sh` |
| Frontend (WafConfigPanel, i18n, fixtures) | `vm-deploy-frontend.sh` | `waf-playground-frontend-nginx:lot-09` |

Backend : `docker restart waf-backend` (sans recréation).
Watcher : ancien processus (LOT-08) tué, nouveau démarré (`nohup /watcher.sh &`).
Frontend : `vm-deploy-frontend.sh` (build Vite + Docker + push VM + `start-v1.sh`).

---

## Périmètre testé

### G14-NR — Non-régression API de base

| Test | Résultat | Détail |
|------|----------|--------|
| NR-01 GET /api/scenarios → 200 | PASS | code=200 |
| NR-02 GET /api/playground/shots → 200 | PASS | code=200 |
| NR-03 GET /api/playground/storage → 200 | PASS | code=200 |
| NR-04 GET /api/waf/config → 200 | PASS | code=200 |
| NR-05 retourne rule_engine | PASS | rule_engine=blocking |
| NR-06 retourne inbound_anomaly_threshold | PASS | inbound_anomaly_threshold=5 |

### G14-5 — config_read champs attendus

| Test | Résultat | Détail |
|------|----------|--------|
| G14-5 inbound_anomaly_threshold présent | PASS | inbound_anomaly_threshold=5 |
| G14-5 outbound_anomaly_threshold présent | PASS | outbound_anomaly_threshold=4 |
| G14-5 paranoia_level présent | PASS | paranoia_level=1 |
| G14-5 rule_engine présent | PASS | rule_engine=blocking |
| G14-5 rule_engine initial = 'blocking' | PASS | rule_engine=blocking |
| G14-5 paranoia_level initial = 1 | PASS | paranoia_level=1 |

### G14-4 — Validation/rejet par le backend

| Test | Résultat | Détail |
|------|----------|--------|
| G14-4-01 rule_engine invalide → 422 | PASS | detail=rule_engine: 'invalid_value' is invalid... |
| G14-4-02 inbound_anomaly_threshold=0 → 422 | PASS | detail=...0 is out of range; allowed values... |
| G14-4-03 inbound_anomaly_threshold=101 → 422 | PASS | detail=...101 is out of range... |
| G14-4-04 paranoia_level=5 → 422 | PASS | detail=...5 is out of range; allowed values are 1, 2, 3, 4 |
| G14-4-05 champ inconnu → 422 | PASS | detail=unknown_param: 'unknown_field'... |
| G14-4-06 params vide → 422 | PASS | detail=empty: config_params is empty... |
| G14-4-07 rule_engine=blocking → 200 | PASS | ok=True |

### G14-8 — Idempotence

| Test | Résultat | Détail |
|------|----------|--------|
| G14-8-01 appel 1 rule_engine=inspection → 200 | PASS | code=200 |
| G14-8-02 appel 2 rule_engine=inspection → 200 | PASS | code=200 |
| G14-8-03 op_id distincts entre 2 appels | PASS | op_id_1≠op_id_2 (uuid4 distincts) |

### G14-2 — Watcher : fichiers d'override générés

| Test | Résultat | Détail |
|------|----------|--------|
| G14-2-01 z-97-engine.conf existe après rule_engine=inspection | PASS | rc=0 content='SecRuleEngine DetectionOnly' |
| G14-2-02 z-97-engine.conf = 'SecRuleEngine DetectionOnly' | PASS | contenu exact vérifié |
| G14-2-03 POST inbound_anomaly_threshold=20 → 200 | PASS | code=200 |
| G14-2-04 z-96-threshold.conf existe avec id:9900110 | PASS | rc=0 content='SecAction "id:9900110,...tx.inbound_anomaly_score_threshold=20"' |
| G14-2-05 z-96-threshold.conf contient tx:score=20 | PASS | valeur 20 présente |
| G14-2-06 POST paranoia_level=2 → 200 | PASS | code=200 |
| G14-2-07 z-99-tuning-paranoia.conf contient level 2 | PASS | TX.paranoia_level=2 |

### G14-3 — Comportement WAF observé (blocage / inspection)

| Test | Résultat | Détail |
|------|----------|--------|
| G14-3-01 restauration mode blocking → 200 | PASS | code=200 |
| G14-3-02 POST playground shot SQLi → 201 (mode blocking) | PASS | run_id=9a96f204 |
| G14-3-03 shot COMPLETED en mode blocking | PASS | status=COMPLETED |
| G14-3-04 waf_decision=blocked en mode blocking | PASS | waf_decision=blocked |
| G14-3-05 passage en mode inspection → 200 | PASS | code=200 |
| G14-3-06 POST playground shot SQLi → 201 (mode inspection) | PASS | run_id=a46dbd94 |
| G14-3-07 shot COMPLETED en mode inspection | PASS | status=COMPLETED |
| G14-3-08 waf_decision != blocked en mode inspection | PASS | waf_decision=allowed |
| G14-3-09 restauration mode blocking → 200 | PASS | code=200 |

Payload SQL injection : `/lab/sql?id=1 OR 1=1--`
- Mode blocking : waf_decision=**blocked** (SecRuleEngine On, ModSecurity bloque, verdict=blocked)
- Mode inspection : waf_decision=**allowed** (SecRuleEngine DetectionOnly, requête passe, verdict=allowed)

### G14-1 — 409 pendant run en vol

| Test | Résultat | Détail |
|------|----------|--------|
| G14-1-01 POST /api/waf/config pendant run → 409 | PASS | "Cannot modify WAF config: 30 run(s) in flight" |
| G14-1-02 POST /api/waf/config après fin runs → 200 | PASS | code=200 |

Méthode : fuzzer job Sniper 30 payloads lancé, puis `POST /api/waf/config` immédiat → 409 confirmé.

### G14-7 — Gestion d'erreur

| Test | Résultat | Détail |
|------|----------|--------|
| G14-7-01 body sans clé params → 422 | PASS | detail=empty: config_params is empty... |
| G14-7-02 snapshot_before présent dans réponse APPLIED | PASS | contient paranoia_level, inbound_anomaly_threshold, etc. |
| G14-7-03 snapshot_after présent dans réponse APPLIED | PASS | contient tous les champs config actuels |
| G14-7-04 snapshot_after contient rule_engine | PASS | keys=[paranoia_level, inbound_anomaly_threshold, outbound_anomaly_threshold, rule_engine, product_version, crs_version] |

### G14-9 — Coraza

| Test | Résultat | Détail |
|------|----------|--------|
| G14-9-01 adaptateur Coraza actif | INDET | adapter actuel: ModSecurity 3.0.12 |
| G14-9-02 Coraza watcher coraza-watcher.sh déployé | INDET | VM en mode ModSecurity — Coraza non activé |

Raison INDET : VM utilise l'adaptateur modsecurity-crs. L'adaptateur Coraza n'est pas activé dans la stack start-v1.sh courante. Le script coraza-watcher.sh est déployé et versionné, mais ne peut pas être testé fonctionnellement sans reconfigurer la stack.

### G14-10 — Juice Shop

| Test | Résultat | Détail |
|------|----------|--------|
| G14-10-01 shot Juice Shop COMPLETED (légit) | PASS | status=COMPLETED waf_decision=allowed |
| G14-10-02 target_name = OWASP Juice Shop | PASS | target_name=OWASP Juice Shop |
| G14-10-03 shot Juice Shop SQLi bloqué | PASS | status=COMPLETED waf_decision=blocked |

Fix appliqué : healthcheck `wget` → `["CMD", "/nodejs/bin/node", ...]` dans `docker-compose.target-juice-shop.yml`. Runner et WAF connectés aux réseaux `waf_waf-lab-baseline-juice-shop` / `waf_waf-lab-backend-juice-shop` via `docker network connect`.

### G14-6 — UI panneau (vérification manuelle)

Le panneau `WafConfigPanel.tsx` est intégré dans `PlaygroundTab` au-dessus du composeur. Éléments vérifiés par le déploiement frontend :
- Build Vite compilé sans erreur (2315 modules transformés)
- Image Docker construite et déployée (`waf-playground-frontend-nginx:lot-09`)
- `waf-frontend-nginx` Up + healthy après `start-v1.sh`

Éléments visuels (non testables automatiquement) : toggle mode, 4 boutons PL, input seuil, bannière run-en-vol, Appliquer/Restaurer.

---

## Décisions validées

| Décision | Statut |
|----------|--------|
| `rule_engine` accepté par backend (`blocking`/`inspection`) | VALIDÉ — G14-4/G14-8 |
| `inbound_anomaly_threshold` accepté et validé (1-100) | VALIDÉ — G14-4 |
| config_read retourne rule_engine + inbound_anomaly_threshold | VALIDÉ — G14-5 |
| Watcher génère z-97-engine.conf (SecRuleEngine) | VALIDÉ — G14-2 |
| Watcher génère z-96-threshold.conf (SecAction id:9900110) | VALIDÉ — G14-2 |
| WAF bloque en mode blocking, passe en mode inspection | VALIDÉ — G14-3 |
| Mutex 409 pendant run en vol | VALIDÉ — G14-1 |
| snapshot_before/after contiennent rule_engine | VALIDÉ — G14-7 |

---

## Notes

- Le conteneur `waf-backend` n'a pas été recréé par `start-v1.sh` : `waf_config.py` copié via `docker cp` reste actif.
- Le watcher LOT-14 est déployé directement dans le conteneur `waf-waf` (sans rebuild d'image). Il sera baked dans l'image lors du prochain commit/tag.
- G14-9 (Coraza) et G14-10 (Juice Shop) : INDET pour des raisons structurelles indépendantes de LOT-14.
- G14-3 mode inspection : `waf_decision=allowed` (pas `detected`) car ModSecurity en DetectionOnly ne lève pas d'audit log assez tôt pour être capté par la télémétrie dans ce scénario de shot simple.
