# LOT-14 — Configuration WAF : rule_engine et seuil d'anomalie

**Statut :** CLOTURÉ — C-14 accordé 27/12/2026, PR #21 mergée sur main. 46P/0F/2I.
**Fonctionnalités introduites :** Paramètres WAF (rule_engine, inbound_anomaly_threshold), Centre d'apprentissage (ateliers pédagogiques, consultation Markdown, démarrage par capacités WAF)

---

## Contexte

LOT-13 a livré HTTPQL, les annotations de shots et Match & Replace. L'apprenant peut désormais
filtrer, annoter et transformer ses requêtes.

Ce qu'il ne peut pas encore faire depuis l'interface :

- **Passer le WAF en mode inspection** (détection sans blocage) pour observer les règles qui se
  déclencheraient sans interrompre le trafic.
- **Ajuster le seuil d'anomalie entrant** (`inbound_anomaly_threshold`) pour calibrer la sensibilité
  du moteur de score CRS.

Ces 2 paramètres sont fondamentaux pour comprendre la différence entre bloquer et détecter, et pour
calibrer le WAF sans exclure de règles.

---

## Périmètre

| Composant | Contenu fonctionnel |
|-----------|---------------------|
| Frontend — `WafConfigPanel` | 2 nouveaux champs dans le panneau de configuration WAF existant : sélecteur `rule_engine` (blocking / inspection) et curseur `inbound_anomaly_threshold` (1-100). |
| Backend — `waf_config.py` | Étendu pour accepter et valider `rule_engine` et `inbound_anomaly_threshold` dans `POST /api/waf/config`. Validation : `rule_engine ∈ {blocking, inspection}`, `threshold ∈ [1, 100]`. |
| WAF SDK — `modsecurity.py` | Adaptateur étendu : `configure()` applique `rule_engine` et `inbound_anomaly_threshold` via `modsec-watcher.sh`. |
| WAF — image `lot-14` | `Dockerfile.modsecurity` lot-14 : intègre `modsec-watcher.sh`, script de surveillance qui applique les changements de config sans redémarrage du conteneur. |
| `docker-compose.lot-14.yml` | Surcharge `backend` (bind mount de `waf_config.py`) et `waf` (image `waf-playground-modsecurity:lot-14`). |

**Hors périmètre LOT-14 :**
- Timeline des réponses / timing (reporté).
- Carte de couverture des endpoints (reporté).
- Probe rapide / mini-scan (reporté).
- Support `rule_engine` pour l'adaptateur Coraza (V2 : Coraza n'expose pas le même mécanisme).
- Persistance de la config WAF entre redémarrages (la config est rechargée depuis la DB au démarrage via le SDK).

---

## Architecture

### Flux de configuration

```
Frontend WafConfigPanel
  → POST /api/waf/config {rule_engine: "inspection", inbound_anomaly_threshold: 10}
  → waf_config.py : validation + appel SDK configure()
  → modsecurity.py : génère les directives ModSecurity
  → modsec-watcher.sh : applique les directives dans le conteneur WAF (sans restart)
  → GET /api/waf/config → état mis à jour visible dans le panneau
```

### modsec-watcher.sh

Script embarqué dans l'image `waf-playground-modsecurity:lot-14`. Surveille un fichier de
configuration généré par le SDK et applique les changements via `nginx -s reload`. Évite de
recréer le conteneur pour chaque changement de config.

### docker-compose.lot-14.yml

Fichier de surcharge minimal (2 services) qui s'intègre dans la composition par couches de
`start-v1.sh` (lot-04 → lot-14). Ne duplique aucune configuration des lots précédents.

---

## Tests

### T-14-D — Qualification VM

Résultat : **46P/0F/2I** (27/12/2026).

| Résultat | Valeur |
|----------|--------|
| PASS | 46 |
| FAIL | 0 |
| INDETERMINATE | 2 |

Les 2 indéterminés sont des tests de ressources dont la mesure est dépendante de la charge VM
au moment de l'exécution, sans seuil bloquant.

---

## Critère C-14

| Critère | Bloquant |
|---------|---------|
| `POST /api/waf/config` accepte `rule_engine` (blocking/inspection) et `inbound_anomaly_threshold` (1-100). Valeurs hors plage → 422. | Oui |
| `GET /api/waf/config` retourne les 2 nouveaux champs avec leur valeur effective. | Oui |
| `WafConfigPanel` affiche et soumet les 2 champs. Valeur hors plage bloquée côté UI. | Oui |
| Passage en mode `inspection` : un payload SQLi n'est plus bloqué mais déclenche des règles (verdict `detected`). | Oui |
| `modsec-watcher.sh` applique la config sans redémarrage du conteneur WAF. | Oui |
| Non-régression : tous les tests G1-G85 (lots précédents) PASS. | Oui |
| Accord humain explicite avant clôture (C-14). | Oui |

---

## Impact pédagogique

**W-14-01 "Inspection vs Blocage" :** permet à l'apprenant de passer le WAF en mode `inspection`,
d'envoyer un payload SQLi et d'observer que la règle se déclenche (score + id de règle) sans que
la requête soit bloquée. Question pédagogique : dans quel contexte déploie-t-on un WAF en mode
inspection avant de le passer en blocage ?

**W-14-02 "Calibrer le seuil d'anomalie" :** l'apprenant ajuste `inbound_anomaly_threshold` de
5 à 20, rejoue le même Fuzzer et observe que certains shots précédemment bloqués passent désormais
(`verdict = "allowed"` malgré un score > 0). Question pédagogique : quel compromis faux-positifs /
sécurité ce réglage implique-t-il ?

---

## Gouvernance

- DEV-001 : 1 seul agent actif à la fois.
- Accord humain requis avant clôture LOT-14 (C-14). Accordé le 27/12/2026.
- GOV-02 : aucune décision structurante sans accord humain.

---

## Références

- Contrats API : [`API.md`](../../../architecture/API.md)
- Orchestration Compose : [`COMPOSE-ORCHESTRATION.md`](../../../architecture/COMPOSE-ORCHESTRATION.md)
- Adaptateur ModSecurity : `src/waf_sdk/adapters/modsecurity.py`
- Router WAF config : `src/backend/api/routers/waf_config.py`
- Compose LOT-14 : `docker-compose.lot-14.yml`
- LOT-13 (HTTPQL, Annotations, M&R) : [`LOT-13/README.md`](../LOT-13/README.md)
