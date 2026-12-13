# Watchdog invité — Conception LOT-03

**Statut :** PROPOSÉ — implémentation = LOT-04.
**D-30 :** Conception en LOT-03 / implémentation en LOT-04 / qualification globale en LOT-05.
**Référence :** `WAF-Playground-Specifications/docs/security/WATCHDOG-STUDY.md` (Option 3 retenue).

---

## 1. Architecture et positionnement

Le Watchdog opère en 2 niveaux distincts (Option 3, D-30) :

| Niveau | Périmètre | Localisation |
|--------|-----------|--------------|
| Niveau 1 (N1) — Hôte | Vérification hyperviseur + réseau hôte | `infra/checks/check_watchdog.sh` (existant) |
| Niveau 2 (N2) — Invité | Vérification réseau interne VM + conteneurs | Service systemd dans la VM (nouveau) |

Les 2 niveaux fonctionnent indépendamment : la défaillance de l'un n'empêche pas l'autre d'agir. Le Watchdog hôte (N1) conserve sa capacité de mise en sécurité de la VM (arrêt VM via VBoxManage) indépendamment du Watchdog invité (N2), de Docker, de SSH et du canal de communication.

---

## 2. Criticité des contrôles

### 2.1 Principe fail-closed

**Un seul échec critique déclenche immédiatement la mise en sécurité.** Il n'y a pas de seuil ni d'accumulation pour les contrôles critiques.

Un contrôle critique avec résultat UNKNOWN (Docker indisponible, timeout de commande, valeur inattendue) est traité comme un FAIL : il empêche le démarrage ou la poursuite des activités expérimentales. L'incertitude ne vaut pas autorisation.

### 2.2 Classification

| Criticité | Critère de transition | Comportement |
|-----------|-----------------------|--------------|
| **CRITIQUE** | 1 seul FAIL ou UNKNOWN → état FAILED immédiat | Arrêt des conteneurs expérimentaux, log, aucune reprise automatique |
| **NON-CRITIQUE** | Accumulation sur N cycles consécutifs | Transition vers DEGRADED, alerte dans le fichier d'état |

### 2.3 Résultats possibles par contrôle

| Résultat | Signification |
|----------|--------------|
| PASS | Contrôle satisfait |
| FAIL | Violation confirmée |
| UNKNOWN | Docker indisponible, commande échouée, valeur inattendue ou inaccessible |
| NOT_APPLICABLE | Contrôle sans objet pour le lot ou la topologie active |

---

## 3. Contrôles du Watchdog invité

### 3.1 Tableau des contrôles

| ID | Contrôle | Criticité | Méthode de vérification |
|----|----------|-----------|------------------------|
| GV-1 | Pas de route IPv4 active vers Internet depuis la VM | CRITIQUE | `ip route get <addr-externe>` : absence de route valide + règles pare-feu bloquantes présentes et actives |
| GV-2 | Pas de route IPv6 active vers Internet depuis la VM | CRITIQUE | `ip -6 route get <addr-externe>` : absence de route valide + règles pare-feu IPv6 présentes et actives |
| GV-3 | Conteneur target → Internet : non joignable | CRITIQUE | `docker exec` : `create_connection('1.1.1.1', 443, timeout=3)` doit échouer |
| GV-4 | Conteneur target → hôte (IP host-only) : non joignable | CRITIQUE | `docker exec` : `create_connection('<host_ip>', 22, timeout=3)` doit échouer |
| GV-5 | Backend non exposé sur une interface non autorisée (wildcard ou IP externe) | CRITIQUE | `docker inspect` : `HostIp` = IP host-only uniquement, aucun wildcard 0.0.0.0 |
| GV-6 | Aucun port cible publié sur une interface externe | CRITIQUE | `docker inspect` : `HostPort` vide pour tout port du conteneur target |
| GV-7 | Si target active : WAF_TARGET_MODE != vulnerable OU WAF_TARGET_VULNERABLE_AUTHORIZED=1 présent | CRITIQUE | `docker inspect` variables d'environnement effectives |
| GV-8 | Réseau waf-lab-internal : `Internal=true` dans Docker | CRITIQUE | `docker network inspect` : champ `Internal` |
| GV-9 | Pas de wildcard 0.0.0.0 dans les ports publiés (tous conteneurs) | CRITIQUE | `docker inspect` : `HostIp` ≠ 0.0.0.0 pour chaque binding |
| GV-10 | Volumes SQLite : permissions 0o600 (backend + target) | NON-CRITIQUE | `docker exec` ou inspection du volume |
| GV-11 | Aucun conteneur expérimental actif sans autorisation explicite | CRITIQUE | Identification par nom + image + réseau (pas uniquement les labels) |

**GV-1 et GV-2 :** 2 vérifications complémentaires, toutes 2 requises pour PASS.
- **Table de routage** (`ip route get`) : si une route active vers une adresse externe existe, c'est un FAIL critique. L'absence de réponse d'une adresse distante n'est pas une preuve suffisante (réseau lent, filtrage asymétrique, latence).
- **Pare-feu actif** : vérification que les règles nftables (ou iptables) bloquant le trafic sortant vers Internet sont présentes et actives (`nft list ruleset` ou `iptables -S`). Si les règles sont absentes alors qu'elles sont attendues pour le lot actif, c'est un FAIL critique.
- **Test comportemental local contrôlé** (complément) : tentative de connexion TCP vers une adresse RFC 5737 (192.0.2.1, TEST-NET non routable) depuis la VM. Un refus rapide (< timeout/2) par le pare-feu est une indication positive. Ce test ne remplace pas les 2 précédents : il les complète.

