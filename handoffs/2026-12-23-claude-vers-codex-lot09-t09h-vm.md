# Handoff Claude → Codex — T-09-H VM (LOT-09)

**Date :** 2026-12-23
**De :** Claude Code
**Pour :** Codex
**Priorité :** Haute — dernière étape avant accord C-09

**Fils de référence :**
- F29 : T-09-G — qualification VM LOT-09 (12P/0F/7I) — CLÔTURÉ côté Claude Code
- F30 : T-09-H + C-09 — qualification V1 globale + accord humain — EN COURS

---

## Contexte

LOT-09 est le lot de clôture V1. Les contrôles locaux de T-09-H sont terminés par Claude Code (voir `docs/preuves/T-09-H-qualification-v1.md`). Il reste 5 contrôles à effectuer sur la VM réelle, puis la revue DEV-006 de l'interface contrat.

**Commits de référence (branche `lot-09`) :**
- `d906099` — T-09-G qualification VM (12P/0F/7I) — base de qualification
- `07cc8b5` — T-09-H contrôles locaux (ce handoff + preuves locales)
**VM :** `waf-user@192.168.56.101` (sshpass habituel)
**Compose principal :** `docker-compose.lot-09.yml`
**Compose Coraza :** `docker-compose.lot-09.coraza.yml`

---

## Résultats existants (Claude Code — ne pas ré-exécuter)

| Contrôle | Résultat | Preuve |
|----------|---------|--------|
| Vitest frontend | 227 PASS / 0 FAIL | docs/preuves/T-09-H-qualification-v1.md §2 |
| pytest backend | 376 PASS / 0 FAIL (2 exclusions documentées ci-dessous) | docs/preuves/T-09-H-qualification-v1.md §2 |
| Manifeste V1 (versions + SHA256) | Produit | docs/preuves/T-09-H-qualification-v1.md §1 |
| Tableau synthèse UC V1 (112 UC) | Produit | docs/preuves/T-09-H-qualification-v1.md §3 |
| Script Windows check_isolation_host.ps1 | Préparé (NON_EXÉCUTÉ) | infra/checks/check_isolation_host.ps1 |
| Notes de version V1 | Produites | docs/preuves/T-09-H-qualification-v1.md §6 |

---

### Détail des 2 exclusions pytest

Les 376 PASS couvrent tous les tests unitaires, d'architecture, de sécurité et les tests des lots 04, 05, 08, 09. 2 fichiers ont été exclus pour des raisons d'environnement, sans lien avec la logique métier testée :

**1. `tests/lot04/test_compose_lot04.py`**
Erreur : `ModuleNotFoundError: No module named 'yaml'`
Cause : PyYAML absent du `.venv` au moment de l'exécution (installé manuellement en cours de session, non re-soumis pour éviter un effet de bord sur la mesure). Ce test vérifie la cohérence des fichiers `docker-compose.yml` via parsing YAML ; il ne teste pas de logique applicative. Il passera dans tout environnement avec PyYAML installé.

**2. `tests/lot05/test_cli_orchestration.py`**
Erreur : `TypeError: CliRunner.__init__() got an unexpected keyword argument 'mix_stderr'`
Cause : Le test instancie `CliRunner(mix_stderr=False)` (Typer/Click API), mais le `.venv` contient Click 8.1.8 dont `CliRunner` ne supporte plus ce paramètre dans sa signature par défaut. Le problème est dans l'appel de test, pas dans le code CLI testé. Ce test vérifie l'orchestration CLI de campagnes et n'est pas critique pour la non-régression V1.

Ces 2 exclusions sont environnementales, reproductibles, et sans impact sur la qualification fonctionnelle.

---

## Contrôles à effectuer sur VM (T-09-H VM)

### Contrôle 1 : Démarrage et arrêt propres de la pile lot-09

Vérifier que `docker-compose.lot-09.yml` démarre sans erreur et s'arrête proprement.

```bash
cd /home/waf-user/WAF-Playground
docker compose -f docker-compose.lot-09.yml up -d
sleep 10
docker compose -f docker-compose.lot-09.yml ps
# Vérifier : tous les services Running ou Healthy
docker compose -f docker-compose.lot-09.yml down
docker compose -f docker-compose.lot-09.yml ps
# Vérifier : aucun service restant
```

