---
id: W-12
status: READY
# min_lot: LOT-14 (remplacé par required_capabilities)
required_capabilities: []
requires_checkpoint: false
workspace: administration
niveau: 3/5
duree: 120 min (estimé)
---

# W-12 · Intégration d'une nouvelle cible — WebGoat

| Champ | Valeur |
|---|---|
| **ID** | W-12 |
| **Statut** | DRAFT |
| **Niveau** | 3/5 |
| **Durée estimée** | 120 min |
| **Lot minimum** | LOT-14 |
| **Prérequis** | W-01, W-03, accès SSH à la VM |
| **Espace** | Administration |

---

## Objectif pédagogique

Comprendre le mécanisme d'intégration d'une nouvelle application cible dans le WAF Playground, en ajoutant **WebGoat** (OWASP WebGoat) comme 3e cible après Juice Shop et DVWA.

À la fin de cet atelier, le formateur (ou l'apprenant en mode autonome) est capable de :

1. Identifier les 4 informations nécessaires à l'intégration d'une cible (image, port, healthcheck, TLS).
2. Choisir des sous-réseaux Docker non conflictuels.
3. Écrire l'entrée `targets.yml` et le fichier Compose associé.
4. Générer et valider la config WAF sans démarrer Docker.
5. Charger l'image sur la VM hors ligne et démarrer la stack.
6. Vérifier le bon fonctionnement via l'API et l'UI.
7. Exécuter le retour arrière en supprimant la cible proprement.

---

## Avant de commencer — départ de zéro

> WebGoat est déjà intégré dans le dépôt comme **solution de référence**. L'objectif pédagogique de cet atelier est de reproduire cette intégration depuis zéro, de comprendre chaque décision technique, puis de comparer son résultat avec la solution.

Avant de commencer les étapes, supprimer l'intégration existante :

```bash
cd ~/WAF-Playground

# 1. Retirer l'entrée webgoat de targets.yml
# Supprimer le bloc (id: webgoat) et ses 9 lignes suivantes

# 2. Supprimer le fichier Compose de référence
rm docker-compose.target-webgoat.yml

# 3. Supprimer le bloc start-v1.sh pour webgoat
# Retirer le bloc "if [[ "$TARGETS" == *"webgoat"*" ..." de start-v1.sh

# 4. Vérifier que webgoat n'est plus connu du système
grep -r "webgoat" targets.yml docker-compose*.yml start-v1.sh 2>/dev/null
# Attendu : aucune ligne
```

Une fois ces 4 opérations faites, le lab est dans l'état "avant intégration WebGoat". Suivre les étapes 1 à 8 pour reconstruire l'intégration. Comparer son fichier `docker-compose.target-webgoat.yml` avec la solution de référence disponible dans l'historique git (`git show HEAD:docker-compose.target-webgoat.yml`).

---

## Contexte : pourquoi WebGoat ?

OWASP WebGoat est une application intentionnellement vulnérable, conçue pour enseigner les failles web de manière interactive (injections, XSS, désérialisation, etc.). Contrairement à DVWA — centré sur des formulaires simples — WebGoat propose des leçons structurées avec des exercices corrigés.

L'intégrer dans le WAF Playground permet aux apprenants de tester des payloads ciblés sur une cible plus riche, et de comparer les résultats avec Juice Shop.

---

## Préparation hors ligne

### Ressources Docker

WebGoat est disponible sur Docker Hub :

```
Image  : webgoat/webgoat
Tag    : latest  (ou une version fixe comme v2023.8 pour plus de stabilité)
Port   : 8080
```

Vérifier le port exposé par l'image :

```bash
docker pull webgoat/webgoat:latest
docker inspect webgoat/webgoat:latest | grep -A5 ExposedPorts
```

Résultat attendu : `8080/tcp`.

Vérifier la disponibilité des outils de healthcheck dans l'image :

```bash
docker run --rm --entrypoint="" webgoat/webgoat:latest which curl wget
```

WebGoat embarque `curl`. La commande healthcheck est donc :

```
curl -sf http://127.0.0.1:8080/WebGoat/login > /dev/null
```

Tester dans un conteneur en cours d'exécution (attendre le démarrage JVM, environ 60 secondes) :

```bash
CID=$(docker run -d webgoat/webgoat:latest)
sleep 70
docker exec $CID curl -sf http://127.0.0.1:8080/WebGoat/login > /dev/null 2>&1
echo "exit: $?"   # doit afficher exit: 0
docker stop $CID && docker rm $CID
```

### Préparer l'archive pour la VM hors ligne

La VM n'a pas accès à internet. Exporter l'image depuis l'hôte :

```bash
# Sur l'hôte
docker pull webgoat/webgoat:latest
docker save webgoat/webgoat:latest | gzip > webgoat.tar.gz
scp webgoat.tar.gz waf-user@192.168.56.101:~
```

---

## Étape 1 : choisir l'identifiant et les sous-réseaux

Sous-réseaux déjà réservés (ne pas réutiliser) :

| Plage | Usage |
|---|---|
| 172.31.0.0/24 – 172.31.5.0/24 | Infrastructure de base |
| 172.31.6.0/24 | waf-lab-backend-juice-shop |
| 172.31.7.0/24 | waf-lab-baseline-juice-shop |
| 172.31.8.0/24 | waf-lab-backend-dvwa |
| 172.31.9.0/24 | waf-lab-baseline-dvwa |

Sous-réseaux WebGoat :

```
backend  → 172.31.10.0/24
baseline → 172.31.11.0/24
```

Identifiant retenu : `webgoat`

---

## Étape 2 : ajouter l'entrée dans `targets.yml`

Ouvrir `targets.yml` à la racine du projet et ajouter le bloc suivant après le bloc `dvwa` :

```yaml
  - id: webgoat
    name: "OWASP WebGoat"
    waf_vhost: "webgoat"
    waf_backend_url: "http://webgoat-protected:8080"
    baseline_url: "http://webgoat-baseline:8080"
    tls_backend: false
    image: "webgoat/webgoat"
    version: "latest"
    default_path: "/WebGoat/login"
    enabled: true
```

---

## Étape 3 : créer `docker-compose.target-webgoat.yml`

Créer ce fichier à la racine du projet :

```yaml
# docker-compose.target-webgoat.yml
# Override à ajouter à la stack principale pour activer OWASP WebGoat.
# Usage :
#   ./start-v1.sh --targets webgoat
#
# 2 instances distinctes (D-comparabilité) :
#   - webgoat-protected : derrière le WAF (waf-lab-backend-webgoat)
#   - webgoat-baseline  : accès direct runner (waf-lab-baseline-webgoat)
#
# Prérequis : exécuter scripts/generate-waf-configs.py avant de démarrer la stack.

services:
  webgoat-protected:
    image: webgoat/webgoat:latest
    profiles: ["webgoat"]
    container_name: waf-webgoat-protected
    networks:
      - waf-lab-backend-webgoat
    restart: unless-stopped
    healthcheck:
      test: ["CMD-SHELL", "curl -sf http://127.0.0.1:8080/WebGoat/login > /dev/null"]
      interval: 15s
      timeout: 5s
      start_period: 90s
      retries: 5
    labels:
      waf-playground.lot: "14"
      waf-playground.service: "webgoat-protected"
      waf-playground.target: "webgoat"

  webgoat-baseline:
    image: webgoat/webgoat:latest
    profiles: ["webgoat"]
    container_name: waf-webgoat-baseline
    networks:
      - waf-lab-baseline-webgoat
    restart: unless-stopped
    healthcheck:
      test: ["CMD-SHELL", "curl -sf http://127.0.0.1:8080/WebGoat/login > /dev/null"]
      interval: 15s
      timeout: 5s
      start_period: 90s
      retries: 5
    labels:
      waf-playground.lot: "14"
      waf-playground.service: "webgoat-baseline"
      waf-playground.target: "webgoat"

  waf:
    networks:
      - waf-lab-backend-webgoat

  runner:
    networks:
      - waf-lab-baseline-webgoat

networks:
  waf-lab-backend-webgoat:
    driver: bridge
    internal: true
    ipam:
      config:
        - subnet: 172.31.10.0/24

  waf-lab-baseline-webgoat:
    driver: bridge
    internal: true
    ipam:
      config:
        - subnet: 172.31.11.0/24
```

---

## Étape 4 : modifier `start-v1.sh`

Localiser le bloc qui gère DVWA (vers la ligne 155) :

```bash
elif [[ "$TARGETS" == "dvwa" ]]; then
  COMPOSE_FILES+=(-f docker-compose.target-dvwa.yml)
  PROFILE_ARGS+=(--profile dvwa)
fi
```

Ajouter un `elif` pour WebGoat juste avant le `fi` :

```bash
elif [[ "$TARGETS" == "dvwa" ]]; then
  COMPOSE_FILES+=(-f docker-compose.target-dvwa.yml)
  PROFILE_ARGS+=(--profile dvwa)
elif [[ "$TARGETS" == "webgoat" ]]; then
  COMPOSE_FILES+=(-f docker-compose.target-webgoat.yml)
  PROFILE_ARGS+=(--profile webgoat)
fi
```

Mettre également à jour la ligne d'aide (`--targets`) en ajoutant `webgoat` aux valeurs acceptées.

---

## Étape 5 : valider la configuration (sans Docker)

```bash
cd /chemin/vers/WAF-Playground &&
python3 scripts/generate-waf-configs.py \
  --targets targets.yml \
  --out waf/conf.d/vhosts
```

Résultat attendu : 2 fichiers supplémentaires `vhost-webgoat-modsec.conf` et `vhost-webgoat-coraza.conf`.

Vérifier le contenu :

```bash
grep -E "server_name|waf_backend" waf/conf.d/vhosts/vhost-webgoat-modsec.conf
```

Résultat attendu :

```
server_name webgoat;
set $waf_backend "http://webgoat-protected:8080";
```

---

## Étape 6 : isolation réseau — points de vigilance

Les réseaux `waf-lab-backend-webgoat` et `waf-lab-baseline-webgoat` sont déclarés `internal: true`. Cela signifie que les conteneurs WebGoat n'ont pas accès à internet.

WebGoat télécharge des ressources au premier démarrage si l'option `WEBGOAT_CSRF_ENABLED` ou des plugins sont activés. Sur une VM hors ligne, ce comportement peut provoquer un timeout. Vérifier les logs au premier démarrage :

```bash
docker logs waf-webgoat-protected 2>&1 | tail -20
```

Si WebGoat tente des connexions sortantes bloquées, les logs affichent des erreurs `Connection refused` ou `UnknownHostException`. Ces erreurs sont bénignes dans le contexte du lab (l'application reste utilisable).

---

## Étape 7 : déploiement sur la VM

### Charger l'image (hors ligne)

```bash
ssh waf-user@192.168.56.101 &&
docker load < ~/webgoat.tar.gz &&
docker images | grep webgoat
```

### Transférer les fichiers sources

```bash
# Depuis l'hôte
VM="waf-user@192.168.56.101"
SRC="/chemin/vers/WAF-Playground"

scp $SRC/targets.yml $VM:/home/waf-user/
scp $SRC/docker-compose.target-webgoat.yml $VM:/home/waf-user/
scp $SRC/start-v1.sh $VM:/home/waf-user/
```

Si le dépôt Git est synchronisé sur la VM : `git pull` suffit.

### Démarrer la stack

```bash
ssh waf-user@192.168.56.101 &&
cd /home/waf-user &&
./start-v1.sh --targets webgoat
```

Vérifier que les conteneurs passent `healthy` (attendre jusqu'à 90 secondes pour la JVM WebGoat) :

```bash
./start-v1.sh --action ps
```

Résultat attendu :

```
waf-webgoat-protected   Up X minutes (healthy)
waf-webgoat-baseline    Up X minutes (healthy)
```

---

## Étape 8 : qualification

**Test 1 — routage WAF :**

```bash
# Depuis la VM
curl -sk -H "Host: webgoat" https://192.168.56.101/WebGoat/login -o /dev/null -w "HTTP:%{http_code}\n"
```

Résultat attendu : `HTTP:200` (ou `HTTP:302` si redirection vers login).

**Test 2 — API targets :**

```bash
curl -sk https://192.168.56.101/api/playground/targets | python3 -m json.tool
```

Résultat attendu : `webgoat` présent dans la liste.

**Test 3 — UI :**

Ouvrir `https://192.168.56.101` depuis l'hôte, aller dans Playground, et vérifier que "OWASP WebGoat" apparaît dans le sélecteur de cible.

**Test 4 — shot de qualification :**

Depuis l'UI, envoyer un shot `GET /WebGoat/login` vers WebGoat. Vérifier qu'une réponse apparaît (verdict `allowed` ou `blocked` selon la config WAF).

---

## Retour arrière

Pour supprimer la cible WebGoat de la stack :

1. Arrêter les conteneurs WebGoat :

```bash
ssh waf-user@192.168.56.101 &&
cd /home/waf-user &&
docker compose -f docker-compose.yml -f docker-compose.target-webgoat.yml \
  --profile webgoat down
```

2. Supprimer le bloc `webgoat` dans `targets.yml`.

3. Supprimer `docker-compose.target-webgoat.yml` et retirer le bloc `elif` correspondant dans `start-v1.sh`.

4. Régénérer les configs WAF (sans WebGoat) :

```bash
python3 scripts/generate-waf-configs.py --targets targets.yml --out waf/conf.d/vhosts
```

5. Redémarrer la stack sans `--targets webgoat`.

6. Contrôle : vérifier que `/api/playground/targets` ne retourne plus `webgoat`.

---

## Dépannage courant

**Le conteneur reste `starting` au-delà de 90 secondes**

La JVM WebGoat met environ 60 secondes à démarrer. Si le healthcheck échoue après 90 secondes, vérifier les logs :

```bash
docker logs waf-webgoat-protected | tail -30
```

Causes courantes : port 8080 déjà utilisé sur le réseau interne, mémoire insuffisante sur la VM (WebGoat nécessite au moins 512 Mo libres).

**Le WAF retourne 502 sur `Host: webgoat`**

Vérifier que le service `waf` est bien rattaché à `waf-lab-backend-webgoat` dans le Compose et que `waf_backend_url` pointe sur `webgoat-protected:8080`.

**WebGoat retourne une page d'erreur Spring**

Normal au 1er démarrage si l'application initialise sa base de données. Attendre 10 secondes supplémentaires et recharger.

---

## Critères de réussite

- [ ] `targets.yml` contient un bloc `webgoat` valide (vhosts, URLs, default_path).
- [ ] `docker-compose.target-webgoat.yml` créé avec 2 services (`webgoat-protected`, `webgoat-baseline`) sur des réseaux distincts.
- [ ] `generate-waf-configs.py` s'exécute sans erreur et génère `vhost-webgoat-modsec.conf` et `vhost-webgoat-coraza.conf`.
- [ ] Les 2 conteneurs WebGoat passent `healthy` (délai JVM attendu : 60-90 s).
- [ ] `curl -sk -H "Host: webgoat" https://192.168.56.101/WebGoat/login -o /dev/null -w "%{http_code}"` retourne 200 ou 302.
- [ ] `/api/playground/targets` retourne une entrée `webgoat` dans la liste.
- [ ] Un shot `GET /WebGoat/login` depuis l'UI produit un résultat (verdict `allowed` ou `blocked`).
- [ ] Retour arrière complet : conteneurs stoppés, bloc retiré de `targets.yml`, configs WAF régénérées, stack redémarrée sans WebGoat.

## Critères et preuves de qualification de l'atelier

**Niveau de qualification attendu :** exécution complète par un formateur ou apprenant autonome, avec preuves datées.

**Preuves à fournir :**
- Sortie de `generate-waf-configs.py` montrant `vhost-webgoat-*.conf` générés.
- Sortie de `docker compose ps` montrant les 2 services WebGoat `healthy`.
- Réponse HTTP au test de routage WAF (curl ou capture navigateur).
- Réponse JSON de `/api/playground/targets` avec `webgoat` présent.
- Capture du résultat d'un shot WebGoat depuis l'UI.
- Sortie du retour arrière (ps après suppression).

**Requalification nécessaire si :** changement de l'image WebGoat (nouveau port ou healthcheck), évolution du schéma de `targets.yml`, refactoring de `start-v1.sh`.

---

## Références

- Guide technique complet : `docs/guides/integration-nouvelle-cible.md`
- Catalogue des cibles : `targets.yml`
- Compose de référence : `docker-compose.target-webgoat.yml`
- Architecture réseau : `docs/architecture/reseau.md`
- OWASP WebGoat : https://owasp.org/www-project-webgoat/
