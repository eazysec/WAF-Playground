# Guide : intégrer une nouvelle application cible dans le WAF Playground

Ce guide explique comment ajouter n'importe quelle application web vulnérable (DVWA, WebGoat, Metasploitable, etc.) comme cible de test dans le WAF Playground.

L'exemple fil rouge est **DVWA** (Damn Vulnerable Web Application).

---

## Comment le lab fonctionne : les 3 rôles d'une cible

Pour chaque cible, le lab démarre **2 conteneurs** de la même image :

| Conteneur | Rôle | Réseau |
|-----------|------|--------|
| `{id}-protected` | Instance derrière le WAF (chemin A) | `waf-lab-backend-{id}` |
| `{id}-baseline` | Instance accès direct runner (chemin C) | `waf-lab-baseline-{id}` |

Le WAF (nginx) route vers `{id}-protected` via un vhost dédié. L'alternant choisit la cible dans l'UI, le runner injecte le header `Host: {waf_vhost}`, nginx route vers le bon backend.

```
Navigateur  →  UI  →  POST /api/playground/shots  {target_id: "dvwa"}
                              │
              Backend résout dvwa → waf_vhost=dvwa, baseline_url=http://dvwa-baseline:80
                              │
              Runner              Runner
              chemin A ──────▶ WAF (Host: dvwa) ──▶ dvwa-protected:80
              chemin C ──────────────────────────▶ dvwa-baseline:80
```

---

## Étape 1 : identifier l'image et son port

Avant de toucher un fichier, répondre à ces 4 questions sur l'application à intégrer.

**Q1 : quelle image Docker utiliser et quelle est sa version stable ?**

```
Exemple DVWA : vulnerables/web-dvwa    tag : latest
```

Vérifier sur Docker Hub ou le registre de l'image :
```bash
docker pull vulnerables/web-dvwa:latest
docker inspect vulnerables/web-dvwa:latest | grep -A5 ExposedPorts
```

**Q2 : sur quel port l'application écoute-t-elle à l'intérieur du conteneur ?**

```
Exemple DVWA : 80 (HTTP)
```

**Q3 : comment vérifier que l'application est prête (healthcheck) ?**

Choisir la commande la plus légère qui retourne 0 si l'app répond, non-0 sinon.

```bash
# Avec curl (outil le plus courant) :
curl -sf http://127.0.0.1:{port}/ > /dev/null

# Si curl absent, avec wget :
wget -qO- http://127.0.0.1:{port}/ > /dev/null

# Si ni curl ni wget, avec php (cas DVWA : curl absent, php présent) :
php -r "exit(file_get_contents('http://127.0.0.1:{port}/') !== false ? 0 : 1);"

# En dernier recours, avec bash /dev/tcp (vérifie TCP uniquement, pas HTTP) :
bash -c "exec 3<>/dev/tcp/127.0.0.1/{port} 2>/dev/null"
```

**Vérifier la disponibilité de l'outil avant de l'utiliser** — ne pas supposer que `curl` est présent :
```bash
docker run --rm --entrypoint="" {image}:{version} which curl wget php
```

Exemple DVWA : `curl` et `wget` sont absents, `php` est disponible. La commande healthcheck pour DVWA est donc :
```
php -r "exit(file_get_contents('http://127.0.0.1/') !== false ? 0 : 1);"
```

Tester la commande dans un conteneur en cours d'exécution (pas `--entrypoint=""` : il faut qu'Apache soit démarré) :
```bash
CID=$(docker run -d {image}:{version})
sleep 20  # attendre le démarrage de l'application
docker exec $CID php -r "exit(file_get_contents('http://127.0.0.1/') !== false ? 0 : 1);" 2>/dev/null
echo "exit: $?"  # doit afficher exit: 0
docker stop $CID && docker rm $CID
```

**Q4 : l'application utilise-t-elle HTTPS en interne (backend vers WAF) ?**

```
Exemple DVWA : non → tls_backend: false
```

Si l'application écoute en HTTP (cas habituel pour les labs) : `tls_backend: false`.
Si elle écoute en HTTPS avec un certificat signé par la CA du lab : `tls_backend: true`.

---

## Étape 2 : choisir un identifiant et des sous-réseaux

**Identifiant (`id`)** : uniquement des lettres minuscules, chiffres et tirets. Pas d'espace, pas de point, pas de slash.

```
Exemple DVWA : dvwa
```

**Sous-réseaux Docker** : chaque cible a besoin de 2 sous-réseaux `/24` distincts (backend + baseline), non déjà utilisés dans la stack.

Sous-réseaux déjà réservés (à ne pas réutiliser) :

| Plage | Usage |
|-------|-------|
| 172.31.0.0/24 – 172.31.5.0/24 | Infrastructure de base (LOT-04) |
| 172.31.6.0/24 | waf-lab-backend-juice-shop |
| 172.31.7.0/24 | waf-lab-baseline-juice-shop |