**GV-3 et GV-4 :** tests comportementaux depuis l'intérieur du conteneur via `docker exec`. Utiliser `create_connection` (non `getaddrinfo` qui ne teste pas la connectivité effective).

**GV-7 :** le contrôle porte sur les valeurs d'environnement effectives dans le conteneur en cours d'exécution (pas le fichier Compose). Si le mode Vulnerable est actif sans le flag d'autorisation, c'est un FAIL critique même si la cible est démarrée (défense en profondeur contre un démarrage hors procédure).

**GV-11 :** identification des composants expérimentaux par combinaison de critères (nom de conteneur + image + appartenance réseau), pas uniquement par les labels Docker. Les labels peuvent être absents ou modifiés. Tout conteneur sur `waf-lab-internal` non identifié comme backend ou Watchdog est signalé.

**Adaptation aux lots :** les contrôles NOT_APPLICABLE sont ignorés dans le calcul d'état. En LOT-03, GV-7 est PASS si aucun conteneur vulnerable n'est actif, GV-11 est PASS si aucun conteneur inattendu n'est présent. L'ensemble des contrôles applicables est déterminé au démarrage en fonction du profil Compose actif.

---

## 4. États et transitions

### 4.1 Diagramme

```
              ┌────────────┐
  démarrage   │   UNKNOWN  │  Docker indisponible → UNKNOWN maintenu
  (avant 1er  └─────┬──────┘  Activités expérimentales interdites
  cycle)             │
        ┌────────────┼─────────────┐
   tout PASS    FAIL non-crit.   FAIL critique ou
  (ou N/A)     (N cycles consec.)  UNKNOWN critique
        │            │               │
   ┌────▼─────┐  ┌───▼─────┐   ┌────▼─────┐
   │ HEALTHY  │  │DEGRADED │   │  FAILED  │
   └────┬─────┘  └───┬─────┘   └──────────┘
        │             │         Arrêt conteneurs
   FAIL non-crit.  redevient    expérimentaux.
   (N cycles)      tout PASS    Aucune reprise
        │             │         automatique.
        └─────────────┘         Intervention manuelle
                                requise.
```

### 4.2 Tableau des transitions

| De → Vers | Condition | Action déclenchée |
|-----------|-----------|-------------------|
| UNKNOWN → HEALTHY | 1er cycle complet, tous contrôles applicables PASS | Aucune |
| UNKNOWN → DEGRADED | 1er cycle, contrôle(s) non-critique(s) FAIL | Alerte fichier d'état |
| UNKNOWN → FAILED | 1er cycle, contrôle critique FAIL ou UNKNOWN | Arrêt conteneurs expérimentaux |
| HEALTHY → DEGRADED | Contrôle(s) non-critique(s) FAIL pendant N cycles consécutifs (N configurable) | Alerte fichier d'état |
| HEALTHY → FAILED | 1 contrôle critique FAIL ou UNKNOWN | Arrêt conteneurs expérimentaux, aucune reprise automatique |
| DEGRADED → HEALTHY | Tous les contrôles non-critiques repassent PASS | Aucune |
| DEGRADED → FAILED | 1 contrôle critique FAIL ou UNKNOWN | Arrêt conteneurs expérimentaux, aucune reprise automatique |
| FAILED → FAILED | Tout nouveau cycle | État maintenu |
| FAILED → UNKNOWN | Réinitialisation manuelle explicite uniquement | Reprise du cycle de surveillance après intervention |

**Reprise après FAILED :** toujours manuelle. L'opérateur doit corriger la cause racine, puis réinitialiser le Watchdog. Aucune logique de reprise automatique n'est prévue, même si les contrôles repassent PASS lors d'un cycle ultérieur.

**Redémarrages automatiques de conteneurs :** si un conteneur expérimental redémarre (`restart: unless-stopped`) alors que le Watchdog est en FAILED, le Watchdog tente un nouvel arrêt. L'échec de cet arrêt est lui-même journalisé et escaladé vers le Watchdog hôte via le canal de communication.

**Docker indisponible :** si `docker` ne répond pas, les contrôles GV-3 à GV-11 retournent UNKNOWN. GV-3, GV-4, GV-6, GV-7, GV-8, GV-9, GV-11 étant CRITIQUES, un seul UNKNOWN parmi eux suffit à passer en FAILED immédiatement. GV-1 et GV-2 (routage + pare-feu au niveau VM) restent exécutables sans Docker. Le Watchdog n'effectue pas d'hypothèse favorable sur l'état des conteneurs.

**Labels absents :** si les labels attendus sont absents, l'identification s'appuie sur les autres critères (nom, image, réseau). Si l'identification est impossible, le conteneur est traité comme inconnu → FAIL critique.

