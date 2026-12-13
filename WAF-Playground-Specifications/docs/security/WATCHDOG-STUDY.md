# Étude Watchdog — Comparaison des architectures de surveillance

**Statut :** ÉTUDE — non décidé. Validation humaine requise avant implémentation.
**Date :** 12/12/2026
**Référence :** SEC-006, LOT-00 (check_isolation_host.sh, check_isolation_vm.sh, check_watchdog.sh)
**Bloquant LOT :** décision requise avant LOT-05 (campagnes réelles)

---

## Principe commun (toutes options)

Le Watchdog n'est pas le mécanisme principal d'isolation.
Les protections préventives (nftables, iptables, Docker networks) doivent rester efficaces
indépendamment de l'état du Watchdog.

Comportement fail-closed : si le Watchdog est arrêté, défaillant ou indisponible,
aucune campagne ne peut démarrer. Les conteneurs `waf-vulnerable=true` sont arrêtés.

---

## Option 1 — Watchdog exclusivement côté hôte

### Description
Un seul processus de surveillance sur l'hôte Debian (et Windows).
Surveille : configuration VirtualBox, interfaces réseau de la VM, absence de NAT/bridge,
état de la VM, règles nftables hôte, publications de ports Docker visibles depuis l'hôte.

### Mécanisme
- Hôte Debian : script bash cyclique (`check_watchdog.sh` existant, étendu) ou service systemd.
- Hôte Windows : script PowerShell (`Start-Watchdog.ps1` existant, étendu).
- Cycle configurable (défaut 30s, LOT-00).

### Ce que ça ne peut pas vérifier
- Routage interne à la VM (IPv4/IPv6 intra-VM).
- Règles iptables effectives dans la VM (sans SSH actif).
- Publications de ports Docker depuis l'intérieur de la VM.
- Communications interconteneurs.
- État des règles nftables effectives dans la VM.

### Complexité
Faible. Un seul processus. Pas d'agent invité. Privilèges : VBoxManage (utilisateur vboxusers) + nft (root ou sudo borné).

### Performances
Très faibles. Pas de charge dans la VM.

### Limites
Surveillance partielle de l'état réel de la VM. Compatible avec fail-closed sur l'état observable depuis l'hôte.

---

## Option 2 — Watchdog exclusivement côté invité

### Description
Un processus de surveillance dans la VM uniquement.
Surveille : routage IPv4/IPv6, règles iptables/nftables effectives, interfaces réseau,
réseaux Docker, ports exposés, communications interconteneurs.

### Mécanisme
- Service système léger dans la VM (script bash en boucle + systemd unit, ou daemon Python).
- Peut lire les règles effectives avec privilèges root dans la VM.
- Résultats exposés via fichier ou socket local.

### Ce que ça ne peut pas vérifier
- Configuration VirtualBox côté hyperviseur.
- Interfaces réseau de la VM vues depuis l'hôte.
- Connexions hôte-VM non autorisées initiées depuis l'hôte.
- État du filtrage hôte (nftables).

### Complexité
Moyenne. Nécessite un agent invité déployé et maintenu. Dépendance au bon fonctionnement de la VM (si la VM démarre avec une mauvaise config, le watchdog n'est actif qu'après démarrage).

### Performances
Faibles à l'intérieur de la VM. Pas de charge sur l'hôte.

### Limites
Ne détecte pas les dérives de configuration hyperviseur. Ne peut pas être fail-closed sur l'hôte.

---

## Option 3 — Surveillance à deux niveaux (recommandation de la contre-expertise)

### Description
Niveau hôte : surveille ce que l'hôte peut observer (hyperviseur, interfaces VM, nftables hôte).
Niveau invité : surveille ce que seule la VM peut observer (routage interne, iptables VM, Docker interne).

Les 2 niveaux sont indépendants. Un échec d'un niveau est bloquant.

### Mécanisme

**Niveau hôte (existant à étendre) :**
- `check_isolation_host.sh` / `Check-IsolationHost.ps1` : contrôles H-1 à H-4, nftables hôte.
- `check_watchdog.sh` / `Start-Watchdog.ps1` : cycle 30s, fail-closed sur labels waf-vulnerable.
- Pas de conteneurisation du watchdog hôte.

**Niveau invité (à créer en LOT-04 ou LOT-05) :**
- Service système léger dans la VM (systemd unit, non-root si possible, root pour iptables).
- `check_isolation_vm.sh` étendu ou service dédié.
- Surveille : V-1 à V-11 (existants) + communications interconteneurs + règles nftables VM effectives.
- Résultat exposé localement (fichier d'état, PID file) — pas d'exposition réseau externe.
- Si le service invité est arrêté ou absent : état INDÉTERMINÉ → campagnes interdites.

**Coordination :**
- Le script de démarrage de campagne (LOT-05 Runner) vérifie les 2 niveaux avant d'autoriser une campagne.
- Fail-closed si l'un des 2 niveaux est FAIL ou INDÉTERMINÉ.

### Ce que ça couvre
- Côté hôte : hyperviseur, interfaces VM, nftables hôte, publications Docker visibles hôte.
- Côté invité : routage VM, iptables/nftables VM, Docker interne, communications interconteneurs.

### Ce que ça ne peut pas couvrir
- Vulnérabilités de l'hyperviseur (VirtualBox) lui-même : surveillance manuelle humaine.
- État au moment du démarrage de la VM (watchdog invité actif après démarrage seulement).

### Complexité
Moyenne à élevée. 2 composants à maintenir. Coordination entre niveaux.

### Performances
Très faibles (scripts bash/Python légers, cycle 30s).

### Risques
- Agent invité doit démarrer correctement → risk d'état INDÉTERMINÉ au boot.
- Si la VM est compromise, l'agent invité peut être altéré → le watchdog hôte reste le dernier filet.

---

## Comparaison synthétique

| Critère | Option 1 (hôte seul) | Option 2 (invité seul) | Option 3 (2 niveaux) |
|---------|---------------------|----------------------|---------------------|
| Couverture hyperviseur | Complète | Nulle | Complète |
| Couverture routage VM interne | Nulle | Complète | Complète |
| Couverture iptables VM effectives | Nulle | Complète | Complète |
| Complexité | Faible | Moyenne | Moyenne à élevée |
| Ressources supplémentaires | Négligeables | Faibles (VM) | Faibles (VM + hôte) |
| Privilèges requis | VBoxManage + nft (hôte) | root (VM) | Les deux |
| Fail-closed cohérent | Partiel | Partiel | Complet |
| Extension à Windows | PASS (existant) | Neutre | PASS |

---

## Recommandation et orientation validée (12/12/2026)

**Option 3 retenue** comme direction architecturale par l'utilisateur (12/12/2026).
Seule option permettant un fail-closed cohérent couvrant les 2 niveaux d'isolation.

**Pour LOT-03 :** Option 1 (hôte seul) est suffisante. La cible est en développement,
pas de campagne réelle.

**Pour LOT-05 (campagnes) :** Option 3 nécessaire. L'agent invité doit être déployé et
qualifié avant le premier lancement de campagne réelle.

**Ne pas conteneuriser le Watchdog hôte.** Le placer dans un conteneur nécessiterait
un montage du socket Docker ou des privilèges élevés → rejetés (PKG-03).

**Décision partielle 12/12/2026 :** Option 3 validée comme direction. L'agent invité (niveau VM) reste à planifier dans un lot (LOT-04 ou LOT-05). Décision de planification requise avant démarrage du lot concerné.

---

**Ce document est une ÉTUDE. Aucune modification du Watchdog existant sans accord explicite.**
