# UC-INST — Installation et déploiement

**Domaine :** Installation et déploiement
**Lots de référence :** LOT-00
**Acteurs :** Admin, Développeur
**Version du document :** 1.0

---

## UC-INST-001 — Préparer le poste hôte Debian

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Installer et vérifier VirtualBox sur un hôte Debian avant la création de la VM |
| Exigences | D-11, D-16, SEC-001, SEC-005 |
| Lots | LOT-00 |
| Interfaces | Bash |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | IMPLÉMENTÉ |
| Testable dès | LOT-00 |
| Bloquant pour | UC-INST-003 |

**Critères d'acceptation :**
1. `vboxmanage --version` retourne une version 7.x ou supérieure.
2. `lsmod | grep vboxdrv` retourne au moins la ligne vboxdrv.
3. `dkms status` affiche le module VirtualBox à l'état `installed`.
4. L'utilisateur appartient au groupe `vboxusers` (`groups $USER | grep vboxusers`).
5. Si Secure Boot est actif (`mokutil --sb-state` → `enabled`), les modules sont signés via MOK ; désactiver Secure Boot est interdit.
6. La preuve T-00-A datée est produite dans `docs/preuves/`.

**Tests associés :** T-00-A
**Qualification :** PASS sur Debian (preuve T-00-A produite). NON_EXÉCUTÉ sur Windows (procédure documentée mais non testée sur machine physique réelle).

---

## UC-INST-002 — Préparer le poste hôte Windows

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Installer et vérifier VirtualBox 7.x sur un hôte Windows avec Hyper-V et VBS intacts |
| Exigences | D-11, D-16, SEC-001 |
| Lots | LOT-00 |
| Interfaces | PowerShell |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | IMPLÉMENTÉ |
| Testable dès | LOT-00 |
| Bloquant pour | UC-INST-003 (plateforme Windows) |

**Critères d'acceptation :**
1. `vboxmanage --version` depuis PowerShell retourne une version 7.x ou supérieure.
2. Hyper-V n'est pas désactivé : VirtualBox 7.x fonctionne via le backend Hyper-V.
3. VBS (Core Isolation) n'est pas désactivé.
4. `vboxmanage` est disponible dans le PATH (`Get-Command vboxmanage` réussit).
5. PowerShell 7+ est installé (`$PSVersionTable.PSVersion` → 7.x).
6. Windows Firewall reste actif (aucun script ne le désactive).
7. La preuve T-00-A-windows datée est produite ou la plateforme est déclarée NON_VALIDÉ avec accord utilisateur (Bloc B).

**Tests associés :** T-00-A
**Qualification :** NON_EXÉCUTÉ — aucune machine Windows physique disponible lors de LOT-00. Déclaré NON_VALIDÉ avec accord utilisateur (condition B-2 de C-00).

---

## UC-INST-003 — Créer et configurer la VM VirtualBox

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Créer la VM avec exactement 1 adaptateur host-only dès sa création, selon le profil choisi |
| Exigences | D-11, D-12, D-13, SEC-001, SEC-004 |
| Lots | LOT-00 |
| Interfaces | Bash, PowerShell |
| Version cible | V1 |
| Criticité | Critique |
| Maturité | IMPLÉMENTÉ |
| Testable dès | LOT-00 |
| Bloquant pour | UC-INST-004, UC-ISOL-001 |

**Préconditions :**
- UC-INST-001 ou UC-INST-002 satisfait selon la plateforme.
- VirtualBox 7.x opérationnel.

**Parcours nominal :**
1. Choisir le profil parmi : Minimal (2 vCPU / 4 Go / 40 Go), Recommandé (4 vCPU / 8 Go / 60 Go), Confort (8 vCPU / 16 Go / 100 Go).
2. Créer la VM avec `vboxmanage createvm` en spécifiant l'adaptateur host-only dès la création.
3. Configurer le réseau : NIC 1 = HostOnly sur `vboxnet0` (192.168.56.0/24), NIC 2 à 8 = disabled.
4. Désactiver les dossiers partagés, les ports USB et l'accès clipboard.
5. Vérifier la configuration avec `check_isolation_host --vm waf-playground`.
6. Vérifier sur fixtures : fixture NAT retourne non-0, fixture host-only retourne 0.