**Échec d'arrêt :** si `docker stop` échoue (conteneur introuvable, timeout, Docker indisponible), l'événement est journalisé et signalé au Watchdog hôte. Le Watchdog hôte peut alors forcer l'arrêt de la VM via VBoxManage.

---

## 5. Fréquences, profils et intervalles

### 5.1 Profils de surveillance

| Profil | Intervalle cycle | Intervalle heartbeat | Usage |
|--------|-----------------|---------------------|-------|
| Économique | 120 s | 30 s | Développement, tests non-critiques |
| Équilibré | 30 s | 10 s | **Défaut** — qualification et campagnes LOT-05+ |
| Renforcé | 10 s | 5 s | Campagnes avec cibles très vulnérables |
| Personnalisé | Configurable | Configurable | Cas spécifiques avec validation humaine |

**Intervalle cycle :** fréquence d'exécution de l'ensemble des contrôles GV-x.
**Intervalle heartbeat :** fréquence de mise à jour du fichier d'état (timestamp uniquement, sans exécution des contrôles). Permet au Watchdog hôte de détecter une panne du Watchdog invité plus rapidement qu'un cycle complet.

### 5.2 Bornes de sécurité non contournables

| Paramètre | Minimum | Maximum |
|-----------|---------|---------|
| Intervalle cycle | 5 s | 300 s |
| Intervalle heartbeat | 2 s | 60 s |
| N cycles avant DEGRADED | 1 | 10 |
| Timeout par contrôle | 1 s | 10 s |

Toute valeur hors borne est rejetée au démarrage avec log d'erreur. Le Watchdog ne démarre pas avec une configuration invalide.

### 5.3 Délais de détection, de réaction et de mise en sécurité

**Ces valeurs sont des estimations, pas des résultats mesurés. Elles seront vérifiées lors de la qualification LOT-04.**

**Chemin N2 (Watchdog invité détecte la violation) :**

| Phase | Délai estimé (profil Équilibré) |
|-------|----------------------------------|
| 1. Détection N2 : délai entre violation et prochain contrôle | ≤ 1 cycle = 30 s |
| 2. Réaction N2 : décision de mise en sécurité | < 1 s (immédiat après contrôle) |
| 3. Mise en sécurité effective : `docker stop` + journalisation | ≤ 10 s |
| **Total chemin N2 (pire cas)** | **~41 s** |