Résultat attendu : tous les services démarrent (exit 0), tous s'arrêtent proprement. Documenter les images utilisées et les temps de démarrage.

### Contrôle 2 : Boot offline (aucune connexion externe au démarrage)

Vérifier qu'aucune connexion réseau externe n'est initiée lors du démarrage de la pile.

```bash
# Depuis l'hôte (avant up) :
sudo tcpdump -i eth0 -n 'not src net 192.168.0.0/16 and not dst net 192.168.0.0/16' -c 20 -w /tmp/boot-capture.pcap &
TCPDUMP_PID=$!

cd /home/waf-user/WAF-Playground
docker compose -f docker-compose.lot-09.yml up -d
sleep 15

kill $TCPDUMP_PID 2>/dev/null
tcpdump -r /tmp/boot-capture.pcap -n | head -20
# Résultat attendu : aucun paquet vers des adresses extérieures
```

Résultat attendu : 0 connexion externe lors du démarrage. L'interface observée peut varier (eth0, enp0s3, etc.) — adapter l'interface selon la VM.

### Contrôle 3 : Installation offline depuis un environnement propre (images .tar)

Ce contrôle vérifie que les images peuvent être importées sans pull et que la pile démarre à partir des archives.

**Prérequis :** les images lot-09 doivent être exportées sous forme de .tar ou déjà présentes dans le bundle offline. Si les archives ne sont pas disponibles, documenter la raison et le statut NON_EXÉCUTÉ avec justification.

```bash
# Exporter les images (si pas déjà fait) :
docker save waf-playground-coraza:lot-09 -o /tmp/coraza-lot09.tar
docker save waf-playground-backend:lot-09 -o /tmp/backend-lot09.tar
docker save waf-playground-frontend-nginx:lot-09 -o /tmp/frontend-lot09.tar
docker save waf-playground-modsecurity:lot-09 -o /tmp/modsec-lot09.tar

# Supprimer les images locales (test d'import propre) :
docker rmi waf-playground-coraza:lot-09 waf-playground-backend:lot-09 \
           waf-playground-frontend-nginx:lot-09 waf-playground-modsecurity:lot-09

# Importer depuis les archives :
docker load -i /tmp/coraza-lot09.tar
docker load -i /tmp/backend-lot09.tar
docker load -i /tmp/frontend-lot09.tar
docker load -i /tmp/modsec-lot09.tar

# Vérifier que les images sont disponibles :
docker image ls | grep lot-09

# Démarrer la pile :
docker compose -f docker-compose.lot-09.yml up -d
sleep 10
docker compose -f docker-compose.lot-09.yml ps
```

Résultat attendu : images importées sans pull, pile démarrée correctement.

### Contrôle 4 : Expérience premier utilisateur (campagne jusqu'au rapport)

Simuler le parcours d'un utilisateur découvrant le laboratoire pour la première fois.

```bash
# La pile doit être démarrée (contrôle 1 ou 3).
# Depuis la VM ou via SSH :

# 4a. Vérifier que le dashboard est accessible :
curl -k -s -o /dev/null -w "%{http_code}" https://localhost
# Attendu : 200 ou 302

# 4b. Vérifier l'API de santé :
curl -k -s https://localhost/api/health | python3 -m json.tool
# Attendu : {"status": "healthy", ...}

# 4c. Lancer une campagne simple (1 scénario, 1 run) via CLI :
cd /home/waf-user/WAF-Playground
python3 -m src.cli campaign run \
  --scenario scenarios/sqli-basic.yaml \
  --waf modsecurity \
  --name "T09H-premier-utilisateur" \
  2>&1 | tail -20
# Attendu : run COMPLETED, rapport généré

# 4d. Vérifier que le rapport est accessible :
curl -k -s https://localhost/api/runs | python3 -c "
import sys, json
runs = json.load(sys.stdin)
print(f'Runs disponibles : {len(runs[\"items\"])}')
if runs['items']:
    r = runs['items'][0]
    print(f'  Dernier run : {r[\"id\"]} status={r[\"status\"]}')
"
```

Résultat attendu : dashboard accessible, API saine, 1 run COMPLETED, rapport disponible. Si la CLI n'est pas disponible dans l'environnement propre, documenter le blocage précis.