**Cas d'erreur :**
- Profil Minimal avec stack complète : composants actifs peuvent être réduits, l'isolation ne peut jamais être allégée.
- VirtualBox < 7 avec Hyper-V actif sous Windows : incompatible, bloquer et documenter.
- Secure Boot avec modules non signés : bloquer et documenter, ne pas désactiver Secure Boot.

**Contraintes de sécurité :**
- Aucun adaptateur NAT ni bridge, même temporairement.
- `check_isolation_host` retourne 0 avant tout démarrage de la VM.

**Postconditions :**
- `vboxmanage showvminfo waf-playground | grep "NIC 1"` → HostOnly.
- `vboxmanage showvminfo waf-playground | grep "NIC 2"` → disabled.
- Preuve T-00-B datée produite dans `docs/preuves/`.

**Critères d'acceptation :**
1. NIC 1 est HostOnly, NIC 2 à 8 sont disabled.
2. `check_isolation_host --vm waf-playground` retourne 0.
3. Fixture NAT : `check_isolation_host` retourne non-0.
4. Fixture host-only conforme : `check_isolation_host` retourne 0.
5. Aucune configuration NAT ni bridge présente à aucun moment.
6. Profil VM documenté (Minimal / Recommandé / Confort) avec ressources hôte requises.

**Tests associés :** T-00-B
**Qualification :** PASS sur Debian (preuves T-00-B produites, fixtures validées). NON_EXÉCUTÉ sur Windows (Bloc B C-00).

---

## UC-INST-004 — Installer Docker et les services dans la VM depuis le bundle offline

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Installer Docker Engine et Docker Compose dans la VM sans aucune connexion réseau externe, depuis le bundle offline préparé |
| Exigences | D-18, D-19, SEC-004 |
| Lots | LOT-00 |
| Interfaces | Bash |
| Version cible | V1 |
| Criticité | Critique |
| Maturité | IMPLÉMENTÉ |
| Testable dès | LOT-00 |
| Bloquant pour | UC-INST-005, UC-ISOL-002 |

**Préconditions :**
- UC-INST-003 satisfait.
- Bundle offline préparé (UC-OFFLINE-001) et intégrité vérifiée (UC-OFFLINE-002).
- ISO montée en lecture seule sur le lecteur DVD virtuel.

**Parcours nominal :**
1. Vérifier l'intégrité du bundle : `sha256sum -c /mnt/cdrom/manifest.sha256` → toutes les lignes retournent "OK".
2. Installer les paquets Docker depuis le montage : `dpkg -i /mnt/cdrom/packages/*.deb`.
3. Charger les images Docker : `docker load -i /mnt/cdrom/docker/<image>.tar`.
4. Vérifier que Docker fonctionne sans connexion réseau externe.
5. Éjecter le DVD après installation.
6. Vérifier l'éjection : `vboxmanage showvminfo waf-playground | grep "IDE"` → "empty".

**Cas d'erreur :**
- Dépendances transitives manquantes : `dpkg -i` échoue avec des dépendances non satisfaites. Reconstruire le bundle avec `apt-get --print-uris` sur un système identique.
- SHA256 incorrect : arrêter l'installation, ne pas utiliser le bundle corrompu.
- DVD non éjecté avant qualification isolation : bloquer la qualification.

**Contraintes de sécurité :**
- Aucun téléchargement depuis la VM pendant ou après l'installation (D-18).
- Vérification d'intégrité obligatoire avant tout `dpkg -i` ou `docker load`.
- DVD éjecté avant tout contrôle d'isolation.