Prendre les 2 suivants libres :

```
Exemple DVWA :
  backend  → 172.31.8.0/24
  baseline → 172.31.9.0/24
```

Pour chaque nouvelle cible ajoutée après DVWA, incrémenter de 2 (/10 et /11, puis /12 et /13, etc.).

---

## Étape 3 : ajouter l'entrée dans `targets.yml`

Ouvrir `targets.yml` à la racine du projet et ajouter un bloc à la fin de la liste `targets`.

```yaml
  - id: dvwa
    name: "DVWA (Damn Vulnerable Web Application)"
    waf_vhost: "dvwa"
    waf_backend_url: "http://dvwa-protected:80"
    baseline_url: "http://dvwa-baseline:80"
    tls_backend: false
    image: "vulnerables/web-dvwa"
    version: "latest"
    enabled: true
```

**Règles de nommage dans ce bloc :**

| Champ | Contrainte | Exemple |
|-------|-----------|---------|
| `id` | `[a-z0-9-]+` uniquement | `dvwa` |
| `waf_vhost` | `[a-z0-9-]+` uniquement, sans point | `dvwa` |
| `waf_backend_url` | `http://` ou `https://` + nom du service Docker protected | `http://dvwa-protected:80` |
| `baseline_url` | `http://` ou `https://` + nom du service Docker baseline | `http://dvwa-baseline:80` |
| `tls_backend` | `true` si backend HTTPS, `false` sinon | `false` |
| `image` | nom complet de l'image Docker | `vulnerables/web-dvwa` |
| `version` | tag de l'image | `latest` |
| `enabled` | `true` pour que l'UI et l'API exposent cette cible | `true` |

Le nom des services Docker (`dvwa-protected`, `dvwa-baseline`) doit correspondre exactement à ce que vous allez écrire dans le fichier Compose à l'étape suivante.

---

## Étape 4 : créer `docker-compose.target-{id}.yml`

Créer le fichier `docker-compose.target-dvwa.yml` à la racine du projet.

Le modèle ci-dessous est prêt à copier-coller. Remplacer chaque occurrence de `dvwa` par l'identifiant de votre cible, et adapter l'image, le port, le healthcheck et les subnets.

```yaml
# docker-compose.target-dvwa.yml
# Override à ajouter à la stack principale pour activer DVWA.
# Usage :
#   ./start-v1.sh --targets dvwa
#
# 2 instances distinctes (D-comparabilité) :
#   - dvwa-protected : derrière le WAF (waf-lab-backend-dvwa)
#   - dvwa-baseline  : accès direct runner (waf-lab-baseline-dvwa)
#
# Prérequis : exécuter scripts/generate-waf-configs.py avant de démarrer la stack.

services:
  dvwa-protected:
    image: vulnerables/web-dvwa:latest
    profiles: ["dvwa"]
    container_name: waf-dvwa-protected
    networks:
      - waf-lab-backend-dvwa
    restart: unless-stopped
    healthcheck:
      test: ["CMD-SHELL", "php -r \"exit(file_get_contents('http://127.0.0.1/') !== false ? 0 : 1);\""]
      interval: 15s
      timeout: 5s
      start_period: 60s
      retries: 5
    labels:
      waf-playground.lot: "12"
      waf-playground.service: "dvwa-protected"
      waf-playground.target: "dvwa"

  dvwa-baseline:
    image: vulnerables/web-dvwa:latest
    profiles: ["dvwa"]
    container_name: waf-dvwa-baseline
    networks:
      - waf-lab-baseline-dvwa
    restart: unless-stopped
    healthcheck:
      test: ["CMD-SHELL", "php -r \"exit(file_get_contents('http://127.0.0.1/') !== false ? 0 : 1);\""]
      interval: 15s
      timeout: 5s
      start_period: 60s
      retries: 5
    labels:
      waf-playground.lot: "12"
      waf-playground.service: "dvwa-baseline"
      waf-playground.target: "dvwa"

  waf:
    networks:
      - waf-lab-backend-dvwa

  runner:
    networks:
      - waf-lab-baseline-dvwa

networks:
  waf-lab-backend-dvwa:
    driver: bridge
    internal: true
    ipam:
      config:
        - subnet: 172.31.8.0/24

  waf-lab-baseline-dvwa:
    driver: bridge
    internal: true
    ipam:
      config:
        - subnet: 172.31.9.0/24
```

**Points de vigilance :**

