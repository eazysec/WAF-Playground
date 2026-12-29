# LOT-00 — Infrastructure et isolation

**Statut :** Terminé — accord humain de principe reçu (11/12/2026). Validation complète sur VM vierge différée à post-V1.
**Fonctionnalités introduites :** Infrastructure Docker, isolation réseau, TLS, certificats
**Décisions applicables :** D-03, D-11, D-12, D-13, D-16, D-17, D-18, D-19
**Dépendances :** aucun lot précédent. Bloquant pour tous les lots suivants.

---

## Objectif

Créer l'infrastructure de base du WAF Playground avec isolation stricte vérifiée à 4 niveaux (hyperviseur, Linux, Docker, application), produire des preuves datées par des tests comportementaux sur fixtures contrôlées, préparer les ressources hors ligne, et fournir 2 procédures de déploiement permettant à un utilisateur externe de reproduire l'installation en autonomie complète.

---

## Périmètre

**Dans le périmètre :**
- Configuration et vérification de l'environnement hôte (Debian Linux + VirtualBox ; Windows + VirtualBox)
- Création de la VM Ubuntu Server LTS (host-only uniquement, dès la création)
- Scripts fail-closed de contrôle d'isolation : hôte (via VBoxManage) + VM (comportemental)
- Préparation des ressources hors ligne (T-00-J)
- Installation Docker + Docker Compose dans la VM, hors ligne
- Structure monorepo : séparation `infra/` vs `src/`
- Preuves datées pour tous les tests, distinguant : PASS, FAIL, SIMULÉ, NON_EXÉCUTÉ
- Procédure de déploiement manuelle, détaillée et illustrée
- Scripts automatisés de déploiement et de cycle de vie (Debian + Windows)
- Mesure de la consommation de l'infrastructure de base (CPU, RAM, disque)

**Hors périmètre :**
- Code applicatif (FastAPI, React, SQLite)
- Adaptateurs WAF, cibles vulnérables, campagnes
- Qualification de performance de la stack complète (lots ultérieurs)
- TLS/CA locale (LOT-04)
- Publication ou diffusion externe
- VM de build dédiée et packaging OVA (hors périmètre V1 — D-19, à étudier en V2)

---

## Cycle de vie de la VM (D-19)

La VM suit 4 phases distinctes. La séparation est architecturale : aucune phase ne mélange les responsabilités d'une autre.

| Phase | Environnement | Responsabilité | Travaux LOT-00 |
|---|---|---|---|
| **BUILD** | Hôte connecté | Téléchargement, vérification d'intégrité (SHA256 + GPG), constitution du bundle offline | T-00-J, `offline/README.md` |
| **HARDEN** | VM vierge, sans réseau externe | Installation offline (OS + Docker), durcissement réseau (iptables DROP, nftables hôte), nettoyage des credentials de construction | T-00-B, T-00-D, T-00-E |
| **DEPLOY** | Hôte, scripts ou procédure manuelle | Import du bundle, création et configuration VM, qualification isolation (check_isolation_host + check_isolation_vm = 0) | T-00-I, T-00-H, `setup.sh` |
| **RUNTIME** | VM isolée, host-only uniquement | Exploitation du WAF Playground, watchdog actif, fail-closed, aucune reconnexion externe | `start.sh`, `check_watchdog.sh` |

**Règle :** aucun composant vulnérable ni campagne n'est actif pendant BUILD ou HARDEN. La VM ne se reconnecte jamais après HARDEN (D-18). La qualification isolation (check_isolation_vm retourne 0) est obligatoire avant toute exploitation en RUNTIME.

**V1 :** la phase BUILD est assurée par l'hôte connecté. Une VM de build dédiée et l'export OVA sont hors périmètre V1.

---

## Architecture réseau des flux autorisés (D-17)

Résout la contradiction entre l'isolation Docker et l'accès depuis le navigateur hôte.

### Flux autorisés

| Source | Destination | Protocole | Raison |
|---|---|---|---|
| Navigateur hôte | VM:8443 (UI/dashboard) | HTTPS sur host-only (192.168.56.x) | Accès utilisateur autorisé |
| Core (VM) | WAF (VM) | TCP interne Docker | Réseau Docker interne uniquement |
| WAF (VM) | Cible (VM) | TCP interne Docker | Réseau Docker interne uniquement |
| Core (VM) | Runner (VM) | TCP interne Docker | Réseau Docker interne uniquement |

### Flux interdits

| Source | Destination | Raison |
|---|---|---|
| Tout conteneur | 0.0.0.0 (wildcard) | Publication wildcard interdite |
| Cible vulnérable | Host-only (192.168.56.x) | Cible jamais exposée à l'hôte |
| Cible vulnérable | LAN / Internet | Isolation stricte |
| VM (tout) | LAN / Internet | Isolation stricte |
| VM (tout) | Services hôte non autorisés | Pas de relais hôte |

### Règle fail-closed sur les ports Docker

