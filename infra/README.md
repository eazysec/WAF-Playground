# infra/ — Infrastructure WAF Playground

Ce répertoire contient tout ce qui relève de l'infrastructure d'hébergement de la VM :
configuration VirtualBox, scripts de contrôle d'isolation, scripts de déploiement et de cycle de vie.

**Le code applicatif (`src/`) ne contient aucune référence à VirtualBox ni à aucun hyperviseur.**

## Structure

```
infra/
  virtualbox/
    README.md              Procédures VM, prérequis, profils, ajout d'un autre hyperviseur
    secure-boot.md         Signature MOK — jamais désactiver Secure Boot
  checks/
    check_isolation_host.sh      Hôte Debian — VBoxManage + nftables
    Check-IsolationHost.ps1      Hôte Windows — VBoxManage + Windows Firewall
    check_isolation_vm.sh        VM — comportemental IPv4+IPv6, whitelist ports
    check_watchdog.sh            Hôte Debian — surveillance continue (30s)
    Start-Watchdog.ps1           Hôte Windows — surveillance continue (30s)
    fixtures/
      vminfo_host_only.txt       Fixture conforme (test GREEN)
      vminfo_with_nat.txt        Fixture avec NAT (test RED)
      vminfo_with_bridge.txt     Fixture avec Bridge (test RED complémentaire)
  scripts/
    debian/
      setup.sh       Crée la VM et configure l'isolation
      start.sh       Démarre la VM (après contrôle d'isolation)
      stop.sh        Arrête proprement la VM
      uninstall.sh   Supprime la VM et nettoie (idempotent)
      diagnose.sh    Diagnostique les problèmes courants
    windows/
      setup.ps1
      start.ps1
      stop.ps1
      uninstall.ps1
      diagnose.ps1
  README.md          Ce fichier
```

## Fail-closed

**Avant tout démarrage de composant vulnérable :**
1. `check_isolation_host` retourne 0
2. `check_isolation_vm` retourne 0
3. Le watchdog est actif

Code 1 (FAIL) ou code 2 (INDÉTERMINÉ) = même traitement : aucun composant vulnérable ne démarre.

## Tests des scripts de contrôle (TDD RED/GREEN)

```bash
# RED — fixture avec NAT doit retourner non-0 :
bash infra/checks/check_isolation_host.sh --fixture infra/checks/fixtures/vminfo_with_nat.txt
echo "Code : $?"  # → 1 attendu

# RED — fixture avec Bridge doit retourner non-0 :
bash infra/checks/check_isolation_host.sh --fixture infra/checks/fixtures/vminfo_with_bridge.txt
echo "Code : $?"  # → 1 attendu

# GREEN — fixture conforme doit retourner 0 :
bash infra/checks/check_isolation_host.sh --fixture infra/checks/fixtures/vminfo_host_only.txt
echo "Code : $?"  # → 0 attendu
```

## Vérification de séparation infra/applicatif

```bash
grep -r "virtualbox\|vboxmanage\|vboxnet" src/
# → 0 résultat attendu
```