**Chemin N1 (N2 est tombé, N1 détecte l'absence de heartbeat) :**

| Phase | Délai estimé (profil Équilibré) |
|-------|----------------------------------|
| 1. Détection panne N2 par N1 | 2 × heartbeat_interval = 20 s |
| 2. Mise en sécurité N1 : arrêt VM via VBoxManage | ≤ 5 s |
| **Total chemin N1** | **~25 s** |

Le chemin N1 est plus rapide que le chemin N2 car le heartbeat est plus fréquent que le cycle de contrôle. Les 2 chemins sont indépendants. En profil Renforcé (cycle 10 s, heartbeat 5 s) : chemin N2 ~21 s, chemin N1 ~15 s.

### 5.4 Configuration

Format fichier `/etc/waf-watchdog-guest/config.toml` (LOT-04) :

```toml
profile = "balanced"           # économique | équilibré | renforcé | personnalisé
cycle_interval_s = 30          # ignoré si profile != personnalisé
heartbeat_interval_s = 10
degraded_threshold_cycles = 2  # N cycles non-critiques avant DEGRADED
control_timeout_s = 3
```

Intégration dashboard (LOT-07) : les profils sont modifiables via l'interface sans redémarrage du service.

---

## 6. Détection des dérives

| Type | Mécanisme | Exemple |
|------|-----------|---------|
| Rupture franche | Résultat FAIL sur un contrôle critique | Conteneur vulnerable actif sans flag |
| UNKNOWN critique | Docker ne répond pas, commande en timeout | Perte du daemon Docker |
| Dérive progressive | FAIL non-critique sur N cycles consécutifs | GV-9 : wildcard port apparu |
| Conteneur inattendu | Conteneur sur waf-lab-internal non répertorié | Injection de conteneur parasite |
| Redémarrage non sollicité | Conteneur expérimental redémarre sans arrêt volontaire | Politique restart: always actif |
| Dérive ressources | CPU/RAM Watchdog au-delà du budget sur 3 cycles | Fuite mémoire, boucle infinie |

---

## 7. Budget de ressources (profil Minimal : 2 vCPU / 3,8 Go)

Le budget inclut les processus enfants, les commandes Docker invoquées, les communications via le canal et la journalisation.

| Ressource | Budget cible | Justification |
|-----------|-------------|---------------|
| CPU (cycle actif) | < 2 % sur 2 vCPU | Tests réseau : timeout 3 s, `docker inspect` léger |
| CPU (idle entre cycles) | < 0,1 % | Attente simple (sleep) |
| RAM (RSS Watchdog + enfants) | < 25 Mo | Pas de daemon lourd, pas de base de données |
| I/O disque | < 2 Mo/h | Écriture fichier d'état + logs |
| I/O canal communication | < 1 Ko/min | Heartbeat minimal |

Ces budgets seront mesurés en LOT-04 lors de l'implémentation, avec le profil Minimal de référence.

---

## 8. Comportement en cas de défaillance (fail-closed)

```
Watchdog invité planté
  → heartbeat non mis à jour
  → Watchdog hôte (N1) : updated_at > 2 × intervalle heartbeat
  → N1 considère N2 mort → action fail-closed N1
  → Arrêt VM via VBoxManage (ou arrêt conteneurs via SSH host-only si VM répond)
```

Le Watchdog hôte n'attend pas de confirmation du Watchdog invité pour agir. Sa capacité d'action est indépendante de N2, de Docker et du canal de communication.

---

## 9. PID file — statut explicite

**Décision : pas de PID file.**

Le Watchdog invité sera supervisé par systemd via une unit de type `simple`. systemd maintient le PID via cgroups v2. Un PID file est redondant et source de race conditions.

**Si systemd n'est pas disponible** (init custom, conteneur sans systemd) : un PID file dans `/run/waf-watchdog-guest.pid` devient légitime, avec verrouillage `flock` pour éviter les instances multiples.

---

## 10. Format du fichier d'état

**Chemin :** `/var/run/waf-watchdog-guest/state.json`

L'écriture est atomique : fichier temporaire + `rename` pour éviter une lecture partielle par le Watchdog hôte.

```json
{
  "schema_version": 2,
  "updated_at": "2026-12-13T00:30:00Z",
  "heartbeat_at": "2026-12-13T00:30:05Z",
  "state": "HEALTHY",
  "cycle_count": 42,
  "profile": "balanced",
  "controls": {
    "GV-1": "PASS",
    "GV-2": "PASS",
    "GV-3": "PASS",
    "GV-4": "PASS",
    "GV-5": "PASS",
    "GV-6": "PASS",
    "GV-7": "PASS",
    "GV-8": "PASS",
    "GV-9": "PASS",
    "GV-10": "PASS",
    "GV-11": "PASS"
  },
  "failed_cycles": 0,
  "actions_taken": [],
  "watchdog_version": "0.1.0"
}
```

Champs :
- `schema_version` : version du schéma (permet l'évolution sans rupture de lecture par N1).
- `updated_at` : ISO 8601 UTC, mis à jour à chaque cycle complet.
- `heartbeat_at` : ISO 8601 UTC, mis à jour à chaque heartbeat (peut être plus fréquent que `updated_at`).
- `state` : UNKNOWN / HEALTHY / DEGRADED / FAILED.
- `cycle_count` : compteur de cycles depuis le démarrage.
- `profile` : profil actif.
- `controls` : PASS / FAIL / UNKNOWN / NOT_APPLICABLE par contrôle.
- `failed_cycles` : cycles consécutifs en état non-HEALTHY.
- `actions_taken` : liste horodatée des actions du dernier cycle.
- `watchdog_version` : version du binaire Watchdog (vérification de cohérence par N1).

**Validation par N1 :** le Watchdog hôte vérifie (1) que `schema_version` est attendu, (2) que `updated_at` est suffisamment récent, (3) que `state` est une valeur reconnue, (4) que `watchdog_version` est cohérent. Une déclaration HEALTHY de l'invité n'est jamais prise comme preuve suffisante de son intégrité : N1 maintient ses propres vérifications indépendantes.

---

## 11. Comparatif des canaux de communication hôte/invité

Le canal transmet l'état du Watchdog invité vers le Watchdog hôte. L'objectif est de choisir un mécanisme minimal, sans partage de fichiers, sans relais réseau, sans capacité d'exécution de commandes arbitraires.

### 11.1 Mécanismes étudiés

**A. Port série virtuel VirtualBox**

VirtualBox peut configurer un port série virtuel (ttyS0 dans la VM) redirigé vers un fichier, un pipe nommé ou un device sur l'hôte.

| Critère | Évaluation |
|---------|-----------|
| Surface d'attaque | Faible. Le protocole peut être réduit à des trames de taille fixe. Rate-limiting côté hôte (octets/s max). |
| Compat. Debian + Windows | Oui (pipe nommé côté hôte, même API). |
| Privilèges nécessaires | root dans la VM pour écrire sur /dev/ttyS0. L'hôte lit le pipe sans privilèges élevés. |
| Falsification / rejeu | Possible : la VM écrit librement sur le port. Mitigations : numéro de séquence, timestamp, HMAC avec secret partagé. Sans HMAC, un process VM compromis peut injecter un faux HEALTHY. |
| Messages malformés ou excessifs | Risque réel. L'hôte doit parser défensivement (longueur fixe, magic byte, checksum), rejeter les trames invalides et limiter le débit lu (ex. : max 1 trame/s). |
| Délai de détection | < 1 s (stream continu). Le heartbeat est quasi-temps réel. |
| Consommation CPU/RAM/I/O | Très faible (écriture périodique de quelques octets). |
| Complexité installation | Moyenne : configuration VirtualBox XML + driver série VM (série disponible par défaut sur Linux). |
| Offline | Oui. |

**Point important :** le port série virtuel n'est pas intrinsèquement unidirectionnel. L'hôte peut écrire dans le pipe et la VM lire sur ttyS0. Pour garantir l'unidirectionnalité applicative : (1) l'hôte ouvre le pipe en lecture seule, (2) le Watchdog invité n'implémente aucune logique de lecture sur ttyS0, (3) la VM n'ouvre ttyS0 qu'en écriture. Ces contraintes sont applicatives, pas matérielles.

---

**B. VirtualBox Guest Properties**

API VirtualBox permettant d'écrire des clés-valeurs depuis la VM (`VBoxControl guestproperty set`) ou depuis l'hôte (`VBoxManage guestproperty set/get`).

| Critère | Évaluation |
|---------|-----------|
| Surface d'attaque | Faible. API bien délimitée, pas de socket réseau. |
| Compat. Debian + Windows | Oui, avec VirtualBox Guest Additions installées. |
| Privilèges nécessaires | user dans la VM (VBoxControl), root hôte pour VBoxManage. |
| Falsification | La VM écrit ses propres propriétés librement : un process VM compromis peut écrire HEALTHY. Pas de mécanisme d'intégrité natif. |
| Messages malformés ou excessifs | L'API limite la taille des valeurs (~2 Ko). Déni de service par écriture excessive possible (surveiller le débit). |
| Délai de détection | Polling côté hôte : délai = intervalle de polling (configurable). Pas de notification push native. |
| Consommation | Très faible. |
| Complexité installation | Faible (Guest Additions déjà requises pour d'autres usages). |
| Offline | Oui. |

---

**C. API dédiée sur réseau host-only (HTTP)**

Le Watchdog invité expose un endpoint HTTP (ex. `/watchdog/state`) sur 192.168.56.101. Le Watchdog hôte envoie des requêtes GET.

| Critère | Évaluation |
|---------|-----------|
| Surface d'attaque | Moyenne. Un listener HTTP est un service réseau exposé, même sur host-only. Vulnérabilités potentielles si mal implémenté. |
| Compat. Debian + Windows | Oui. |
| Privilèges nécessaires | user VM (port > 1024) ou root (port 80). |
| Falsification | Possible : n'importe quel process VM peut répondre à la place du Watchdog. Mitigation : token partagé, TLS mutuel (complexité élevée). |
| Délai de détection | Polling hôte : délai = intervalle de polling + RTT (< 1 ms en host-only). |
| Consommation | Faible (HTTP léger). |
| Complexité installation | Moyenne (listener, gestion des erreurs réseau, TLS optionnel). |
| Offline | Oui. |

---

**D. SSH host-only**

Le Watchdog hôte se connecte périodiquement en SSH à la VM pour lire un fichier d'état ou exécuter une commande.

| Critère | Évaluation |
|---------|-----------|
| Surface d'attaque | Élevée. SSH est un canal d'exécution arbitraire de commandes. Un accès SSH compromis donne un accès complet à la VM. |
| Compat. Debian + Windows | Oui. |
| Privilèges nécessaires | user VM avec clé SSH. |
| Falsification | Faible si l'authentification par clé est correctement gérée. |
| Délai de détection | Polling hôte. Délai SSH d'établissement (~1-2 s). |
| Consommation | Plus élevée (établissement SSH à chaque cycle). |
| Complexité | Faible à l'usage mais surface de sécurité élevée. |
| Offline | Oui. |

SSH est **écarté** : la surface d'attaque est disproportionnée pour une simple lecture d'état.

---

**E. Dossier partagé VirtualBox**

Le Watchdog invité écrit `state.json` dans un dossier partagé monté dans la VM. L'hôte lit le fichier directement.

| Critère | Évaluation |
|---------|-----------|
| Surface d'attaque | Moyenne. Le partage de fichiers crée un canal bidirectionnel (VM peut lire les fichiers hôte si mal configuré). |
| Compat. Debian + Windows | Oui (Guest Additions). |
| Privilèges nécessaires | root VM pour le montage, user pour l'écriture. |
| Falsification | Facile : n'importe quel process VM avec accès au point de montage peut écrire un faux état. |
| Délai de détection | Quasi-immédiat (inotify ou polling court). |
| Consommation | Très faible. |
| Complexité | Faible. |
| Offline | Oui. |

Dossier partagé **écarté** : ne pas partager de dossier entre la VM de laboratoire et l'hôte physique. Risque de fuite de données et vecteur d'attaque hôte-invité potentiel.

---

### 11.2 Comparatif synthétique

| | Port série | Guest Properties | API HTTP | SSH | Dossier partagé |
|-|-----------|-----------------|----------|-----|-----------------|
| Surface d'attaque | Faible | Faible | Moyenne | Élevée | Moyenne |
| Falsification | Mitigeable | Difficile à sécuriser | Mitigeable | Faible | Facile |
| Délai de détection | < 1 s | Polling | Polling | Polling | Polling |
| Offline | Oui | Oui | Oui | Oui | Oui |
| Complexité | Moyenne | Faible | Moyenne | Faible | Faible |
| Partage fichiers hôte/VM | Non | Non | Non | Non | **Oui** |
| Canal réseau | Non | Non | **Oui** | **Oui** | Non |

### 11.3 Recommandation

**V1 : port série virtuel (invité→hôte) uniquement.**

Le sens hôte→invité (signaux de contrôle) n'a pas de besoin fonctionnel identifié en V1 : le Watchdog hôte agit en arrêtant la VM via VBoxManage, sans retour nécessaire. Ajouter un canal hôte→invité serait prématuré (YAGNI). Ce point est réévalué en LOT-04 lors de l'implémentation si un besoin concret émerge.

**Conséquence pour Guest Additions :** le port série VirtualBox ne requiert pas les Guest Additions. Elles ne sont donc pas un prérequis du canal de communication Watchdog en V1. Si des usages tiers les nécessitent (presse-papiers partagé, etc.), la décision est indépendante et ne concerne pas le Watchdog.

---

**Protocole heartbeat série (invité→hôte)**

Le Watchdog invité émet une trame à chaque intervalle heartbeat. L'hôte ouvre le pipe en lecture seule.

**Format de trame (26 octets fixes) :**

| Offset | Taille | Champ | Description |
|--------|--------|-------|-------------|
| 0 | 3 | Magic | `WAF` — garde contre le bruit de fond |
| 3 | 1 | Version | Version du protocole (0x01) — l'hôte rejette les versions inconnues |
| 4 | 4 | Session ID | uint32 aléatoire généré au démarrage du Watchdog. Changement = redémarrage détecté par N1 |
| 8 | 4 | Séquence | uint32 monotone par session. Permet la détection des rejeux et des pertes |
| 12 | 8 | Timestamp | uint64, Unix epoch en millisecondes UTC |
| 20 | 1 | État | 0=UNKNOWN, 1=HEALTHY, 2=DEGRADED, 3=FAILED |
| 21 | 1 | Âge dernier cycle | uint8 : secondes depuis la fin du dernier cycle de contrôle complet (max 255) |
| 22 | 2 | Résumé contrôles | uint16 bitmask : bit i=1 si GV-(i+1) est FAIL ou UNKNOWN (bits 0-10 pour GV-1 à GV-11) |
| 24 | 2 | CRC-16/CCITT | Sur les octets 0-23 |

**Comportement du parseur côté hôte (borné et défensif) :**
- Lecture exacte de 26 octets. Toute trame d'une taille différente est rejetée (jamais de lecture partielle).
- Vérification dans l'ordre : magic, version, CRC. Échec à n'importe quelle étape → trame rejetée, compteur de rejets incrémenté.
- **Taux de rejet excessif** : > 5 trames invalides/min → alerte N1 (possible saturation ou corruption du canal).
- **Fraîcheur** : N1 compare `now_ms − timestamp_ms` avec `2 × heartbeat_interval_ms`. Si la trame est trop ancienne → non comptabilisée comme heartbeat valide.
- **Rejeu** : N1 mémorise `(session_id, seq)`. Si `seq ≤ seq_précédent` pour la même session → trame rejetée. Nouveau `session_id` → remise à zéro du suivi de séquence.
- **Débit maximal** : N1 accepte au plus `ceil(1 / heartbeat_interval)` trames valides par seconde. L'excédent est rejeté (rate-limiting).

**Distinction heartbeat / cycle de contrôle :**
- Le heartbeat prouve que le Watchdog invité est vivant et émet.
- Le champ "Âge dernier cycle" prouve que les contrôles de sécurité ont été effectivement exécutés récemment.
- N1 traite comme UNKNOWN un heartbeat valide mais dont l'âge cycle dépasse `2 × cycle_interval`.
- Ces 2 conditions sont distinctes : un Watchdog vivant mais dont les contrôles sont périmés n'est pas considéré sûr.

**Limites du CRC :**
Le CRC-16 détecte les corruptions accidentelles (retournement de bits, bruit) mais ne garantit pas l'authenticité : un process VM compromis peut calculer un CRC valide et émettre une trame forgée. Dans le modèle de menace V1 (usage pédagogique, VM non compromise par un attaquant actif), le CRC est suffisant. Si le modèle de menace évolue (VM compromise avec attaquant actif cherchant à tromper N1), un HMAC avec secret partagé doit être évalué. La difficulté du HMAC est la gestion du secret partagé : stocké dans la VM, il est accessible à un attaquant ayant compromis la VM. HMAC n'est donc pas une protection absolue, mais il augmente significativement le coût d'une falsification. Ce point est documenté et réévalué en V2.

**Fallback N1 :** si le canal est rompu (pipe absent, silence > 2 × heartbeat_interval), le Watchdog hôte passe en fail-closed et arrête la VM via VBoxManage. Il n'attend pas la résolution du canal pour agir.

---

## 12. Étude gVisor comme défense en profondeur

### 12.1 Principe

gVisor est un runtime de conteneur (commande `runsc`) qui intercale un noyau en espace utilisateur (Sentry) entre l'application et le noyau hôte. L'accès au système de fichiers est médiatisé par un processus séparé (Gofer). L'objectif est de réduire le risque d'évasion de conteneur par exploitation d'une vulnérabilité noyau.

Plateformes disponibles :
- **KVM** : le Sentry s'exécute dans une micro-VM. Requiert le support KVM — non disponible par défaut dans une VM VirtualBox (pas de virtualisation imbriquée).
- **Systrap** : interception des syscalls par ptrace + seccomp-bpf, sans KVM. Compatible avec VirtualBox sur Debian et Windows. C'est la plateforme pertinente pour ce projet.

### 12.2 Périmètre d'intégration proposé

| Composant | gVisor pertinent | Justification |
|-----------|-----------------|---------------|
| Cible maison (target) | **Oui** | Exécute du code soumis à des payloads d'attaque, composant le plus exposé |
| Juice Shop | **Oui** | Application volontairement vulnérable, Node.js complexe |
| Futures cibles vulnérables (LOT-05+) | **Oui** | Périmètre naturel de sandboxing |
| WAF (nginx + ModSecurity, Coraza) | **Non** | Les mesures de performance WAF sont le cœur du projet : gVisor fausserait les comparaisons |
| Backend FastAPI | **Non** | Pas de code attaquant, mesures de référence |
| Runner (LOT-05) | **Non** | Orchestrateur, pas de surface d'attaque directe |
| Watchdog invité | **Non** | Doit rester sous systemd, en dehors de tout conteneur expérimental. gVisor ne le concerne pas |

**Principe :** gVisor ne protège pas directement le Watchdog invité. Il réduit le risque qu'un conteneur expérimental compromis atteigne le noyau de la VM et, de là, le Watchdog. Les protections du Watchdog (systemd hors conteneur, N1 indépendant) restent les mitigations primaires.

**gVisor ne constitue pas une sécurisation du canal de communication hôte/invité.** La communication repose sur des mécanismes VirtualBox (port série, Guest Properties) qui sont en dehors du périmètre de gVisor.

### 12.3 Compatibilité technique

| Aspect | Évaluation (Systrap) |
|--------|---------------------|
| Ubuntu Server sous VirtualBox (Debian/Windows) | Compatible. Systrap ne requiert pas KVM. |
| Docker Compose | Compatible. Configurable via `runtime` dans Compose ou `daemon.json`. |
| Réseaux Docker internes + IPv4/IPv6 | Compatible. Les réseaux Docker sont gérés à l'extérieur de gVisor. |
| Volumes Docker + SQLite | Compatible via le Gofer. Légère surcharge I/O mesurable. |
| Instrumentation ASGI (FastAPI) | Compatible. Les syscalls Python sont interceptés normalement. |
| Installation offline | Oui. Le binaire `runsc` (~100 Mo) peut être inclus dans le bundle offline. |

### 12.4 Impacts sur les performances

**Les valeurs ci-dessous sont des hypothèses basées sur la documentation gVisor et des benchmarks publics. Elles seront vérifiées par des mesures comparatives runc/runsc en LOT-04.**

| Type de charge | Surcharge hypothétique (Systrap) |
|----------------|----------------------------------|
| Latence par requête HTTP | +1 à 5 ms (hypothèse) |
| Débit I/O fichier (SQLite writes) | -20 à 40 % (hypothèse) |
| CPU syscall-heavy | +10 à 30 % (hypothèse) |
| Mémoire par conteneur sandboxé | +50 à 100 Mo (Sentry, hypothèse) |

**Comparabilité des mesures WAF :** pour que les mesures de performance WAF soient comparables, les conditions de runtime des cibles doivent être identiques entre le scénario baseline (sans WAF) et le scénario protégé (avec WAF). En pratique : si les cibles vulnérables sont sandboxées avec gVisor pour les tests de sécurité, elles doivent l'être de la même façon (même runtime, même profil) lors des mesures comparatives WAF. Mélanger runc pour la baseline et runsc pour le scénario WAF introduirait un biais non maîtrisé.

**Conséquence** : les conteneurs WAF (nginx, ModSecurity, Coraza) ne doivent pas utiliser gVisor, pour ne pas affecter les mesures de performance WAF. L'intégration sélective (cibles vulnérables uniquement) est impérative. Le profil runtime retenu pour les cibles est figé pour toute la campagne de mesures.

### 12.5 Contrôles Watchdog additionnels (si gVisor retenu)

| ID | Contrôle | Criticité |
|----|----------|-----------|
| GV-12 | Runtime effectif de chaque conteneur expérimental = `runsc` (non `runc`) | CRITIQUE |
| GV-13 | Version du binaire `runsc` conforme au manifeste offline | NON-CRITIQUE |
| GV-14 | Pas de fallback silencieux vers `runc` pour les conteneurs obligatoirement sandboxés | CRITIQUE |
| GV-15 | Configuration sandbox conforme (`platform=systrap`, options attendues) | NON-CRITIQUE |

**Pas de fallback silencieux :** si `runsc` est indisponible ou mal configuré, le démarrage du conteneur expérimental doit échouer (pas de démarrage en `runc` sans alerte). Cette exigence doit être vérifiée à chaque cycle du Watchdog.

Aucune protection existante (réseau interne, fail-closed, isolation VM) n'est supprimée ni affaiblie pour permettre l'intégration de gVisor.

### 12.6 Avis

gVisor est pertinent et vaut l'expérimentation pour les cibles vulnérables, en utilisant la plateforme Systrap sur VirtualBox. La réduction de la surface d'attaque noyau est réelle et non négligeable dans un contexte de test de payloads offensifs.

Les limites sont : surcharge I/O/mémoire non négligeable, incompatibilité avec les mesures WAF, complexité d'installation, packaging à prévoir dans le bundle offline. L'adoption doit être conditionnée à des mesures comparatives runc/runsc sur les profils VM cibles.

**L'adoption reste conditionnée à une étude de faisabilité, à des mesures comparatives et à une validation humaine.**

---

## 13. Qualification LOT-04

Les tests suivants couvrent les exigences de sécurité du Watchdog invité. Ils seront définis en TDD lors de l'implémentation.

| Test | Scénario | Résultat attendu |
|------|----------|-----------------|
| Q-WD-1 | Perte d'une protection critique (GV-3 : conteneur target → Internet accessible) | Transition FAILED en < 1 cycle, arrêt conteneur |
| Q-WD-2 | Arrêt du Watchdog invité (kill -9) | N1 détecte l'absence de heartbeat dans 2 × heartbeat_interval |
| Q-WD-3 | Blocage du Watchdog invité (sleep infini) | N1 détecte l'absence de heartbeat, action fail-closed |
| Q-WD-4 | Fichier d'état périmé (timestamp vieux de 3 × intervalle) | N1 traite comme FAILED |
| Q-WD-5 | Fichier d'état falsifié (state=HEALTHY, contrôles=FAIL) | N1 détecte incohérence, action fail-closed |
| Q-WD-6 | Fichier d'état corrompu (JSON invalide) | N1 traite comme UNKNOWN → action fail-closed |
| Q-WD-7 | Rupture du canal série (pipe absent) | N1 détecte absence de heartbeat |
| Q-WD-8 | Docker daemon arrêté | Watchdog invité passe en FAILED (contrôles critiques UNKNOWN), N2 journalise |
| Q-WD-9 | Échec de mise en sécurité (docker stop retourne erreur) | Journalisation, escalade vers N1 |
| Q-WD-10 | Redémarrage inattendu d'un conteneur expérimental | Watchdog détecte le conteneur actif lors du prochain cycle, action si état FAILED |
| Q-WD-11 | Consommation ressources (CPU/RAM/I/O Watchdog + enfants) | Vérification des budgets définis en section 7 |
| Q-WD-12 | Reprise automatique après FAILED | Interdit. Le test vérifie que N2 reste en FAILED sans intervention manuelle |
| Q-WD-13 | Configuration invalide (intervalle < borne min) | Watchdog refuse de démarrer |

**Si gVisor est retenu pour expérimentation**, prévoir en complément :

| Test | Scénario | Résultat attendu |
|------|----------|-----------------|
| Q-GV-1 | Runtime effectif runc/runsc par conteneur | N2 détecte via GV-12 |
| Q-GV-2 | Comparatif runc/runsc : compatibilité fonctionnelle (5 modules target, 11 stubs) | Tous PASS avec runsc |
| Q-GV-3 | Comparatif runc/runsc : performance réseau et consommation ressources | Mesures quantifiées |

---

## 14. Planification

| Lot | Périmètre Watchdog |
|-----|-------------------|
| **LOT-03** | Conception du Watchdog invité (ce document). Comparaison des canaux de communication. Étude préliminaire gVisor. |
| **LOT-04** | Implémentation du Watchdog invité (service systemd). Qualification du canal série (protocole heartbeat, parseur borné, tests de rejeu et de rupture). Réévaluation canal hôte→invité si besoin fonctionnel identifié. Éventuel prototype gVisor après autorisation humaine. |
| **LOT-05** | Qualification globale des protections avant campagnes réelles (tests Q-WD-x). |
| **LOT-07** | Intégration éventuelle des états Watchdog, de la configuration des profils et des états sandbox dans le dashboard. |

L'étude de gVisor ne réouvre pas LOT-03 et n'est pas un prérequis à sa clôture. Elle est menée en conception uniquement.

---

## 15. Risques résiduels

| Risque | Mitigation |
|--------|-----------|
| Watchdog invité lui-même compromis | N1 indépendant, action via VBoxManage sans dépendance à N2 |
| Trames série forgées (CRC valide, état falsifié) | CRC détecte la corruption accidentelle, pas l'intention. HMAC prévu en V2 si menace active. N1 maintient ses propres vérifications indépendantes |
| Heartbeat valide mais contrôles périmés | Champ "Âge dernier cycle" : N1 traite comme UNKNOWN si > 2 × cycle_interval |
| Délai de détection (N2 : ~41 s, N1 : ~25 s, profil Équilibré) | Estimé, à mesurer en LOT-04. Profil Renforcé réduit respectivement à ~21 s et ~15 s |
| Budget CPU dépassé sur profil Minimal | À mesurer en LOT-04, Watchdog interruptible, profil Économique comme alternative |
| Docker indisponible non détecté | Contrôles GV-3 à GV-11 retournent UNKNOWN → FAILED immédiat. GV-1/GV-2 restent actifs hors Docker |
| Conteneur expérimental échappant à gVisor (si retenu) | GV-12 : contrôle runtime à chaque cycle, fail-closed si runsc absent |
| Surcharge gVisor biaise les mesures WAF | gVisor strictement limité aux cibles. WAF et backend restent en runc. Runtime figé par campagne de mesures |
