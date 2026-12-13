# Préparation des ressources hors ligne (T-00-J) — Phase BUILD

Ce dossier couvre la **phase BUILD** du cycle de vie de la VM (D-19) : toutes les ressources nécessaires à l'installation sont préparées sur l'hôte connecté, avant tout déploiement dans la VM labo.

La VM labo ne se connecte jamais à Internet (D-18, SEC-004). Toutes les ressources sont préparées depuis un **environnement connecté distinct**, transférées via une image ISO montée en lecture seule dans VirtualBox, puis vérifiées par SHA256 à l'arrivée.

> **Cycle de vie (D-19) :** BUILD (ce dossier) → HARDEN (installation offline + durcissement réseau) → DEPLOY (setup.sh ou guide manuel) → RUNTIME (exploitation isolée).

## Ressources à préparer

| Ressource | Format | Source |
|---|---|---|
| ISO Ubuntu Server LTS | `.iso` | ubuntu.com/download/server |
| Paquets Docker Engine + dépendances | `.deb` | packages.docker.com |
| Docker Compose | Binaire statique | github.com/docker/compose/releases |
| Image Alpine (tests d'isolation) | `.tar` via `docker save` | docker pull alpine |
| Images applicatives (lots suivants) | `.tar` via `docker save` | définies par lot |

## Procédure — Environnement connecté

### 1. Télécharger et vérifier l'ISO Ubuntu Server LTS

```bash
# Télécharger l'ISO et les fichiers de vérification depuis ubuntu.com
wget https://releases.ubuntu.com/<version>/ubuntu-<version>-live-server-amd64.iso
wget https://releases.ubuntu.com/<version>/SHA256SUMS
wget https://releases.ubuntu.com/<version>/SHA256SUMS.gpg

# Vérifier la signature GPG (clé officielle Ubuntu)
gpg --keyid-format long --keyserver hkps://keyserver.ubuntu.com \
    --recv-keys 0x<empreinte_ubuntu>
gpg --verify SHA256SUMS.gpg SHA256SUMS
# → "Good signature from Ubuntu..." attendu

# Vérifier l'intégrité de l'ISO
sha256sum -c SHA256SUMS --ignore-missing
# → "ubuntu-<version>-live-server-amd64.iso: OK" attendu
```

### 2. Télécharger les paquets Docker et leurs dépendances transitives

Utiliser `apt-get --print-uris` sur un système identique à la VM cible (même version Ubuntu Server LTS, même architecture amd64) :

```bash
# Sur un système Ubuntu identique à la VM cible (environnement connecté) :
apt-get install --print-uris \
    docker-ce docker-ce-cli containerd.io docker-compose-plugin \
    | grep "^'" | sed "s/'//g;s/ .*$//" > urls.txt

# Télécharger tous les paquets listés :
mkdir -p offline-bundle/packages
wget -P offline-bundle/packages/ $(cat urls.txt)

# Vérifier que toutes les dépendances sont présentes :
dpkg-deb --info offline-bundle/packages/*.deb | grep "^Package:" | sort
```

### 3. Télécharger Docker Compose

```bash
# Vérifier la dernière version sur github.com/docker/compose/releases
COMPOSE_VERSION="v2.x.y"
wget -O offline-bundle/docker-compose-linux-x86_64 \
    https://github.com/docker/compose/releases/download/${COMPOSE_VERSION}/docker-compose-linux-x86_64
wget -O offline-bundle/docker-compose-linux-x86_64.sha256 \
    https://github.com/docker/compose/releases/download/${COMPOSE_VERSION}/docker-compose-linux-x86_64.sha256
sha256sum -c offline-bundle/docker-compose-linux-x86_64.sha256
# → "docker-compose-linux-x86_64: OK" attendu
```

### 4. Préparer les images Docker

```bash
# Alpine avec outils de test d'isolation (ping + curl) :
docker pull alpine
docker run --rm alpine sh -c "apk add iputils curl && exit" 2>/dev/null || \
    docker build -t alpine-test - <<'EOF'
FROM alpine
RUN apk add --no-cache iputils curl
EOF

docker save alpine-test -o offline-bundle/alpine-test.tar
sha256sum offline-bundle/alpine-test.tar
```

### 5. Générer le manifeste

```bash
find offline-bundle -type f -exec sha256sum {} \; | sort > offline-bundle/manifest.sha256
cp offline-bundle/manifest.sha256 offline/manifest.sha256
```

### 6. Créer l'image ISO de données

```bash
genisoimage -o waf-resources.iso -r -J -V "WAF-RESOURCES" offline-bundle/
sha256sum waf-resources.iso > waf-resources.iso.sha256
# Conserver waf-resources.iso.sha256 séparément (ne pas l'inclure dans l'ISO)
```

## Procédure — Côté hôte VirtualBox (transfert vers la VM)

### Montage de l'ISO (VM à l'arrêt)

```bash
# Vérifier que la VM est à l'arrêt :
vboxmanage showvminfo waf-playground | grep "^State:"
# → "powered off" attendu

# Monter l'ISO en lecture seule :
vboxmanage storageattach waf-playground \
    --storagectl "IDE Controller" --port 0 --device 0 \
    --type dvddrive --medium /chemin/vers/waf-resources.iso

# Vérifier le montage :
vboxmanage showvminfo waf-playground | grep "IDE"
# → doit afficher le chemin de l'ISO
```

### Dans la VM (après démarrage)

```bash
# Monter le DVD en lecture seule :
sudo mount /dev/sr0 /mnt/cdrom -o ro

# Vérifier l'intégrité de toutes les ressources :
sha256sum -c /mnt/cdrom/manifest.sha256
# → toutes les lignes doivent retourner "OK"

# Installer Docker depuis le bundle hors ligne :
sudo dpkg -i /mnt/cdrom/packages/*.deb

# Installer Docker Compose :
sudo install -m 0755 /mnt/cdrom/docker-compose-linux-x86_64 /usr/local/bin/docker-compose

# Charger l'image Alpine de test :
docker load -i /mnt/cdrom/alpine-test.tar
```

### Éjection obligatoire (avant contrôles d'isolation)

```bash
# Depuis la VM :
sudo umount /mnt/cdrom

# Depuis l'hôte (VM à l'arrêt ou avec Guest Additions) :
vboxmanage storageattach waf-playground \
    --storagectl "IDE Controller" --port 0 --device 0 \
    --type dvddrive --medium emptydrive

# Vérifier l'éjection :
vboxmanage showvminfo waf-playground | grep "IDE"
# → doit afficher "empty" ou "no medium"
```

## Manifeste (offline/manifest.sha256)

Le fichier `offline/manifest.sha256` est le manifeste de référence généré lors de la préparation. Il est versionné dans le dépôt et doit correspondre exactement aux fichiers présents dans l'image ISO.

Format :
```
<sha256>  offline-bundle/ubuntu-<version>-live-server-amd64.iso
<sha256>  offline-bundle/packages/docker-ce_<version>_amd64.deb
<sha256>  offline-bundle/alpine-test.tar
...
```

**Les fichiers binaires (`.iso`, `.tar`, `.deb`) ne sont pas versionnés dans git.** Seul le manifeste l'est. Les ressources sont recréées à chaque installation à partir de ce manifeste.