**Postconditions :**
- `docker --version` et `docker compose version` retournent des versions valides.
- `sha256sum -c manifest.sha256` → toutes les lignes "OK" (preuve T-00-J produite).
- `vboxmanage showvminfo` → DVD "empty" ou "no medium".

**Critères d'acceptation :**
1. `sha256sum -c /mnt/cdrom/manifest.sha256` → toutes les lignes "OK" avant installation.
2. `docker --version` retourne une version valide après installation.
3. `docker compose version` retourne une version valide.
4. `docker info` s'exécute sans erreur.
5. DVD éjecté après transfert (`vboxmanage showvminfo` → "empty").
6. Aucun téléchargement réseau depuis la VM pendant l'installation.

**Tests associés :** T-00-E, T-00-J
**Qualification :** PASS sur Debian (preuves T-00-E, T-00-J produites).

---

## UC-INST-005 — Vérifier l'installation initiale

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Valider l'installation complète par un smoke test post-install et qualifier l'isolation à 4 niveaux |
| Exigences | D-12, D-19, SEC-002, SEC-006 |
| Lots | LOT-00 |
| Interfaces | Bash |
| Version cible | V1 |
| Criticité | Critique |
| Maturité | IMPLÉMENTÉ |
| Testable dès | LOT-00 |
| Bloquant pour | RUNTIME (phase 4 du cycle de vie D-19) |

**Critères d'acceptation :**
1. `check_isolation_host --vm waf-playground` retourne 0.
2. `check_isolation_vm.sh` retourne 0 (contrôles V-1 à V-11 tous satisfaits).
3. Aucun flux interdit observé (IPv4 et IPv6) : Internet, LAN hôte, DNS externe injoignables depuis la VM.
4. `ip route show` ne contient aucune ligne "default via".
5. `docker ps --format '{{.Ports}}'` ne contient ni `0.0.0.0` ni l'IP d'une cible vulnérable.
6. Règles nftables hôte présentes : `nft list table inet waf_host_isolation` affiche les 2 règles drop.
7. Aucun résultat INDÉTERMINÉ non résolu dans les tests comportementaux.

**Tests associés :** T-00-C, T-00-D, T-00-E, T-00-F
**Qualification :**
- V-1 à V-11 : PASS (preuves T-00-C, T-00-E produites).
- H-1 (NIC HostOnly) : PASS.
- H-2 (aucun NAT/bridge) : PASS.
- H-3 (filtrage hôte nftables) : INDÉTERMINÉ — voir H3-QUALIFICATION.md. Script retourne correctement INDÉTERMINÉ (correction implémentée). Qualification réelle bloquée : chantier séparé non encore autorisé.
- H-4 (état VM connu) : PASS.

---

## UC-INST-006 — Désinstaller proprement le laboratoire

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Supprimer la VM, les règles nftables et les artefacts du laboratoire sans laisser de résidus |
| Exigences | D-16, SEC-001 |
| Lots | LOT-00 |
| Interfaces | Bash, PowerShell |
| Version cible | V1 |
| Criticité | Normale |
| Maturité | IMPLÉMENTÉ |
| Testable dès | LOT-00 |
| Bloquant pour | — |

**Critères d'acceptation :**
1. `uninstall.sh` / `uninstall.ps1` demande une confirmation explicite avec le nom de la VM et la liste des ressources à supprimer.
2. La VM est arrêtée avant suppression.
3. Les règles nftables sont supprimées : `nft list tables | grep waf_host_isolation` retourne vide.
4. `vboxmanage list vms | grep waf-playground` retourne vide.
5. `uninstall.sh` relancé après suppression retourne 0 (idempotent).
6. Mode `--dry-run` liste les actions sans rien exécuter.

**Tests associés :** T-00-I
**Qualification :** PASS sur Debian (idempotence vérifiée). NON_EXÉCUTÉ sur Windows (Bloc B C-00).
