# VirtualBox — Procédures de création et configuration VM

## Prérequis

| Point | Debian Linux | Windows |
|---|---|---|
| VirtualBox | 7.x depuis dépôt Oracle ou contrib Debian | 7.0+ depuis oracle.com |
| Headers noyau | `dpkg -l linux-headers-$(uname -r)` → `ii` | Sans objet |
| DKMS | `dpkg -l dkms` → `ii` | Sans objet |
| Groupe vboxusers | `groups $USER | grep vboxusers` | Sans objet |
| Secure Boot | Voir `secure-boot.md` | Voir section Windows |
| PowerShell | Sans objet | 7.0+ (`pwsh`) |

## Création de la VM — Résumé des exigences

- **Nom :** `waf-playground` (paramétrable via `--vm`)
- **1 seul adaptateur réseau :** HostOnly sur `vboxnet0` (192.168.56.0/24), défini dès la création
- **Aucun adaptateur NAT, bridge, ou interne**, même temporairement
- **Aucun dossier partagé, aucun port USB, clipboard désactivé**
- **Profil de référence V1 :** 4 vCPU, 8 Go RAM, 60 Go disque dynamique (Ubuntu Server LTS)

## Profils de ressources (D-13)

| Profil | vCPU | RAM | Disque | Prérequis hôte (estimation) |
|---|---|---|---|---|
| Minimal | 2 | 4 Go | 40 Go | 4 vCPU / 8 Go / 50 Go libres |
| Recommandé (V1) | 4 | 8 Go | 60 Go | 6 vCPU / 12 Go / 70 Go libres |
| Confort | 8 | 16 Go | 100 Go | 10 vCPU / 20 Go / 120 Go libres |

Prérequis hôte = VM + réserve hôte estimée (2 vCPU + 4 Go RAM). À confirmer par mesures réelles.

## Création automatisée

Utiliser les scripts de déploiement :

```bash
# Debian Linux
bash infra/scripts/debian/setup.sh --profile recommande

# Windows (PowerShell 7+)
pwsh -File infra/scripts/windows/setup.ps1 -Profile recommande
```

Les scripts affichent l'état avant chaque action, demandent confirmation pour les modifications réseau, et ne désactivent aucune protection existante.

## Création manuelle pas-à-pas

Voir `docs/guides/installation-manuelle.md` pour la procédure détaillée avec captures d'écran.

## Ajout d'un autre hyperviseur

Les scripts de déploiement utilisent **uniquement VBoxManage** et sont séparés du code applicatif (`src/`). Pour ajouter un autre hyperviseur (VMware, Proxmox, KVM) :

1. Créer un répertoire `infra/<hyperviseur>/`
2. Créer les scripts équivalents respectant les mêmes contraintes :
   - 1 seul adaptateur réseau host-only
   - Aucun NAT/bridge
   - Script `check_isolation_host_<hyperviseur>.sh` retournant 0 / 1 / 2
   - Même format de log horodaté ISO-8601
3. Ne pas modifier `src/`, `infra/checks/check_isolation_vm.sh`, ni le code applicatif
4. Mettre à jour la matrice de flux dans `docs/` pour le nouvel hyperviseur

Le code applicatif (`src/`) n'a aucune référence à VirtualBox ni à aucun hyperviseur. Cette séparation est vérifiée par :

```bash
grep -r "virtualbox\|vboxmanage\|vboxnet" src/
# → 0 résultat attendu
```

## Références

- [Documentation VirtualBox](https://www.virtualbox.org/manual/)
- Secure Boot / MOK : voir `infra/virtualbox/secure-boot.md`
