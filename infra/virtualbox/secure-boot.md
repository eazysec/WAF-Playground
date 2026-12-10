# Secure Boot et signature MOK — VirtualBox sur Debian

## Principe

Quand Secure Boot est actif sur le poste hôte, le noyau Linux refuse de charger des modules non signés. Les modules VirtualBox (`vboxdrv`, `vboxnetflt`, `vboxnetadp`, `vboxsf`) doivent être signés avec une clé inscrite dans la base MOK (Machine Owner Key) du firmware UEFI.

**La seule procédure recommandée est la signature MOK. Désactiver Secure Boot n'est jamais une option.**

Si la signature MOK échoue sur ton environnement : documenter le blocage dans `docs/preuves/T-00-A-<date>.txt`. La plateforme n'est pas supportée en V1.

## Vérifier l'état

```bash
mokutil --sb-state
# → "SecureBoot enabled" : signature requise
# → "SecureBoot disabled" : procédure non requise
```

## Procédure de signature MOK

### Étape 1 — Générer une paire de clés MOK

```bash
# Choisir un répertoire sécurisé, hors du dépôt git
mkdir -p ~/.mok && chmod 700 ~/.mok
openssl req -new -x509 -newkey rsa:2048 -keyout ~/.mok/mok.key -out ~/.mok/mok.crt \
    -nodes -days 36500 \
    -subj "/CN=WAF-Playground VirtualBox MOK"
# Note : la clé privée (~/.mok/mok.key) ne doit jamais quitter cette machine
# et ne doit jamais être versionnée dans git
```

### Étape 2 — Inscrire la clé dans la base MOK

```bash
sudo mokutil --import ~/.mok/mok.crt
# → demande un mot de passe d'inscription (à taper lors du redémarrage)
```

### Étape 3 — Redémarrer et valider dans MokManager

Au prochain démarrage, MokManager (interface bleue UEFI) apparaît :
1. Choisir « Enroll MOK »
2. Choisir « Continue »
3. Choisir « Yes »
4. Saisir le mot de passe choisi à l'étape 2
5. Choisir « Reboot »

### Étape 4 — Configurer DKMS pour signer automatiquement les modules

```bash
# Créer le fichier de configuration DKMS pour VirtualBox
VBOX_VERSION=$(vboxmanage --version | sed 's/r.*//')
sudo mkdir -p /etc/dkms

# Configurer la clé de signature dans /etc/dkms/vboxsf.conf (et vboxdrv, vboxnetflt, etc.)
# En pratique, créer /etc/dkms/sign_helper.sh :
cat << 'EOF' | sudo tee /usr/lib/dkms/sign_helper.sh
#!/bin/bash
/lib/modules/"$1"/build/scripts/sign-file sha256 \
    /root/.mok/mok.key \
    /root/.mok/mok.crt \
    "$2"
EOF
sudo chmod +x /usr/lib/dkms/sign_helper.sh
```

### Étape 5 — Réinstaller les modules VirtualBox via DKMS

```bash
VBOX_VERSION=$(vboxmanage --version | sed 's/r.*//')

# Vérifier que DKMS connaît VirtualBox
dkms status | grep -i vbox

# Si DKMS ne connaît pas VirtualBox, le reconstruire :
sudo dkms install "vboxhost/${VBOX_VERSION}" --force
```

### Vérification GREEN

```bash
# Les modules doivent être chargés sans erreur :
sudo modprobe vboxdrv
lsmod | grep vbox
# → vboxdrv, vboxnetflt, vboxnetadp apparaissent

# DKMS doit indiquer "installed" :
dkms status | grep vbox
# → vboxhost/<version>, <kernel>: installed
```

## En cas d'échec

Si les étapes ci-dessus échouent (MokManager n'apparaît pas, modules refusés malgré la signature, incompatibilité Secure Boot firmware) :

1. Documenter le blocage dans `docs/preuves/T-00-A-<date>.txt` avec :
   - Version VirtualBox
   - Version du noyau (`uname -r`)
   - Sortie de `mokutil --sb-state`
   - Sortie de `dkms status`
   - Message d'erreur exact
2. Marquer la plateforme comme **non supportée en V1** pour cet environnement
3. Ne pas désactiver Secure Boot

## Références

- Procédure officielle Debian : `/usr/share/doc/virtualbox/changelog.Debian.gz`
- Ubuntu : [wiki.ubuntu.com/UEFI/SecureBoot/DKMS](https://wiki.ubuntu.com/UEFI/SecureBoot/DKMS)
