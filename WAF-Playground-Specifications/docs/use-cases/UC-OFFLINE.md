# UC-OFFLINE — Gestion du bundle offline

**Domaine :** Gestion du bundle offline
**Lots de référence :** LOT-00
**Acteurs :** Admin, Développeur
**Version du document :** 1.0

---

## UC-OFFLINE-001 — Assembler le bundle offline sur l'hôte connecté

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Préparer depuis un environnement connecté distinct l'ensemble des ressources nécessaires à l'installation hors ligne de la VM |
| Exigences | D-18, D-19, SEC-004, SEC-005 |
| Lots | LOT-00 |
| Interfaces | Bash |
| Version cible | V1 |
| Criticité | Critique |
| Maturité | IMPLÉMENTÉ |
| Testable dès | LOT-00 |
| Bloquant pour | UC-OFFLINE-002, UC-INST-004 |

**Préconditions :**
- Environnement connecté distinct de la VM labo (jamais la VM labo elle-même).
- Dépôt Ubuntu et dépôt Docker accessibles depuis cet environnement.
- Système Debian identique à la VM (même version, même architecture) disponible pour résoudre les dépendances transitives.

**Parcours nominal :**
1. Télécharger l'ISO Ubuntu Server LTS et vérifier la signature GPG officielle.
2. Résoudre et télécharger les paquets Docker Engine avec leurs dépendances transitives : `apt-get install --print-uris docker-ce docker-ce-cli containerd.io docker-compose-plugin` sur le système identique.
3. Télécharger les images Docker sous forme de fichiers `.tar` : `docker save <image> -o <image>.tar`.
4. Générer le manifeste avant création de l'ISO : `find offline-bundle -type f -exec sha256sum {} \;`.
5. Créer l'image ISO de données : `genisoimage -o waf-resources.iso -r -J -V "WAF-RESOURCES" offline-bundle/`.
6. Calculer et conserver le SHA256 de l'ISO elle-même.

**Cas d'erreur :**
- Dépendances transitives incomplètes : vérifier avec `dpkg-deb --info offline-bundle/packages/*.deb | grep "Package:"` que toutes les dépendances sont présentes.
- Signature GPG Ubuntu non vérifiable : documenter le risque résiduel, ne pas utiliser la ressource sans vérification d'authenticité.

**Contraintes de sécurité :**
- La VM labo ne se reconnecte jamais (D-18) : toute préparation se fait sur un système distinct.
- Vérification GPG de l'ISO Ubuntu obligatoire.
- Manifeste SHA256 généré avant la création de l'ISO, pas après.

**Postconditions :**
- Répertoire `offline-bundle/` contenant l'ISO, les paquets `.deb`, les images `.tar`.
- Fichier `offline/manifest.sha256` présent.
- SHA256 de `waf-resources.iso` conservé séparément.
- Preuve T-00-J datée produite.

**Critères d'acceptation :**
1. L'ISO Ubuntu Server LTS est présente avec son SHA256 officiel vérifié.
2. Les paquets Docker Engine et leurs dépendances transitives sont présents.
3. Les images Docker requises sont présentes sous forme de fichiers `.tar`.
4. `offline/manifest.sha256` contient une entrée SHA256 pour chaque fichier du bundle.
5. Le SHA256 de `waf-resources.iso` est calculé et conservé.
6. La signature GPG Ubuntu est vérifiée (PASS) ou le risque résiduel est documenté si la vérification est impossible (NON_EXÉCUTÉ avec motif).

**Tests associés :** T-00-J
**Qualification :** PASS (preuve T-00-J produite). Vérification GPG Ubuntu : PASS ou NON_EXÉCUTÉ (motif documenté dans la preuve).

---

## UC-OFFLINE-002 — Vérifier l'intégrité du bundle

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Contrôler l'intégrité de toutes les ressources du bundle avant toute installation |
| Exigences | D-18, SEC-004 |
| Lots | LOT-00 |
| Interfaces | Bash |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | IMPLÉMENTÉ |
| Testable dès | LOT-00 |
| Bloquant pour | UC-INST-004 |

**Critères d'acceptation :**
1. `sha256sum -c offline/manifest.sha256` depuis la VM retourne "OK" pour chaque ligne.
2. Toute ligne retournant "FAILED" bloque l'installation : ne jamais utiliser un fichier dont le SHA256 ne correspond pas.
3. Le manifeste lui-même est présent et non vide avant la vérification.
4. La vérification est exécutée après montage du DVD, avant tout `dpkg -i` ou `docker load`.

**Tests associés :** T-00-J
**Qualification :** PASS (sortie `sha256sum -c` produite dans la preuve T-00-J).

---

