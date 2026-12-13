# Guide d'installation manuelle — WAF Playground

**Version VirtualBox de référence :** 7.2.x
**OS hôte testé :** Debian Linux (PASS sur Debian 12 avec VirtualBox 7.2.22)
**OS hôte Windows :** NON_EXÉCUTÉ (scripts créés mais non testés sur machine physique)
**VM :** Ubuntu Server LTS (sans interface graphique)
**Date de rédaction :** 10/12/2026

> Ce guide permet à un utilisateur externe d'installer et d'utiliser le WAF Playground en autonomie complète. Chaque action est accompagnée d'une vérification : «vous devez voir…». Si la vérification échoue, arrêtez-vous et consultez la section Diagnostic.

---

## Table des matières

0. [Cycle de vie de la VM](#0-cycle-de-vie-de-la-vm)
1. [Prérequis matériels](#1-prérequis-matériels)
2. [Prérequis logiciels](#2-prérequis-logiciels)
3. [Création de la VM pas-à-pas](#3-création-de-la-vm-pas-à-pas)
4. [Configuration réseau host-only](#4-configuration-réseau-host-only)
5. [Filtrage réseau hôte](#5-filtrage-réseau-hôte)
6. [Préparation et transfert des ressources hors ligne](#6-préparation-et-transfert-des-ressources-hors-ligne)
7. [Contrôles d'isolation](#7-contrôles-disolation)
8. [Déploiement des services](#8-déploiement-des-services)
9. [Arrêt propre](#9-arrêt-propre)
10. [Désinstallation](#10-désinstallation)
11. [Diagnostic des problèmes courants](#11-diagnostic-des-problèmes-courants)

---

## 0. Cycle de vie de la VM

La VM WAF Playground suit 4 phases distinctes. Ce guide couvre les phases BUILD, HARDEN et DEPLOY. La phase RUNTIME est décrite dans le README principal du projet.

| Phase | Où | Ce que vous faites |
|---|---|---|
| **BUILD** | Hôte connecté à Internet | Télécharger l'ISO Ubuntu, les paquets Docker, les images, constituer le bundle offline avec vérification SHA256. Sections 6 de ce guide. |
| **HARDEN** | VM vierge, sans réseau externe | Installer l'OS et Docker depuis le bundle, appliquer le durcissement réseau (iptables DROP). Sections 3-5 puis 6-7. |
| **DEPLOY** | Hôte, scripts ou étapes manuelles | Configurer VirtualBox, monter le bundle, lancer les contrôles d'isolation jusqu'à code 0. Sections 1-7. |
| **RUNTIME** | VM isolée, host-only uniquement | Lancer le WAF Playground, watchdog actif. `infra/scripts/debian/start.sh`. |

**Règle critique :** `check_isolation_vm.sh` doit retourner code 0 avant tout usage en RUNTIME. Un code 1 ou 2 bloque le démarrage (fail-closed).

---

## 1. Prérequis matériels

Choisissez le profil adapté à votre matériel. Le profil Recommandé est la référence pour V1.

| Profil | vCPU | RAM | Disque | Prérequis hôte (estimation) |
|---|---|---|---|---|
| Minimal | 2 | 4 Go | 40 Go | 4 vCPU / 8 Go RAM / 50 Go libres |
| **Recommandé (V1)** | **4** | **8 Go** | **60 Go** | **6 vCPU / 12 Go RAM / 70 Go libres** |
| Confort | 8 | 16 Go | 100 Go | 10 vCPU / 20 Go RAM / 120 Go libres |

> Les prérequis hôte incluent une réserve pour le système hôte (2 vCPU + 4 Go RAM). Le profil Minimal peut nécessiter de réduire le nombre de composants actifs simultanément. L'isolation n'est jamais allégée quel que soit le profil.

---

## 2. Prérequis logiciels

### Sur Debian Linux

Vérifier et installer dans cet ordre :

**a. Headers noyau**

```bash
dpkg -l linux-headers-$(uname -r)
```

Vous devez voir : une ligne commençant par `ii  linux-headers-...`

Si absent :
```bash
sudo apt install linux-headers-$(uname -r)
```

**b. DKMS**

```bash
dpkg -l dkms
```

Vous devez voir : une ligne `ii  dkms  ...`

Si absent :
```bash
sudo apt install dkms
```

**c. VirtualBox 7.x**

Depuis le dépôt contrib Debian (recommandé sur Debian 12) :
```bash
sudo apt install virtualbox
```

Ou depuis le dépôt Oracle (version plus récente) : voir oracle.com/virtualization/technologies/vm/downloads/virtualbox-downloads.html

Vérification :
```bash
vboxmanage --version
```

Vous devez voir : un numéro de version commençant par `7.`

**d. Groupe vboxusers**

```bash
groups $USER | grep vboxusers
```

Vous devez voir : `vboxusers` dans la liste.

Si absent :
```bash
sudo usermod -aG vboxusers $USER
# Se reconnecter (logout / login) pour que le groupe soit effectif
```

**e. Secure Boot**

```bash
mokutil --sb-state
```

- Si `SecureBoot enabled` : les modules VirtualBox doivent être signés via MOK. Suivre la procédure dans `infra/virtualbox/secure-boot.md` avant de continuer.
- Si `SecureBoot disabled` : continuer directement.

**f. Vérification des modules chargés**

```bash
lsmod | grep vbox
```

Vous devez voir : `vboxdrv`, `vboxnetflt`, `vboxnetadp` dans la liste.

Si absent après l'installation de VirtualBox :
```bash
sudo modprobe vboxdrv
sudo modprobe vboxnetflt
sudo modprobe vboxnetadp
```

### Sur Windows

| Vérification | Commande PowerShell | Résultat attendu |
|---|---|---|
| VirtualBox 7.x | `vboxmanage --version` | Numéro commençant par `7.` |
| PowerShell 7+ | `$PSVersionTable.PSVersion` | Major ≥ 7 |
| `vboxmanage` dans PATH | `Get-Command vboxmanage` | Chemin valide |
| Windows Firewall | `Get-NetFirewallProfile \| Select Name, Enabled` | Tous les profils = True |
| Hyper-V | `Get-WindowsOptionalFeature -Online -FeatureName Microsoft-Hyper-V` | State documenté |

> **Ne jamais désactiver Hyper-V, VBS, Core Isolation ni le Windows Firewall.** VirtualBox 7.0+ fonctionne avec Hyper-V actif via le backend Hyper-V (performances légèrement réduites).

---

## 3. Création de la VM pas-à-pas

### Option A — Création automatisée (recommandée)

```bash
# Debian Linux
bash infra/scripts/debian/setup.sh --profile recommande

# Windows (PowerShell 7+)
pwsh -File infra\scripts\windows\setup.ps1 -Profile recommande
```

Le script affiche l'état avant chaque action et demande confirmation pour les modifications réseau.

### Option B — Création manuelle via VBoxManage

**Étape 1 — Créer l'interface host-only (si absente)**

```bash
# Vérifier si vboxnet0 existe :
ip link show vboxnet0
# Si la commande retourne "Device vboxnet0 does not exist" :
vboxmanage hostonlyif create
vboxmanage hostonlyif ipconfig vboxnet0 --ip 192.168.56.1 --netmask 255.255.255.0
```

Vous devez voir :
```bash
ip link show vboxnet0
# → vboxnet0: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 ...
ip addr show vboxnet0 | grep "inet "
# → inet 192.168.56.1/24 ...
```

**Étape 2 — Créer et enregistrer la VM**

```bash
vboxmanage createvm --name "waf-playground" --ostype "Ubuntu_64" --register
```

Vous devez voir : `Virtual machine 'waf-playground' is created and registered.`

**Étape 3 — Configurer les ressources (profil Recommandé)**

```bash
vboxmanage modifyvm "waf-playground" \
    --cpus 4 \
    --memory 8192 \
    --vram 16 \
    --acpi on \
    --ioapic on \
    --hwvirtex on \
    --audio-driver none \
    --clipboard-mode disabled \
    --draganddrop disabled \
    --usb off \
    --rtcuseutc on
```

**Étape 4 — Configurer le réseau (1 seul adaptateur HostOnly)**

```bash
vboxmanage modifyvm "waf-playground" \
    --nic1 hostonly \
    --hostonlyadapter1 vboxnet0 \
    --nic2 none \
    --nic3 none \
    --nic4 none
```

Vérification immédiate :
```bash
vboxmanage showvminfo "waf-playground" | grep "NIC [1-4]:"
```

Vous devez voir :
```
NIC 1:   MAC: ..., Attachment: Host-only Interface 'vboxnet0', ...
NIC 2:   disabled
NIC 3:   disabled
NIC 4:   disabled
```

**Étape 5 — Créer le disque**

```bash
# Trouver le répertoire par défaut des VM :
VM_DIR=$(vboxmanage list systemproperties | grep "Default machine folder" | sed 's/.*: *//')
DISK="${VM_DIR}/waf-playground/waf-playground.vdi"

vboxmanage createmedium disk \
    --filename "$DISK" \
    --size 61440 \
    --format VDI \
    --variant Standard

vboxmanage storagectl "waf-playground" --name "SATA" --add sata --bootable on
vboxmanage storageattach "waf-playground" \
    --storagectl "SATA" --port 0 --device 0 \
    --type hdd --medium "$DISK"

vboxmanage storagectl "waf-playground" --name "IDE Controller" --add ide
vboxmanage modifyvm "waf-playground" --boot1 dvd --boot2 disk --boot3 none
```

---

## 4. Configuration réseau host-only

L'interface host-only (`vboxnet0`) permet au navigateur de l'hôte d'accéder aux services de la VM (UI, dashboard) sans exposer la VM au LAN ni à Internet.

### Vérification sur Debian

```bash
# Interface présente et configurée :
ip addr show vboxnet0
# Vous devez voir : inet 192.168.56.1/24

# Depuis la VM (après installation de l'OS) :
ip addr show
# Vous devez voir : une interface avec une IP dans 192.168.56.0/24

# Test de connectivité hôte ↔ VM :
ping -c 3 192.168.56.x   # depuis la VM — remplacer x par l'IP de la VM
ping -c 3 192.168.56.1   # depuis la VM → hôte
```

Vous devez voir : des réponses ICMP dans les 2 sens (hôte ↔ VM).

### Vérification sur Windows

```powershell
Get-NetIPAddress | Where-Object { $_.InterfaceAlias -match "VirtualBox" }
# Vous devez voir : une IP dans 192.168.56.x
```

---

## 5. Filtrage réseau hôte

L'hôte ne doit pas relayer les paquets entre `vboxnet0` et les autres interfaces (LAN, Internet).

### Debian — nftables

**Vérification de l'état initial (à documenter avant toute modification) :**

```bash
sysctl net.ipv4.ip_forward
sysctl net.ipv6.conf.all.forwarding
nft list ruleset 2>/dev/null || iptables -L FORWARD -v -n
```

**Ajout des règles (si aucune règle ne bloque le forwarding vers vboxnet0) :**

```bash
# Créer le fichier de règles :
sudo tee /etc/nftables-waf-playground.conf << 'EOF'
table inet waf_host_isolation {
  chain forward_vboxnet {
    type filter hook forward priority filter + 10;
    iifname "vboxnet0" oifname != "vboxnet0" drop comment "WAF-Playground: no relay from host-only outward"
    iifname != "vboxnet0" oifname "vboxnet0" drop comment "WAF-Playground: no relay into host-only from outside"
  }
}
EOF

# Appliquer :
sudo nft -f /etc/nftables-waf-playground.conf

# Rendre persistant après redémarrage :
echo 'include "/etc/nftables-waf-playground.conf"' | sudo tee -a /etc/nftables.conf
```

**Vérification :**

```bash
nft list table inet waf_host_isolation
```

Vous devez voir : les 2 règles `drop` dans la chaîne `forward_vboxnet`.

> Les règles sont ajoutées dans une table dédiée. Elles ne modifient pas la politique globale de FORWARD ni les règles existantes (VPN, Docker hôte, autres services restent fonctionnels). La table peut être supprimée proprement avec `nft delete table inet waf_host_isolation`.

### Windows

```powershell
# Vérifier que le forwarding est désactivé sur l'interface VirtualBox :
Get-NetIPInterface | Where-Object { $_.InterfaceAlias -match "VirtualBox" } |
    Select-Object InterfaceAlias, Forwarding
```

Vous devez voir : `Forwarding = Disabled` sur toutes les interfaces VirtualBox.

Si `Forwarding = Enabled` : ne pas modifier silencieusement. Contacter l'administrateur ou désactiver manuellement dans les paramètres réseau avancés.

---

## 6. Préparation et transfert des ressources hors ligne

La VM ne se connecte jamais à Internet. Les ressources sont préparées depuis un environnement connecté distinct.

Voir la procédure complète dans `offline/README.md`.

**Résumé :**

1. Sur l'environnement connecté : préparer les ressources (ISO Ubuntu, paquets Docker, images Docker) et générer `offline/manifest.sha256`
2. Créer une image ISO de données : `genisoimage -o waf-resources.iso -r -J -V "WAF-RESOURCES" offline-bundle/`
3. Sur l'hôte VirtualBox : monter l'ISO en lecteur DVD (VM à l'arrêt)
4. Dans la VM : vérifier l'intégrité (`sha256sum -c /mnt/cdrom/manifest.sha256` → toutes "OK") puis installer
5. Éjecter le DVD après le transfert

**Vérification de l'éjection :**

```bash
vboxmanage showvminfo waf-playground | grep "IDE"
# Vous devez voir : "empty" ou "no medium"
```

---

## 7. Contrôles d'isolation

Les 2 scripts de contrôle doivent retourner 0 avant tout démarrage de composant vulnérable.

### Script hôte

```bash
# Debian :
bash infra/checks/check_isolation_host.sh --vm waf-playground
echo "Code de retour : $?"
# Vous devez voir : [OK] Tous les contrôles d'isolation hôte sont PASS. / Code : 0

# Windows :
pwsh -File infra\checks\Check-IsolationHost.ps1 -VmName waf-playground
echo "Code de retour : $LASTEXITCODE"
```

**Test du mécanisme fail-closed sur fixture :**

```bash
# RED — doit retourner non-0 (NAT détecté) :
bash infra/checks/check_isolation_host.sh --fixture infra/checks/fixtures/vminfo_with_nat.txt
echo "Code : $?"
# Vous devez voir : [FAIL] H-2-NAT ... / Code : 1

# GREEN — doit retourner 0 :
bash infra/checks/check_isolation_host.sh --fixture infra/checks/fixtures/vminfo_host_only.txt
echo "Code : $?"
# Vous devez voir : [OK] Tous les contrôles d'isolation hôte sont PASS. / Code : 0
```

### Script VM

À exécuter depuis l'intérieur de la VM :

```bash
# Copier le script dans la VM (via l'ISO de données lors du transfert)
# ou via SSH sur l'IP host-only depuis l'hôte
bash check_isolation_vm.sh --lan-ip 192.168.1.1
# Remplacer 192.168.1.1 par l'IP réelle de ton LAN hôte
echo "Code de retour : $?"
# Vous devez voir : [OK] Tous les contrôles d'isolation VM sont PASS. / Code : 0
```

Interprétation des codes :
- `0` : PASS — isolation confirmée
- `1` : FAIL — isolation rompue, ne pas démarrer de composant vulnérable
- `2` : INDÉTERMINÉ — outil absent ou résultat ambigu, traité comme FAIL

### Watchdog

```bash
# Démarrer le watchdog (hôte Debian) :
bash infra/checks/check_watchdog.sh --vm waf-playground &
# Le watchdog vérifie l'isolation toutes les 30 secondes.
# En cas d'échec, il arrête automatiquement les conteneurs waf-vulnerable=true.
```

---

## 8. Déploiement des services

> LOT-00 ne déploie pas de service applicatif. Cette section sera complétée à partir de LOT-01.

Le script `start.sh` / `start.ps1` :
1. Exécute `check_isolation_host` → si code ≠ 0 : arrêt immédiat (fail-closed)
2. Démarre la VM en mode headless
3. Lance le watchdog en arrière-plan

```bash
bash infra/scripts/debian/start.sh --vm waf-playground
```

Accès depuis le navigateur hôte : `http://192.168.56.x` (port défini à partir de LOT-01, HTTPS à partir de LOT-04).

---

## 9. Arrêt propre

```bash
bash infra/scripts/debian/stop.sh --vm waf-playground
# → arrête le watchdog, les conteneurs vulnérables, puis la VM (acpipowerbutton)
```

Si la VM ne répond pas après 60 secondes :
```bash
bash infra/scripts/debian/stop.sh --vm waf-playground --force
# → poweroff forcé
```

---

## 10. Désinstallation

```bash
bash infra/scripts/debian/uninstall.sh --vm waf-playground
# → demande confirmation (nom de la VM à saisir)
# → arrête la VM, supprime la VM et ses fichiers, supprime les règles nftables
```

Vérification après désinstallation :
```bash
vboxmanage list vms | grep waf-playground
# → vide : VM supprimée

nft list tables | grep waf_host_isolation
# → vide : table supprimée
```

---

## 11. Diagnostic des problèmes courants

Lancer d'abord le script de diagnostic :
```bash
bash infra/scripts/debian/diagnose.sh
# Windows :
pwsh -File infra\scripts\windows\diagnose.ps1
```

### Problème : modules VirtualBox non chargés (Secure Boot actif)

**Symptôme :** `lsmod | grep vbox` retourne vide après installation de VirtualBox.

**Solution :** Suivre la procédure MOK dans `infra/virtualbox/secure-boot.md`. **Ne jamais désactiver Secure Boot.**

### Problème : DKMS cassé après mise à jour noyau

**Symptôme :** `dkms status` retourne un statut autre que `installed` pour vboxhost.

**Solution :**
```bash
sudo dkms install "vboxhost/$(vboxmanage --version | sed 's/r.*//')" --force
```

### Problème : interface vboxnet0 absente

**Symptôme :** `ip link show vboxnet0` → `Device vboxnet0 does not exist`

**Solution :**
```bash
vboxmanage hostonlyif create
vboxmanage hostonlyif ipconfig vboxnet0 --ip 192.168.56.1 --netmask 255.255.255.0
```

### Problème : VM ne démarre pas

**Symptôme :** `vboxmanage startvm waf-playground --type headless` retourne une erreur.

**Vérifications :**
```bash
# Logs VirtualBox :
cat ~/VirtualBox\ VMs/waf-playground/Logs/VBox.log | tail -50

# Vérifier l'état de la VM :
vboxmanage showvminfo waf-playground | grep "^State:"

# Vérifier que les modules sont chargés :
lsmod | grep vboxdrv
```

### Problème : réseau host-only non joignable depuis la VM

**Symptôme :** `ping 192.168.56.1` depuis la VM → `Network unreachable`

**Vérifications dans la VM :**
```bash
ip addr    # vérifier qu'une IP 192.168.56.x est assignée
ip route   # vérifier la route vers 192.168.56.0/24
```

**Cause probable :** l'interface réseau de la VM n'est pas configurée. Vérifier la configuration netplan ou interfaces dans la VM.

### Problème : incompatibilité Hyper-V / VBS (Windows)

**Symptôme :** VirtualBox < 7.0 avec Hyper-V actif → VM refuse de démarrer.

**Solution :** Mettre à jour VirtualBox vers 7.0+. Ne pas désactiver Hyper-V.

### Problème : `check_isolation_host` retourne 1

**Symptôme :** un contrôle échoue. Lire le message sur stderr pour identifier lequel (H-1 à H-4).

**H-1 ou H-2 :** un adaptateur NAT ou Bridge est présent sur la VM.
```bash
vboxmanage showvminfo waf-playground | grep "NIC"
# Identifier le NIC problématique et le désactiver :
vboxmanage modifyvm waf-playground --nic<N> none
```

**H-3 :** les règles nftables sont absentes (redémarrage sans persistance).
```bash
sudo nft -f /etc/nftables-waf-playground.conf
nft list table inet waf_host_isolation
```

### Problème : `check_isolation_vm` retourne 2 (INDÉTERMINÉ)

**Symptôme :** un outil requis est absent dans la VM (`dig`, `ping`, `docker`).

**Solution :** installer l'outil manquant depuis le bundle hors ligne, puis relancer le contrôle. Ne jamais reconnecter la VM à Internet.

```bash
# Remonter l'ISO de données si nécessaire pour installer des outils supplémentaires
sudo apt install -f /mnt/cdrom/packages/<outil>.deb
```