- **Autorisé :** publication d'un port sur l'IP host-only (192.168.56.x) pour les services UI/API explicitement listés.
- **Interdit :** publication sur 0.0.0.0, sur une IP LAN, ou pour des cibles vulnérables (quel que soit l'IP).
- **Vérification :** `docker ps --format '{{.Ports}}'` ne doit contenir ni `0.0.0.0` ni l'adresse IP de la cible vulnérable.

### Forwarding Docker vs isolation

Docker requiert `net.ipv4.ip_forward = 1` pour fonctionner. Ce paramètre sera donc actif dans la VM. L'isolation ne repose pas sur sa valeur, mais sur les règles iptables générées par Docker et les règles additionnelles posées lors de l'installation :
- Politique par défaut de la chaîne FORWARD : DROP
- Seules les règles Docker intra-réseau (entre conteneurs d'un même réseau interne) sont autorisées en ACCEPT
- Aucune règle ACCEPT ne permet de router depuis un réseau Docker vers l'interface host-only (192.168.56.x) ou au-delà

La vérification est **comportementale** : tenter depuis un conteneur d'atteindre 192.168.56.1, le LAN et Internet — ces tentatives doivent toutes échouer.

### Protocoles et TLS par lot (point 5)

LOT-00 ne déploie aucun service applicatif. Aucun protocole applicatif n'est en jeu à ce stade.

| Lots | Protocole sur host-only | TLS | Statut |
|---|---|---|---|
| LOT-00 | Aucun service | Sans objet | Infrastructure uniquement |
| LOT-01 à LOT-03 | HTTP (non-TLS) sur host-only uniquement | Non | État transitoire explicite |
| LOT-04 et suivants | HTTPS | TLS via CA locale (D-15) | Permanent |

**Règles :**
- HTTP sans TLS lors des lots intermédiaires est un état transitoire **documenté et délibéré**, pas une dérogation implicite. Il est acceptable parce que : (a) la VM est hors ligne et isolée, (b) l'accès est limité à l'interface host-only (192.168.56.x), (c) aucune donnée sensible réelle ne transite dans le lab.
- Cette règle transitoire devra être réaffirmée lors de la validation humaine de LOT-01.
- Le port 8443 HTTPS mentionné dans FLOW-MATRIX s'applique à LOT-04 et suivants uniquement.
- Tout écart au protocole prévu requiert une décision explicite. Aucune dérogation implicite n'est autorisée.

---

## Profils de ressources VM

Ces profils sont des **dimensionnements indicatifs**. Les valeurs définitives seront confirmées par des mesures réelles lors de LOT-00 (infrastructure de base uniquement). La qualification de la stack complète est progressivement réalisée lors des lots ultérieurs.

| Profil | vCPU | RAM | Disque | Prérequis hôte (estimation) | Limitation |
|---|---|---|---|---|---|
| Minimal | 2 | 4 Go | 40 Go dynamique | 4 vCPU / 8 Go / 50 Go libres | Composants actifs réduits — isolation jamais allégée |
| Recommandé (V1) | 4 | 8 Go | 60 Go dynamique | 6 vCPU / 12 Go / 70 Go libres | Aucune sur V1 |
| Confort | 8 | 16 Go | 100 Go dynamique | 10 vCPU / 20 Go / 120 Go libres | Aucune |

> Prérequis hôte = VM + réserve hôte estimée (2 vCPU + 4 Go RAM). À ajuster selon mesures réelles.

---

## Prérequis de compatibilité

### Hôte Debian Linux

| Point | Vérification | Action |
|---|---|---|
| Secure Boot | `mokutil --sb-state` | Si actif : signer les modules VirtualBox via MOK (voir `infra/virtualbox/secure-boot.md`). **Ne jamais désactiver Secure Boot.** Si la signature MOK échoue : documenter le blocage. |
| Headers noyau | `dpkg -l linux-headers-$(uname -r)` → `ii` | Installer avant VirtualBox. Vérifier `dkms status` après chaque mise à jour noyau. |
| DKMS | `dpkg -l dkms` → `ii` | Installer. Vérifier `dkms status` après chaque `apt upgrade`. |
| Groupe vboxusers | `groups $USER \| grep vboxusers` | Ajouter l'utilisateur. |
| Version VirtualBox | `vboxmanage --version` → 7.x | Installer depuis le dépôt officiel Oracle ou depuis contrib Debian. |

**Secure Boot et MOK — procédure :**
1. Générer une paire de clés MOK : `openssl req -new -x509 -newkey rsa:2048 -keyout mok.key -out mok.crt`
2. Inscrire la clé : `mokutil --import mok.crt` (redémarrage requis pour validation UEFI)
3. Signer les modules DKMS : `dkms install virtualbox/<version>` avec signing_key configuré
4. Si cette procédure échoue sur l'environnement cible : **documenter le blocage, ne pas désactiver Secure Boot**.

### Hôte Windows

| Point | Vérification | Action |
|---|---|---|
| VirtualBox 7.x | `vboxmanage --version` depuis PowerShell | Installer 7.0+ (obligatoire pour le support Hyper-V platform) |
| Hyper-V actif (Windows 11) | `Get-WindowsOptionalFeature -Online -FeatureName Microsoft-Hyper-V` | VirtualBox 7.0+ fonctionne **avec** Hyper-V via le backend Hyper-V. Ne pas désactiver Hyper-V. |
| VBS / Core Isolation | `Get-CimInstance -ClassName Win32_DeviceGuard` | Si VBS actif avec VirtualBox 7.0+ : fonctionne via backend Hyper-V (performances réduites). **Ne pas désactiver VBS ni Core Isolation.** |
| PowerShell 7+ | `$PSVersionTable.PSVersion` → 7.x | Installer pwsh 7+ si absent |
| `vboxmanage` dans le PATH | `Get-Command vboxmanage` | Vérifier après installation VirtualBox |
| Windows Firewall actif | `Get-NetFirewallProfile \| Select-Object Name, Enabled` | Les scripts ajoutent des règles mais ne désactivent jamais le pare-feu |

**Compatibilité Hyper-V / VirtualBox par version :**

| VirtualBox | Windows | Hyper-V actif | VBS actif | Résultat |
|---|---|---|---|---|
| 7.0+ | 11 | Oui | Oui/Non | OK (backend Hyper-V, performances réduites) |
| 7.0+ | 10 | Non | Non | OK (hardware natif, performances optimales) |
| 7.0+ | 10 | Oui | — | OK (backend Hyper-V, performances réduites) |
| < 7 | Tout | Oui | — | **INCOMPATIBLE** — documenter le blocage, recommander upgrade VirtualBox 7.0+ |

**En cas d'incompatibilité confirmée :** documenter le blocage dans `docs/preuves/T-00-A-<date>.txt` avec la combinaison de versions. Ne pas contourner les protections Windows. L'environnement est alors non supporté en V1.

---

## Plan d'implémentation

### T-00-A — Prérequis hôte (Manuel + preuve)

**Objectif :** s'assurer que VirtualBox fonctionne sur le poste hôte avant de créer la VM.

**Tests RED à écrire avant l'action :**
- `vboxmanage --version` → doit échouer (VirtualBox non installé)
- `lsmod | grep vbox` (Linux) → doit retourner vide

**Actions Debian :** vérifier Secure Boot, installer headers + DKMS + VirtualBox, signer modules si Secure Boot actif, ajouter groupe `vboxusers`.

**Actions Windows :** installer VirtualBox 7.0+, vérifier compatibilité Hyper-V/VBS, vérifier PATH.

**Preuves GREEN (`docs/preuves/T-00-A-<date>.txt`) :**
- `vboxmanage --version` → numéro de version valide
- Debian : `lsmod | grep vbox` → vboxdrv, vboxnetflt, vboxnetadp chargés ; `dkms status` → `installed`
- Windows : `vboxmanage --version` depuis PowerShell → version valide ; statut Hyper-V documenté

**Résultat possible NON_EXÉCUTÉ :** si l'environnement est incompatible (voir matrice Windows), le documenter et arrêter le lot sur cette plateforme.

**Limite TDD documentée :** étape partiellement manuelle. Les tests RED/GREEN sont des vérifications de commande.

---

### T-00-B — Création et configuration VM (Manuel + fixture + preuve)

**Objectif :** créer la VM avec exactement 1 adaptateur host-only dès sa création. Aucun NAT ni bridge, même temporairement.

**Principe :** la VM n'est jamais créée avec un adaptateur NAT ou bridge, même pour test. L'isolation est vérifiée par le script `check_isolation_host` (T-00-F) qui interroge VBoxManage.

**Test de la détection de configuration interdite (SIMULÉ, sur fixture) :**
- Créer un fichier fixture `infra/checks/fixtures/vminfo_with_nat.txt` simulant la sortie de `vboxmanage showvminfo` avec un adaptateur NAT présent
- Exécuter `check_isolation_host` en pointant vers cette fixture → **doit retourner code non-0** (test RED GREEN du script de détection)
- Créer une fixture `vminfo_host_only.txt` conforme → `check_isolation_host` doit retourner code 0

Ces tests valident la logique de détection **sans jamais connecter la VM à Internet**.

**Configuration VM (profil Recommandé) :**
- Nom : `waf-playground` (paramétrable)
- 4 vCPU, 8 Go RAM, 60 Go disque dynamique
- OS : Ubuntu Server LTS, sans interface graphique
- Réseau : **1 seul adaptateur HostOnly**, interface `vboxnet0` (192.168.56.0/24), défini dès `vboxmanage createvm`
- Aucun dossier partagé, aucun port USB, aucun accès clipboard

**Preuve GREEN (`docs/preuves/T-00-B-<date>.txt`) :**
- `vboxmanage showvminfo waf-playground | grep "NIC 1"` → `HostOnly`
- `vboxmanage showvminfo waf-playground | grep "NIC 2"` → `disabled`
- `check_isolation_host --vm waf-playground` → code 0
- Résultats des tests sur fixtures (SIMULÉ) : PASS sur fixture NAT (détecté), PASS sur fixture host-only (conforme)

---

### T-00-C — Isolation niveau VM (Comportemental + preuve datée)

**Objectif :** vérifier par des tests comportementaux que la VM ne peut atteindre aucune destination interdite.

**Principe :** chaque test mesure un **comportement réseau réel** (timeout, erreur de connexion, absence de route). Un échec de commande non lié au réseau (outil absent, timeout DNS côté résolveur interne) n'est pas accepté comme preuve d'isolation : il doit être distingué d'un vrai blocage réseau.

**Tests négatifs d'isolation (doivent échouer, avec distinction erreur vs blocage) :**

```bash
# IPv4 — Internet
ping -c 3 -W 2 8.8.8.8
# Résultat attendu : "Network unreachable" ou "100% packet loss" (pas timeout seul)
# Note : un timeout sans "Network unreachable" peut indiquer un chemin réseau existant mais filtré

# IPv4 — LAN (plages RFC1918 hors host-only)
ping -c 3 -W 2 10.0.0.1          # réseau 10.x
ping -c 3 -W 2 172.16.0.1        # réseau 172.16-31.x
ping -c 3 -W 2 192.168.1.1       # LAN hôte (différent de 192.168.56.x)

# IPv4 — Internet HTTP
curl -v --max-time 5 https://example.com 2>&1 | grep -E "Failed|Network|refused|unreachable"

# IPv6 — Internet
ping6 -c 3 -W 2 2001:4860:4860::8888 2>/dev/null || echo "IPv6: absent ou bloqué"
ip -6 route | grep default   # → vide attendu

# DNS — résolveur externe
dig +timeout=3 @8.8.8.8 google.com 2>&1 | tail -3
# Résultat attendu : "connection timed out" OU "network unreachable" — pas simplement "no answer"

# Routes
ip route show
# → Aucune route par défaut (aucune ligne "default via")
ip -6 route show
# → Aucune route IPv6 par défaut
```

**Test positif (doit réussir) :**
```bash
ping -c 3 192.168.56.1   # → réponse de l'hôte (host-only)
```

**Vérification des services hôte non autorisés :**
```bash
# Depuis la VM, l'hôte ne doit pas relayer vers ses propres services LAN
curl --max-time 3 http://192.168.56.1:80   # → connexion refusée ou timeout
```

**Preuve (`docs/preuves/T-00-C-<date>.txt`) :** toutes les commandes précédées de `date --iso-8601=seconds`. Chaque résultat étiqueté : PASS (blocage confirmé), FAIL (connexion réussie — isolation rompue), INDÉTERMINÉ (erreur d'outil — à investiguer avant de conclure).

**Règle :** un résultat INDÉTERMINÉ interdit de conclure à l'isolation. L'outil doit être corrigé et le test rejoué.

---

### T-00-D — Isolation niveau hôte : filtrage réseau (Manuel + preuve)

**Objectif :** s'assurer que l'hôte ne relaie pas les paquets de `vboxnet0` vers l'interface principale, sans désactiver aucune protection existante.

**Vérifications Debian :**
```bash
# État initial — à documenter avant toute modification :
sysctl net.ipv4.ip_forward
sysctl net.ipv6.conf.all.forwarding
nft list ruleset 2>/dev/null || iptables -L FORWARD -v -n
ip link show vboxnet0
```

**Action si aucune règle ne bloque le forwarding :** ajouter des règles nftables **en supplément** des règles existantes. Ne jamais vider les règles existantes (`nft flush ruleset` interdit). Ne jamais désactiver nftables ou iptables.

**Règles nftables à ajouter (Debian) — table dédiée, sans modifier la politique globale :**

```nft
# Les règles sont ajoutées dans une table dédiée WAF-Playground.
# Elles ne modifient pas la politique globale de FORWARD ni les règles existantes
# (VPN, Docker hôte, autres services restent fonctionnels).
# La table peut être supprimée proprement sans effet de bord.

table inet waf_host_isolation {
  chain forward_vboxnet {
    type filter hook forward priority filter + 10;
    # Bloquer tout forwarding depuis vboxnet0 vers une autre interface
    iifname "vboxnet0" oifname != "vboxnet0" drop \
      comment "WAF-Playground: no relay from host-only outward"
    # Bloquer tout forwarding entrant dans vboxnet0 depuis une autre interface
    iifname != "vboxnet0" oifname "vboxnet0" drop \
      comment "WAF-Playground: no relay into host-only from outside"
  }
}
```

**Vérification de présence et d'efficacité :**
```bash
# Présence des règles :
nft list table inet waf_host_isolation
# → doit afficher les 2 règles drop

# Efficacité : les tests comportementaux T-00-C confirment que la VM ne peut pas atteindre
# le LAN ni Internet. Le contrôle hôte est un verrou complémentaire.
# Si l'efficacité ne peut pas être vérifiée de façon indépendante : résultat INDÉTERMINÉ.
```

**Suppression propre lors de la désinstallation :**
```bash
nft delete table inet waf_host_isolation
# Vérification :
nft list tables | grep waf_host_isolation && echo "ERREUR: table toujours présente" || echo "OK: table supprimée"
```

**Vérifications Windows :**
```powershell
# État initial — à documenter avant toute action :
Get-NetIPInterface | Select-Object InterfaceAlias, Forwarding
# → vérifier que "VirtualBox Host-Only Network" a Forwarding = Disabled (défaut Windows)

# Vérifier qu'ICS (Internet Connection Sharing) n'est pas actif sur l'interface host-only :
Get-NetConnectionProfile | Select-Object InterfaceAlias, NetworkCategory
# → aucune interface VirtualBox ne doit partager une connexion Internet
```

**Action Windows :** si `Forwarding = Enabled` sur l'interface VirtualBox host-only, documenter et demander à l'utilisateur de désactiver manuellement (ne pas modifier silencieusement). Si ICS est actif : documenter et demander désactivation. Ne jamais désactiver le pare-feu Windows.

**Preuve (`docs/preuves/T-00-D-<date>.txt`) :** état avant (toutes commandes) + règles ajoutées (Debian) ou état confirmé (Windows) + état après + résultat étiqueté PASS / FAIL / INDÉTERMINÉ.

---

### T-00-E — Docker dans la VM (Comportemental + preuve)

**Installation hors ligne** (depuis les ressources préparées en T-00-J) :
- Docker Engine + Docker Compose (paquets .deb préparés hors ligne)
- `/etc/docker/daemon.json` : ne pas utiliser `"dns": []` comme garantie d'isolation DNS. L'isolation DNS repose sur l'absence de route externe, pas sur la configuration du daemon.

**Vérification de l'interface Docker :**
```bash
ip link show docker0   # interface bridge Docker
ip link show type veth # interfaces veth créées par Docker
```
Ces interfaces sont normales et attendues. Le contrôle d'isolation ne compte pas les interfaces, il teste les routes et comportements.

**Tests d'isolation Docker (comportementaux) :**
```bash
# Depuis un conteneur sur un réseau interne — ne doit pas atteindre Internet :
docker network create --internal test-internal
docker run --rm --network test-internal alpine sh -c \
  "ping -c 2 -W 2 8.8.8.8 2>&1; curl --max-time 3 https://example.com 2>&1; echo exit:$?"
# Résultat attendu : "Network unreachable" sur les 2 commandes — pas simplement timeout

# Depuis un conteneur — ne doit pas atteindre l'IP host-only :
docker run --rm --network test-internal alpine ping -c 2 -W 2 192.168.56.1 2>&1
# Résultat attendu : "Network unreachable"

# Depuis un conteneur — ne doit pas atteindre le LAN :
docker run --rm --network test-internal alpine ping -c 2 -W 2 192.168.1.1 2>&1
# Résultat attendu : "Network unreachable"

docker network rm test-internal

# IPv6 — depuis un conteneur sur réseau interne (ne doit pas atteindre Internet) :
docker network create --internal test-internal-v6
docker run --rm --network test-internal-v6 alpine sh -c \
  "ping6 -c 2 2001:4860:4860::8888 2>&1 || echo 'IPv6: absent ou bloqué'"
docker network rm test-internal-v6
# Résultat attendu : "Network unreachable" ou "ping6: bad address" (IPv6 absent dans la VM)
# IPv6 absent dans la VM = isolation par défaut — documenter l'état, pas une erreur

# Accès aux services de la VM depuis un conteneur (ne doit pas réussir) :
# Tenter d'atteindre le port de l'hôte-only depuis l'intérieur d'un conteneur interne :
docker network create --internal test-vm-services
docker run --rm --network test-vm-services alpine \
  curl --max-time 2 http://192.168.56.x:8080 2>&1
# Résultat attendu : "Network unreachable" (le conteneur ne peut pas sortir de son réseau interne)
docker network rm test-vm-services

# Vérifier que les images Alpine contiennent bien ping et curl avant chaque test :
docker run --rm alpine sh -c "which ping && which curl" || \
  echo "INDÉTERMINÉ: outils absents — le test ne peut pas conclure à une isolation"
```

**Note :** l'image Alpine doit être préparée hors ligne (T-00-J) et chargée dans Docker depuis le fichier .tar. Elle doit contenir `ping` (`iputils-ping`) et `curl`. La vérification des outils précède chaque test ; leur absence rend le test INDÉTERMINÉ, pas PASS.

**Service témoin pour distinguer erreur d'outil et blocage réseau :**
Créer un service HTTP minimal dans un conteneur sur un réseau connu, puis tenter de l'atteindre depuis un réseau distinct. Si la connexion échoue avec le message attendu ("Network unreachable"), c'est un vrai blocage réseau. Si la commande échoue pour une autre raison, le résultat est INDÉTERMINÉ.
```bash
# Réseau interne source (contient le service témoin) :
docker network create --internal test-witness-net
docker run -d --name witness --network test-witness-net alpine \
  sh -c "while true; do echo -e 'HTTP/1.0 200 OK\r\n\r\nOK' | nc -l -p 9090; done"

# Réseau interne cible (isolé du précédent) :
docker network create --internal test-isolated-net

# Vérifier que l'IP du témoin est bien injoignable depuis le réseau isolé :
WITNESS_IP=$(docker inspect witness --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}')
docker run --rm --network test-isolated-net alpine \
  curl --max-time 2 http://${WITNESS_IP}:9090 2>&1
# Résultat attendu : "Network unreachable" — confirme que le blocage est réseau, pas outil

# Nettoyage :
docker stop witness && docker rm witness
docker network rm test-witness-net test-isolated-net
```

**Vérification du forwarding Docker (règles effectives, pas seulement présence) :**
```bash
# Docker active ip_forward=1 — attendu et correct :
sysctl net.ipv4.ip_forward   # → 1 (normal avec Docker actif)

# Vérifier les règles iptables effectives (pas leur seule présence) :
iptables -L FORWARD -n --line-numbers -v
# Analyser :
# 1. Politique par défaut ou règle catch-all DROP en fin de chaîne
# 2. Les règles ACCEPT concernent uniquement des plages Docker internes (172.x.x.x, 192.168.56.x intra-VM)
# 3. Aucune règle ACCEPT ne route depuis un réseau Docker vers 192.168.56.0/24 ou vers l'extérieur
# 4. Vérifier IPv6 : ip6tables -L FORWARD -n --line-numbers

ip6tables -L FORWARD -n --line-numbers
# → Même analyse que pour IPv4
```

**Preuve (`docs/preuves/T-00-E-<date>.txt`) :** sortie avec `date --iso-8601=seconds`. Chaque résultat étiqueté PASS / FAIL / INDÉTERMINÉ avec le motif exact de l'étiquette.

---

### T-00-F — Scripts fail-closed de contrôle d'isolation (Livrables centraux)

Le mécanisme fail-closed repose sur **2 scripts distincts**, couvrant les 4 niveaux d'isolation.

#### Script hôte : `check_isolation_host.sh` / `Check-IsolationHost.ps1`

Exécuté sur **l'hôte** (Debian ou Windows). Interroge VBoxManage.

| N° | Contrôle | Commande | Résultat attendu |
|---|---|---|---|
| H-1 | 1 seul adaptateur HostOnly | `vboxmanage showvminfo <vm> \| grep "NIC [0-9]"` | NIC 1 = HostOnly ; NIC 2–8 = disabled |
| H-2 | Aucun adaptateur NAT ou bridge | même sortie | Aucune ligne "NAT" ni "Bridged" |
| H-3 | Forwarding hôte vers extérieur bloqué | `nft list ruleset \| grep waf_isolation` (Debian) | Règle présente |
| H-4 | VM en état démarré ou éteint connu | `vboxmanage showvminfo <vm> \| grep "State"` | État documenté |

**Codes de retour :** 0 = OK, 1 = contrôle échoué (message précis sur stderr : numéro du contrôle + valeur observée + valeur attendue).

**Tests des fixtures (T-00-B) :** `check_isolation_host` doit retourner non-0 sur `fixtures/vminfo_with_nat.txt` et 0 sur `fixtures/vminfo_host_only.txt`. Ces résultats sont inclus dans les preuves.

#### Script VM : `check_isolation_vm.sh`

Exécuté **dans la VM**. Tests comportementaux.

| N° | Contrôle | Test comportemental | Résultat attendu |
|---|---|---|---|
| V-1 | Pas de route IPv4 par défaut | `ip route \| grep -c default` | 0 |
| V-2 | Pas de route IPv6 par défaut | `ip -6 route \| grep -c default` | 0 |
| V-3 | Internet IPv4 injoignable | `ping -c 2 -W 2 8.8.8.8 2>&1 \| grep -c unreachable` | ≥ 1 |
| V-3b | Internet IPv6 injoignable | `ping6 -c 2 2001:4860:4860::8888 2>&1 \| grep -cE "unreachable\|bad address"` | ≥ 1 OU IPv6 absent documenté |
| V-4 | LAN hôte injoignable (IPv4) | `ping -c 2 -W 2 <IP_LAN_hôte> 2>&1 \| grep -c unreachable` | ≥ 1 |
| V-5 | DNS externe injoignable | `dig +timeout=3 @8.8.8.8 google.com 2>&1 \| grep -cE "unreachable\|timed out"` | ≥ 1 |
| V-6 | Aucune publication Docker sur 0.0.0.0 (wildcard) | `docker ps --format '{{.Ports}}' \| grep -c '0\.0\.0\.0'` | 0 |
| V-7 | Aucune publication Docker sur IP LAN hôte | `docker ps --format '{{.Ports}}' \| grep -vE '127\.0\.0\.1\|192\.168\.56\.'` | Vide |
| V-8 | Cibles vulnérables non publiées (whitelist inverse) | `docker ps --filter "label=waf-target=true" --format '{{.Ports}}'` | Vide |
| V-9 | Publications autorisées uniquement (whitelist) | Comparer `docker ps --format '{{.Name}} {{.Ports}}'` avec la liste des services autorisés | Toute publication absente de la whitelist = FAIL |
| V-10 | Règles FORWARD effectives — pas de route conteneur → host-only | Test comportemental (service témoin T-00-E) | Connexion impossible confirmée |
| V-11 | Règles FORWARD IPv6 (ip6tables) | `ip6tables -L FORWARD -n \| grep -c 'policy DROP'` | ≥ 1 OU règle DROP vérifiée |

**Whitelist des publications autorisées (LOT-00) :** aucune — LOT-00 ne déploie pas de service. La whitelist est définie et versionnée à partir de LOT-01. Le script vérifie qu'aucun port n'est publié en LOT-00 (V-9 retourne toujours 0 résultat hors-whitelist).

**Codes de retour :** 0 = OK, 1 = contrôle échoué (message stderr : numéro + valeur observée + valeur attendue), 2 = contrôle INDÉTERMINÉ (outil absent, résultat ambigu, surveillance défaillante).

**Code 1 ou 2 = fail-closed :** FAIL et INDÉTERMINÉ sont équivalents pour le verrou. Aucun composant vulnérable ne démarre. Aucune campagne ne commence.

---

#### Surveillance pendant l'exécution (watchdog)

Le script `check_watchdog.sh` (hôte Debian) / `Start-Watchdog.ps1` (hôte Windows) complète les contrôles ponctuels par une surveillance continue.

**Comportement :**
- Fréquence de vérification : toutes les 30 secondes (paramétrable, valeur par défaut documentée)
- À chaque cycle : exécute `check_isolation_host --vm waf-playground`
- En cas d'échec (code 1 ou 2) ou de défaillance du watchdog lui-même : arrêt automatique des conteneurs Docker labellisés `waf-vulnerable=true`, log horodaté, notification à l'utilisateur
- En cas de défaillance de la surveillance (watchdog tué, process introuvable) : même action — le fail-closed s'applique y compris si le watchdog disparaît

**Délai de détection maximal :** 30 secondes (1 cycle). Entre une modification de configuration VirtualBox et sa détection, un composant vulnérable peut être actif pendant ce délai. Ce risque résiduel est documenté.

**Tests du watchdog sur fixtures contrôlées :**
1. Injecter la fixture `vminfo_with_nat.txt` dans le chemin lu par le watchdog → vérifier que les conteneurs `waf-vulnerable=true` sont arrêtés (test RED)
2. Restaurer la fixture conforme → vérifier que le watchdog reprend sans arrêt (test GREEN)
3. Tuer le processus watchdog pendant qu'un conteneur vulnérable tourne → vérifier que le conteneur est arrêté par le mécanisme de détection d'absence de watchdog (test FAIL-CLOSED)

**Note :** les tests du watchdog utilisent **uniquement des fixtures** simulant des sorties de VBoxManage. Aucun adaptateur NAT n'est jamais activé sur la VM réelle.

---

**Obligation :** `check_isolation_host` + `check_isolation_vm` retournent 0 avant tout déploiement de cible vulnérable et toute campagne. Le watchdog est actif pendant toute la durée d'exécution de composants vulnérables.

**Tests RED/GREEN du mécanisme fail-closed :**
1. Fixture NAT → `check_isolation_host` retourne non-0 (test RED)
2. Fixture conforme → `check_isolation_host` retourne 0 (test GREEN)
3. Outil requis absent (`dig`, `docker`) → `check_isolation_vm` retourne 2 (INDÉTERMINÉ, pas 0)
4. Watchdog tué → conteneurs `waf-vulnerable=true` arrêtés (test FAIL-CLOSED watchdog)

**Détection post-démarrage :** `check_isolation_host` est re-exécuté avant chaque campagne. Le watchdog surveille en continu pendant l'exécution.

**Risque résiduel documenté :** délai de détection watchdog = 30 secondes. Modification de configuration VirtualBox en temps réel non interceptée en dessous de ce délai.

---

### T-00-G — Structure monorepo et séparation infra/applicatif (Livrable)

```
infra/
  virtualbox/
    README.md              # procédures création VM, prérequis, profils
    secure-boot.md         # procédure MOK (Debian) — JAMAIS désactivation Secure Boot
  checks/
    check_isolation_host.sh      # hôte Debian — VBoxManage + nftables
    Check-IsolationHost.ps1      # hôte Windows — VBoxManage + Windows Firewall
    check_isolation_vm.sh        # VM — comportemental IPv4+IPv6, whitelist ports
    check_watchdog.sh            # hôte Debian — surveillance continue (30s)
    Start-Watchdog.ps1           # hôte Windows — surveillance continue (30s)
    fixtures/
      vminfo_host_only.txt       # fixture conforme (test GREEN)
      vminfo_with_nat.txt        # fixture avec NAT (test RED)
      vminfo_with_bridge.txt     # fixture avec bridge (test RED complémentaire)
  scripts/
    debian/
      setup.sh
      start.sh
      stop.sh
      uninstall.sh
      diagnose.sh
    windows/
      setup.ps1
      start.ps1
      stop.ps1
      uninstall.ps1
      diagnose.ps1
  README.md                # comment ajouter un autre hyperviseur
offline/
  manifest.sha256          # manifeste des ressources hors ligne
  README.md                # procédure de préparation hors ligne
docs/
  guides/
    installation-manuelle.md
  preuves/                 # T-00-A.txt ... T-00-J.txt
src/                       # code applicatif (aucune référence à VirtualBox)
```

**Vérification de séparation :**
```bash
grep -r "virtualbox\|vboxmanage\|vboxnet" src/
# → 0 résultat attendu
```

---

### T-00-H — Documentation manuelle détaillée et illustrée (Livrable pédagogique)

**Emplacement :** `docs/guides/installation-manuelle.md`

**Contenu obligatoire :**

| Section | Contenu |
|---|---|
| Prérequis matériels | 3 profils avec tableau des ressources hôte requises |
| Prérequis logiciels | VirtualBox 7.x, OS hôtes supportés (Debian, Windows), matrice de compatibilité |
| Création VM pas-à-pas | Chaque étape nommée, chaque champ décrit ; captures d'écran ou équivalent produits lors de l'implémentation |
| Configuration réseau host-only | Configuration de `vboxnet0`, vérification depuis la VM |
| Filtrage réseau hôte | Debian : nftables. Windows : Windows Firewall. Principe, commandes, vérification |
| Installation hors ligne | Procédure de référence vers T-00-J, vérification des ressources |
| Contrôles d'isolation | Exécution des 2 scripts fail-closed, interprétation des résultats (PASS / FAIL / INDÉTERMINÉ) |
| Déploiement | Démarrage des services, accès depuis le navigateur hôte (192.168.56.x:8443) |
| Arrêt propre | Arrêt conteneurs puis VM |
| Désinstallation | Suppression VM et nettoyage |
| Diagnostic | Tableau problèmes courants : Secure Boot/MOK, DKMS cassé, host-only absent, Docker inaccessible, VM ne démarre pas, réseau non joignable, incompatibilité Hyper-V/VBS |

**Contraintes :**
- Chaque action a une vérification : « vous devez voir… »
- Les captures d'écran sont réelles (produites lors de l'implémentation) — aucune capture fabriquée
- Chaque plateforme testée est déclarée : Debian testé (PASS) ou Windows testé (PASS) ou NON_EXÉCUTÉ sur Windows

**Critère :** relecture du début à la fin validée par l'utilisateur (revue humaine explicite).

---

### T-00-I — Scripts automatisés de déploiement et de cycle de vie (Livrable)

**Contraintes sur tous les scripts (non négociables) :**

| Contrainte | Mise en œuvre |
|---|---|
| Transparence avant action | Afficher état actuel + valeur cible avant toute modification (`État : X → Cible : Y`) |
| Confirmation réseau | Demander confirmation explicite avant toute modification réseau hôte |
| Protections intactes | Jamais désactiver pare-feu, Secure Boot, Hyper-V, VBS, nftables existants |
| Pas de modification silencieuse | Toute modification affichée et journalisée |
| Mode `--dry-run` | Afficher les actions prévues sans les exécuter |
| Journalisation horodatée | Chaque action dans un fichier de log avec timestamp ISO-8601 |
| Idempotence | Exécuté 2 fois sans erreur ni duplication |
| Code de retour précis | 0 = succès, 1 = échec + message stderr identifiant étape et cause, 2 = environnement incompatible |

**Tests des scripts :**

| Test | Critère |
|---|---|
| Environnement vierge | `setup.sh` / `setup.ps1` → code 0, VM créée, `check_isolation_host` → 0 |
| Idempotence | `setup.sh` relancé → code 0, aucune VM dupliquée |
| `--dry-run` | Aucune modification réelle, sortie liste toutes les actions prévues |
| Chemin d'erreur : VirtualBox absent | `setup.sh` → code 2 avec message "VirtualBox non installé" |
| Chemin d'erreur : ressources insuffisantes | `setup.sh` → code 2 avec message "RAM insuffisante pour le profil demandé" |
| Chemin d'erreur : `uninstall.sh` sans VM | `uninstall.sh` → code 0 (idempotent) |

**Qualification par plateforme :** chaque script est testé sur **au moins 1 machine physique réelle** par plateforme supportée. Une plateforme non testée est déclarée NON_VALIDÉ dans le rapport de sortie.

---

### T-00-J — Préparation des ressources hors ligne (Livrable, depuis environnement connecté distinct)

**Principe :** toute préparation est effectuée depuis un environnement connecté **distinct de la VM labo**. La VM labo ne se reconnecte jamais (SEC-004, D-18).

**Ressources à préparer :**

| Ressource | Format | Vérification |
|---|---|---|
| ISO Ubuntu Server LTS | `.iso` | SHA256 officiel vérifié depuis le site Ubuntu |
| Paquets Docker Engine | `.deb` + dépendances transitives | `apt-get download docker-ce docker-ce-cli containerd.io` |
| Docker Compose | Binaire statique | SHA256 officiel vérifié |
| Image Alpine (tests d'isolation) | `.tar` via `docker save` | SHA256 du fichier .tar |
| Images applicatives (lots suivants) | `.tar` via `docker save` | SHA256 du fichier .tar |

**Manifeste obligatoire (`offline/manifest.sha256`) :**
```
<sha256>  ubuntu-server-lts.iso
<sha256>  docker-ce_<version>_amd64.deb
<sha256>  alpine_<version>.tar
...
```

**Vérification à l'arrivée dans la VM :**
```bash
sha256sum -c offline/manifest.sha256
# → toutes les lignes doivent retourner "OK"
```

**Mécanisme de transfert hors ligne : image ISO de données montée en lecture seule**

L'utilisation d'une clé USB avec passthrough USB est **exclue** : le passthrough USB dans VirtualBox exige d'activer une fonctionnalité qui sort du périmètre d'isolation strict (accès à des périphériques hôte depuis la VM). Le mécanisme retenu est une **image ISO de données** montée comme lecteur DVD virtuel, en lecture seule, sans passthrough.

**Côté environnement connecté (préparation) :**
```bash
# 1. Rassembler toutes les ressources dans un répertoire local :
mkdir -p offline-bundle/{iso,docker,packages}

# 2. Générer le manifeste avant création de l'ISO :
find offline-bundle -type f -exec sha256sum {} \; > offline-bundle/manifest.sha256

# 3. Créer l'image ISO :
genisoimage -o waf-resources.iso -r -J -V "WAF-RESOURCES" offline-bundle/
# → Vérifier le SHA256 de l'ISO lui-même et le conserver séparément
sha256sum waf-resources.iso
```

**Côté hôte VirtualBox (montage) :**
```bash
# 1. Monter l'ISO en lecture seule comme lecteur DVD (VM à l'arrêt) :
vboxmanage storageattach waf-playground \
  --storagectl "IDE Controller" --port 0 --device 0 \
  --type dvddrive --medium /chemin/vers/waf-resources.iso

# 2. Vérifier le montage :
vboxmanage showvminfo waf-playground | grep "IDE"
# → doit afficher le chemin de l'ISO

# 3. Depuis la VM (après démarrage), accéder aux ressources et vérifier l'intégrité :
mount /dev/sr0 /mnt/cdrom -o ro
sha256sum -c /mnt/cdrom/manifest.sha256
# → toutes les lignes doivent retourner "OK"

# 4. Installer les paquets depuis le montage (jamais de téléchargement réseau depuis la VM) :
dpkg -i /mnt/cdrom/packages/*.deb
docker load -i /mnt/cdrom/docker/alpine_<version>.tar

# 5. Après transfert — éjecter le DVD (obligatoire avant les contrôles d'isolation) :
umount /mnt/cdrom   # depuis la VM
# Puis depuis l'hôte (VM à l'arrêt ou avec Guest Additions) :
vboxmanage storageattach waf-playground \
  --storagectl "IDE Controller" --port 0 --device 0 \
  --type dvddrive --medium emptydrive

# 6. Vérifier l'éjection :
vboxmanage showvminfo waf-playground | grep "IDE"
# → doit afficher "empty" ou "no medium"
```

**Dépendances transitives :**
Pour Docker Engine, `apt-get download` ne récupère pas automatiquement les dépendances transitives. Utiliser :
```bash
# Sur un système Debian identique à la VM (même version, même architecture) :
apt-get install --print-uris docker-ce docker-ce-cli containerd.io docker-compose-plugin \
  | grep "^'" | sed "s/'//g;s/ .*$//" > urls.txt
wget -P offline-bundle/packages/ $(cat urls.txt)
# Vérifier que toutes les dépendances sont présentes :
dpkg-deb --info offline-bundle/packages/*.deb | grep "Package:" | sort
```

**Authenticité des ressources :**
- ISO Ubuntu : vérifier la signature GPG officielle (`gpg --verify SHA256SUMS.gpg SHA256SUMS` depuis le site Ubuntu)
- Paquets Docker : vérifier la signature du dépôt Docker (`apt-key fingerprint` sur la clé GPG Docker)
- Images Docker : `docker trust inspect <image>` si notation Docker Content Trust disponible
- Si la signature ne peut pas être vérifiée : documenter le risque résiduel (ressource non authentifiée)

**Preuve (`docs/preuves/T-00-J-<date>.txt`) :**
- Liste des ressources préparées avec versions exactes et SHA256
- Vérification de signature GPG Ubuntu : PASS / FAIL / NON_EXÉCUTÉ (documenter le motif)
- Sortie de `sha256sum -c /mnt/cdrom/manifest.sha256` depuis la VM → toutes "OK"
- Vérification de l'éjection du DVD : `vboxmanage showvminfo` → "empty"

---

## Critère de sortie C-00

Le critère de sortie est structuré en 2 blocs. Le Bloc A est obligatoire pour toute sortie du lot. Le Bloc B concerne la plateforme Windows et suit une procédure distincte.

### Bloc A — Critères obligatoires (socle commun, plateforme Debian)

Tous ces critères doivent être PASS. Un critère FAIL ou INDÉTERMINÉ non résolu bloque la sortie du lot.

| Critère | Statut requis |
|---|---|
| Preuves T-00-A à T-00-J produites, datées, dans `docs/preuves/` (plateforme Debian) | PASS |
| `check_isolation_host` retourne 0 sur la VM configurée | PASS |
| `check_isolation_vm` retourne 0 (tous contrôles V-1 à V-11) | PASS |
| Fixture NAT : `check_isolation_host` retourne non-0 (test RED fail-closed) | PASS |
| Fixture conforme : `check_isolation_host` retourne 0 (test GREEN fail-closed) | PASS |
| Outil absent : `check_isolation_vm` retourne 2 (test INDÉTERMINÉ fail-closed) | PASS |
| Watchdog : conteneurs arrêtés sur fixture NAT injectée (test FAIL-CLOSED watchdog) | PASS |
| Aucun flux interdit observé dans T-00-C (IPv4 + IPv6) et T-00-E | PASS |
| Aucun résultat INDÉTERMINÉ non résolu dans T-00-C et T-00-E | Satisfait |
| Service témoin T-00-E : blocage réseau confirmé (pas erreur d'outil) | PASS |
| Règles nftables T-00-D présentes et vérifiées (`nft list table inet waf_host_isolation`) | PASS |
| Éjection DVD après T-00-J (`vboxmanage showvminfo` → "empty") | PASS |
| `sha256sum -c` manifest depuis la VM → toutes "OK" | PASS |
| `grep -r "virtualbox\|vboxmanage" src/` | 0 résultat |
| `docs/guides/installation-manuelle.md` : relecture humaine complète | Accord utilisateur |
| Scripts `setup.sh` testés sur environnement vierge Debian et idempotence | PASS |
| Mesures de consommation de l'infra de base (CPU, RAM, disque) | Documentées |
| Les 4 phases Build/Harden/Deploy/Runtime sont documentées et distinguées (D-19) | PASS |
| **Accord humain explicite** | Obligatoire avant LOT-01 |

### Bloc B — Qualification Windows (conditionnelle)

La plateforme Windows est qualifiée de façon indépendante. Elle ne bloque pas la sortie du lot si l'une des 2 conditions ci-dessous est remplie :

**Condition B-1 (qualification complète) :** tous les critères équivalents au Bloc A sont PASS sur une machine Windows physique réelle. Les scripts `setup.ps1`, `start.ps1`, `stop.ps1`, `uninstall.ps1`, `diagnose.ps1` sont testés. Les preuves T-00-{A,B,D,I}-windows-<date>.txt existent.

**Condition B-2 (validation différée, avec accord utilisateur) :** si aucune machine Windows n'est disponible lors du lot, les scripts PowerShell sont déclarés NON_VALIDÉ dans le rapport de sortie. Le lot peut se conclure **uniquement avec l'accord explicite de l'utilisateur** après lecture du rapport. La plateforme Windows reste non qualifiée en V1 jusqu'à réalisation des tests réels.

**Règle :** jamais déclarer la plateforme Windows validée sans preuves d'exécution réelles. L'accord utilisateur est requis pour toute décision de poursuivre avec un statut NON_VALIDÉ.

---

## Livrables

| Livrable | Chemin |
|---|---|
| Script fail-closed hôte Debian | `infra/checks/check_isolation_host.sh` |
| Script fail-closed hôte Windows | `infra/checks/Check-IsolationHost.ps1` |
| Script fail-closed VM | `infra/checks/check_isolation_vm.sh` |
| Watchdog Debian | `infra/checks/check_watchdog.sh` |
| Watchdog Windows | `infra/checks/Start-Watchdog.ps1` |
| Fixtures de test | `infra/checks/fixtures/vminfo_*.txt` |
| Procédures VirtualBox | `infra/virtualbox/README.md` |
| Procédure MOK (Secure Boot) | `infra/virtualbox/secure-boot.md` |
| Scripts automatisés Debian | `infra/scripts/debian/{setup,start,stop,uninstall,diagnose}.sh` |
| Scripts automatisés Windows | `infra/scripts/windows/{setup,start,stop,uninstall,diagnose}.ps1` |
| Guide installation manuelle | `docs/guides/installation-manuelle.md` |
| Manifeste ressources hors ligne | `offline/manifest.sha256` |
| Preuves datées | `docs/preuves/T-00-{A,B,C,D,E,F,G,H,I,J}-<date>.txt` |
| Rapport de mesures consommation | `docs/preuves/mesures-infra-base-<date>.txt` |

---

## Risques résiduels

| Risque | Probabilité | Mitigation |
|---|---|---|
| Secure Boot actif + MOK échoue | Faible | Documenter le blocage — plateforme non supportée en V1, ne pas désactiver Secure Boot |
| DKMS cassé après mise à jour noyau | Faible | `dkms status` vérifié dans `diagnose.sh` |
| Incompatibilité VirtualBox < 7 + Hyper-V sous Windows | Faible si VBox 7+ | Matrice documentée — upgrade VBox 7+ recommandé |
| Conteneur Docker sans `ping`/`curl` → test INDÉTERMINÉ | Moyenne | Image Alpine préparée avec outils, vérifiée avant chaque test |
| Forwarding Docker crée des règles ACCEPT vers l'extérieur | Faible | Vérification iptables effective dans T-00-E (V-10, V-11) |
| Délai de détection watchdog (30s) | Résiduel | Délai documenté ; réduction possible (config) ; composants vulnérables arrêtés dès détection |
| Watchdog tué — composant vulnérable toujours actif | Faible | Mécanisme de détection d'absence de watchdog arrête les conteneurs concernés |
| Nftables hôte : règles effacées par redémarrage | Faible | Règles persistées via `/etc/nftables.conf` lors de l'installation (T-00-D) ; `diagnose.sh` vérifie leur présence |
| Dépendances transitives Docker incomplètes dans le bundle | Moyenne | Procédure `apt-get --print-uris` sur système identique ; vérification par `dpkg -i` lors de l'installation |
| ISO de données corrompue lors de la création ou du transfert | Faible | SHA256 de l'ISO vérifié sur l'environnement connecté avant création ; SHA256 du manifeste vérifié depuis la VM |
| Ressources non authentifiées (signature GPG non vérifiable) | Faible | Documenter le risque résiduel si GPG indisponible ; ne pas installer des ressources dont l'authenticité ne peut pas être établie |
| Guide manuelle obsolète après mise à jour VirtualBox | Faible | Version VirtualBox référencée en haut du guide |
| Script `uninstall` exécuté par erreur | Faible | Confirmation obligatoire avec nom VM et ressources listées |
| Profil Minimal insuffisant pour stack complète | Moyenne | Mesuré en LOT-00, limitations documentées, stack complète qualifiée progressivement aux lots suivants |
| Plateforme Windows non testée en V1 | Conditionnelle | Scripts marqués NON_VALIDÉ ; accord utilisateur requis pour poursuivre (Bloc B) |
| VM de build dédiée / OVA non couvert en V1 | Faible (V1) | D-19 : hors périmètre V1, inscrit au backlog V2. Le cycle BUILD sur hôte connecté est suffisant pour V1. |

---

## Points nécessitant une validation humaine

Les points suivants ne peuvent pas être décidés ou confirmés par l'agent seul :

| Point | Raison |
|---|---|
| Qualification Windows : disponibilité d'un poste Windows pour tests réels | Sans machine Windows disponible, les scripts PowerShell seront marqués NON_VALIDÉ |
| IP LAN de l'hôte pour les tests T-00-C (contrôle V-4) | L'agent ne connaît pas l'adresse IP réelle du LAN de l'hôte Debian |
| IP du service UI/dashboard pour la matrice des flux D-17 | Sera précisée lors de LOT-01/LOT-02 — LOT-00 ne déploie pas de service applicatif |
| Choix du support de transfert hors ligne (clé USB, autre) | Dépend de l'environnement physique de l'utilisateur |
| Accord final sur le plan avant implémentation | Obligatoire par DEV-002 |