## UC-OFFLINE-003 — Transférer le bundle vers la VM

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Monter le bundle offline comme lecteur DVD virtuel sur la VM sans passthrough USB |
| Exigences | D-18, D-19, SEC-004 |
| Lots | LOT-00 |
| Interfaces | Bash |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | IMPLÉMENTÉ |
| Testable dès | LOT-00 |
| Bloquant pour | UC-INST-004 |

**Préconditions :**
- ISO `waf-resources.iso` disponible sur l'hôte.
- VM à l'arrêt.

**Parcours nominal :**
1. Monter l'ISO en lecture seule comme lecteur DVD : `vboxmanage storageattach waf-playground --storagectl "IDE Controller" --port 0 --device 0 --type dvddrive --medium /chemin/vers/waf-resources.iso`.
2. Vérifier le montage : `vboxmanage showvminfo waf-playground | grep "IDE"` → affiche le chemin de l'ISO.
3. Démarrer la VM.
4. Depuis la VM : `mount /dev/sr0 /mnt/cdrom -o ro`.
5. Vérifier l'intégrité (UC-OFFLINE-002).
6. Après transfert, éjecter le DVD (voir UC-OFFLINE-004).

**Cas d'erreur :**
- Passthrough USB : interdit, le passthrough USB VirtualBox sort du périmètre d'isolation strict (accès aux périphériques hôte depuis la VM). Utiliser exclusivement l'image ISO.
- Chemin de l'ISO incorrect : `vboxmanage storageattach` retourne une erreur. Vérifier le chemin absolu.

**Contraintes de sécurité :**
- Mécanisme exclusif : image ISO montée en lecture seule. Le passthrough USB est interdit.
- La VM ne se reconnecte jamais à un réseau externe pendant le transfert.

**Critères d'acceptation :**
1. Le DVD est monté en lecture seule.
2. `vboxmanage showvminfo waf-playground | grep "IDE"` affiche le chemin de l'ISO.
3. `mount | grep /mnt/cdrom` montre le montage en mode `ro` depuis la VM.
4. Aucun passthrough USB n'est utilisé.

**Tests associés :** T-00-J
**Qualification :** PASS (preuve T-00-J produite).

---

## UC-OFFLINE-004 — Installer depuis le bundle en environnement isolé

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Installer l'OS, Docker et les images dans la VM sans aucune connexion réseau externe, puis éjecter le DVD |
| Exigences | D-18, D-19, SEC-004 |
| Lots | LOT-00 |
| Interfaces | Bash |
| Version cible | V1 |
| Criticité | Critique |
| Maturité | IMPLÉMENTÉ |
| Testable dès | LOT-00 |
| Bloquant pour | UC-INST-005 |

**Préconditions :**
- UC-OFFLINE-003 satisfait : DVD monté, intégrité vérifiée (UC-OFFLINE-002).
- VM sans route réseau externe (phase HARDEN du cycle D-19).

**Parcours nominal :**
1. Vérifier l'absence de connexion externe : `ip route show` → aucune ligne "default via".
2. Installer Docker depuis le montage : `dpkg -i /mnt/cdrom/packages/*.deb`.
3. Charger les images : `docker load -i /mnt/cdrom/docker/<image>.tar`.
4. Vérifier que Docker fonctionne.
5. Depuis la VM : `umount /mnt/cdrom`.
6. Depuis l'hôte (VM à l'arrêt) : éjecter le DVD avec `vboxmanage storageattach ... --medium emptydrive`.
7. Vérifier l'éjection : `vboxmanage showvminfo waf-playground | grep "IDE"` → "empty".

**Cas d'erreur :**
- `dpkg -i` échoue sur des dépendances manquantes : arrêter, reconstruire le bundle avec les dépendances transitives complètes.
- DVD non éjecté avant qualification isolation : bloquer UC-INST-005, éjecter d'abord.

**Contraintes de sécurité :**
- Aucun téléchargement réseau depuis la VM pendant toute la phase HARDEN.
- DVD obligatoirement éjecté avant tout contrôle d'isolation.
- `docker compose pull` interdit dans la VM offline : utiliser `--pull never --no-build` (D-38).

**Postconditions :**
- Docker et les images nécessaires sont installés.
- DVD éjecté (`vboxmanage showvminfo` → "empty").
- Preuve T-00-J datée mise à jour.

**Critères d'acceptation :**
1. `dpkg -i` réussit sans erreur de dépendances manquantes.
2. `docker load` réussit pour chaque image `.tar`.
3. `docker info` s'exécute sans erreur.
4. `vboxmanage showvminfo waf-playground | grep "IDE"` → "empty" ou "no medium".
5. Aucune connexion réseau externe n'a eu lieu pendant l'installation (`ip route show` → aucune route par défaut).

**Tests associés :** T-00-E, T-00-J
**Qualification :** PASS (preuves T-00-E, T-00-J produites, éjection DVD vérifiée).