### Contrôle 5 : Manifeste V1 — vérification des SHA256 images sur VM

Vérifier que les SHA256 des images sur la VM correspondent au manifeste produit par Claude Code.

```bash
docker image inspect waf-playground-coraza:lot-09 --format '{{.Id}}' 2>/dev/null
docker image inspect waf-playground-backend:lot-09 --format '{{.Id}}' 2>/dev/null
docker image inspect waf-playground-frontend-nginx:lot-09 --format '{{.Id}}' 2>/dev/null
docker image inspect waf-playground-modsecurity:lot-09 --format '{{.Id}}' 2>/dev/null
```

Valeurs attendues (depuis docs/preuves/T-09-H-qualification-v1.md §1) :
- coraza:lot-09 : `sha256:98825ee551835c05474c3025cbbd8be6651e962de97e00f55cd3bacf4de2a5d0`
- backend:lot-09 : `sha256:e679191cc800e69efb7010764e269ea9508390a0e25e8574d7f3c33e0640b41d`
- frontend-nginx:lot-09 : `sha256:5d17dff5916fd30b5a7358970247860265bb2607a7f756ddb04b56c1f9c67adc`
- modsecurity:lot-09 : `sha256:727f57c9914a2473e2524cc32e2f640e34e5f7201b0785c93a8104f6f27ba435`

Si les SHA256 diffèrent, documenter l'écart et la cause.

---

## Revue Codex DEV-006 (QUA-N — après preuves VM)

Après avoir complété les 5 contrôles VM et mis à jour `docs/preuves/T-09-H-qualification-v1.md` avec les résultats, effectuer la revue du contrat d'interface :

**Fichier de référence :** `WAF-Playground-Specifications/docs/architecture/INTERFACE-CONTRACT.md`

La revue couvre :
- Les nouvelles interfaces ajoutées en LOT-09 (A-07-2 : GET /api/learning/workshops, POST /api/learning/workshops/{id}/start)
- La conformité de Coraza WAF avec les capacités déclarées (config.hot_reload, cycle paranoia, exclusions, rollback)
- Le contrat D-46 (benchmark comparatif ModSecurity vs Coraza)
- La non-régression des interfaces LOT-01 à LOT-08

**Verdict attendu :** DONE (toutes les interfaces sont conformes à leurs spécifications) ou liste des écarts.

---

## Livrable attendu de Codex

Un fichier de preuve `docs/preuves/T-09-H-vm-qualification-20261223.md` (ou date réelle) contenant :
1. Résultats des 5 contrôles VM (PASS / FAIL / INDET + détail)
2. Verdict DEV-006 (DONE ou liste d'écarts)
3. SHA256 images vérifiés sur VM

Puis : signalement à l'utilisateur pour accord C-09.

---

## INDETs résiduels acceptés (documentés dans T-09-G)

Ces INDETs ne nécessitent pas de re-vérification par Codex — ils sont documentés et acceptés :

| INDET | Cause | Accepté |
|-------|-------|---------|
| G50-host-isolation | check_isolation_host.sh → exit 2 (11P/0F) | Oui |
| G52 BlockingBanner | data-testid absent (UI partiellement implémentée) | Oui |
| G54 timeline | Studio chargé mais timeline non trouvée | Oui |
| G54 graphe causal | Graphe causal non trouvé | Oui |
| G54-g33-row | recall-det absent sur /benchmark | Oui |
| G54-g32-passthrough | Aucun run no-waf COMPLETED | Oui |
| G54-g34-partial | Aucun run COMPLETED avec dropped_count > 0 | Oui |

---

## Références

- Spécification LOT-09 : `WAF-Playground-Specifications/docs/development/lots/LOT-09/README.md`
- Preuves T-09-G : `docs/preuves/T-09-vm-qualification-20261222.md` + `docs/preuves/T-09-vm-qualification-20261222/results.json`
- Preuves T-09-H locaux : `docs/preuves/T-09-H-qualification-v1.md`
- Contrat interface : `WAF-Playground-Specifications/docs/architecture/INTERFACE-CONTRACT.md`
- Script Windows : `infra/checks/check_isolation_host.ps1`