- `profiles: ["dvwa"]` : le profil doit correspondre exactement à l'identifiant. Cela évite de démarrer les conteneurs par défaut sans le flag `--targets`.
- `container_name: waf-{id}-protected` : le préfixe `waf-` permet d'identifier facilement les conteneurs du lab dans `docker ps`.
- `networks: internal: true` : les réseaux sont internes (pas d'accès internet depuis les conteneurs). C'est une exigence de sécurité du lab.
- Les blocs `waf:` et `runner:` à la fin ajoutent les 2 nouveaux réseaux aux services existants (extension Docker Compose). Ne pas dupliquer les autres clés de ces services.

---

## Étape 5 : modifier `start-v1.sh`

Ouvrir `start-v1.sh` et localiser le bloc qui gère Juice Shop (vers la ligne 148) :

```bash
# Ajout Juice Shop (target secondaire F38 LOT-12) si demandé
PROFILE_ARGS=()
if [[ "$TARGETS" == "juice-shop" ]]; then
  COMPOSE_FILES+=(-f docker-compose.target-juice-shop.yml)
  PROFILE_ARGS+=(--profile juice-shop)
fi
```

Ajouter un bloc `elif` pour la nouvelle cible :

```bash
# Ajout Juice Shop (target secondaire F38 LOT-12) si demandé
PROFILE_ARGS=()
if [[ "$TARGETS" == "juice-shop" ]]; then
  COMPOSE_FILES+=(-f docker-compose.target-juice-shop.yml)
  PROFILE_ARGS+=(--profile juice-shop)
elif [[ "$TARGETS" == "dvwa" ]]; then
  COMPOSE_FILES+=(-f docker-compose.target-dvwa.yml)
  PROFILE_ARGS+=(--profile dvwa)
fi
```

Mettre également à jour la ligne d'aide (option `--targets` dans `--help`) en ajoutant `dvwa` aux valeurs acceptées, et le commentaire de la variable `TARGETS` en haut du script.

---

## Étape 6 : valider la configuration (sans démarrer Docker)

Cette étape s'exécute en local, sans VM ni Docker. Elle vérifie que `targets.yml` est valide et génère les vhosts nginx.

```bash
cd /chemin/vers/WAF-Playground &&
python3 scripts/generate-waf-configs.py \
  --targets targets.yml \
  --out waf/conf.d/vhosts
```

Résultat attendu :
```
Génération des configs WAF depuis targets.yml…
  écrit (commentaire) : waf/conf.d/vhosts/vhost-default-modsec.conf
  écrit (commentaire) : waf/conf.d/vhosts/vhost-default-coraza.conf
  écrit : waf/conf.d/vhosts/vhost-juice-shop-modsec.conf
  écrit : waf/conf.d/vhosts/vhost-juice-shop-coraza.conf
  écrit : waf/conf.d/vhosts/vhost-dvwa-modsec.conf
  écrit : waf/conf.d/vhosts/vhost-dvwa-coraza.conf
OK — 6 fichier(s) généré(s) dans waf/conf.d/vhosts
```

Vérifier le contenu du vhost généré pour s'assurer que les valeurs sont correctes :
```bash
cat waf/conf.d/vhosts/vhost-dvwa-modsec.conf
```

Résultat attendu (extrait) :
```nginx
server {
    listen 443 ssl;
    server_name dvwa;
    ...
    location / {
        set $waf_backend "http://dvwa-protected:80";
        proxy_pass $waf_backend;
        # (pas de directives TLS car tls_backend: false)
        ...
    }
}
```

Si le script échoue avec une erreur de validation, corriger `targets.yml` selon le message d'erreur et relancer.

---

## Étape 7 : tirer l'image sur la VM

Se connecter à la VM et vérifier que l'image est disponible. Sur un environnement sans internet, charger l'image depuis une archive tar.

**Si la VM a accès à internet :**
```bash
ssh waf-user@192.168.56.101 &&
docker pull vulnerables/web-dvwa:latest &&
docker images | grep dvwa
```

**Si la VM est hors ligne (cas habituel) :**

1. Sur l'hôte, exporter l'image :
```bash
docker pull vulnerables/web-dvwa:latest
docker save vulnerables/web-dvwa:latest | gzip > dvwa.tar.gz
scp dvwa.tar.gz waf-user@192.168.56.101:~
```

2. Sur la VM, charger l'image :
```bash
ssh waf-user@192.168.56.101 &&
docker load < ~/dvwa.tar.gz &&
docker images | grep dvwa
```

---

## Étape 8 : transférer les fichiers modifiés sur la VM

Les vhosts générés à l'étape 6 **n'ont pas besoin d'être transférés** : `start-v1.sh` les régénère automatiquement sur la VM lors du démarrage avec `--targets`. Seuls les fichiers sources doivent être transférés.

```bash
# Depuis l'hôte (adapter KEY et SRC selon votre environnement) :
KEY="/chemin/vers/votre_cle_ssh"
SRC="/chemin/vers/WAF-Playground"
VM="waf-user@192.168.56.101"

scp -i $KEY $SRC/targets.yml $VM:/home/waf-user/
scp -i $KEY $SRC/docker-compose.target-{id}.yml $VM:/home/waf-user/
scp -i $KEY $SRC/start-v1.sh $VM:/home/waf-user/
```

Le projet est à la racine de `/home/waf-user/` sur la VM, pas dans un sous-dossier.

Si le dépôt Git est synchronisé sur la VM (via `git pull`), cette étape se réduit à un `git pull` sur la VM.

---

## Étape 9 : démarrer la stack et vérifier

Sur la VM :

```bash
cd /home/waf-user

# Démarrer avec la nouvelle cible
./start-v1.sh --targets dvwa

# Vérifier l'état des conteneurs (attendre que dvwa-protected et dvwa-baseline passent healthy)
./start-v1.sh --action ps
```

Résultat attendu dans la colonne `STATUS` :
```
waf-dvwa-protected   Up X minutes (healthy)
waf-dvwa-baseline    Up X minutes (healthy)
```

Le démarrage de DVWA peut prendre jusqu'à 60 secondes (start_period du healthcheck). Si les conteneurs restent en `starting` au-delà de 90 secondes, consulter les logs :

```bash
docker logs waf-dvwa-protected
docker logs waf-dvwa-baseline
```

**Vérifier que le WAF route correctement vers DVWA :**
```bash
# Depuis la VM — le WAF écoute sur l'IP host-only (pas sur 127.0.0.1) :
curl -sk -H "Host: dvwa" https://192.168.56.101/ -o /dev/null -w "HTTP:%{http_code}\n"
```

Résultat attendu : les premières lignes HTML de DVWA (`<html>`, `<title>`, etc.).

**Vérifier que la nouvelle cible apparaît dans l'API backend :**
```bash
curl -sk https://192.168.56.101/api/playground/targets | python3 -m json.tool
```

Résultat attendu :
```json
[
    {"id": "default", "name": "Playground Target"},
    {"id": "juice-shop", "name": "OWASP Juice Shop"},
    {"id": "dvwa", "name": "DVWA (Damn Vulnerable Web Application)"}
]
```

**Vérifier l'UI :** ouvrir `https://192.168.56.101` depuis l'hôte, aller dans Playground, et vérifier que "DVWA" apparaît dans le sélecteur de cible. Envoyer un shot vers DVWA et vérifier qu'une réponse apparaît.

---

## Dépannage courant

**Le script `generate-waf-configs.py` échoue avec "id invalide"**

L'identifiant contient un caractère interdit. Seuls `[a-z0-9-]` sont acceptés. Vérifier que `id` et `waf_vhost` dans `targets.yml` ne contiennent pas de majuscules, underscores, points ou espaces.

**Le conteneur reste en `unhealthy` ou `starting`**

Le healthcheck échoue. Vérifier :
1. Que `curl` (ou la commande du healthcheck) est bien disponible dans l'image :
   ```bash
   docker exec waf-dvwa-protected which curl
   ```
2. Que l'application écoute bien sur le port attendu :
   ```bash
   docker exec waf-dvwa-protected ss -tlnp
   ```
3. Allonger `start_period` dans le Compose si l'application met plus de 60 secondes à démarrer.

**Le WAF retourne 502 sur `Host: {id}`**

La cible `{id}-protected` n'est pas joignable depuis le conteneur `waf`. Vérifier :
1. Que le service waf est bien rattaché au réseau `waf-lab-backend-{id}` dans le Compose.
2. Que le conteneur `{id}-protected` est `healthy`.
3. Que le nom du service dans `waf_backend_url` correspond exactement au nom du service Docker Compose (clé sous `services:`).

**La cible n'apparaît pas dans l'API `/api/playground/targets`**

Vérifier que `enabled: true` est bien positionné dans le bloc de la cible dans `targets.yml`. Redémarrer le backend si `targets.yml` a été modifié après le démarrage du conteneur :
```bash
docker restart waf-backend
```

**Le runner retourne "baseline_url non autorisée"**

La `baseline_url` dans `targets.yml` ne correspond pas à ce que le runner a chargé au démarrage. Le runner lit `targets.yml` une seule fois au lancement. Redémarrer le runner :
```bash
docker restart waf-runner
```

---

## Récapitulatif des fichiers à créer ou modifier

| Fichier | Action |
|---------|--------|
| `targets.yml` | Ajouter 1 bloc pour la nouvelle cible |
| `docker-compose.target-{id}.yml` | Créer (copier-coller depuis le modèle) |
| `start-v1.sh` | Ajouter 1 bloc `elif` pour le nouveau `--targets {id}` |
| `waf/conf.d/vhosts/vhost-{id}-modsec.conf` | Généré automatiquement par `generate-waf-configs.py` |
| `waf/conf.d/vhosts/vhost-{id}-coraza.conf` | Généré automatiquement par `generate-waf-configs.py` |
