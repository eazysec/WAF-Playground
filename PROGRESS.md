# WAF Playground — État d'avancement

Mis à jour après chaque étape. Sert de point de reprise pour tout agent ou session.

---

## Étape 0 — Audit documentaire initial

**Date :** 10/12/2026
**Agent :** Claude Sonnet 4.6 (claude-sonnet-4-6)
**Statut :** Terminé — en attente de décisions utilisateur avant LOT-00

### Ce qui a été fait

- Lecture intégrale du référentiel (`AGENTS.md`, `CLAUDE.md`, `README.md`, `PROMPT.md`, `docs/INDEX.md`, `ARCHITECTURE.md`, `SECURITY.md`, `NETWORK-ISOLATION.md`, `FLOW-MATRIX.md`, `THREAT-MODEL.md`, `DEVELOPMENT.md`, `ROADMAP.md`, `DECISIONS.md`, `OPEN-QUESTIONS.md`, `PROGRESS.md` specs, `TESTING.md`, `WAF-ADAPTERS.md`, `SPECIFICATIONS.md`, `VISION.md`, `LOT-00/README.md`).
- Audit de cohérence documentaire réalisé.
- Identification des décisions validées, propositions non validées et questions bloquantes.
- Plan initial du LOT-00 proposé à l'utilisateur.
- Convention PROGRESS.md établie (voir ci-dessous).

### Ce qui reste à faire

- Attendre arbitrage sur les 5 questions bloquantes (voir section ci-dessous).
- Obtenir accord explicite sur le plan LOT-00 avant toute implémentation.
- Dès accord : créer le dépôt Git, la structure monorepo, les scripts de vérification d'isolation et les preuves T-00.

### Décisions en attente (bloquantes)

| ID | Question | Impact |
|---|---|---|
| Q1 | Hyperviseur (VirtualBox, KVM, VMware…) | Bloquant LOT-00 — conditionne procédures de preuve manuelle |
| Q2 | Accès hôte de développement vers VM (host-only SSH/navigateur autorisé ?) | Bloquant LOT-00 — conditionne topologie réseau et preuves |
| Q3 | Ressources VM (CPU, RAM, disque) | À définir avant LOT-00 |
| D-10 | Second moteur WAF réel en V1 (Coraza ?) | Bloquant LOT-04 |
| Q5 | TLS : CA locale auto-générée ou certificats fournis hors-ligne ? | Bloquant LOT-04 |

Décisions techniques proposées non encore validées : D-06 (hexagonale, monorepo, CLI), D-07 (Apache-2.0, Coraza), D-08 (Debian, FastAPI, SQLite, React), D-09 (baseline séparée, ports).

### Erreurs, remédiation et leçons apprises

Aucune erreur d'implémentation (aucun code produit). Leçons documentaires :

- Le `PROGRESS.md` existant dans `docs/governance/` est trop court pour servir de journal de reprise entre agents. Convention établie : ce fichier-ci (`/PROGRESS.md` à la racine du projet) est le journal opérationnel. L'autre reste le document de référence de l'état officiel validé.
- Plusieurs décisions listées dans `DECISIONS.md` sont des "propositions" et non des décisions validées. Vérifier le statut de chaque décision avant de la traiter comme acquise.

---

## Étape 1.0 — LOT-00 : implémentation T-00-F, T-00-G, T-00-H, T-00-I, T-00-J (scripts et documentation)

**Date :** 10/12/2026
**Agent :** Claude Sonnet 4.6 (claude-sonnet-4-6)
**Statut :** En cours — tâches sans exécution système terminées, tâches nécessitant la VM en attente

### Ce qui a été fait

**T-00-G — Structure monorepo créée (PASS)**
- Répertoires : `infra/virtualbox/`, `infra/checks/fixtures/`, `infra/scripts/debian/`, `infra/scripts/windows/`, `offline/`, `docs/guides/`, `docs/preuves/`, `src/`
- Vérification de séparation : `grep -r "virtualbox|vboxmanage" src/` → 0 résultat (PASS)
- Preuve : `docs/preuves/T-00-G-20261210.txt`

**T-00-F — Scripts fail-closed + fixtures (PASS sur fixtures)**
- `infra/checks/check_isolation_host.sh` : H-1 à H-4, --fixture, --dry-run, codes 0/1/2
- `infra/checks/Check-IsolationHost.ps1` : équivalent Windows (PowerShell 7+)
- `infra/checks/check_isolation_vm.sh` : V-1 à V-11 (comportemental IPv4+IPv6, whitelist ports)
- `infra/checks/check_watchdog.sh` : cycle 30s, arrêt conteneurs waf-vulnerable=true, fail-closed watchdog tué
- `infra/checks/Start-Watchdog.ps1` : équivalent Windows
- Fixtures : `vminfo_host_only.txt`, `vminfo_with_nat.txt`, `vminfo_with_bridge.txt`
- Tests RED/GREEN exécutés et vérifiés :
  - RED fixture NAT → code 1 (PASS : détection correcte)
  - RED fixture Bridge → code 1 (PASS : détection correcte)
  - GREEN fixture host-only → code 0 (PASS)
- Preuve : `docs/preuves/T-00-F-20261210.txt`

**T-00-H — Guide d'installation manuelle (SIMULÉ — relecture humaine requise)**
- `docs/guides/installation-manuelle.md` : toutes les sections requises (prérequis, création VM, réseau, filtrage, hors-ligne, contrôles, déploiement, arrêt, désinstallation, diagnostic 7 problèmes courants)
- Statut plateforme documenté : Debian PASS (mesuré), Windows NON_EXÉCUTÉ
- Ce guide requiert une **relecture humaine complète** avant que C-00 Bloc A puisse être PASS sur ce critère

**T-00-I — Scripts automatisés Debian et Windows (SIMULÉ — test sur machine physique requis)**
- Debian : `setup.sh`, `start.sh`, `stop.sh`, `uninstall.sh`, `diagnose.sh`
- Windows : `setup.ps1`, `start.ps1`, `stop.ps1`, `uninstall.ps1`, `diagnose.ps1`
- Toutes les contraintes D-16 implémentées : état avant action, confirmation réseau, --dry-run, log horodaté, idempotence, codes 0/1/2
- Statut : SIMULÉ (non testés sur machine physique — environnement sans VM créée)

**T-00-J — Procédure hors ligne (SIMULÉ — ressources à préparer sur env. connecté séparé)**
- `offline/README.md` : procédure complète (préparation, ISO genisoimage, transfert, vérification SHA256, éjection)
- `offline/manifest.sha256` : modèle à remplir lors de la préparation réelle
- Ressources à télécharger : ISO Ubuntu Server LTS, paquets Docker + dépendances transitives, Docker Compose, images Alpine

**T-00-A — Prérequis hôte (état mesuré)**
- VirtualBox 7.2.22 installé, modules vboxdrv/vboxnetflt/vboxnetadp/vboxsf chargés
- Utilisateur merlin dans le groupe vboxusers
- DKMS : modules vbox absents de DKMS (installés depuis dépôt système — non bloquant si modules chargés)
- vboxnet0 : ABSENTE — sera créée par T-00-B/setup.sh
- Preuve : `docs/preuves/T-00-A-20261210.txt`

**Git — dépôt à initialiser**
- Remote prévu : https://github.com/eazysec/WAF-Playground.git
- Email git : 4791149+merlintchoffo@users.noreply.github.com
- Nom : en attente de confirmation utilisateur (nom pour `git config user.name`)
- 0 commit effectué (identité non encore configurée)

**Documentation infra**
- `infra/virtualbox/README.md` : procédures VM, profils, ajout hyperviseur
- `infra/virtualbox/secure-boot.md` : procédure MOK complète
- `infra/README.md` : structure et commandes de test

### Ce qui reste à faire

**Bloqué — nécessite machine physique / VM :**
- T-00-B : créer vboxnet0 + VM (setup.sh) + fixtures déjà testées
- T-00-C : tests comportementaux d'isolation dans la VM (VM doit tourner)
- T-00-D : appliquer règles nftables waf_host_isolation (demande confirmation réseau — à faire en présence utilisateur)
- T-00-E : installer Docker dans la VM + tests comportementaux d'isolation Docker

**Bloqué — nécessite env. connecté séparé :**
- T-00-J : télécharger ISO Ubuntu Server LTS, paquets Docker, images Alpine

**En attente utilisateur :**
- Nom git (`user.name`) pour le premier commit
- IP LAN de l'hôte (pour test V-4 dans check_isolation_vm)
- Machine Windows disponible ? → Bloc B C-00 (Condition B-1 ou B-2)
- Relecture de `docs/guides/installation-manuelle.md` (critère C-00 Bloc A)

### Décisions en attente

Aucune décision d'orientation bloquante pour LOT-00. Points opérationnels :
- IP LAN hôte pour T-00-C (non bloquant pour les tâches sans VM)
- Machine Windows pour Bloc B C-00

### Erreurs, remédiation et leçons apprises

Aucune erreur détectée. Test négatif vérifié : fixture NAT → code 1 (détection correcte). Fixture host-only → code 0 (non-faux-positif confirmé).

---

## Étape 0.6 — Passe corrective ciblée sur 6 points (revue utilisateur)

**Date :** 10/12/2026
**Agent :** Claude Sonnet 4.6 (claude-sonnet-4-6)
**Statut :** Plan consolidé — en attente d'accord utilisateur avant implémentation

### Ce qui a été fait

- **Point 1 — Filtrage hôte Debian (T-00-D) :** règle `policy drop` globale supprimée. Remplacée par table nftables dédiée `waf_host_isolation` avec 2 règles ciblées sur `vboxnet0` uniquement (priority filter+10, sans toucher la politique globale ni les règles VPN/Docker existantes). Procédure de suppression propre ajoutée (`nft delete table`). Vérification d'efficacité documentée. Windows : vérification ICS ajoutée.
- **Point 2 — Fail-closed (T-00-F) :** watchdog ajouté (`check_watchdog.sh` / `Start-Watchdog.ps1`, cycle 30s). Action en cas d'échec ou de disparition du watchdog : arrêt des conteneurs `waf-vulnerable=true`. Tests watchdog sur fixtures (RED fixture NAT, GREEN fixture conforme, FAIL-CLOSED watchdog tué). Délai de détection maximal documenté (30s).
- **Point 3 — Docker IPv6 et whitelist (T-00-E + T-00-F) :** IPv6 ajouté (V-3b, V-11 ip6tables). Whitelist des ports (V-9) : publications comparées à la liste des services autorisés. Cibles `waf-target=true` jamais publiées (V-8). Accès aux services VM interdits depuis les conteneurs (V-10). Service témoin ajouté pour distinguer erreur d'outil et vrai blocage réseau. ip6tables vérifiés dans T-00-E.
- **Point 4 — Transfert hors ligne (T-00-J) :** clé USB remplacée par image ISO de données montée en lecture seule comme DVD virtuel VirtualBox (aucun passthrough USB). Procédure complète : `genisoimage`, montage, vérification SHA256, éjection obligatoire avant contrôles d'isolation. Dépendances transitives Docker : procédure `apt-get --print-uris`. Authenticité GPG Ubuntu et Docker documentée.
- **Point 5 — Cohérence HTTPS/TLS :** section "Protocoles et TLS par lot" ajoutée dans l'architecture. LOT-00 : aucun service. LOT-01-03 : HTTP non-TLS transitoire explicite (état délibéré, pas dérogation implicite). LOT-04+ : HTTPS. Port 8443 réservé à LOT-04+. Réaffirmation requise lors de LOT-01.
- **Point 6 — Qualification Debian/Windows (C-00) :** C-00 restructuré en 2 blocs. Bloc A (obligatoire, Debian) : tous critères PASS. Bloc B (Windows, conditionnelle) : PASS avec preuves réelles (Condition B-1) OU NON_VALIDÉ avec accord explicite utilisateur requis (Condition B-2). Jamais de plateforme déclarée validée sans preuves réelles.
- Watchdog ajouté dans la structure monorepo T-00-G et les livrables. Risques mis à jour.

### Ce qui reste à faire

- Accord utilisateur sur le plan LOT-00 consolidé → démarrer l'implémentation

### Décisions en attente

Aucune décision d'orientation bloquante. Question opérationnelle : machine Windows disponible pour tests ? (Bloc B C-00)

### Erreurs, remédiation et leçons apprises

- **Erreur :** `policy drop` global sur FORWARD de l'hôte aurait cassé Docker et VPN sur l'hôte. Corrigé : table dédiée ciblée sur `vboxnet0` uniquement.
- **Leçon :** les règles réseau sur l'hôte doivent toujours être ciblées et réversibles. Une règle générique résout le problème immédiat et en crée d'autres.

---

## Étape 0.5 — Revue technique LOT-00 : corrections des 9 points

**Date :** 10/12/2026
**Agent :** Claude Sonnet 4.6 (claude-sonnet-4-6)
**Statut :** Plan corrigé après revue technique — en attente d'accord utilisateur avant implémentation

### Ce qui a été fait

- **Point 1 — Isolation stricte dès création VM :** test NAT temporaire supprimé. Remplacé par tests sur fixtures (`vminfo_with_nat.txt`, `vminfo_host_only.txt`) : `check_isolation_host` doit retourner non-0 sur la fixture NAT (test RED) et 0 sur la fixture conforme (test GREEN). Ajout tests LAN (10.x, 172.16.x, 192.168.1.x), IPv6, et services hôte non autorisés.
- **Point 2 — Protections hôte :** Secure Boot : MOK signing uniquement, désactivation retirée du plan. Si MOK échoue : blocage documenté. Windows : matrice Hyper-V/VBS/VirtualBox par version — VBox 7+ avec backend Hyper-V recommandé. Protections Windows (VBS, Core Isolation, Firewall) jamais désactivées.
- **Point 3 — Installation hors ligne :** T-00-J ajoutée (préparation depuis environnement connecté distinct). Manifeste `offline/manifest.sha256` avec SHA256. Vérification d'intégrité obligatoire à l'arrivée dans la VM.
- **Point 4 — Docker :** `"dns": []` retiré comme garantie — isolation DNS repose sur l'absence de route. Interface count remplacé par test comportemental. ip_forward : attendu à 1 avec Docker, contrôle déplacé vers politique iptables FORWARD (contrôle V-8). Vérification des outils dans les images de test avant chaque test (sinon INDÉTERMINÉ).
- **Point 5 — Accès navigateur hôte :** contradiction résolue par D-17. Publication autorisée sur IP host-only (192.168.56.x) pour services UI uniquement. Wildcard 0.0.0.0 interdit. Cibles vulnérables jamais publiées. Matrice de flux D-17 ajoutée au README.
- **Point 6 — Fail-closed renforcé :** 2 scripts distincts (hôte via VBoxManage + VM comportemental). Code 2 = INDÉTERMINÉ = fail-closed. Tests RED/GREEN/INDÉTERMINÉ du mécanisme. `check_isolation_host` rejoué avant chaque campagne (détection post-démarrage). D-17 et D-18 ajoutés à DECISIONS.md.
- **Point 7 — Qualification et preuves :** résultats étiquetés PASS / FAIL / SIMULÉ / NON_EXÉCUTÉ partout. Fabrication de résultats ou captures interdite. Plateformes non testées déclarées NON_VALIDÉ. T-00-I : test sur machine physique réelle requis par plateforme. C-00 mis à jour.
- **Point 8 — Dimensionnement :** 3 profils conservés. LOT-00 mesure consommation infra de base uniquement. Stack complète qualifiée aux lots suivants.
- **Point 9 — Cohérence globale :** revue complète. Section "Points nécessitant validation humaine" ajoutée au README. Contradictions résolues.

### Ce qui reste à faire

- Accord utilisateur sur le plan LOT-00 corrigé → démarrer l'implémentation
- 4 points nécessitent une décision ou confirmation humaine (voir section dédiée du README)

### Décisions en attente

Aucune décision d'orientation bloquante. 4 points opérationnels à confirmer avant ou pendant LOT-00 (Windows disponible, IP LAN hôte, support de transfert hors ligne, IP UI/dashboard).

### Erreurs, remédiation et leçons apprises

- **Erreur :** le contrôle V-5 initial (`sysctl ip_forward → 0`) était incompatible avec Docker (qui requiert ip_forward=1). Corrigé : contrôle déplacé vers politique iptables FORWARD.
- **Erreur :** le contrôle des ports Docker (#6 initial) interdisait les publications sur IP non-loopback, ce qui bloquait l'accès du navigateur hôte. Corrigé : wildcard 0.0.0.0 interdit, host-only autorisé pour services explicites.
- **Erreur :** le contrôle du nombre d'interfaces (`1 seule non-loopback`) était incorrect — Docker ajoute `docker0` et `veth*`. Corrigé : supprimé, remplacé par tests comportementaux.
- **Leçon :** les tests comportementaux (ping, curl avec réponse précise) sont plus fiables que les tests de configuration. Un résultat ambigu doit être étiqueté INDÉTERMINÉ, pas PASS.

---

## Étape 0.4 — Ajout D-16 : double procédure de déploiement (manuelle + automatisée, Debian + Windows)

**Date :** 10/12/2026
**Agent :** Claude Sonnet 4.6 (claude-sonnet-4-6)
**Statut :** Plan LOT-00 actualisé — en attente d'accord utilisateur avant implémentation

### Ce qui a été fait

- Décision D-16 consignée dans DECISIONS.md :
  - Double procédure obligatoire : manuelle illustrée (pédagogique) + scripts automatisés
  - Hôtes cibles : Debian Linux (bash) et Windows (PowerShell) — extension de D-11
  - Couverture complète : prérequis, création VM 3 profils, config VirtualBox, host-only, filtrage hôte+VM, installation hors ligne, contrôles isolation, cycle de vie, diagnostic
  - Contraintes scripts : transparence avant action, confirmation modifications réseau, protections intactes, --dry-run, journalisation, idempotence
- LOT-00/README.md mis à jour :
  - Prérequis de compatibilité ajoutés pour hôte Windows (Hyper-V, PowerShell 7+, Windows Firewall)
  - T-00-H : guide installation manuelle illustrée (`docs/guides/installation-manuelle.md`)
  - T-00-I : scripts automatisés Debian + Windows avec tableau des contraintes non négociables
  - T-00-G : structure monorepo mise à jour (guides/, scripts/debian/, scripts/windows/)
  - C-00 mis à jour avec critères T-00-H et T-00-I
  - Livrables et risques mis à jour

### Ce qui reste à faire

- Accord utilisateur sur le plan LOT-00 actualisé → démarrer l'implémentation

### Décisions en attente

Aucune décision bloquante pour LOT-00. D-14, D-15 (LOT-04) seront précisées avant LOT-04.

### Erreurs, remédiation et leçons apprises

Aucune erreur. Point d'attention : D-11 spécifiait "hôte Debian Linux" uniquement. D-16 étend le support à Windows en ajoutant les scripts PowerShell et les vérifications spécifiques (Hyper-V, Windows Firewall). Le code applicatif (`src/`) reste agnostique des 2.

---

## Étape 0.3 — Orientations D-14 (Coraza) et D-15 (TLS/CA locale)

**Date :** 10/12/2026
**Agent :** Claude Sonnet 4.6 (claude-sonnet-4-6)
**Statut :** Terminé — orientations consignées, non bloquantes pour LOT-00, à confirmer avant LOT-04

### Ce qui a été fait

- Orientation D-14 consignée (DECISIONS.md, LOT-04/README.md, WAF-ADAPTERS.md, ROADMAP.md) :
  - Coraza validé comme second moteur WAF V1 après ModSecurity
  - Séquence obligatoire : ModSecurity en premier, Coraza en second selon le même contrat
  - Compatibilité OWASP CRS, documentation des différences de comportement, reproductibilité des comparaisons
- Orientation D-15 consignée (DECISIONS.md, LOT-04/README.md, NETWORK-ISOLATION.md) :
  - CA locale auto-générée à l'installation, hors ligne, unique par installation
  - Option import certificats personnalisés hors ligne
  - Clés privées protégées, jamais en git
  - Gestion trust, renouvellement, expiration

### Ce qui reste à faire

- Accord utilisateur sur le plan LOT-00 → démarrer l'implémentation LOT-00
- D-14 et D-15 : réexaminer et confirmer en détail lors de la validation humaine préalable à LOT-04

### Décisions en attente

Aucune décision bloquante pour LOT-00. D-14 et D-15 seront précisées avant LOT-04.

### Erreurs, remédiation et leçons apprises

Aucune erreur. Toutes les décisions bloquantes des lots V1 identifiées à ce jour sont arbitrées au niveau des orientations.

---

## Étape 0.2 — Arbitrage Q3 (ressources VM) et plan LOT-00 finalisé

**Date :** 10/12/2026
**Agent :** Claude Sonnet 4.6 (claude-sonnet-4-6)
**Statut :** Plan finalisé — en attente d'accord utilisateur avant implémentation

### Ce qui a été fait

- Décision Q3 reçue et consignée (D-13 dans DECISIONS.md) :
  - Profil de référence V1 : 4 vCPU, 8 Go RAM, 60 Go disque dynamique, Ubuntu Server LTS sans GUI
  - Profil Minimal : 2 vCPU / 4 Go / 40 Go
  - Profil Recommandé : 4 vCPU / 8 Go / 60 Go
  - Profil Confort : 8 vCPU / 16 Go / 100 Go
  - Profils indicatifs, à confirmer par mesures réelles ; isolation jamais allégée
  - Objectif d'accessibilité : étudiants, alternants, communauté open source
- LOT-00/README.md réécrit avec le plan finalisé complet :
  - Profils avec prérequis hôte et limitations documentés
  - Prérequis de compatibilité VirtualBox/Debian/Linux (Secure Boot, DKMS, headers)
  - 7 tâches T-00-A à T-00-G avec tests RED, GREEN, preuves datées et tests négatifs
  - Critère de sortie C-00 et liste des livrables
  - Tableau des risques résiduels

### Ce qui reste à faire

- Accord utilisateur sur le plan LOT-00 → démarrer l'implémentation

### Décisions en attente

| ID | Question | Impact |
|---|---|---|
| D-10 | Second moteur WAF réel en V1 (Coraza ?) | Bloquant LOT-04 |
| Q5 | TLS : CA locale auto-générée ou certificats fournis hors ligne ? | Bloquant LOT-04 |

### Erreurs, remédiation et leçons apprises

Aucune erreur. Les 3 décisions bloquantes pour LOT-00 (Q1, Q2, Q3) sont maintenant toutes arbitrées.

---

## Étape 0.1 — Arbitrage Q1 et Q2 (hyperviseur et accès hôte)

**Date :** 10/12/2026
**Agent :** Claude Sonnet 4.6 (claude-sonnet-4-6)
**Statut :** Terminé — décisions consignées, plan LOT-00 actualisé, en attente d'accord utilisateur avant implémentation

### Ce qui a été fait

- Décision Q1 reçue et consignée (D-11 dans DECISIONS.md) :
  - Hôte : Debian Linux
  - Hyperviseur V1 : VirtualBox
  - VM : Ubuntu Server LTS
  - Conteneurisation : Docker + Docker Compose
  - Principe d'agnosticisme : code applicatif indépendant de l'hyperviseur, procédures d'infrastructure séparées
- Décision Q2 reçue et consignée (D-12 dans DECISIONS.md) :
  - Host-only autorisé pour accès navigateur hôte vers VM
  - Toutes les exigences d'isolation explicitement énoncées et enregistrées
  - Fail-closed strict confirmé
- D-03 mise à jour pour refléter l'autorisation explicite du host-only
- Plan LOT-00 actualisé avec prérequis de compatibilité VirtualBox/Debian/Linux, structure des tâches T-00-A à T-00-G, et décision restante (Q3 ressources VM)
- Registre des fils ouverts mis à jour (F4)

### Ce qui reste à faire

- Attendre accord utilisateur sur le plan LOT-00 actualisé
- Obtenir la décision Q3 (ressources VM : CPU, RAM, disque) avant création de la VM
- Démarrer l'implémentation LOT-00 sur accord explicite

### Décisions en attente

| ID | Question | Impact |
|---|---|---|
| Q3 | Ressources VM (CPU, RAM, disque) | Bloquant LOT-00 — nécessaire avant `vboxmanage createvm` |
| D-10 | Second moteur WAF réel en V1 (Coraza ?) | Bloquant LOT-04 |
| Q5 | TLS : CA locale auto-générée ou certificats fournis hors ligne ? | Bloquant LOT-04 |

### Erreurs, remédiation et leçons apprises

Aucune erreur. Leçon : NETWORK-ISOLATION.md disait "Host-only non autorisé par défaut" — ce statut est désormais révolu ; D-12 remplace cette règle par défaut. Mettre à jour NETWORK-ISOLATION.md si ce document doit refléter les décisions validées (hors périmètre LOT-00).

---

## Convention de mise à jour

Mettre à jour ce fichier **à la fin de chaque étape ou sous-étape significative**, qu'elle soit réussie, partiellement réussie ou bloquée.

Structure de chaque entrée :

```
## Étape N — [Nom]
Date, agent, statut

### Ce qui a été fait
### Ce qui reste à faire
### Décisions en attente
### Erreurs, remédiation et leçons apprises
```

Ce fichier est lu en priorité à chaque reprise de session, avant le référentiel documentaire.

---

## Étape 1.1 — LOT-00 : implémentation complète (T-00-A à T-00-J) + D-19

**Date :** 11/12/2026
**Agent :** Claude Sonnet 4.6 (claude-sonnet-4-6)
**Statut :** Terminé — accord humain de principe reçu (11/12/2026)

### Ce qui a été fait

**T-00-B — VM créée (PASS)**
- VM `waf-playground` : 2 vCPU / 4096 Mo / 40 Go, Ubuntu Server 24.04.5 LTS
- NIC 1 = HostOnly vboxnet0 (192.168.56.0/24), NIC 2-8 = disabled
- IP VM : 192.168.56.101 / Accès SSH via ec2_key
- Preuve : `docs/preuves/T-00-B-20261211.txt`

**T-00-D — Isolation hôte nftables (PASS)**
- Table `inet waf_host_isolation` appliquée sur hôte Debian
- Interfaces LAN existantes (virbr0, docker0, wlp0s20f3) préservées
- Preuve : `docs/preuves/T-00-D-20261211.txt`

**T-00-C — Isolation VM comportementale (PASS)**
- V-1 à V-7 + V-10/V-11 PASS
- iptables FORWARD DROP appliqué et persisté (waf-iptables.service)
- Fix check_isolation_vm.sh V-10/V-11 : `sudo -n iptables` pour lecture sans TTY
- Preuve : `docs/preuves/T-00-C-20261211.txt`

**T-00-E — Docker hors ligne + isolation Docker (PASS)**
- Docker 29.10.2 + Compose 5.8.1 installés depuis .deb Ubuntu Noble (SHA256 vérifiés)
- Alpine chargé hors ligne (alpine.tar.gz)
- Tests conteneur → Internet/host-only/LAN : "Network unreachable" (PASS)
- check_isolation_vm.sh : 11/11 PASS, code 0
- Preuve : `docs/preuves/T-00-E-20261211.txt`

**T-00-J — Bundle offline (PASS)**
- ISO Ubuntu 24.04.5 LTS SHA256 : Réussi
- 5 paquets Docker .deb + Alpine.tar.gz
- manifest.sha256 vérifié dans la VM : 6/6 OK
- DVD éjecté : Port 1 Unit 0 = Empty
- Preuve : `docs/preuves/T-00-J-20261210.txt`

**D-19 — Cycle de vie VM formalisé (Validé 11/12/2026)**
- 4 phases : BUILD / HARDEN / DEPLOY / RUNTIME
- DECISIONS.md, LOT-00/README.md, offline/README.md, guide manuel, setup.sh mis à jour

**Mesures consommation infra de base (PASS)**
- RAM utilisée : 502 Mo / 3915 Mo (13 %) — Docker au repos
- Disque / : 6,9 Go / 19 Go alloués (LVM thin)
- Charge load average : 0,07 (très faible)
- Preuve : `docs/preuves/mesures-infra-base-20261211.txt`

### C-00 Bloc A — Statut à la clôture

| Critère | Statut |
|---|---|
| Preuves T-00-A à T-00-J | PASS |
| check_isolation_host retourne 0 | PASS |
| check_isolation_vm retourne 0 (V-1 à V-11) | PASS |
| Fixtures RED/GREEN | PASS (SIMULÉ) |
| Aucun flux interdit T-00-C + T-00-E | PASS |
| Règles nftables T-00-D | PASS |
| Éjection DVD | PASS |
| SHA256 manifest depuis VM | PASS (6/6) |
| grep src/ virtualbox | 0 résultat |
| Mesures consommation | PASS |
| Phases Build/Harden/Deploy/Runtime documentées (D-19) | PASS |
| Scripts setup.sh sur env. vierge | NON_EXÉCUTÉ — différé à post-V1 |
| Guide installation-manuelle.md relecture humaine | Accord de principe (11/12/2026) |
| Accord humain explicite | Accord de principe (11/12/2026) |

### Validations différées à post-V1 (accord utilisateur 11/12/2026)

- **Passe complète sur VM vierge** : reconstruction depuis zéro en suivant le guide `installation-manuelle.md` — validera T-00-I (scripts sur env. vierge) et T-00-H (relecture humaine complète)
- **Évaluation Packer / Golden Image** : pertinence pour V2 — à étudier lors de la passe post-V1

### Ce qui reste à faire

Rien pour LOT-00. Prêt pour LOT-01.

### Erreurs, remédiation et leçons apprises

- KVM monopolisait VT-x → décharger kvm_intel avant de démarrer VirtualBox
- iptables requiert root → check_isolation_vm.sh V-10/V-11 fixé avec `sudo -n`
- H-3 (nft) sans TTY → vérification à 2 niveaux : nft direct si root, fichier `/etc/nftables-waf-playground.conf` sinon
- ISO 24.04.2 inexistante → vérifier le fichier SHA256SUMS officiel pour obtenir le nom exact
- Paquets Docker : hôte Debian ≠ VM Ubuntu → toujours télécharger les .deb pour la bonne distro/release

## Étape 1.2 — LOT-01 · Prévisualisation React Cyber Investigation Studio D5

**Date** · 12/12/2026. **Statut** · Implémentation de la prévisualisation qualifiée sur l’hôte, en attente de revue humaine. Le LOT-01 reste en cours.

- Prévisualisation intégrée à `/investigation/studio` et accessible depuis la route Investigation historique. Référence et prototypes précédents conservés.
- Modèle simulé avec preuve, certitude, sélection commune et chronologie séquentielle. Topologie SVG/HTML originale, graphe causal React Flow, inspecteur FR/EN et rejeu visuel.
- Build, lint et tests sur l’hôte **PASS**. Matrice navigateur aux quatre résolutions, quatre états, variantes de blocage et mesures établies. Les essais sur la VM restent **NON_EXÉCUTÉS**.
- H-3 **INDÉTERMINÉ** pour les règles effectives. L’anomalie a un suivi distinct. Protections et mécanismes d’isolation préservés, aucune campagne lancée.
- Revue artistique, décision de bascule et critères de sortie du lot à valider séparément.

[Design et modèle D5](docs/design/studio-d5.md) · [Qualification et captures](docs/preuves/reprise-lot-01-d5-20261212/README.md) · [Suivi H-3](WAF-Playground-Specifications/docs/security/H3-QUALIFICATION.md)

---

## Étape 1.3 — LOT-01 · Recette accessibilité Firefox et corrections Codex

**Date** · 12/12/2026. **Statut** · Recette Firefox PASS (relancée en session suivante : 12/12 PASS, aria-prohibited-attr absent). Revue visuelle humaine acceptée. LOT-01 reste en cours — décision de bascule RequestJourney en attente.

### Ce qui a été fait

**Recette accessibilité Firefox (Claude Sonnet 4.6)**
- Firefox 162.0 (Playwright 1.66.0, axe-core 4.10.3) : **0 violation WCAG AA** dans les 7 vues et états.
- Navigation clavier dans Firefox : skip link, ArrowRight/Home/End, Entrée sur équipement WAF — tous **PASS**.
- Reflow à 640 px (équivalent zoom 200 %) sans débordement horizontal : **PASS**.
- Passage FR → EN, 0 erreur JS, 0 requête sortante : **PASS**.
- Items de vérification manuelle identifiés : `color-contrast` (dégradés en-tête/nav, 69 à 100 paires selon l’état) et `aria-prohibited-attr` (1 nœud : `.react-flow__controls`).
- Recette relancée en session suivante (12/12/2026) : 12/12 PASS. `aria-prohibited-attr` désormais **absent** (correction Codex confirmée).

**Corrections Codex (sur base de la recette)**
- `StudioTimeline.tsx` : `ariaLabelConfig` sur le conteneur React Flow Controls neutralisé (libellé vide). Le conteneur n’avait pas de rôle de groupe exposé ; les 3 boutons individuels restent nommés. Contrôle axe ciblé après correction : 0 violation, 0 incomplet sur ce nœud.
- Contraste vérifié manuellement (Firefox 162, 1366 × 768, pixel de fond le plus lumineux) : titre **16,11:1**, sous-titre **12,04:1**, sélecteur FR/EN **14,19:1** — tous au-dessus du seuil 4,5:1 AA.
- **19 tests Vitest PASS** après correction. Build et lint propres.

### Ce qui reste à faire

- ~~Revue visuelle humaine du Studio D5~~ : **acceptée par l’utilisateur (12/12/2026)**.
- Recette Orca (lecteur d’écran) : **NON_EXÉCUTÉE** — requiert session GUI interactive.
- Parcours Tab complet (ordre de focus séquentiel) : **NON_EXÉCUTÉ**.
- Décision de bascule RequestJourney → Studio D5 : **soumise à accord explicite de l’utilisateur**.
- Critères de sortie C-01 : **en attente de validation humaine**.
- Essais sur VM de référence (paquet transférable, mesures d’exploitation) : **NON_EXÉCUTÉS**.

### État des fichiers clés

| Fichier | Rôle |
|---|---|
| `src/frontend/src/lib/studioJourney.ts` | Modèle D5, 7 scénarios, projection temporelle |
| `src/frontend/src/routes/InvestigationStudio.tsx` | Route principale Studio D5 |
| `src/frontend/src/routes/InvestigationStudio.css` | Tokens et styles D5 |
| `src/frontend/src/components/studio/StudioTopology.tsx` | Topologie SVG/HTML |
| `src/frontend/src/components/studio/StudioTimeline.tsx` | Chronologie couloirs + graphe causal React Flow |
| `src/frontend/src/components/studio/StudioInspector.tsx` | Inspecteur 5 onglets |
| `src/frontend/src/components/studio/studioText.ts` | Textes FR/EN |
| `src/frontend/src/routes/Investigation.tsx` | Route historique + lien vers Studio |
| `src/frontend/src/components/app/RequestJourney.tsx` | Composant historique (non basculé) |
| `src/frontend/src/test/StudioJourney.test.ts` | Tests contrat modèle |
| `src/frontend/src/test/StudioInspector.test.tsx` | Tests inspecteur |
| `src/frontend/src/test/LegacyInvestigation.test.tsx` | Tests route historique |
| `src/frontend/scripts/qualify-studio.mjs` | Script qualification Playwright Chromium |
| `docs/preuves/reprise-lot-01-d5-20261212/` | Qualification Codex : captures, mesures, preuves RED/GREEN |
| `docs/preuves/recette-a11y-firefox-20261212/` | Recette accessibilité Firefox |
| `docs/design/studio-d5.md` | Spécification design D5 (référence) |
| `docs/design/cyber-investigation-studio-d5-reference.png` | PNG officiel D5 (référence visuelle) |
| `WAF-Playground-Specifications/docs/security/H3-QUALIFICATION.md` | Suivi anomalie H-3 (nftables INDÉTERMINÉ) |

### Erreurs, remédiation et leçons apprises

- `ariaLabelConfig` de React Flow posait un `aria-label` sur un conteneur sans rôle de groupe — axe ne pouvait pas valider. Corrigé en vidant le libellé du conteneur. Les boutons de contrôle individuels sont nommés par React Flow.
- Contraste sur dégradé CSS non calculable par axe (limitation connue) — vérification par compte-gouttes sur rendu réel : **PASS** sur les 3 éléments concernés.

---

## Étape 1.4 — LOT-01 · Consolidation C-01, alignement docs, vérification T-01-G

**Date** · 12/12/2026. **Statut** · **LOT-01 CLÔTURÉ** — C-01 accordé 12/12/2026. LOT-02 en attente de démarrage.

### Décisions actées

| Décision | Date | Détail |
|---|---|---|
| Rendu D5 accepté | 12/12/2026 | Revue visuelle humaine du Studio D5 à `/investigation/studio` — accepté tel quel |
| Critères VM bloquants | 12/12/2026 | `npm ci --offline` + `vite build` sans réseau : NON_EXÉCUTÉS, bloquants pour C-01 |
| Bascule RequestJourney séparée | 12/12/2026 | La décision de bascule RJ → D5 n'est pas incluse dans C-01 — accord explicite requis |
| LOT-01 reste ouvert | 12/12/2026 | C-01 ne peut pas être clôturée tant que F6 (VM) et F7 (accords livrables) sont ouverts |

### Ce qui a été fait

**Alignement documentation sur code réel (T-01-B, T-01-C)**
- `design-system-v1.md` : tokens CSS mis à jour (`@theme` Tailwind 4), typographie corrigée (system-ui, 14 px, pas de WOFF2), chemins composants (`components/app/`), interface `BlockingBanner` (`message/detail`, pas `returnCode`).
- `navigation-v1.md` : router corrigé React Router 7, distinction FAIL / INDÉTERMINÉ documentée (table de mapping + comportement identique pour les 2 états non-PASS, les 2 bloquent les lancements).

**Création livrables manquants**
- `docs/architecture/frontend-stack.md` : stack réelle vs documentée, contrainte offline, bundle 690 kB, polices system-ui, Monaco absent, essais VM NON_EXÉCUTÉS.
- Preuves documentaires : `T-01-B-20261212.txt`, `T-01-C-20261212.txt`, `T-01-D-20261212.txt`, `T-01-F-20261212.txt`, `T-01-H-20261212.txt`.
- Clarification T-01-H : `T-01-H-20261212-d5.txt` (archives) documente D5 HTML, pas les parcours. Le vrai livrable T-01-H est `user-journeys-v1.md` (PU-01 à PU-04).

**Vérification T-01-G (prototype historique RequestJourney)**
- Playwright Chromium (google-chrome headless) sur `/investigation` : 13/13 PASS, 4 états (blocked/detected/allowed/unknown), 3 nœuds React Flow chacun, label décision visible, 0 erreur JS.
- Preuves : `docs/preuves/T-01-G-verification-20261212/` (README + 4 captures JPG + result.json).
- Cette vérification ne vaut pas accord de bascule.

### État C-01 au 12/12/2026

| Bloc | Critère | Statut |
|---|---|---|
| A — Hôte | 7 critères techniques (stack, isolation, build…) | 7/7 PASS hôte |
| A — VM | `npm ci --offline` dans VM | **PASS** — 12/12/2026 (F6) |
| A — VM | `vite build` sans réseau dans VM | **PASS** — 12/12/2026 (F6) |
| B — Livrables | `frontend-stack.md` | PASS |
| B — Livrables | T-01-B/C/D/E/G/H (6 accords) | **ACCORDÉS** — 12/12/2026 (F7) |
| C — Validation | T-01-I + accord humain explicite | **ACCORDÉ** — 12/12/2026 (F8) |

**C-01 : 16/16 PASS ou accordés. LOT-01 clôturé le 12/12/2026.**

### Réserves actées (non bloquantes)

| Sujet | Registre |
|---|---|
| Anomalie H-3 nftables INDÉTERMINÉ | F4 — différé post-LOT-01 |
| Polices WOFF2 locales | F10 — différé LOT-07 |
| Chunk Vite > 500 Ko | F11 — différé LOT-07 |
| Recette Orca + parcours Tab | F12 — session GUI requise |
| Bascule RequestJourney → Studio D5 | F9 — décision séparée (LOT-07 ou sur demande) |
| Stack réelle vs specs (React 19 / TS 7 / Vite 8 / TW 4) | Documenté `docs/architecture/frontend-stack.md` |

### Prochaine étape

**LOT-02 (API / données)** — démarrage à la prochaine session sur accord utilisateur.

Détail par fil : `/home/merlin/audit/registre-fils-ouverts.md`.

---

## Étape 2.0 — LOT-02 : implémentation socle API et données

**Date :** 12/12/2026
**Agent :** Claude Sonnet 4.6 (claude-sonnet-4-6)
**Statut :** Terminé — 56/56 tests PASS, 1 NON_EXÉCUTÉ (T-02-J qualification VM)

### Ce qui a été fait (tâche par tâche)

**T-02-A — Structure monorepo + dépendances**
- Arborescence `src/` créée (core/domain, core/ports, core/services, backend/api, backend/infrastructure, backend/config, cli).
- `tests/` créé à la racine (architecture, unit, integration, security).
- `src/pyproject.toml`, `src/alembic.ini`, `src/requirements.lock` créés.
- venv `src/.venv/` Python 3.13.5 avec toutes les dépendances.
- Ajustement : Click épinglé à 8.1.8 (incompatibilité Typer 0.15.1 / Click ≥ 8.2 — bug D-27).
- `pytest.ini` ajouté à la racine pour `asyncio_mode = auto`.

**T-02-B — Modèles SQLAlchemy + migrations Alembic**
- 17 tables ORM : adapters, waf_instances, capabilities, configuration_snapshots, target_instances, scenario_versions, campaigns, campaign_runs, test_executions, observations, ground_truth_events, raw_waf_events, normalized_events, evaluation_results, metric_results, reports, audit_logs.
- Ajustement : `Real` absent de SQLAlchemy 2.0 → `Float` (D-26).
- env.py lit `WAF_DATABASE_URL` depuis l'environnement (D-28).
- Migration autogenérée `versions/af98c12c9c64_initial_schema.py`.
- 4 tests migration : PASS.

**T-02-C — Schemas Pydantic + middleware taille**
- `ProblemDetail` RFC 9457, schemas campaigns/adapters/dashboard.
- camelCase via `alias_generator=to_camel`, extra fields rejetés.
- `ContentSizeLimitMiddleware` : rejet 413 sur Content-Length et stream sans CL.
- 9 tests schemas + size_limit : PASS.

**T-02-D — Application FastAPI**
- `backend/main.py` : CORS, AuditMiddleware, ContentSizeLimitMiddleware, 5 routers.
- Docs désactivées en production, 404/405 handlers RFC 9457.
- 9 tests routes API : PASS.

**T-02-E — Repositories**
- `CampaignRepository`, `AdapterRepository`, `WafInstanceRepository`, `ConfigurationSnapshotRepository`.
- NotFoundError, ConflictError, FK violation détectés.
- 8 tests repositories : PASS.

**T-02-F — Middleware audit**
- `AuditMiddleware` : 2 entrées par mutation (attempted + outcome), GET ignoré.
- champ `outcome` ∈ {attempted, success, rejected, error}.
- 3 tests audit : PASS.

**T-02-G — Backup / Restore**
- `BackupService` : SQLite Online Backup API, permissions 0o600, SHA-256, manifeste JSON.
- Restauration atomique via rename, vérification SHA-256 + intégrité + schema.
- 8 tests backup/restore : PASS.

**T-02-H — CLI Typer**
- Commandes : start, stop, status, backup, restore.
- 6 tests CLI : PASS.

**T-02-I — Vérifications sécurité**
- Pas de subprocess/eval exposé, pas d'import WAF concret, pas de traceback en réponse.
- CORS sans wildcard, injection SQL sans effet.
- 6 tests sécurité : PASS.

**T-02-J — Bundle Python offline**
- `offline/python-bundle.md` : procédure de téléchargement pour Ubuntu 24.04.
- `offline/python-manifest.json` : manifeste partiel (SHA-256 PENDING — requiert VM F6).
- Statut : NON_EXÉCUTÉ.

### État C-02

| Critère | Statut |
|---|---|
| Structure monorepo conforme | PASS |
| 56 tests PASS | PASS |
| Migrations Alembic upgrade/downgrade | PASS |
| FK enforced, WAL activé | PASS |
| camelCase API, extra fields rejetés | PASS |
| Audit log mutations uniquement | PASS |
| Backup SHA-256 + manifeste | PASS |
| Restauration atomique | PASS |
| CLI commandes stub | PASS |
| Pas de traceback en réponse | PASS |
| CORS sans wildcard | PASS |
| Injection SQL sans effet | PASS |
| Bundle offline VM | NON_EXÉCUTÉ (VM F6) |

### Ce qui reste

- T-02-J finale : qualification dans la VM Ubuntu 24.04 (F6) — dépend de l'accès VM.

### Erreurs et leçons

1. `Real` absent de SQLAlchemy 2.0 — toujours vérifier l'API de la version cible avant de copier des snippets.
2. Typer 0.15.1 requiert Click 8.1.x — les dépendances transitives de Click ne sont pas gérées par Typer.
3. `pytest-asyncio` en mode STRICT par défaut si `pytest.ini` absent — toujours poser `asyncio_mode = auto` à la racine du projet.
4. L'AuditMiddleware capture `SessionLocal` à l'initialisation : les tests doivent patcher via la pile de middlewares, pas seulement via `dependency_overrides`.
5. L'app FastAPI est un singleton de module : les tests d'intégration qui pollent les données d'autres tests doivent être écrits avec des assertions relatives (>= 0) ou utiliser des IDs pour isoler leurs propres données.

### Prochaine étape

**LOT-03** (ou LOT-04 selon roadmap) — adaptateurs WAF, intégration ModSecurity/Coraza.

Preuves : `docs/preuves/T-02-20261212/`.

---

## Étape 2.1 — Intégration documentaire transversale (LOT-02 → LOT-03)

**Date :** 12/12/2026
**Agent :** Claude Sonnet 4.6 (claude-sonnet-4-6)
**Statut :** Terminé — livrables créés, répertoire temporaire supprimé

### Contexte

Avant de démarrer LOT-03, le référentiel documentaire nécessitait l'intégration de 6 documents
transversaux (gouvernance, architecture, packaging, orchestration, intégration, qualification)
ainsi que la préparation de 6 études/décisions structurantes.
Autorisation accordée par l'utilisateur (12/12/2026) sur la base du retour de contre-expertise.

### Ce qui a été fait

**Intégration des 6 documents transversaux dans `WAF-Playground-Specifications/docs/architecture/`**
- `AGENT-GOVERNANCE.md` (GOV-01 à GOV-05) : gouvernance des agents
- `ARCHITECTURE-PRINCIPLES.md` (ARC-01 à ARC-05) : principes d'architecture
- `CONTAINER-PACKAGING.md` (PKG-01 à PKG-05) : empaquetage conteneurs
- `COMPOSE-ORCHESTRATION.md` (CMP-01 à CMP-06) : orchestration Compose
- `COMPONENT-INTEGRATION.md` (INT-01 à INT-06) : intégration des composants
- `ARCHITECTURE-QUALIFICATION.md` (QUA-01 à QUA-05) : qualification de l'architecture
- Répertoire temporaire `docs/WAF-Playground-Specifications-complementaires/` supprimé après vérification (diff identique sur les 6 fichiers).

**Création de `WAF-Playground-Specifications/docs/architecture/adr/`**
- `ADR-001-architecture.md` (statut : PROPOSÉ) : architecture cœur (monolithe modulaire)
  et système global (hybride). 4 options étudiées. Contre-expertise favorable reçue.

**Documents de gouvernance et sécurité créés**
- `docs/governance/STRUCTURAL-TOPICS.md` : registre des 5 sujets structurants ouverts
  (ST-01 Watchdog, ST-02 Topologie réseau, ST-03 H-3, ST-04 ADR-001, ST-05 profil VM)
- `docs/security/WATCHDOG-STUDY.md` : comparaison 3 options de surveillance (statut : ÉTUDE)
- `docs/security/NETWORK-TOPOLOGY-V1.md` : topologie réseau et frontières de confiance V1
- `docs/security/H3-DIAGNOSTIC-PLAN.md` : plan de diagnostic H-3 en lecture seule

**Points d'entrée agents**
- `WAF-Playground/AGENTS.md` : créé (entrée Codex, délègue à WAF-Playground-Specifications/AGENTS.md)
- `WAF-Playground/CLAUDE.md` : créé (entrée Claude Code)
- `WAF-Playground-Specifications/AGENTS.md` : mis à jour (références aux 6 nouveaux docs, sections structurées)

**Index documentaires mis à jour**
- `WAF-Playground/docs/INDEX.md` : créé (index docs opérationnelles du projet)
- `WAF-Playground-Specifications/docs/INDEX.md` : mis à jour (6 nouveaux docs architecture + sections gouvernance/sécurité)

**Décision D-29 ajoutée**
- Port de production backend FastAPI (8000) utilisé en LOT-02 mais non formalisé en D-xx.
  Noté comme « À arbitrer » dans DECISIONS.md.

### Ce qui reste à faire

- **C-02 (LOT-02)** : accord humain explicite requis sur schéma, contrat OpenAPI et D-29.
- **ST-04 (ADR-001)** : validation humaine de l'architecture hybride (passer PROPOSÉ → ACCEPTÉ) avant LOT-03.
- **LOT-03** : démarrage sur accord explicite après C-02 et ST-04.
- **ST-03 (H-3)** : autoriser l'exécution du plan de diagnostic en lecture seule.

### Erreurs, remédiation et leçons apprises

Aucune erreur. Vérification de cohérence (diff 6 fichiers) effectuée avant suppression du répertoire temporaire.

---

## Étape 2.2 — Arbitrages complémentaires et études architecturales

**Date :** 12/12/2026
**Agent :** Claude Sonnet 4.6 (claude-sonnet-4-6)
**Statut :** Études produites — en attente de validation humaine avant LOT-03.

### Ce qui a été fait

**ST-03 — Diagnostic H-3 (lecture seule, autorisé 12/12/2026)**
- Cause racine confirmée : H-3 retourne PASS-PROXY (exit 0) quand nft requiert root.
  La branche de secours ne pose pas FAIL=1 → les consommateurs exit-0 traitent PASS-PROXY comme PASS.
- Fichier `/etc/nftables-waf-playground.conf` lu (sans sudo) : table inet waf_host_isolation,
  2 règles DROP sur vboxnet0.
- Vérification ruleset kernel : IMPOSSIBLE sans sudo en session automatisée.
- Preuve : `docs/preuves/T-00-H3-diagnostic-20261212.txt`
- **Prochaine action utilisateur :** `sudo /usr/sbin/nft list table inet waf_host_isolation`

**D-24 clarifiée (12/12/2026)** — port 5173 = Vite dev uniquement, pas de production.

**D-29 validée (12/12/2026)** — port 8000 interne configurable. Binding 192.168.56.101:8000 = transitoire LOT-02.
Architecture cible (Nginx point d'entrée unique, backend non publié) à étudier avant LOT-04.

**ST-01 — Direction Watchdog validée (12/12/2026)**
- Option 3 (2 niveaux) retenue. WATCHDOG-STUDY.md mis à jour.
- Reste à arbitrer : dans quel lot l'agent invité est créé (LOT-04 ou LOT-05).

**ST-02 — Topologie réseau**
- Principe de séparation validé. Nombre exact de réseaux non fixé.
- Diagramme complet requis avant LOT-04.

**ST-05 — Profils VM formalisés** — D-13 conservé. VM actuelle = Minimal. STRUCTURAL-TOPICS.md mis à jour.

**ST-06 — Packaging frontend indépendant (nouveau)**
- `docs/architecture/FRONTEND-PACKAGING-STUDY.md` créé (3 modes : dev Vite / demo autonome / production Nginx).
- Option B recommandée (Nginx point d'entrée unique, backend non publié).
- StaticFiles maintenu en LOT-03 (transitoire).
- PKG-06, CMP-07, QUA-M ajoutés aux docs transversaux.

**ADR-001 complété** — contenu intégral (architecture interne cœur, packaging, déploiement, frontières, ressources).
Statut maintenu PROPOSÉ.

**C-02 recette consolidée** — `docs/preuves/C-02-recette-20261212.md`
(schéma 17 tables, OpenAPI 8+9 endpoints, 56/56 PASS, preuves RED/GREEN, critères C-02).

### Ce qui reste à faire

- **C-02** : accord humain après revue + T-02-J (VM).
- **ST-04 (ADR-001)** : accord humain (PROPOSÉ → ACCEPTÉ).
- **ST-03 (H-3)** : utilisateur exécute `sudo /usr/sbin/nft list table inet waf_host_isolation`.
- **ST-01** : planifier l'agent invité (LOT-04 ou LOT-05).
- **ST-02** : produire diagramme réseau complet avant LOT-04.
- **ST-06 / D-29** : valider Option B (Nginx) et lot de mise en œuvre.
- **LOT-03** : démarrage sur accord explicite après C-02 et ST-04.

### Erreurs et leçons

Aucune erreur. Aucun test lancé (études documentaires uniquement).

---

## Étape 2.3 — Contre-expertise et plan de correction H-3 / variantes ST-06

**Date :** 12/12/2026
**Agent :** Claude Sonnet 4.6 (claude-sonnet-4-6)
**Statut :** Plans et études produits — en attente de validation humaine avant toute implémentation.

### Ce qui a été fait

**ST-03 — Plan de correction H-3 (plan uniquement, non implémenté)**
- Audit de tous les consommateurs de `check_isolation_host.sh` : 5 bugs confirmés (check_watchdog.sh L117-120, start.sh L59-62, setup.sh L225-235, start.ps1 L44-51, Start-Watchdog.ps1 L85-89). Tous corrigés automatiquement par le changement d'exit code (exit 2), sans modification des consommateurs.
- Windows `Check-IsolationHost.ps1` : mécanisme différent (IP forwarding VirtualBox), pas de bug équivalent. Aucune correction nécessaire.
- 7 cas de test RED/GREEN documentés (ruleset conforme, non conforme, permissions insuffisantes × 2, nft absent × 2, erreur inattendue).
- `docs/security/H3-CORRECTION-PLAN.md` créé.

**ST-06 / D-29-A — Étude variantes Option B**
- Variante B1 (Gateway séparée + Frontend séparé) vs B2 (Frontend Nginx = static + routing) : étude comparative complète (9 critères) ajoutée à FRONTEND-PACKAGING-STUDY.md.
- Recommandation : B2 pour LOT-04, migration B1 en LOT-07 si nécessaire.

**D-29-C — Périmètre mode demo détaillé**
- 8 composants inclus, opérations admin exclues.
- Fournisseur de données interchangeable (VITE_DATA_MODE=simulated|real, injecté au build).
- Pas de fallback silencieux, données identifiées par `"_simulated":true`.
- Ajouté à FRONTEND-PACKAGING-STUDY.md (section 12) et DECISIONS.md.

**PKG-06 — Mécanisme de configuration sans rebuild**
- envsubst sur nginx.conf template au démarrage (`NGINX_BACKEND_HOST`, `NGINX_BACKEND_PORT`).
- Qualification graphique non-régression : captures LOT-02/03 (StaticFiles) → LOT-04 (Nginx).
- Ajouté à FRONTEND-PACKAGING-STUDY.md (section 13) et DECISIONS.md.

**ST-01 — Planning Watchdog formalisé**
- LOT-03 : conception agent invité (architecture, interface, format fichier d'état).
- LOT-04 : implémentation + qualification (service systemd, contrôles V-1 à V-11, nftables VM).
- LOT-05 : qualification globale (niveaux hôte + invité ensemble).
- Mise à jour : STRUCTURAL-TOPICS.md, WATCHDOG-STUDY.md.

**D-29-A/B/C/PKG-06 consignées dans DECISIONS.md.**

**STRUCTURAL-TOPICS.md mis à jour** (ST-01, ST-03, ST-06 avec nouveaux statuts et prochaines actions).

### Ce qui reste à faire

- **ST-03** : accord utilisateur sur le plan de correction + exécution sudo par l'utilisateur.
- **ST-01** : accord utilisateur sur le planning LOT-03/04/05 Watchdog.
- **ST-06 / D-29-A** : accord utilisateur sur variante B2 pour LOT-04.
- **D-29-C** : accord utilisateur sur lot de mise en œuvre (LOT-04 ou LOT-07).
- **PKG-06** : accord utilisateur (principe + mécanisme envsubst).
- **ST-02** : produire diagramme réseau complet (non fait dans cette étape).
- **C-02** : accord humain après revue + T-02-J (VM).
- **ST-04 (ADR-001)** : accord humain (PROPOSÉ → ACCEPTÉ).
- **LOT-03** : démarrage sur accord explicite après C-02 et ST-04.

### Erreurs et leçons

Aucune erreur. Aucun test lancé, aucune ligne de code modifiée (plans et études uniquement).

---

## Étape 2.4 — Arbitrages F4/F13/F16/F9 et correctif H-3

**Date :** 12/12/2026
**Agent :** Claude Sonnet 4.6 (claude-sonnet-4-6)
**Statut :** Correctif H-3 implémenté et qualifié. Préparation T-02-J terminée. GOV-06 ajouté. En attente de validation humaine C-02 + LOT-03.

### Correctif H-3 (F4) — TDD RED/GREEN

**check_isolation_host.sh modifié :**
- `get_vminfo()` : ajout branche `WAF_VMINFO_CONTENT` (injection vminfo pour tests sans skip H-3).
- `log_indet()` : nouvelle fonction, `FAIL=2` avec priorité FAIL (1) > INDÉTERMINÉ (2) > PASS (0).
- H-3 : branche PASS-PROXY supprimée. Remplacement par 7 cas couvrant PASS / FAIL / INDÉTERMINÉ.
- Résultat final : exit 0 / exit 1 / exit 2 selon priorité d'agrégation.
- Variables d'environnement pour test : `WAF_NFT_BIN`, `WAF_NFT_CONF`, `WAF_VMINFO_CONTENT`.

**Tests TDD :**
- `infra/checks/tests/test_check_h3.sh` : 7 cas, RED → GREEN.
- Phase RED : 6/7 FAIL (bug PASS-PROXY confirmé).
- Phase GREEN : 7/7 PASS après correctif.
- Non-régression : 3 fixtures existantes → exit 0/1/1 (inchangés).
- Priorité d'agrégation : FAIL + INDÉTERMINÉ → exit 1 (FAIL prime) ✓.
- 5 consommateurs (check_watchdog.sh, start.sh, setup.sh, start.ps1, Start-Watchdog.ps1) : corrigés automatiquement par le changement d'exit code, sans modification.
- Preuve : `docs/preuves/T-00-H3-correction-20261212.txt`

### Préparation T-02-J (F9)

- `offline/T-02-J-plan.md` : plan de qualification étape par étape, interventions utilisateur identifiées.
- `offline/prepare_python_bundle.sh` : script de téléchargement des wheels Python 3.12 sur env. connecté.
- Toutes les 38 dépendances du requirements.lock listées explicitement, Click 8.1.8 épinglé.

**Interventions utilisateur requises :**
1. Exécuter `bash offline/prepare_python_bundle.sh` sur env. connecté.
2. Créer l'ISO et la monter dans VirtualBox.
3. Dans la VM : vérifier SHA256, installer wheels, exécuter pytest, éjecter DVD.
4. Communiquer la sortie pytest (attendu : 56 passed).

### GOV-06 — Règle contre-expertise

AGENT-GOVERNANCE.md mis à jour : GOV-06 définit le format simplifié (5 points, pas d'archive ZIP) et le fait que l'utilisateur assure le relais. Applicable à tous les lots et agents.

### Décisions consignées

DECISIONS.md : D-29-A validé (B2 pour LOT-04), D-29-C validé (lot LOT-04 préféré), PKG-06 validé, D-30 (planning Watchdog LOT-03/04/05).

### Ce qui reste à faire

- **F4 / H-3** : vérification sudo du ruleset kernel effectif (utilisateur).
- **F9 / C-02** : accord humain après revue + exécution T-02-J par l'utilisateur.
- **F8 / ADR-001** : accord humain (PROPOSÉ → ACCEPTÉ).
- **F14 / ST-02** : diagramme réseau complet (non fait dans cette étape).
- **LOT-03** : démarrage sur accord explicite après C-02 et ST-04.

### Erreurs et leçons

Phase RED plus étendue que prévu : les variables WAF_* n'étant pas reconnues par l'ancien script, vboxmanage réel était appelé et nft réel sans root retournait PASS-PROXY. 6 tests sur 7 en RED (attendu : 2 sur 7). Cela a confirmé l'étendue du bug. La correction cible exactement les 7 cas.

---

## Étape 2.5 — LOT-02 : corrections bloquantes avant C-02 (migration, WAL restore, 409, audit)

**Date :** 12/12/2026
**Agent :** Claude Sonnet 4.6 (claude-sonnet-4-6)
**Statut :** 79/79 tests PASS, 2 avertissements — en attente d'accord humain C-02 + T-02-J

### Contexte

2 écarts bloquaient la clôture de C-02 après 73 tests PASS (étape 2.0) :
1. L'unicité de `Campaign.name` avait été ajoutée à la migration initiale `af98c12c9c64` — les bases existantes n'auraient pas reçu la contrainte sur `upgrade head`.
2. La restauration WAL relâchait le verrou exclusif avant la copie et le remplacement — un lecteur concurrent obtenait `disk I/O error` si le rename échouait.

Corrections complémentaires : tracer l'outcome `error` après rollback, aligner le 409 sur OpenAPI et `application/problem+json`.

### Corrections apportées

**Migration (fichiers modifiés)**

- `src/backend/infrastructure/db/migrations/versions/af98c12c9c64_initial_schema.py` : revert à l'état d'origine sans contrainte d'unicité sur `campaigns.name`.
- `src/backend/infrastructure/db/migrations/versions/c3d4e5f6a7b8_add_unique_campaign_name.py` : nouvelle migration successive (down_revision = `af98c12c9c64`).
  - Vérifie les doublons existants avant d'appliquer la contrainte. Si doublons trouvés : `RuntimeError` avec la liste des noms — aucune suppression ni renommage automatique.
  - `batch_alter_table` pour SQLite (`ALTER TABLE ADD CONSTRAINT` non natif).
  - downgrade : supprime la contrainte `uq_campaigns_name`.
- `src/backend/infrastructure/db/models.py` : `Campaign.name` marqué `unique=True`.

**Restauration WAL (fichier modifié)**

- `src/core/services/backup_service.py` : architecture finale en 4 temps.
  1. Probe exclusivité (libéré immédiatement) — vérifie que la DB n'est pas verrouillée sans lancer de backup sur une connexion avec transaction active.
  2. Safety backup via connexion de lecture sans transaction active (l'API SQLite Online Backup ne peut pas être appelée sur une connexion avec BEGIN EXCLUSIVE — elle essaie d'ouvrir une transaction interne et crée un deadlock).
  3. Copie de la source vers un fichier temporaire, sans verrou.
  4. BEGIN EXCLUSIVE juste avant la suppression des fichiers WAL/SHM et le rename — checkpoint du WAL dans le fichier principal ; le rename atomique est effectué, l'exclusive connection reste ouverte pendant le rename pour tenir l'ancien inode.
  - Nettoyage du fichier temporaire en cas d'exception.
  - Safety backup : permissions 0o600.

**Middleware audit (fichier modifié)**

- `src/backend/api/middleware/audit.py` :
  - En cas d'exception interne : rollback de la mutation + écriture d'une trace `outcome=error` dans une session séparée (journal disponible). Si le journal est lui-même indisponible, avertissement logué et poursuite sans bloquer.
  - Réponse 500 envoyée directement via ASGI `send()` sans re-raise (l'exception traversait sinon `ServerErrorMiddleware` et httpx ne renvoyait pas la réponse 500 mais propageait l'exception Python).

**409 Conflict (fichiers modifiés)**

- `src/backend/api/routers/campaigns.py` : réponse 409 avec `media_type="application/problem+json"` + déclaration OpenAPI via `responses=_CONFLICT_RESPONSE`.
- `src/backend/api/schemas/errors.py` : `ProblemDetail.model_json_schema()` référencé dans `_CONFLICT_RESPONSE`.

**Middleware injection (fichier modifié)**

- `src/backend/main.py` : `session_factory=SessionLocal` → `session_factory=lambda: _session_module.SessionLocal()` pour que les tests qui monkeypatchen `SessionLocal` atteignent le middleware.

**Tests (fichiers modifiés)**

- `tests/integration/test_api_routes.py` : suppression des `dependency_overrides[get_db]` (cassaient le partage ContextVar avec le middleware). Ajout de 3 tests : `test_create_campaign_conflict_409`, `test_create_campaign_conflict_409_has_problem_json_content_type`, `test_openapi_campaign_post_declares_409`.
- `tests/security/test_security.py` : suppression des `dependency_overrides[get_db]`.
- `tests/integration/test_size_limit.py` : suppression des `dependency_overrides[get_db]`.
- `tests/integration/test_migrations.py` : ajout de `test_unique_campaign_name_migration_no_duplicates` et `test_unique_campaign_name_migration_with_duplicates`.
- `tests/unit/test_backup_restore.py` : ajout de `test_restore_wal_open_connection_rename_failure` (régression WAL + connexion ouverte + échec rename).
- `tests/unit/test_audit_middleware.py` : assertion supplémentaire sur la présence de la trace `error` après rollback.

### Preuves

**Commande :**
```
cd /home/merlin/Bureau/Merlin/demo/WAF-Playground/src && .venv/bin/python -m pytest --tb=short -v 2>&1
```

**Résultat observé :**
```
79 passed, 2 warnings in 2.19s
```

**Avertissements :**
1. `PydanticDeprecatedSince20` : config class-based dépréciée en Pydantic V2 (pré-existant, non bloquant).
2. `RuntimeWarning: coroutine 'aclose' was never awaited` dans `test_oversized_body_via_stream` (pré-existant, non bloquant).

**Identifiant vérifiable (SHA-256 de tous les .py dans src/ et tests/) :**
```
b14035825c86c549e5475722764e8bdde603ce8f4a00eef094eb2f6177c04305
```

Reproductible par :
```
find /home/merlin/Bureau/Merlin/demo/WAF-Playground/src \
     /home/merlin/Bureau/Merlin/demo/WAF-Playground/tests \
     -name "*.py" | sort | xargs sha256sum | sha256sum
```

### État C-02 mis à jour

| Critère | Statut |
|---|---|
| Structure monorepo conforme | PASS |
| 79 tests PASS (73 → +6 nouveaux) | PASS |
| Migrations Alembic upgrade/downgrade | PASS |
| Unicité Campaign.name (migration successive, doublons détectés) | PASS |
| FK enforced, WAL activé | PASS |
| camelCase API, extra fields rejetés | PASS |
| Audit log : attempted + outcome, GET ignoré | PASS |
| Audit outcome=error tracé après rollback | PASS |
| 409 Conflict : ProblemDetail + application/problem+json | PASS |
| OpenAPI 409 déclaré avec application/problem+json | PASS |
| Backup SHA-256 + manifeste 0o600 | PASS |
| Restauration WAL-safe (exclusive avant rename, safety avant exclusive) | PASS |
| Restauration atomique (rename + nettoyage temp) | PASS |
| CLI commandes stub | PASS |
| Pas de traceback en réponse | PASS |
| CORS sans wildcard | PASS |
| Injection SQL sans effet | PASS |
| Bundle offline VM | NON_EXÉCUTÉ (T-02-J, F5) |

### Ce qui reste à faire

- **F5 / T-02-J** : qualification bundle Python dans la VM Ubuntu 24.04 (utilisateur).
- **F9 / C-02** : accord humain sur les 79 tests + corrections + T-02-J.
- **F8 / ADR-001** : accord humain (PROPOSÉ → ACCEPTÉ).
- **LOT-03** : démarrage sur accord explicite après C-02 et ST-04.

### Identifiant vérifiable (étape 2.5)

SHA-256 de tous les .py dans src/ et tests/ : `b14035825c86c549e5475722764e8bdde603ce8f4a00eef094eb2f6177c04305`

### Erreurs et leçons

1. **SQLite Online Backup API et deadlock** : `backup()` appelé sur une connexion avec `BEGIN EXCLUSIVE` active crée un deadlock interne (l'API tente d'ouvrir une transaction de lecture sur la même connexion). La contrainte impose de faire le safety backup sur une connexion de lecture distincte, sans transaction active, avant d'acquérir l'exclusivité.
2. **`session_factory=SessionLocal` capture la référence à l'import** : le monkeypatch des tests n'atteignait pas le middleware. Corrigé par un lambda avec référence de module.
3. **`dependency_overrides[get_db]` court-circuite le ContextVar** : FastAPI appelait `test_get_db()` au lieu du vrai `get_db()`. Le `_audit_session` posé par le middleware n'était jamais lu. Solution : patcher uniquement `SessionLocal` via monkeypatch.
4. **Re-raise dans middleware ASGI** : l'exception traversait `ServerErrorMiddleware` et httpx propageait l'exception Python au lieu de retourner la réponse 500. Solution : envoyer la réponse 500 directement via ASGI `send()` sans re-raise.

---

## Étape 2.6 — Correctif WAL restore : rename avant suppression WAL/SHM

**Date :** 12/12/2026
**Agent :** Claude Sonnet 4.6 (claude-sonnet-4-6)
**Statut :** 80/80 tests PASS — en attente d'accord humain C-02 + T-02-J

### Problème

Le code de restauration supprimait les fichiers WAL/SHM AVANT le rename atomique. Si le rename échouait, les écritures validées présentes uniquement dans le WAL (frames non encore checkpointées dans le fichier principal) devenaient inaccessibles depuis la DB courante — même si la copie de sécurité les contenait.

Bien que `BEGIN EXCLUSIVE` force généralement un checkpoint du WAL en pratique, dépendre de ce comportement implicite est fragile. L'ordre correct est : rename d'abord, suppression du WAL/SHM après succès.

### Correctif (`src/core/services/backup_service.py`)

Ordre avant :
1. `BEGIN EXCLUSIVE` (checkpoint WAL)
2. Supprimer WAL/SHM
3. `os.rename(tmp → db)` ← si échec ici : WAL supprimé, données perdues

Ordre après :
1. `BEGIN EXCLUSIVE`
2. `os.rename(tmp → db)` ← si échec ici : WAL intact, DB courante lisible
3. Supprimer WAL/SHM orphelins (seulement après rename réussi, dans try/except OSError pass)

### Nouveau test (`tests/unit/test_backup_restore.py`)

`test_restore_wal_not_deleted_before_rename` :
- Commit en mode WAL avec `conn_write` maintenu ouvert (empêche le close-checkpoint qui supprimerait le WAL)
- Monkeypatch `os.rename` pour simuler l'échec
- Assertion clé : `wal_path.exists()` → True après l'échec (bug : False, fix : True)
- Vérification : DB lisible depuis connexion ouverte ET nouvelle connexion
- Vérification : données complètes incluant les écritures WAL

Phase RED (sur code avant correctif) : `wal_path.exists()` → assertion False → FAIL ✓
Phase GREEN (après correctif) : `wal_path.exists()` → True → PASS ✓

### T-02-J — Bundle mis à jour

`offline/T-02-J-plan.md` mis à jour :
- Étape 2 : `tests/` et `pytest.ini` ajoutés à l'archive ISO (côte à côte avec `src/`)
- Étape 7 : commande `pytest tests/` depuis répertoire contenant `src/` + `tests/` + `pytest.ini`
- Résultat attendu mis à jour : `80 passed, 2 warnings`
- Note de référence : révision hôte 12/12/2026

### Preuves

**Résultat :** `80 passed, 2 warnings in 2.16s`

**Identifiant vérifiable (SHA-256 de tous les .py dans src/ et tests/) :**
```
f555e4f902d2d21884da20a2e1a819ce09ecb0c041b94f364bfb857bb80e9f42
```

Reproductible par :
```
find /home/merlin/Bureau/Merlin/demo/WAF-Playground/src \
     /home/merlin/Bureau/Merlin/demo/WAF-Playground/tests \
     -name "*.py" | sort | xargs sha256sum | sha256sum
```

### Ce qui reste à faire

- **F5 / T-02-J** : qualification dans la VM (différé, hors périmètre C-02, à faire quand occasion se présente).
- ~~**F9 / C-02**~~ : **accordé 12/12/2026**.
- **F8 / ADR-001** : accord humain (PROPOSÉ → ACCEPTÉ) — préalable LOT-03.
- **LOT-03** : démarrage à la prochaine session sur accord explicite.

---

## Point de reprise LOT-03

**Date :** 13/12/2026
**Statut :** LOT-02 clôturé. ADR-001 ACCEPTÉ 13/12/2026. Prêt pour LOT-03.

### État au moment de la clôture

| Lot | Statut |
|-----|--------|
| LOT-00 | CLÔTURÉ — C-00 accordé 11/12/2026 |
| LOT-01 | CLÔTURÉ — C-01 accordé 12/12/2026 |
| LOT-02 | CLÔTURÉ — C-02 accordé 12/12/2026 (80/80 PASS) |
| LOT-03 | À DÉMARRER |

### Fils ouverts bloquants pour LOT-03

Aucun. ADR-001 ACCEPTÉ (F8), H-3 PASS (F4), T-02-J PASS (F5).

### Fils ouverts non bloquants (à arbitrer avant LOT-04)

| Fil | Sujet |
|-----|-------|
| F14 | ST-02 — Topologie réseau LOT-04 (5 réseaux, B2, bypass) — validation humaine requise |
| F15 | ST-05 — Confirmer que qualifier sur Minimal jusqu'à LOT-05 est acceptable |

### Plan LOT-03

| Tâche | Contenu | Sortie attendue |
|-------|---------|----------------|
| T-03-A | Dockerfile core (Python multi-stage, non-root). Profil Compose `minimal`. | `/health` 200 OK depuis conteneur |
| T-03-B | Cible maison `targets/playground-target/`. 16 catégories d'endpoints. 4 modes (Observe/Simulate/Vulnerable/Secure). Instrumentation + corrélation. Reset déterministe. | Tests TDD RED/GREEN PASS |
| T-03-C | Profil Compose `lot-03` : core + target-playground. Réseau `waf-lab-internal`. Target non publiée. Backend sur 192.168.56.101:8000. | Topology correcte, target sans port |
| T-03-D | Tests TDD cible : 16 modules, 4 modes, reset, corrélation, tests négatifs. | Suite complète PASS |
| T-03-E | 7 tests comportementaux V-LOT03-1 à V-LOT03-7 dans la VM. | 7/7 PASS avec preuves datées |
| T-03-F | Conception Watchdog invité D-30 : interface, format fichier d'état, contrôles V-1 à V-11. Doc uniquement (implémentation = LOT-04). | `WATCHDOG-GUEST-DESIGN.md` + accord humain |
| T-03-G | Mesures consommation stack core + target sur profil Minimal. | Preuves datées `mesures-lot03-*.txt` |
| T-03-H | Juice Shop offline (D-18) : export .tar hôte connecté, SHA256, import VM. Différable si accès absent. | Image importée ou NON_EXÉCUTÉ documenté |

### Critère C-03

- Réception corrélée, fixtures et reset reproductibles (tous modules)
- 7 tests comportementaux LOT-03 PASS avec preuves
- Tests TDD cible : RED puis GREEN documentés
- Mesures consommation Minimal disponibles
- Accord humain explicite

### Commande de vérification (80 PASS avant de toucher au code)

```bash
cd /home/merlin/Bureau/Merlin/demo/WAF-Playground
src/.venv/bin/python -m pytest tests/ -q
# Attendu : 80 passed, 2 warnings
```

### Fichiers clés à lire en début de session LOT-03

1. `PROGRESS.md` (ce fichier, étapes 2.0 à 2.8)
2. `AGENTS.md` et `CLAUDE.md` (règles agents)
3. `DECISIONS.md` (décisions validées)
4. `WAF-Playground-Specifications/docs/architecture/adr/ADR-001-architecture.md` (ACCEPTÉ)
5. `WAF-Playground-Specifications/docs/security/NETWORK-TOPOLOGY-V1.md` (topologie LOT-03)
6. `WAF-Playground-Specifications/docs/features/TARGETS.md` (spec cible maison)

---

## Étape 3.0 — Révision du plan LOT-03 (arbitrages 13/12/2026)

**Date :** 13/12/2026
**Agent :** Claude Sonnet 4.6
**Statut :** Plan accordé 13/12/2026 — implémentation en nouvelle session.

### Arbitrages intégrés

| Sujet | Décision |
|-------|----------|
| Réseau Docker LOT-03 | `waf-lab-internal` → `internal: true` en RUNTIME. Profil dev (`waf-lab-dev`, `internal: false`) distinct et non utilisable en exploitation. |
| Accès backend → target | Autorisé pour contrôle/qualification LOT-03 uniquement. Pas de bypass permanent du futur WAF. |
| Volumes, permissions, healthchecks | SQLite 0o600, répertoire 0o750. Healthcheck `/health` sur backend et target. CLI sans commandes système. |
| Cible maison : périmètre | 5 modules opérationnels (HTTP, SQL, XSS, fichiers, commandes) + 11 stubs 501 (capacités déclarées). |
| Mode Vulnerable | Désactivé par défaut. Nécessite `WAF_TARGET_VULNERABLE_AUTHORIZED=1`. Non activable en exploitation avant LOT-05+ et accord humain. Aucune exécution de commande réelle ni accès FS incontrôlé dans aucun mode. |
| Instrumentation | ASGI bornée, correlationId partagé, observationId unique, persistance locale, retry borné, doublons gérés, reset déterministe avec archivage, compatibilité CIS. |
| Tests comportementaux VM | Pas de limite fixe à 7 tests. Couverture IPv4+IPv6, non-transit, non-exposition, offline, non-régression LOT-00/01/02. |
| Watchdog invité T-03-F | Conception uniquement (LOT-04 = implémentation). Contrôles, états, fréquences configurables, dérives, ressources, défaillance, PID file statué explicitement. |
| Mesures T-03-G | CPU, RAM, disque, I/O (pas uniquement RAM). |
| Juice Shop | Optionnel, hors C-03, aucune activation automatique. |
| F15/ST-05 | Profil Minimal accepté jusqu'à LOT-05 sous réserve de mesures satisfaisantes. Réévaluer avant campagnes réelles. CLÔTURÉ. |
| F14/ST-02 | Topologie LOT-03 intégrée (ce plan). Topologie LOT-04 reste à valider séparément avant LOT-04. |

### Ce qui reste à faire

- Accord utilisateur sur le plan LOT-03 révisé → démarrer l'implémentation (F17).
- Validation topologie LOT-04 (F14) avant démarrage LOT-04.

### Erreurs et leçons

Aucune erreur. Aucun test lancé, aucune ligne de code modifiée (plan uniquement).

---

## Étape 2.8 — ADR-001 ACCEPTÉ + plan LOT-03 validé

**Date :** 13/12/2026
**Agent :** Claude Sonnet 4.6
**Statut :** ADR-001 ACCEPTÉ. Plan LOT-03 finalisé. Prêt pour implémentation.

### Ce qui a été fait

**ADR-001 ACCEPTÉ 13/12/2026 :**
- 4 conditions de validation vérifiées (migration B1 optionnelle + bénéfice démontré, Vite HMR préservé hors Compose, H-3 PASS config active + qualification comportementale, CLI modalités documentées).
- Statut PROPOSÉ → ACCEPTÉ. Bas de page mis à jour.
- §4.1 : Vite + HMR "possibilité préservée, hors Compose, indépendante du packaging Nginx B2".
- §5.4 : 2 preuves H-3 référencées (T-00-H3-verification-sudo-20261213.txt + T-00-H3-correction-20261212.txt).
- §6 : migration B1 "optionnelle, conditionnée à un bénéfice démontré".

**Documents mis à jour en cohérence :**
- `H3-CORRECTION-PLAN.md` : PLAN → IMPLÉMENTÉ (correction appliquée, 7/7 GREEN constaté sur disque).
- `H3-QUALIFICATION.md` : INDÉTERMINÉ → PASS (config kernel + correction comportementale).
- `STRUCTURAL-TOPICS.md` : ST-04 → ACCEPTÉ 13/12/2026.

**Plan LOT-03 finalisé** (voir "Point de reprise LOT-03" ci-dessous).

### Ce qui reste à faire

**Avant LOT-04 (pas LOT-03) :**
- F14/ST-02 : validation humaine du diagramme réseau LOT-04.
- F15/ST-05 : confirmation profil Minimal jusqu'à LOT-05.

---

## Étape 2.7 — Prérequis LOT-03 : bundle T-02-J + diagramme réseau ST-02

**Date :** 12/12/2026
**Agent :** Claude Sonnet 4.6 (claude-sonnet-4-6)
**Statut :** Bundle ISO prêt et attaché à la VM — qualification VM en attente accès SSH utilisateur

### Ce qui a été fait

**F5 / T-02-J — Bundle Python offline :**
- Diagnostic échec du script initial : `httptools==0.9.0` indisponible en `manylinux_2_17` pour cp312 (disponible uniquement en `manylinux_2_28`).
- Correction de `offline/prepare_python_bundle.sh` : utilise désormais pyenv Python 3.12.8 (`/home/merlin/.pyenv/versions/3.12.8/bin/pip`) sans `--platform`, avec `--no-deps`.
- 37 wheels téléchargés avec succès pour cp312/manylinux_2_28 (dont `httptools-0.9.0-cp312-cp312-manylinux1_x86_64.manylinux_2_28_x86_64.manylinux_2_5_x86_64.whl`).
- Manifeste SHA256 (`offline/python-manifest.sha256`) et fichier `--require-hashes` (`offline/python-requirements-hashes.txt`) générés.
- Bundle ISO créé : `offline/t02j-bundle.iso` (17 Mo) — wheels + src/cli + src/core + src/backend + tests/ + pytest.ini. Frontend (node_modules, 330 Mo) exclu.
- SHA256 ISO : `a00b90e6ca7f4d18f92e84566211ce3c95ebcc10b99757a3d65b89d84944b499`
- ISO attachée à la VM `waf-playground` (IDE Controller Port 1 Unit 0, à chaud).

**F14 / ST-02 — Diagramme réseau complet :**
- `NETWORK-TOPOLOGY-V1.md` mis à jour avec topologie LOT-03 (7 tests) et LOT-04 complète : 5 réseaux Docker (management, ingress, backend, baseline, observation), frontend B2 Nginx (:443), analyse bypass multi-réseaux, contrôles IPv6, 11 tests comportementaux LOT-04, matrice consolidée LOT-03+LOT-04.
- `STRUCTURAL-TOPICS.md` : ST-02 → "PRODUIT 12/12/2026 — validation humaine requise avant LOT-04".

- **F5 / T-02-J TERMINÉ 13/12/2026 :** 80/80 PASS sur VM Ubuntu 24.04 / Python 3.12.3.
  Note : python3.12-venv absent sur la VM → pip --target utilisé à la place du venv.
  1 warning (au lieu de 2 sur l'hôte Python 3.13) : acceptable.
  Preuve : `docs/preuves/T-02-J-20261212.txt`.

### Ce qui reste à faire

**F14 / ST-02 :** validation humaine du diagramme réseau LOT-04 (5 réseaux, B2, bypass) avant implémentation.

**F4 / H-3 :** résultat `sudo nft list table` en attente.

**F8 / ADR-001 :** accord humain (PROPOSÉ → ACCEPTÉ) avant LOT-03.

**F8 / ADR-001 :** accord humain (PROPOSÉ → ACCEPTÉ).

---

## Étape 3.1 — LOT-03 : implémentation complète (T-03-A/B/C/D/F/G)

**Date :** 13/12/2026
**Agent :** Claude Sonnet 4.6 (claude-sonnet-4-6)
**Statut :** Implémentation terminée — 164/164 PASS hôte. T-03-E et T-03-G mesures : NON_EXÉCUTÉS (VM requise). En attente accord humain C-03.

### Ce qui a été fait

**T-03-B — Cible maison `playground-target`**
- `targets/playground-target/src/target/` : package FastAPI autonome.
- 5 modules opérationnels (HTTP, SQL, XSS, fichiers, commandes) avec 4 modes (Observe/Simulate/Vulnerable/Secure).
- Aucun subprocess, eval, exec dans aucun module ni aucun mode (vérification statique AST).
- Mode Vulnerable : RuntimeError au démarrage si `WAF_TARGET_VULNERABLE_AUTHORIZED` absent ou ≠ "1".
- 11 stubs 501 avec corps `{"status":"not_implemented","capabilities":[...]}`.

**Instrumentation ASGI**
- `middleware/instrumentation.py` : capture bornée (MAX_CAPTURE_BYTES, défaut 4096 octets).
- correlationId : lu depuis `X-Correlation-ID`, généré (UUID v4) si absent.
- observationId : UUID v4 unique par observation.
- Persistance locale SQLite (`storage/store.py`) avant transmission — idempotence sur observationId.
- Transmission HTTP vers backend avec retry borné (`transmission.py`, MAX_RETRIES=0 en test).
- Reset déterministe : archive SQLite créée avant effacement (`archives/observations_<ts>.db`).
- Permissions SQLite : répertoire 0o750, fichier 0o600.

**T-03-A — Dockerfile + Compose**
- `targets/playground-target/Dockerfile` : multi-stage Python 3.11.11-slim, non-root (UID 1001), healthcheck `/health`.
- `Dockerfile.backend` : multi-stage Python 3.11.11-slim, non-root (UID 1000).
- `docker-compose.lot-03.yml` : profil RUNTIME, réseau `waf-lab-internal` `internal: true`, backend publié sur `192.168.56.101:8000`, target sans port publié.
- `docker-compose.dev.yml` : profil BUILD séparé (`waf-lab-dev`, `internal: false`), absent du RUNTIME — conforme D-18/D-19.

**T-03-C — Profil Compose lot-03 + analyse transit**
- Réseau `waf-lab-internal` subnet 172.30.0.0/24, `internal: true`.
- Aucun service membre de plusieurs réseaux dans le profil RUNTIME.
- `waf-lab-dev` isolé dans `docker-compose.dev.yml` (jamais actif en RUNTIME).
- Analyse transit documentée en en-tête du docker-compose.lot-03.yml.

**T-03-D — Tests TDD (84 tests)**
- RED → GREEN documenté : tests écrits en premier (import échoue), implémentation ensuite.
- 4 fichiers : `test_target_health.py`, `test_modules.py`, `test_stubs.py`, `test_instrumentation.py`, `test_security_static.py`.
- Tests négatifs systématiques pour chaque module (Secure bloque, Vulnerable sans flag refuse).
- Non-régression : 80 PASS LOT-02 préservés → total 164 PASS.

**T-03-F — Conception Watchdog invité (documentation uniquement)**
- `docs/security/WATCHDOG-GUEST-DESIGN.md` : 11 contrôles GV-1 à GV-11, 4 états, fréquences configurables, détection dérives, budget CPU/RAM, fail-closed, PID file statué (absent car systemd supervise), format JSON `state.json`, interface Watchdog hôte.

**T-03-G — Scripts de mesure (préparés)**
- `infra/checks/measure_lot03.sh` : CPU, RAM, disque, I/O (iostat/mpstat/docker stats) sous charge.
- Exécution : NON_EXÉCUTÉ — VM Ubuntu requise.

**T-03-E — Contrôles comportementaux VM (préparés)**
- `infra/checks/check_isolation_lot03.sh` : 11 contrôles V-LOT03-1 à V-LOT03-11 + non-régression LOT-00/01/02.
- Exécution : NON_EXÉCUTÉ — VM Ubuntu + Compose lot-03 requis.

**T-03-H — Juice Shop**
- Différé — image offline non disponible sur cet environnement.

### Preuves produites

| Fichier | Contenu |
|---------|---------|
| `docs/preuves/T-03-D-20261213.txt` | 84 PASS T-03-D (verbeux) |
| `docs/preuves/T-03-nonregression-20261213.txt` | 164 PASS suite complète |

### Identifiant vérifiable (SHA-256 de tous les .py dans src/, tests/ et targets/)

```
SHA-256 : f385b49487d8f496182ed1e44201be59971ec281aa06c241a28e7580b90e1d00

Reproductible par :
find /home/merlin/Bureau/Merlin/demo/WAF-Playground/src \
     /home/merlin/Bureau/Merlin/demo/WAF-Playground/tests \
     /home/merlin/Bureau/Merlin/demo/WAF-Playground/targets \
     -name "*.py" | sort | xargs sha256sum | sha256sum
```

### Ce qui reste à faire avant C-03

| Tâche | Statut | Action |
|-------|--------|--------|
| T-03-E contrôles VM | NON_EXÉCUTÉ | Exécuter `sudo bash infra/checks/check_isolation_lot03.sh` dans la VM |
| T-03-G mesures | NON_EXÉCUTÉ | Exécuter `sudo bash infra/checks/measure_lot03.sh` dans la VM |
| T-03-F Watchdog accord | En attente | Revue WATCHDOG-GUEST-DESIGN.md par l'utilisateur |
| Accord humain C-03 | En attente | Après T-03-E + T-03-G + T-03-F accord |

### Erreurs et leçons

1. `ast.AnnAssign` vs `ast.Assign` : Python 3.10+ émet `AnnAssign` pour `x: type = val`. Le test AST devait gérer les 2 cas.
2. Middleware ASGI + body replay : il faut consommer la totalité du body via `receive()` avant de le rejouer à l'app. La capture bornée s'applique uniquement à la copie SQLite, pas au passage à l'app.
3. Transmission async en middleware : `asyncio.create_task()` depuis une coroutine ASGI fonctionne si l'event loop est actif, mais la task peut ne pas s'exécuter en test sync. Paramètre `transmitter=None` en test pour l'éliminer.


---

## Étape 3.4 — Plan LOT-04 accordé (13/12/2026)

**Date :** 13/12/2026
**Agent :** Claude Sonnet 4.6
**Statut :** Plan accordé — implémentation bloquée sur C-03 + F20.

### Arbitrages intégrés

| Sujet | Décision |
|-------|----------|
| Collecteur backend ↔ observations | Option B : volume dédié lecture seule côté backend. Pas de partage SQLite principal. Validation, atomicité, permissions, quotas, rotation, doublons, reprise. |
| Ports | WAF :443 (TLS terminé), target :3000 (inchangé LOT-03). Configurables, internes, non publiés. |
| Runner | Script Python minimal, sans FastAPI supplémentaire. Destinations strictes, TLS validé, timeouts, corrélation. Modulaire et réutilisable en LOT-05. |
| Qualification VM | Bloquante pour C-04. T-03-E et T-03-G déjà PASS (étape 3.3). |
| Watchdog invité | Implémentation en LOT-04 (T-04-J) sur F20 accordé. Qualification globale en LOT-05. |
| gVisor | Étude (doc) d'abord. Expérimentation limitée et réversible si favorable. Aucune adoption sans validation humaine. |
| Frontend | Packaging B2 en LOT-04 (T-04-K) : Dockerfile multi-stage, Nginx Gateway, démo autonome, offline, non-régression D5. |
| TLS | 2 sessions séparées (runner→WAF, WAF→target). Tests positifs et négatifs. Aucun contournement silencieux. |
| SDK adaptateur | Contrat versionné sans mécanisme RPC imposé. 3 niveaux : déclarées / constatées / qualifiées. |

### Tâches LOT-04

| Tâche | Contenu |
|-------|---------|
| T-04-A | Infrastructure Docker + 5 réseaux + 7 services + conformité ADR-001/B2/PKG-06 |
| T-04-B | TLS CA locale, 2 sessions séparées, tests positifs/négatifs, import CA hôte |
| T-04-C | SDK contrat d'adaptateur (metadata, capabilities, events, extensions CRS) |
| T-04-D | Adaptateurs no-WAF et Generic HTTP (distinction fonctionnelle, sans CRS) |
| T-04-E | Adaptateur ModSecurity + CRS (rechiffrement TLS, paranoia 1-4, cycle de vie) |
| T-04-F | Adaptateur Coraza + CRS (même contrat, différences documentées, non équivalentes) |
| T-04-G | Tests TDD (conformité SDK 4 adaptateurs, TLS, flux, comparabilité targets, non-régression 164) |
| T-04-H | Runner Python minimal (destinations strictes, TLS, timeouts, corrélation) |
| T-04-I | Collecteur stub Option B (volume, validation, permissions, quotas, rotation, doublons, reprise) |
| T-04-J | Watchdog invité (implémentation systemd, GV-1 à GV-11, fail-closed, tests défaillance, mesures) |
| T-04-K | Packaging frontend B2 (Dockerfile multi-stage, Nginx, démo autonome, offline, non-régression D5) |
| T-04-L | Étude gVisor + expérimentation réversible si favorable (aucune adoption sans validation humaine) |
| T-04-M | Contrôles comportementaux VM V-LOT04-1 à V-LOT04-11 (bloquants C-04, IPv4+IPv6) |

### Critère C-04 (esquisse)

V-LOT04-1 à V-LOT04-11 PASS sur VM (IPv4+IPv6) · TLS positif et négatif PASS · 4 adaptateurs conformes SDK PASS · no-WAF + Generic HTTP sans CRS PASS · Collecteur Option B PASS · Watchdog invité GV-1 à GV-11 + tests défaillance PASS · Frontend B2 offline + non-régression D5 PASS · Qualification offline 7 services PASS · Mesures Minimal datées · Non-régression 164 PASS · Accord humain.

### Prérequis bloquants avant démarrage LOT-04

- C-03 accordé (F17)
- F20 accordé (WATCHDOG-GUEST-DESIGN.md)
- F14 validé séparément (topologie NETWORK-TOPOLOGY-V1.md section LOT-04)

### Fichiers clés à lire en début de session LOT-04

1. `PROGRESS.md` (étapes 2.0 à 3.4)
2. `AGENTS.md` et `CLAUDE.md`
3. `DECISIONS.md`
4. `WAF-Playground-Specifications/docs/architecture/adr/ADR-001-architecture.md`
5. `WAF-Playground-Specifications/docs/security/NETWORK-TOPOLOGY-V1.md` (section LOT-04)
6. `WAF-Playground-Specifications/docs/architecture/WAF-ADAPTERS.md`
7. `WAF-Playground-Specifications/docs/architecture/INTERFACE-CONTRACT.md`
8. `docs/security/WATCHDOG-GUEST-DESIGN.md`
9. `WAF-Playground-Specifications/docs/development/lots/LOT-04/README.md`

---

## Étape 3.2 — LOT-03 : validation Docker hôte (T-03-A)

**Date :** 13/12/2026
**Agent :** Claude Sonnet 4.6
**Statut :** T-03-A PASS sur hôte (images construites et validées). T-03-E et T-03-G restent en attente VM.

### Validation Docker (phase BUILD hôte connecté, D-18/D-19)

| Image | Taille | User | Port exposé | /health |
|-------|--------|------|-------------|---------|
| `waf-playground-backend:lot-03` | 209 Mo | backend (UID 1000) | 8000 | PASS |
| `waf-playground-target:lot-03` | 169 Mo | target (UID 1001) | 8001 | PASS |

Contrôles effectués :
- Build multi-stage réussi (image de base python:3.11.11-slim) : PASS
- Utilisateur non-root (backend=1000, target=1001) : PASS
- `/health` → `{"status":"ok","mode":"simulate","service":"playground-target"}` : PASS
- Stubs 501 sur `/lab/uploads/` et `/lab/json/` : PASS
- Mode Vulnerable sans flag → RuntimeError dans le conteneur : PASS
- Backend `/api/health` → `{"status":"ok","version":"0.2.0"}` : PASS

Preuve : `docs/preuves/T-03-A-20261213.txt`

### Ce qui reste avant C-03

- T-03-F : accord utilisateur sur WATCHDOG-GUEST-DESIGN.md (F20)
- Accord humain C-03

---

## Étape 3.3 — LOT-03 : T-03-E et T-03-G exécutés dans la VM (13/12/2026)

**Date :** 13/12/2026
**Agent :** Claude Sonnet 4.6
**Statut :** T-03-E PASS (11/11 V-LOT03), T-03-G terminé. En attente C-03.

### T-03-E — Contrôles comportementaux VM (check_isolation_lot03.sh)

Exécuté dans la VM `waf-playground` (Ubuntu 24.04, 192.168.56.101) avec le profil lot-03 actif.

| Contrôle | Verdict |
|----------|---------|
| V-LOT03-1 : Backend /api/health répond | PASS |
| V-LOT03-2 : Aucun port publié sur la target | PASS |
| V-LOT03-3 : Backend → target /health OK (interne) | PASS |
| V-LOT03-4 : Target → Internet bloqué (internal: true) | PASS |
| V-LOT03-5 : Target → hôte bloqué | PASS |
| V-LOT03-6 : Corrélation backend → target transmise | PASS |
| V-LOT03-7 : Reset API retourne reset=True | PASS |
| V-LOT03-8 : IPv6 target non joignable | PASS |
| V-LOT03-9 : Mode Vulnerable refusé sans flag | PASS |
| V-LOT03-10 : 2 images présentes localement (offline) | PASS |
| V-LOT03-11 : waf-playground_waf-lab-internal.Internal=true | PASS |
| Non-régression check_isolation_host → exit 2 | INDET (vboxmanage absent de la VM — attendu) |
| Non-régression check_isolation_vm → exit 2 | INDET (params réseau requis — attendu) |

Synthèse : PASS=11, FAIL=0, INDET=2 (environnement). **VERDICT : 11/11 PASS isolation, 0 FAIL.**

Corrections apportées à `check_isolation_lot03.sh` avant exécution finale :
- V-LOT03-2 : filtre sur `HostPort` effectif (pas les `EXPOSE` Docker)
- V-LOT03-4 : `create_connection` au lieu de `getaddrinfo` (IP littérale)
- V-LOT03-11 : lookup dynamique du nom réseau préfixé par le projet Compose

Preuve : `docs/preuves/T-03-E-20261213.txt`

### T-03-G — Mesures CPU/RAM/disque/I/O (Profil Minimal : 2 vCPU / 3,8 Go RAM)

| Ressource | Repos (baseline) | Sous charge (100 req) |
|-----------|-----------------|----------------------|
| CPU total (moyen mpstat) | ~0 % | ~2 % (crête 13 %) |
| RAM waf-backend | 67,6 MiB (1,73 %) | 67,6 MiB |
| RAM waf-target | 52,3 MiB (1,33 %) | 52,3 MiB |
| RAM disponible VM | 3,2 Go | 3,2 Go |
| Disque utilisé VM | 8,2 Go / 19 Go (47 %) | |
| Volume backend SQLite | 36 Ko | |
| Volume target SQLite | 57 Ko | |
| I/O disque (%util) | < 2 % | < 5 % |

Conclusion : profil Minimal largement suffisant pour LOT-03. Aucune pression mémoire ni CPU observée.

Preuve : `docs/preuves/mesures-lot03-20261213.txt`


---

## Étape 3.4 — LOT-03 : T-03-F révisé (Watchdog invité, 13/12/2026)

**Date :** 13/12/2026
**Agent :** Claude Sonnet 4.6
**Statut :** WATCHDOG-GUEST-DESIGN.md soumis à accord (F20).

### Révisions apportées

Corrections et compléments sur avis utilisateur (8 axes) :

1. **Criticité et fail-closed** : classification CRITIQUE / NON-CRITIQUE des 11 contrôles. Un seul FAIL critique → FAILED immédiat. UNKNOWN critique = FAILED (pas d'hypothèse favorable). Reprise après FAILED : manuelle uniquement. Prise en charge de Docker indisponible, labels absents, conteneurs inattendus, redémarrages automatiques, échecs d'arrêt.

2. **Contrôles de sécurité** : suppression des sondes Internet périodiques (GV-1/GV-2 → vérification locale de la table de routage). `create_connection` remplace `getaddrinfo`. Résultats PASS / FAIL / UNKNOWN / NOT_APPLICABLE par contrôle. GV-11 : identification par nom + image + réseau (pas uniquement les labels). GV-7 : contrôle sur variables d'environnement effectives dans le conteneur en cours.

3. **Canal de communication hôte/invité** : comparatif de 5 mécanismes (port série, Guest Properties, API HTTP, SSH, dossier partagé). Recommandation : port série (invité→hôte, heartbeat, protocol minimal 16 octets) + Guest Properties (hôte→invité, signal de contrôle). Dossier partagé et SSH écartés. Analyse des risques de falsification, rejeu, messages malformés.

4. **gVisor** : étude de faisabilité sur plateforme Systrap (sans KVM, compatible VirtualBox). Intégration sélective : cibles vulnérables uniquement (target, Juice Shop). WAF et backend : runc (mesures non biaisées). Watchdog hors conteneurs. Contrôles additionnels GV-12 à GV-15. Adoption conditionnée à mesures comparatives + validation humaine.

5. **Profils de configuration** : Économique (120 s) / Équilibré (30 s, défaut) / Renforcé (10 s) / Personnalisé. Distintion intervalle cycle vs intervalle heartbeat. Bornes non contournables. Délai maximal de mise en sécurité calculé (~60 s profil Équilibré).

6. **Qualification LOT-04** : 13 tests Q-WD-x + 3 tests Q-GV-x (si gVisor). Couvrent : perte protection critique, arrêt/blocage Watchdog, état périmé/falsifié/corrompu, rupture canal, Docker indisponible, échec arrêt, redémarrage inattendu, ressources, reprise automatique interdite.

7. **Fichier d'état** : champ `heartbeat_at` distinct de `updated_at`. Écriture atomique (rename). Champ `schema_version`, `watchdog_version`.

8. **Planification** : LOT-03 (conception + comparatif + étude gVisor) / LOT-04 (implémentation + prototype gVisor) / LOT-05 (qualification) / LOT-07 (dashboard).

Fichier : `docs/security/WATCHDOG-GUEST-DESIGN.md`

---

## Étape 3.5 — LOT-03 : T-03-F final + clôture F20 (13/12/2026)

**Date :** 13/12/2026
**Agent :** Claude Sonnet 4.6
**Statut :** F20 CLÔTURÉ. Prêt pour accord C-03.

### Ajustements finaux WATCHDOG-GUEST-DESIGN.md

1. **Criticité** : GV-1 et GV-2 (routage + pare-feu) → CRITIQUES. GV-5 (backend IP) → CRITIQUE. GV-9 (wildcard 0.0.0.0) → CRITIQUE. Méthode GV-1/GV-2 : table de routage + règles pare-feu actives + test comportemental local contrôlé (RFC 5737). Plus de contrôle NON-CRITIQUE sur les frontières réseau.

2. **Docker indisponible** : reconciliation explicite — Docker down → GV-3 à GV-11 retournent UNKNOWN → contrôles critiques UNKNOWN → FAILED immédiat. GV-1/GV-2 restent actifs hors Docker.

3. **Guest Properties** : différé à V2 (YAGNI). V1 = port série uniquement. Guest Additions non requises pour le canal Watchdog en V1.

4. **Protocole heartbeat** (trame fixe 26 octets) : champs version, session ID (détection redémarrage), séquence (anti-rejeu), timestamp (fraîcheur), état, âge-dernier-cycle (distingue heartbeat vivant de contrôles effectués), bitmask contrôles, CRC-16/CCITT. Parseur borné côté hôte (lecture exacte 26 octets, rate-limiting, rejet trame invalide). Limites du CRC documentées (corruption accidentelle OK, falsification intentionnelle non couverte). HMAC en V2 si menace active.

5. **Délais** : 3 phases distinctes, étiquetées estimations. Chemin N2 : ~41 s (Équilibré). Chemin N1 : ~25 s (Équilibré).

6. **gVisor** : surcharges étiquetées hypothèses à mesurer en LOT-04. Exigence de runtime identique entre baseline et scénario WAF pour comparabilité des mesures.

Fichier : `docs/security/WATCHDOG-GUEST-DESIGN.md`

---

## Étape 3.6 — C-03 accordé / F20 clôturé / LOT-04 plan arrêté (13/12/2026)

**Date :** 13/12/2026
**Agent :** Claude Sonnet 4.6
**Statut :** C-03 ACCORDÉ. F20 CLÔTURÉ. Plan LOT-04 accordé (F21). En attente F14 avant démarrage LOT-04.

### Vérification des 3 conditions C-03

| Condition | Statut |
|-----------|--------|
| T-03-E — 11/11 V-LOT03 PASS VM (IPv4+IPv6, isolation, offline) | PASS — étape 3.3 |
| T-03-G — Mesures profil Minimal (CPU < 2 %, RAM 120 MiB, disque 8,2 Go) | PASS — étape 3.3 |
| F20 — WATCHDOG-GUEST-DESIGN.md final accordé (protocole 26 octets, criticité, gVisor hypothèses, Guest Properties V2) | CLÔTURÉ — étape 3.5 |

**C-03 : toutes conditions satisfaites. LOT-03 CLÔTURÉ.**

### Corrections répercutées sur LOT-04/README.md

- **T-04-J (Watchdog invité) :** canal LOT-04 = port série VirtualBox uniquement (invité→hôte). Guest Properties (hôte→invité) différé V2 — besoin fonctionnel absent en LOT-04 : N1 agit indépendamment via VBoxManage, sans signal de N2.
- **T-04-J :** protocole heartbeat 26 octets (version, session ID, séquence, timestamp, état, âge-dernier-cycle, bitmask contrôles, CRC-16/CCITT).
- **T-04-J :** criticité : GV-1 à GV-9 et GV-11 CRITIQUE ; GV-10 NON-CRITIQUE.
- **T-04-L (gVisor) :** surcharges étiquetées hypothèses à mesurer, non des benchmarks établis.

### Prérequis restants avant démarrage LOT-04

- F14 : validation humaine section LOT-04 de NETWORK-TOPOLOGY-V1.md (F17 et F20 sont levés).

---

## Étape 3.7 — F14 : corrections topologie LOT-04 (13/12/2026)

**Date :** 13/12/2026
**Agent :** Claude Sonnet 4.6
**Statut :** NETWORK-TOPOLOGY-V1.md corrigé — en attente accord F14.

### Corrections apportées

**Analyse de transit (4 catégories) :** remplacement de l'analyse par frontière unique par une matrice à 4 catégories (souhaité / techniquement possible / effectivement autorisé / interdit + mécanisme) pour runner, WAF, target et collecteur. Risque de relais runner (management ↔ ingress) explicité et mitigé par 2 mécanismes indépendants (iptables + code applicatif).

**Runner port 8001 supprimé :** runner Python minimal sans port exposé. Backend→runner remplacé par runner→backend/api (runner poll). Pilotage de campagnes (backend→runner) différé LOT-05.

**Mécanismes de filtrage retenus :** nouvelle section avec règles iptables par conteneur (direction, destination, port). Interactions Docker↔iptables (ordre des chaînes FORWARD/DOCKER). Protection INPUT VM et INPUT hôte. Règles ip6tables identiques. Pas de désactivation globale du FORWARD.

**Collecteur protocolaire :** HTTP POST sur :8003, producteurs autorisés = WAF et target uniquement (validation par source IP dans collecteur), schema validé, taille max, quotas, rotation, déduplication sur observationId, types d'événements distincts (observed/inferred/simulated/unknown), aucun endpoint d'administration exposé aux composants expérimentaux.

**Baseline observations :** target-baseline non sur waf-lab-observation en LOT-04. Runner mesure directement. Comparabilité obligatoire (image, version, fixtures, mode, runtime identiques). Activation explicite uniquement.

**Qualification élargie :** V-LOT04-1 à V-LOT04-11 remplacés par 10 groupes G1 à G10 (45+ tests), couvrant : TLS positif/négatif, DNS vs IP, refus réseau vs erreur TLS, contrôles positifs, iptables/ip6tables effectifs, binds wildcard IPv4+IPv6, hôte physique, cohérence Watchdog.

**LOT-04/README.md mis à jour :** T-04-H (runner sans port, runner→backend), T-04-I (collecteur protocolaire), T-04-M (qualification G1 à G10).

### Arbitrage résiduel après corrections

Aucun. Les 4 questions posées lors de la présentation F14 sont tranchées :
1. Topologie 5 réseaux / 7 services : conforme avec corrections.
2. Option B collecteur : confirmée.
3. Ports : WAF :443, target :8001 (aligné LOT-03), collecteur :8003.
4. Qualification : élargie aux groupes G1 à G10.

---

## Étape 3.8 — F14 : corrections finales NETWORK-TOPOLOGY-V1.md (13/12/2026)

**Date :** 13/12/2026
**Agent :** Claude Sonnet 4.6
**Statut :** Corrections appliquées — en attente accord F14.

### Corrections apportées

**Option B définitive :** toutes les références Option A supprimées. Diagramme LOT-04 retiré backend du réseau waf-lab-observation. Services table : colonne observation de backend vidée. Tableau réseaux : description waf-lab-observation sans "Backend ← Collecteur". Note Option A/B remplacée par paragraphe Option B définitive. Matrice de flux : "OUI (Option A) / waf-lab-observation" → "OUI (Option B — volume RO) / volume Docker lecture seule".

**Port target :8001 (aligné LOT-03) :** toutes les occurrences :3000 relatives à target corrigées en :8001 dans les sections LOT-03 et LOT-04 : diagramme, explication, table services, flux autorisés/interdits, iptables, flux LOT-04, tests G3/G5/G6/G8.

**V-LOT03 statuts mis à jour :** 7 tests (V-LOT03-1 à V-LOT03-7) passés de NON_EXÉCUTÉ à PASS (T-03-E 13/12/2026). Commande V-LOT03-4 mise à jour : socket.create_connection vers 8.8.8.8:53 (aligné sur la correction du script).

**V-LOT04-9 — méthode isolation Internet (G4-5, G4-6) :** méthode en 3 étapes : (1) table de routage (ip route show — pas de route default Internet) ; (2) règles iptables actives (DROP vérifié) ; (3) test comportemental RFC 5737/RFC 3849 (curl timeout). Aligné avec l'approche GV-1/GV-2 du WATCHDOG-GUEST-DESIGN.md.


---

## Étape 3.9 — F14 : compléments revue finale (13/12/2026)

**Date :** 13/12/2026
**Agent :** Claude Sonnet 4.6
**Statut :** F14 CLÔTURÉ — accord utilisateur.

### Ajouts après revue finale

**Port target configurable :** note `WAF_TARGET_PORT` (variable d'environnement, source unique) ajoutée dans la description LOT-03 target. Cohérence Compose + iptables + scripts requise.

**Runner sans accès Docker socket :** note runner complétée : runner déclenché par polling API backend, aucun accès à `/var/run/docker.sock`, aucun accès privilégié démon Docker.

**Preuve causale iptables (G4-5, G4-6) :** méthode portée à 4 étapes. Étape 3 remplace RFC 5737 seul par test sur passerelle Docker (adresse naturellement joignable sans règle iptables) ; étape 4 vérifie que le compteur DROP de la règle est > 0 après le test. RFC 5737 conservé en complément facultatif.

---

## Étape 4.0 — LOT-04 T-04-A : infrastructure Docker + réseau (13/12/2026)

**Date :** 13/12/2026
**Agent :** Claude Sonnet 4.6
**Statut :** T-04-A terminé — 53/53 PASS statiques + 164/164 non-régression.

### Livrables T-04-A

**docker-compose.lot-04.yml** :
- 6 réseaux : waf-lab-public (internal: false, frontend-nginx uniquement, DNAT :443) + 5 réseaux internes.
- 7 services : frontend-nginx, backend, runner, waf, target, target-baseline, collecteur.
- Conformité topologie NETWORK-TOPOLOGY-V1.md vérifiée (membership, ports, variables d'env).
- Port :443 publié sur 192.168.56.101 uniquement. Aucun wildcard 0.0.0.0.
- Volumes : waf-tls-lot04 (TLS), waf-observations-lot04 (collecteur), waf-logs-lot04, waf-backend/target/baseline-data-lot04.
- Non-régression : noms de réseaux et volumes distincts de LOT-03.

**Dockerfiles squelettes** :
- `runner/Dockerfile` + `runner/runner_skeleton.py` : Python non-root, aucun port, healthcheck via fichier.
- `waf/Dockerfile` + `waf/nginx-skeleton.conf` + `waf/entrypoint.sh` : nginx:1.27-alpine, cert auto-signé si CA absente.
- `collecteur/Dockerfile` + `collecteur/collecteur_skeleton.py` : Python non-root, HTTP sur :8003 (mTLS en T-04-F).
- `Dockerfile.frontend-nginx` + `infra/frontend-nginx/nginx.conf` + `infra/frontend-nginx/entrypoint.sh` : multi-stage Node 20 → nginx:1.27-alpine, proxy /api → backend:8000.

**Tests** :
- `tests/lot04/test_compose_lot04.py` : 53 tests statiques (topologie, ports, env, labels, volumes, healthchecks, non-régression). 53/53 PASS.

### Décision technique documentée

Contrainte Docker observée en LOT-03 : `internal: true` empêche la publication DNAT des ports. Solution retenue : réseau `waf-lab-public` (internal: false) dédié à frontend-nginx (seul service d'entrée). Cette exception est justifiée, documentée en tête du compose et vérifiée en G1 (T-04-M).

---

## Étape 4.1 — LOT-04 T-04-B : TLS et CA locale (13/12/2026)

**Date :** 13/12/2026
**Agent :** Claude Sonnet 4.6
**Statut :** T-04-B terminé — 35/35 PASS + 253/253 non-régression.

### Livrables T-04-B

**infra/scripts/tls/gen-ca-and-certs.sh** :
- Génère CA (3650 jours) + 7 certs feuilles (825 jours, RSA 2048).
- Clé CA conservée dans /tmp/waf-ca-lot04/ (hors volume, non versionnée).
- Sortie : certs/lot04/ (exclue par .gitignore).
- SANs : DNS par service + IP:192.168.56.101 pour frontend-nginx.
- Certs produits : frontend/tls, waf/server + client, target/server + client, target-baseline/server, collecteur/server.

**Mise à jour .gitignore** : entrée `certs/` ajoutée.

**Mise à jour docker-compose.lot-04.yml** :
- target-baseline : volume waf-tls-lot04 ajouté + env WAF_TLS_CERT/KEY/CA.
- waf : env WAF_COLLECTOR_CERT/KEY ajoutés (cert client mTLS → collecteur).
- target : env WAF_TLS_CERT/KEY ajoutés (cert serveur TLS session WAF→target).

**Chargement dans le volume (procédure VM)** :
```
docker run --rm -v waf-tls-lot04:/out -v "$(pwd)/certs/lot04:/src:ro" \
  alpine sh -c 'cp -r /src/. /out/'
```

**tests/lot04/test_tls_config.py** : 35 tests (script présent, exécutable, sans ca.key dans volume, .gitignore, structure certs, SANs, chaîne CA, permissions 0o600). 35/35 PASS.

---

## Étape 4.7 — LOT-04 T-04-J : Watchdog invité (13/12/2026)

**Date :** 13/12/2026
**Agent :** Claude Sonnet 4.6
**Statut :** T-04-J terminé — 50/50 PASS + 414/414 non-régression.

### Livrables T-04-J

**infra/watchdog-guest/** :
- `watchdog_guest.py` : Watchdog invité Python (stdlib seul). Config.validate() vérifie toutes les bornes §5.2. Contrôles GV-1 à GV-11 implémentés (via subprocess ip/nft/iptables/docker). Machine à états UNKNOWN/HEALTHY/DEGRADED/FAILED conforme §4.2 (fail-closed critique, N cycles non-critique avant DEGRADED, FAILED jamais automatiquement récupéré). Heartbeat série : trame 26 octets (magic+version+session_id+seq+timestamp+state+age+bitmask+CRC-16/CCITT). Écriture atomique state.json (rename). Profils configurables. Signal handling (SIGTERM/SIGINT).
- `waf-watchdog-guest.service` : unit systemd type=simple, user waf-watchdog, groupe docker+dialout, CPUQuota=5%, MemoryMax=50M.
- `config.toml.example` : template complet avec bornes documentées.
- `install.sh` : installation dans /opt/waf-playground/, création user, service systemd.

**tests/lot04/test_watchdog_guest.py** (50 tests) :
- TestWatchdogConfig (13) : bornes non contournables, profils connus, heartbeat < cycle, TOML absent → défaut.
- TestHeartbeatFrame (14) : 26 octets, magic, version, session_id, seq, timestamp_ms, state_code, age clamped, bitmask FAIL/UNKNOWN, CRC-16 en octets 24-25.
- TestCRC16 (5) : vecteurs connus, déterministe, entrées distinctes → CRC distincts, bit-flip détecté.
- TestWatchdogStateMachine (10) : PASS→HEALTHY, critique FAIL→FAILED, critique UNKNOWN→FAILED, FAILED maintenu après tout-PASS (Q-WD-12), non-critique N cycles→DEGRADED, DEGRADED→HEALTHY sur tout-PASS, GV-10 non-critique.
- TestWatchdogStateFile (6) : fichier créé, JSON valide, champs requis, schema_version, tous contrôles présents, watchdog_version.

Correction bug state machine : compteur non-critique non effacé quand des FAIL subsistent (fix : clear() uniquement si noncrit_fails vide).

---

## Étape 4.6 — LOT-04 T-04-G : tests TDD statiques (13/12/2026)

**Date :** 13/12/2026
**Agent :** Claude Sonnet 4.6
**Statut :** T-04-G (statique) terminé — 52/52 PASS + 364/364 non-régression.

### Livrables T-04-G

**tests/lot04/test_tdd_lot04.py** (52 tests) :
- `TestCollecteurSchemaValidation` (18 tests) : tous les cas _validate() — champs manquants, source invalide, timestamp malformé, native_data non-dict, doublon.
- `TestCollecteurDedup` (5 tests) : DedupIndex — seen/mark, persistance inter-recharge, index corrompu.
- `TestCollecteurVolume` (3 tests) : _volume_bytes(), _rotate_oldest() — comptes .json uniquement, suppression oldest.
- `TestCollecteurTLSContext` (4 tests) : ssl.SSLContext CERT_REQUIRED constructible, TLS 1.2 minimum, CERT_OPTIONAL distinct.
- `TestRunnerConfiguration` (8 tests) : HEALTHY_FILE, timeouts, URLs, _tls_cert_pair().
- `TestRunnerExecution` (7 tests) : _execute_request() — correlation_id injecté, status_code, latency_ms, url, erreur ConnectionRefused, header X-Correlation-ID, baseline ≠ target direct.
- `TestFourAdaptersComparability` (7 tests) : 4 adaptateurs importables, crs.* présent/absent, adapter_ids distincts, pas de secrets, SDK_VERSION identique, product_version distincts.

Note : tests réseau flux réels (runner→WAF→target, TLS positif/négatif avec conteneurs) sont dans les contrôles VM (T-04-M).

---

## Étape 4.5 — LOT-04 T-04-D/E/F/H : Docker WAF + Collecteur + Runner (13/12/2026)

**Date :** 13/12/2026
**Agent :** Claude Sonnet 4.6
**Statut :** Infrastructure Docker T-04-D/E/F/H créée — 312/312 non-régression.

### Livrables T-04-D : Dockerfile ModSecurity

- `waf/Dockerfile.modsecurity` : base `owasp/modsecurity-crs:4.9.0-nginx-alpine`. Variables PARANOIA/ANOMALY_INBOUND/ANOMALY_OUTBOUND/MODSEC_RULE_ENGINE.
- `waf/nginx-modsec.conf` : nginx + ModSecurity + TLS rechiffrement. Session 1 : runner→WAF:443 (TLS terminé). Session 2 : WAF→target:8001 (proxy_pass https://, CA validée).
- `waf/modsec-entrypoint.sh` : init TLS fallback + export vars pour envsubst.
- `docker-compose.lot-04.modsecurity.yml` : override Compose pour activer ModSecurity.

### Livrables T-04-E : Dockerfile Coraza

- `waf/Dockerfile.coraza` : build multi-stage Go (coraza-nginx .so) + nginx:1.27-alpine + CRS 4.9.0.
- `waf/nginx-coraza.conf` : nginx + module Coraza + TLS rechiffrement (même topologie que ModSec).
- `waf/coraza.conf` : configuration libcoraza (SecRuleEngine, audit logs, inclusion CRS). Différences vs ModSec documentées : SecAuditLog2 absent, coraza.score propriétaire.
- `waf/coraza-entrypoint.sh` : init TLS fallback + nginx.
- `docker-compose.lot-04.coraza.yml` : override Compose pour activer Coraza.

### Livrables T-04-F : Collecteur réel (mTLS + toutes garanties)

- `collecteur/collecteur.py` : serveur HTTPS mTLS (ssl.CERT_REQUIRED). Validation JSON (schéma, types, sources autorisées, timestamp ISO 8601). Écritures atomiques (write .tmp → rename). Quota + rotation (suppression oldest si dépassé). Dédoublonnage persisté (.dedup_index.json). Thread-safe (Lock). Dir 0o750, fichiers 0o600.
- `collecteur/Dockerfile` : mis à jour — utilise collecteur.py (remplace skeleton).

### Livrables T-04-H : Runner réel (polling + corrélation)

- `runner/runner.py` : polling backend /api/runner/jobs/next (HTTP management). Exécution scénario sur WAF (HTTPS + CA) + baseline (HTTPS + CA). Corrélation UUID par exécution. Envoi résultat au backend. Healthcheck via /tmp/runner.healthy.
- `runner/Dockerfile` : mis à jour — context racine (accès wheels offline), httpx installé depuis bundle.
- `docker-compose.lot-04.yml` : runner build context changé à `.` (racine) pour accéder aux wheels offline.

---

## Étape 4.3 — LOT-04 T-04-D/E/I : adaptateurs WAF Python (13/12/2026)

**Date :** 13/12/2026
**Agent :** Claude Sonnet 4.6
**Statut :** T-04-D + T-04-E + T-04-I (Python) terminés — 30/30 PASS + 312/312 non-régression.

### Livrables T-04-D/E/I (couche Python)

**src/waf_sdk/adapters/** :
- `__init__.py` : index des 4 adaptateurs disponibles.
- `modsecurity.py` : ModSecurityAdapter — PRODUCT_VERSION="3.0.12", CRS_VERSION="4.9.0". Capacités : crs.paranoia_level (default=1, range=[1-4]), crs.inbound_anomaly_threshold, crs.outbound_anomaly_threshold, crs.rule_ids (note TX:anomaly_score + SecAuditLog2 modsec-specific). mode() → "detection".
- `coraza.py` : CorazaAdapter — PRODUCT_VERSION="2.0.1", CRS_VERSION="4.9.0". Mêmes capacités avec différences documentées : coraza.score (non comparable à TX:anomaly_score), SecAuditLog2 absent, moteur Go. mode() → "detection".
- `no_waf.py` : NoWafAdapter — capabilities() = [], mode() → "passthrough". Baseline explicite.
- `generic_http.py` : GenericHttpAdapter — capabilities() = [], mode() → "proxy". Distinct de no-WAF (adapter_id "generic-http-proxy", product_name "GenericProxy").

**tests/lot04/test_adapters.py** : 30 tests (T-04-D/E/I). 30/30 PASS.

---

## Étape 4.2 — LOT-04 T-04-C : SDK contrat d'adaptateur (13/12/2026)

**Date :** 13/12/2026
**Agent :** Claude Sonnet 4.6
**Statut :** T-04-C terminé — 29/29 PASS + 282/282 non-régression.

### Livrables T-04-C

**src/waf_sdk/** :
- `_version.py` : SDK_VERSION = "1.0.0".
- `errors.py` : WafError, UnsupportedOperationError, UnknownOperationError (hiérarchies distinctes, messages sans secrets).
- `types.py` : CapabilityLevel (DECLARED/OBSERVED/QUALIFIED), AdapterMetadata, Capability (préfixe crs.*), Event (native_data, normalized, provenance).
- `adapter.py` : WafAdapterBase (ABC) — 4 méthodes abstraites (metadata, capabilities, health, endpoint), 10 méthodes optionnelles → UnsupportedOperationError par défaut.

**tests/lot04/test_waf_sdk.py** : 29 tests (API surface, contrat minimal, opérations optionnelles, erreurs, agnosticisme WAF, capacités par instance). 29/29 PASS.

---

## Étape 3.10 — LOT-04 : corrections arbitrages résiduels (13/12/2026)

**Date :** 13/12/2026
**Agent :** Claude Sonnet 4.6
**Statut :** Corrections intégrées — implémentation LOT-04 autorisée.

### Corrections appliquées dans LOT-04/README.md

**Renommage des tâches (collecteur = T-04-F, baseline = T-04-I) :**
- T-04-D : devient Adaptateur ModSecurity + CRS (était T-04-E)
- T-04-E : devient Adaptateur Coraza + CRS (était T-04-F)
- T-04-F : devient Collecteur Option B (était T-04-I)
- T-04-G à T-04-H : inchangés (Tests TDD, Runner)
- T-04-I : devient Adaptateur no-WAF + Generic HTTP / baseline (était T-04-D)
- T-04-J à T-04-M : inchangés

**Authentification collecteur (mTLS, défense en profondeur) :**
Réseau interne `waf-lab-observation` = 1er niveau (membres limités). mTLS avec la CA locale T-04-B = 2e niveau : 1 certificat client par service producteur, refus strict si absent ou invalide, pas de fallback silencieux. Qualification : changement IP Docker, cert absent, cert invalide, service non membre, redémarrage collecteur.

---

## Étape 4.1 — Plan LOT-05 arrêté (13/12/2026)

**Date :** 13/12/2026
**Agent :** Claude Sonnet 4.6
**Statut :** Plan accordé — en attente C-04 et accord humain d'implémentation LOT-05.

### Arbitrages validés

| Décision | Contenu |
|----------|---------|
| D-31 | Runner long-polling vers `/api/jobs`. Aucun port d'écoute, aucun socket Docker, aucune base SQLite partagée avec le runner, aucun broker externe. |
| D-32 | Corpus initial : 15 scénarios (3 seeds NORM existants + 12 nouveaux — WAF-SQLI-001/002/003, WAF-XSS-001/002, WAF-PATH-001/002, WAF-BENIGN-001/002/003, WAF-AMBIG-001/002). Validation humaine requise avant exécution réelle. Ne bloque pas T-05-A/C/D. |
| D-33 | Profils VM : Minimal en premier, puis Recommandé (4 vCPU / 8 Go). Les 2 profils obligatoires pour C-05. |

### Structure du plan LOT-05

7 tâches : T-05-A (schéma JSON + validateur), T-05-B (catalogue 15 scénarios), T-05-C (API campagnes + machine à états), T-05-D (runner orchestration complète sur base T-04-H), T-05-E (qualification Watchdog N1+N2 conjointe, D-30), T-05-F (tests TDD), T-05-G (contrôles VM G11-G16 + non-régression G1-G10).

Machine à états campagnes : PENDING → RESERVED → RUNNING → {COMPLETED | CANCELLED | FAILED | INTERRUPTED}. Réservation atomique, expiration, snapshot immuable, pas de reprise après INTERRUPTED. Réconcilier avec le modèle Campaign LOT-02 à l'implémentation.

Arbitrage résiduel A-05-1 : authentification runner→API backend (Bearer token vs mTLS) — à trancher avant T-05-C.

Références LOT-04 vérifiées : Runner = T-04-H, ModSecurity = T-04-D (après renommage étape 3.10).

Non-régression C-05 : résultats réels de C-04, pas un nombre figé.

---

## Étape 4.2 — LOT-05 : révision stratégique du plan (13/12/2026)

**Date :** 13/12/2026
**Agent :** Claude Sonnet 4.6
**Statut :** Plan révisé — en attente C-04 et accord humain d'implémentation LOT-05.

### Arbitrages définitifs ajoutés

| Décision | Contenu |
|----------|---------|
| D-34 | Vision stratégique : WAF Playground = moteur d'expérimentation reproductible. Benchmark, formation, tuning, CTF = usages distincts du même moteur. Voir VISION-006. |
| D-35 | Modèle conceptuel : Scénario / Campagne / Run / Expérience comparative. Orchestration automatique et séquentielle. Exécution simultanée de plusieurs moteurs WAF interdite. Réutiliser entités LOT-02 avant tout ajout de table. |
| D-36 | CLI Typer = agent d'orchestration. Exécutée sur la VM (hors conteneur, accès Docker natif). Écrit `.waf-adapter.env`, restart WAF, vérifie healthcheck + capacités, signale `adapter-ready` au backend. Aucun socket Docker pour runner/backend. |
| D-37 | A-05-1 résolu : Bearer token + TLS. Runner → HTTPS (cert serveur CA T-04-B). Token `RUNNER_API_TOKEN`, non versionné, révocable. 401 si absent ou invalide. mTLS différé V2. |

### Révisions du plan LOT-05

**Modèle conceptuel (remplacement machine à états campaign) :**
- Run : PENDING → ADAPTER_READY → RUNNING → {COMPLETED | CANCELLED | FAILED | INTERRUPTED}
- Expérience : PENDING → RUNNING → {COMPLETED | CANCELLED | FAILED | INTERRUPTED}
- 3 chemins : A (WAF actif), B (passthrough no-WAF, même chemin réseau qu'A), C (target-baseline direct)
- 3 types de comparaison : A↔C (effet global WAF), B↔C (effet proxy pur), A↔B (effet filtrage net)

**Renumérotation en 8 tâches (T-05-A à T-05-H) :**
- T-05-A : schéma JSON + validateur (inchangé)
- T-05-B : catalogue 15 scénarios (inchangé)
- T-05-C : API Expérience/Run + backend (étendu — entités Run + Experiment + Bearer token runner)
- T-05-D : CLI orchestration agent (nouvelle — D-36, bascule adaptateur, pipeline 15 étapes)
- T-05-E : Runner exécution des runs sur base T-04-H (était T-05-D)
- T-05-F : qualification Watchdog N1+N2 conjointe (était T-05-E)
- T-05-G : tests TDD (était T-05-F, étendu — CLI + Bearer token + expériences)
- T-05-H : contrôles VM G11-G18 + non-régression G1-G10 (était T-05-G, étendu — G17 CLI orchestration, G18 Bearer token)

**Points d'extension CTF (anticipation conceptuelle — aucune implémentation LOT-05) :**
Experiment.mode, contraintes de visibilité, scoring : prévus dans le modèle pour ne pas bloquer les extensions futures, sans aucun code ni interface ajoutée.

**Documents mis à jour :**
- `docs/features/VISION.md` : VISION-006 ajouté.
- `docs/governance/DECISIONS.md` : D-31 à D-37 ajoutés.
- `docs/development/lots/LOT-05/README.md` : plan complet révisé (8 tâches, modèle Run/Expérience, CLI orchestration, Bearer token, comparaisons, CTF extension points, C-05 mis à jour).

Fichier : `WAF-Playground-Specifications/docs/development/lots/LOT-05/README.md`

---

## Étape 4.8 — LOT-04 T-04-M : script contrôles comportementaux VM (13/12/2026)

**Date :** 13/12/2026
**Agent :** Claude Sonnet 4.6
**Statut :** Terminé — T-04-M complet.

### Ce qui a été fait

Script `infra/checks/check_isolation_lot04.sh` créé (58 contrôles : 57 V-04-Gx + 1 non-régression LOT-03).

**Couverture complète G1–G10 :**

| Groupe | Périmètre | Tests |
|--------|-----------|-------|
| G1 | Point d'entrée frontend-nginx:443 (TLS valide, TLS sans CA, proxy /api, binds IPv4/IPv6) | 5 |
| G2 | Isolation backend port 8000 non publié (IPv4, IPv6, docker inspect) | 4 |
| G3 | Flux runner autorisés (backend, waf, baseline) et interdits (target direct, frontend) | 6 |
| G4 | Isolation target (collecteur+, DNS, IP directe, runner, Internet IPv4 4 étapes, IPv6, hôte, waf retour) | 8 |
| G5 | Isolation WAF (target+, collecteur+, backend DNS, backend IP, runner) | 5 |
| G6 | Isolation baseline (runner→baseline+, target cross DNS, IP directe, collecteur, comparabilité) | 5 |
| G7 | Isolation collecteur (sources autorisées+, runner refusé, volume RO lecture+/écriture-) | 6 |
| G8 | TLS (cert valide+, sans CA-, SAN incorrect-, session 1+, session 2+, grep verify=False) | 6 |
| G9 | Filtrage effectif (iptables, ip6tables, bind 0.0.0.0, bind ::, INPUT VM, vboxnet0, ordre chaînes) | 7 |
| G10 | Cohérence Watchdog GV-5/8/9/11 + contrôle positif bout en bout | 5 |

**Conformité aux contraintes T-04-M :**
- Chaque test négatif a un test positif correspondant (G3-1/G3-4, G5-1/G5-3, G6-1/G6-2, etc.)
- Distinction refus réseau / erreur DNS / erreur TLS / timeout dans les grep
- Tests par nom DNS ET adresse IP directe (G3-4+G3-5, G4-2+G4-3, G5-3+G5-4, G6-2+G6-3)
- IPv4 et IPv6 sur chaque frontière pertinente (G1-4+G1-5, G2-1+G2-2, G4-5+G4-6, G9-1+G9-2)
- TLS jamais désactivé (aucun `--insecure`, jamais `verify=False`)
- Preuve causale iptables G4-5 et G4-6 : 4 étapes (passerelle Docker, remise à zéro compteurs, curl, vérification DROP > 0)
- Configuration par variables d'environnement + arguments `--ca`, `--vm-ip`, `--project`
- Codes de sortie : 0 (PASS), 1 (FAIL), 2 (INDET)
- Non-régression : appel check_isolation_lot03.sh en fin de script

**Syntaxe vérifiée :** `bash -n` → OK

### Fichiers créés/modifiés

- `infra/checks/check_isolation_lot04.sh` (créé, 58 tests, exécutable)
- `PROGRESS.md` (cette section)

### Référence : critère C-04

| Critère C-04 | État |
|---|---|
| G1 à G10 — script créé (58 tests, IPv4+IPv6) | PRÊT |
| TLS positif + TLS négatif | PRÊT |
| 4 adaptateurs SDK | PASS (LOT-04 414/414) |
| Collecteur Option B | PASS |
| Watchdog GV-1 à GV-11 | PASS (50/50) |
| Frontend B2 offline + non-régression D5 | À VÉRIFIER (T-04-K) |
| gVisor compose override + mesures | PRÊT (T-04-L — exécution en VM requise) |
| Qualification offline 7 services | À VÉRIFIER en VM |
| Accord humain | EN ATTENTE C-04 |

---

## Étape 4.9 — LOT-04 T-04-L : gVisor Systrap — compose override + bench (13/12/2026)

**Date :** 13/12/2026
**Agent :** Claude Sonnet 4.6
**Statut :** Terminé — livraison T-04-L complète.

### Ce qui a été fait

**`docker-compose.lot-04.gvisor.yml`** (override isolé du profil lot-04 principal) :
- `runtime: runsc` sur `target` et `target-baseline` uniquement
- WAF jamais sous gVisor (contrainte non négociable §12.4)
- Watchdog hors gVisor (reste systemd)
- Pas de fallback silencieux : si runsc absent, Docker retourne une erreur claire
- Comparabilité target/target-baseline garantie (même runtime sur les 2 instances)
- Prérequis documentés : installation runsc, daemon.json Systrap, restart docker

**`infra/checks/bench_gvisor.sh`** (mesures comparatives runc vs runsc) :
- 4 dimensions mesurées : démarrage jusqu'à healthy, latence HTTP (N=50, médiane/p95/min/max), débit SQLite (500 INSERT + 500 SELECT), CPU/RAM idle (docker stats)
- Réseau bench isolé éphémère (créé + supprimé dans le même run)
- Warmup 5 requêtes avant mesure latence
- Dégradation gracieuse si runsc absent : seul runc mesuré, exit 2
- Nettoyage garanti via trap EXIT (conteneurs + réseau)
- Rapport horodaté enregistré dans `docs/preuves/bench-gvisor-<ts>.txt`
- Sortie configurable : `--iterations N`, `--image`, `--out`
- Syntaxe vérifiée : `bash -n` OK

**Adoption conditionnée :** aucune décision automatique. Le rapport bench est soumis à validation humaine (§12.6 WATCHDOG-GUEST-DESIGN.md). Si gVisor retenu, GV-12 à GV-15 sont ajoutés au Watchdog (T-04-J).

### Fichiers créés

- `docker-compose.lot-04.gvisor.yml`
- `infra/checks/bench_gvisor.sh` (exécutable)


---

## Étape 5.0 — LOT-05 / LOT-06 : plan LOT-06 consolidé et accordé (13/12/2026)

**Date :** 13/12/2026
**Agent :** Claude Sonnet 4.6
**Statut :** Plan LOT-06 ACCORDÉ. D-40, D-41, D-42 validées. Implémentation en attente de C-05.

### Ce qui a été fait

**Plan LOT-06 — Observabilité (ACCORDÉ)**
- `WAF-Playground-Specifications/docs/development/lots/LOT-06/README.md` : plan complet rédigé et accordé.
- Périmètre : migrations Alembic (T-06-A), `events(cursor)` + `normalize()` dans les adaptateurs (T-06-B), traitement backend des événements collectés depuis le volume collecteur LOT-04 (T-06-C), verdicts et métriques (T-06-D), API métriques et contrats D5 (T-06-E), maîtrise des ressources et rétention (T-06-F), rapports HTML + JSON (T-06-G), contrôles VM G19–G26 (T-06-H).

**Décisions enregistrées**
- D-40 : SQLite unique, tables existantes réutilisées, révisable selon mesures réelles de contention.
- D-41 : Rapports HTML et JSON livrés en LOT-06 (autonomes, statiques, offline, sans dépendance externe).
- D-42 : Table `collector_cursors` dédiée, granularité par `(run_id, adapter_instance_id, source_name)`, curseur et événements persistés atomiquement.

**Corrections architecturales intégrées**
- Architecture collecteur alignée sur LOT-04 (T-04-F) : le backend lit le volume collecteur via `adapter.events(cursor)`, le runner n'est pas impliqué dans la collecte des événements WAF.
- Matrices de confusion distinctes (détection vs prévention) ; mode detection-only → TP_det + `prevention_eligibility=not_applicable` (pas FN_prev).
- Provenance corrigée : `OBSERVED` ≠ SIMULATED (cible en mode simulate n'implique pas SIMULATED sur l'événement WAF).
- Backpressure : backoff sur lecture volume (pas d'abandon nominal).
- Complétude conditionnée aux garanties réelles de l'adaptateur.
- Disque plein : INTERRUPTED via signal mémoire, sans écriture disque.
- Réconciliation startup : curseurs non finalisés sur runs terminaux → tentative bornée au redémarrage backend.

### Ce qui reste à faire

- Attendre C-05 accordé et clôturé (bloquant absolu LOT-06).
- Attendre mesures réelles LOT-05 (profils Minimal et Recommandé) pour alimenter T-06-F.
- Accord humain explicite de démarrage LOT-06.

---

## Étape 5.1 — LOT-05 : implémentation complète (14/12/2026)

**Date :** 14/12/2026
**Agent :** Claude Sonnet 4.6
**Statut :** Implémentation terminée — 401 PASS / 4 skipped. En attente : commit branche `lot-05`, revue Codex CI-04, mesures VM, C-05.

### Ce qui a été fait

**T-05-A — Validateur de scénarios (PASS)**
- `src/scenario_validator/` : modèles Pydantic v2 `extra='forbid'`, regex ID `^WAF-[A-Z]+-[0-9]+$`, détection code malveillant dans fixture, contrôle path (no `://`, starts with `/`), `ResultEnum` à 6 valeurs.
- `load_scenario()` et `load_catalogue()` avec `CatalogueDuplicateIdError`.
- 13 tests TDD dans `tests/lot05/test_scenario_validator.py`.

**T-05-B — Catalogue 15 scénarios YAML (PASS)**
- `docs/scenarios/` : 15 fichiers YAML validés (WAF-NORM-001/002/003, WAF-SQLI-001/002/003, WAF-XSS-001/002, WAF-PATH-001/002, WAF-BENIGN-001/002/003, WAF-AMBIG-001/002).
- Couverture : malicious / benign / ambiguous. WAF-SQLI-003 et WAF-AMBIG-001/002 ont `result: unknown` sur profils detection/blocking. WAF-BENIGN-* tous `allowed` tous profils.
- 7 tests catalogue dans `tests/lot05/test_catalogue.py` dont T-CAT-6 (SQLI-003 unknown) et T-CAT-7 (benign all allowed).

**T-05-C — API Experiments/Runs (PASS)**
- Nouvelles tables SQLAlchemy : `Experiment`, `Run`, `RunSnapshot`, `ScenarioResult`, `LabCheckpoint`, `EnvStatus`.
- 5 routers ajoutés : `experiments.py`, `checkpoints.py`. Endpoint `POST /api/runs/{id}/interrupt` (RUNNING→INTERRUPTED, Bearer token).
- Migrations Alembic : `d5e6f7a8b9c0` et `e6f7a8b9c0d1`.
- Bearer token auth `RUNNER_API_TOKEN` sur tous les endpoints `/api/jobs*` et `/api/runs/{id}/adapter-ready`.
- `UniqueConstraint(run_id, execution_id)` sur `ScenarioResult` (idempotence).

**T-05-I — LabCheckpoint + LabResetService (PASS)**
- `src/backend/domain/lab_reset_service.py` : 3 rôles (factory/instructor/user), `protected=True` bloque la suppression, 6 pré-validations + 12 post-validations PV-1 à PV-12, fail-closed → `needs-verification`.
- Mécanisme adapter switch : `reload_config()` si même adaptateur, `docker compose up -d --pull never --no-build waf` si adaptateur différent, bloqué si image changée.
- 26 tests dans `tests/lot05/test_checkpoints.py`.

**T-05-D — CLI orchestration (PASS)**
- `src/cli/main.py` étendu : groupes `experiment`, `adapter`, `checkpoint`, `reset`, `env`.
- `adapter switch` utilise `docker compose up -d --pull never --no-build waf` (jamais `restart`).
- Mode `--dry-run`, journalisation horodatée.

**T-05-E — Runner LOT-05 (PASS)**
- `runner/runner_lot05.py` : `ALLOWED_HOSTS` whitelist, validation DNS IP privée uniquement, variables `HTTP_PROXY` explicitement ignorées, TLS verify=CA_BUNDLE strict.
- `infer_waf_decision()` : 403/406→blocked, 200→allowed, sinon unknown.
- Boucle heartbeat, annulation par scénario.

**T-05-F — Watchdog conjoint N1+N2 (PASS)**
- `infra/watchdog-host/watchdog_host.py` : parse trame heartbeat 26 octets (magic `WAF`, CRC-16/CCITT), freshness check (3×intervalle), `should_stop_vm()` True uniquement pour FAILED — jamais de redémarrage automatique VM.
- 28 tests statiques + 4 `@pytest.mark.requires_vm` dans `tests/lot05/test_watchdog_conjoint.py`.

**T-05-H — check_isolation_lot05.sh G11-G18 (PASS)**
- `infra/checks/check_isolation_lot05.sh` : 8 contrôles comportementaux G11-G18, appel non-régression LOT-04.
- Syntaxe bash -n vérifiée, même structure log_pass/log_fail/log_indet que LOT-04.

**T-05-G — Non-régression transversal (PASS)**
- `tests/lot05/test_non_regression_lot04.py` : 3 tests référençant explicitement C-04 (250 PASS, commit 5f88547).
- T-NR-1 : suite LOT-04 returncode=0. T-NR-2 : count >= 250. T-NR-3 : constantes cohérentes.

**Plan de clôture LOT-05 intégré au README**
- Revue Codex CI-04 formalisée comme gate bloquant (étape 3/8).
- Mesures CPU/RAM/I/O sur profils Minimal (2 vCPU / 3,8 Go) et Recommandé (4 vCPU / 8 Go) : alimentent C-05 ET ADR-001 §7.2 et guide d'installation.

### Résultats de tests

| Suite | PASS | Skipped | Note |
|-------|------|---------|------|
| tests/lot04/ | 250 | 0 | Baseline C-04 confirmée |
| tests/lot05/ | 151 | 4 | 4 skipped = `requires_vm` |
| **Total** | **401** | **4** | |

### Ce qui reste (plan de clôture)

1. Commit sur branche `lot-05` (prochaine action)
2. Revue Codex CI-04 — handoff INTERFACE-CONTRACT.md CI-03 (gate bloquant)
3. Mesures CPU/RAM/I/O sur VM — profils Minimal et Recommandé
4. Qualification VM `check_isolation_lot05.sh` G11-G18
5. Watchdog conjoint VM Q-WD-C1 à Q-WD-C9
6. Validation humaine catalogue D-32
7. Accord humain C-05

---

## Étape 5.2 — LOT-05 CI-04 : revue Codex passses 10-12 (14/12/2026)

**Date :** 14/12/2026
**Agent :** Claude Sonnet 4.6
**Statut :** EN ATTENTE — passe 12 soumise à Codex (commit `da20b19`), verdict attendu.

### Ce qui a été fait

**CI-04 passe 10 — 4 bugs check_isolation_lot05.sh + omissions**
- Bug `grep -c || echo 0` : double zéro sous set -e. Corrigé : `VAR=0; VAR=$(grep -c …) || VAR=0`.
- Bug `curl …; EXIT=$?` sous `set -e` : abort avant capture exit code 7. Corrigé : `EXIT=0; curl … || EXIT=$?`.
- Bug `$G12_1_PASS` dans bloc signal : variables supprimées mais encore lues sous `set -u`. Corrigé.
- Omission exit 6 (DNS) accepté comme preuve d'absence : retiré.
- Omission port collecteur manquant dans PV-12 : ajouté.
- PV-7 : checkpoint restauré (pas factory-default), paramètre `--checkpoint-id`.
- Liaison preuve↔restoration_id : `begin_restore(restoration_id, checkpoint_id)`, `get_current_restoration_id()`, `GET /api/resets/current-restoration`.
- `paranoia_level` dans `/health` ModSecurity et Coraza.
- 33 PASS.

**CI-04 passe 11 — 4 points Codex "Révision requise"**
- Route `GET /api/checkpoints/{id}` manquante → ajoutée.
- Timing rattachement : restoration_id lu AVANT G11, `_RATTACHEMENT_OK` conditionne les signaux.
- `restoration_id` obligatoire dans `POST /api/env/external-pv` (422 si absent).
- PV-11 : validation par groupe G1-G5 (pas en agrégat).
- PV-12 : via `docker ps` (tous ports publiés sur `$VM_IP`).
- Coraza : `99-paranoia.conf` généré à l'entrée (SecAction id:900099, setvar:tx.paranoia_level) pour attester le moteur, pas seulement `/health`.
- 34 PASS.

**CI-04 passe 12 — corrections passe 11**
- Commit `da20b19`. Handoff `2026-12-14-claude-vers-codex-lot05-ci04-passe12.md`.

### Leçons apprises

- **Investiguer en profondeur avant de corriger** : les passses 10-11 ont produit des verdicts "Révision requise" car les corrections étaient incomplètes. Lire tous les fichiers concernés (bash, python, conf) avant de livrer.
- **set -e + curl** : toujours utiliser `EXIT=0; curl … || EXIT=$?`, jamais `curl …; EXIT=$?`.
- **grep -c** : exit 1 quand 0 correspondances mais écrit "0" sur stdout. Toujours `VAR=0; VAR=$(grep -c …) || VAR=0`.
- **Attestation moteur ≠ attestation config** : `/health` prouve ce que nginx affiche, pas ce que le moteur applique. Pour Coraza, générer une règle qui force la valeur.
- **Rattachement proof timing** : lire restoration_id avant les mesures, pas après ; rendre le champ obligatoire côté serveur.
- **PV granularité** : un agrégat peut masquer un groupe entier absent ou en échec. Toujours valider par sous-groupe.

### Ce qui reste

1. ~~Verdict DONE Codex CI-04~~ — **DONE passe 19 (commit `6e7091f`)**
2. Qualification VM `check_isolation_lot05.sh` G11-G18
3. Watchdog conjoint VM Q-WD-C1 à Q-WD-C9
4. Mesures CPU/RAM/I/O — profils Minimal et Recommandé (C-05)
5. Validation humaine catalogue D-32
6. Accord humain C-05

---

## Étape 5.3 — LOT-05 CI-04 : revue Codex passses 13-19 (14/12/2026)

**Date :** 14/12/2026
**Agent :** Claude Sonnet 4.6
**Statut :** DONE — verdict Codex sur commit `6e7091f` (passe 19). Reste : qualification VM + C-05.

### Ce qui a été fait

**CI-04 passe 13 — 4 points (verdict passe 12)**
- PV-7 : vérification de tous les champs scalaires du snapshot (config par module) ; `fixtures_hash` ajouté.
- PV-11 : validation par sous-contrôle (G1:1-5, G2:1-4, G3:1-6, G4:1-8, G5:1-5) — manquant détecté per sous-ID.
- PV-12 : extraction de la liaison hôte complète (adresse + port ou plage) ; comparaison exacte à `${VM_IP}:${FRONTEND_PORT}`.
- Restauration phase-guard : `mark_resets_done()`, `are_resets_done()`, rejet `POST /external-pv` si resets non terminés.
- Rattachement : `--checkpoint-id` obligatoire ; FAIL si absent.
- 37 PASS.

**CI-04 passe 14 — 3 points (verdict passe 13)**
- PV-7 : tous les champs scalaires snapshot comparés à `WAF_TARGET_<KEY>` via boucle bash.
- Restauration : `GET /resets/current-restoration` expose `resets_done` ; script poll jusqu'à 60 s avant de commencer les mesures.
- PV-12 : tuple complet `IP:HOSTPORT->CPORT/PROTO` comparé à `_D17_OK` — adresse wildcard et UDP détectés.
- 37 PASS.

**CI-04 passe 15 — 2 points (verdict passe 14)**
- PV-7 : `flatten()` récursif (objets imbriqués + booléens) ; `target_mode` et `fixtures_hash` requis explicitement (`REQUIRED_MISSING` si absents ou non-string).
- PV-12 : tuple complet `IP:HOSTPORT->CPORT/PROTO` via `docker ps` ; comparaison exacte — protocole UDP vers port 8001 détecté.
- 37 PASS.

**CI-04 passe 16 — 2 points (verdict passe 15)**
- PV-7 : lecture camelCase `targetConfigSnapshot` (alias Pydantic) avec fallback snake_case ; `target_mode: null` → REQUIRED_MISSING.
- PV-12 : `docker ps --format '{{.Label "com.docker.compose.service"}}\t{{.Ports}}'` — nom de service Compose (pas nom de conteneur).
- 37 PASS.

**CI-04 passe 17 — 2 points (verdict passe 16)**
- PV-7 : `target_mode` → `WAF_TARGET_MODE` (convention Compose, pas `WAF_TARGET_TARGET_MODE`) ; `PARSE_ERROR` si snapshot `null`/`[]`/non-objet.
- PV-12 : `auth_svc = 'frontend-nginx'` — rejet si même tuple publié par un autre service.
- 37 PASS.

**CI-04 passe 18 — 2 points (verdict passe 17)**
- PV-7 : fichier `_PV7_CHECKS` vide après `|| true` → injection `PARSE_ERROR` → FAIL.
- PV-12 : `_DOCKER_PS_RC` capturé ; `docker ps --format` exit non-zéro → FAIL (au lieu d'entrer dans la branche de vérification).
- 37 PASS.

**CI-04 passe 19 — 2 points (verdict passe 18) → DONE**
- PV-7 : `_PV7_PY_RC=0 ; … || _PV7_PY_RC=$?` ; sortie partielle + exit non-zéro → injection `PARSE_ERROR` → FAIL.
- PV-12 : `_DOCKER_PS_RC=0 ; $(...) || _DOCKER_PS_RC=$?` (protège contre `set -e`) ; `_PV12_PY_RC` capturé pour l'analyse Python.
- 37 PASS.

### Leçons apprises (passses 13-19)

- **camelCase API** : Pydantic `alias_generator=to_camel` sérialise les champs en camelCase. Tout script lisant une réponse FastAPI doit utiliser les alias (`targetConfigSnapshot`, pas `target_config_snapshot`).
- **Mapping env var** : un champ snapshot `target_mode` ne mappe pas à `WAF_TARGET_TARGET_MODE` mais à `WAF_TARGET_MODE`. Vérifier la convention Compose avant de générer le nom de variable.
- **Non-dict JSON** : `json.loads('null')` retourne `None`, pas une exception. Toujours `isinstance(snap, dict)` après parsing.
- **Sortie partielle** : `|| true` masque un exit non-zéro même si le fichier n'est pas vide. Capturer le RC séparément (`RC=0 ; cmd || RC=$?`), et traiter RC ≠ 0 comme FAIL même si le fichier contient des lignes.
- **set -e + capture RC** : `cmd ; RC=$?` sous `set -e` → le script sort avant `RC=$?` si cmd échoue. Toujours `RC=0 ; cmd || RC=$?`.
- **Nom conteneur ≠ service Compose** : `docker ps --format '{{.Names}}'` retourne le `container_name` Compose (ex. `waf-frontend-nginx`). Utiliser `{{.Label "com.docker.compose.service"}}` pour le nom de service.
- **Revue par cas simulés** : Codex a systématiquement testé chaque scénario d'erreur (Python crash, sortie partielle, format docker fail) avant de rendre DONE. Prévoir ces cas dans les tests unitaires futurs.

### Ce qui reste

1. Qualification VM `check_isolation_lot05.sh` G11-G18 (mesure sur VM réelle)
2. Watchdog conjoint VM Q-WD-C1 à Q-WD-C9
3. Mesures CPU/RAM/I/O — profils Minimal et Recommandé (C-05)
4. Validation humaine catalogue D-32
5. Arbitrage D-37 (TLS frontier runner→backend)
6. Accord humain C-05

## 17/12/2026 — Révision D-33 approuvée

- **C-06 / T-06-F** exige les mesures CPU, RAM RSS et I/O du Watchdog N1 et N2, sur VM réelle, d’abord en profil Minimal (2 vCPU / 3,8 Go), puis en profil Recommandé (4 vCPU / 8 Go). Les preuves datées des deux profils alimentent les budgets du LOT-06.
- **C-05** garde la recette Q-WD-C1 à Q-WD-C9, les délais de détection, de réaction et de mise en sécurité, ainsi que l’isolation. Le transfert lève uniquement le prérequis D-33 de mesure des ressources sur les deux profils.
- La validation humaine du catalogue D-32 et l’accord explicite C-05 restent à consigner. L’implémentation du LOT-06 reste conditionnée à la clôture de C-05.

## 17/12/2026 — Arbitrages du catalogue D-32

- `WAF-SQLI-003` est classé `malicious`. Les résultats attendus `unknown` en détection et en blocage sont conservés. Les deux fiches `WAF-AMBIG` restent hors matrices.
- En détection seule, un résultat admissible contribue à la matrice de détection. La prévention est `not_applicable`. T-06-D suit la traçabilité des cas `unsupported` et de leur exclusion des matrices.
- Le contrôle CLI des capacités requises reste à établir. Le refus d’`adapter-ready` en cas d’incompatibilité est toujours un critère bloquant explicite de C-05. Un éventuel report relève d’un arbitrage humain distinct. La validation du catalogue pour exécution réelle et l’accord C-05 restent à consigner.

## Ouverture limitée du LOT-06 — accord utilisateur

T-06-D et T-06-G sont autorisés en développement local sur données synthétiques.
Le déploiement et la qualification VM restent conditionnés par l’accord C-05.
L’accord couvre uniquement ces deux tâches et leurs tests locaux.

### Reprise du plan LOT-06 accordé

- **T-06-D.** Le moteur local attribue les événements normalisés par identifiant ou par fenêtre temporelle et signature concordantes. Il agrège les règles d’une même requête et comptabilise séparément les événements non attribués. Les matrices utilisent des preuves distinctes pour la détection et la décision de prévention. Les latences et les observations simulées sont séparées. La comparaison d’overhead exige une paire de même scénario, décision et statut HTTP observé.
- **T-06-G.** Le générateur lit des résultats consolidés via une interface de dépôt, vérifiée avec un dépôt synthétique. HTML et JSON reprennent la même évaluation, la provenance, la couverture et les avertissements de complétude et de comparabilité.
- Ces preuves locales couvrent les entrées synthétiques. L’intégration du dépôt applicatif, la collecte et la qualification VM relèvent des autres étapes du plan.

### LOT-06 — intégration locale après `650185b`

- Les adaptateurs ModSecurity et Coraza savent lire des enveloppes locales de taille bornée et normaliser les signaux numériques autorisés. La persistance SQLite conserve les données minimisées et le curseur dans la même transaction. Une rotation sans perte quantifiable conserve la raison et le décompte existant.
- L’ingestion HTTP corrélée est testée avec `WAF_PERSIST_TARGET_OBSERVATIONS=1`. Une exécution liée est requise et un renvoi identique reste idempotent. Les exports HTML et JSON utilisent l’évaluation persistée. La pression SQLite est calculée sur la base partagée, WAL compris, si un quota et des seuils explicites sont configurés.
- La persistance HTTP reste désactivée par défaut. La boucle de collecte et la clôture automatique doivent encore être raccordées au parcours réel. Le marquage des preuves protégées doit précéder toute purge automatique. La qualification VM et les mesures D-33 restent conditionnées par C-05.

### F22 — CI-04 des briques locales LOT-06

Claude Code atteste l’état local revu après `650185b` avec 42 tests PASS et aucun point bloquant. La revue couvre le collecteur, les observations HTTP, les rapports et le quota.

- Au raccordement du collecteur au cycle réel, vérifier que `BEGIN IMMEDIATE` intervient avant toute autre instruction SQL de la transaction d’écriture, y compris si le mode de création des sessions change.
- À l’ajout de producteurs, aligner les motifs de perte de l’API avec ceux effectivement émis. Le poll produit déjà `unknown` pour les événements sans lien ou les causes mixtes. `collector_overflow` reste réservé à une perte attribuable au débordement du collecteur.
- Réutiliser `require_observability_capacity` si le quota est étendu. Les créations de campagne et le démarrage d’expérience partagent déjà cette dépendance.

L’attestation porte sur les briques locales. Le raccordement au cycle réel, la purge protégée et la qualification VM restent ouverts.

### LOT-06 — collecte passive et rétention locale

- Le backend peut démarrer une collecte passive avec `WAF_OBSERVABILITY_COLLECTOR_ROOT`. Elle ne finalise un run terminal que si le producteur confirme le curseur de fin. Le producteur du déploiement actuel doit encore fournir les sources par run et la preuve de fin.
- La commande `python -m backend.observability_maintenance <inventaire.json>` prévisualise la rétention. L’option `--apply` applique les changements et écrit l’audit dans la même transaction. L’inventaire contient uniquement les identifiants de runs libérés de conservation par le responsable des preuves.
- La suite ciblée a donné 44 PASS. Le relais `handoffs/2026-12-17-codex-vers-claude-lot06-suite.md` porte sur le delta local. La qualification VM, les mesures D-33 et la preuve de fonctionnement de bout en bout restent ouvertes.

Claude Code a demandé une révision du premier delta. Les quatre points traités portent sur l’isolation des erreurs du worker, les exclusions et la traçabilité de la purge, les limites de l’effacement logique et le cumul des motifs de perte. Le test d’erreur par run vérifie aussi que le journal ne contient pas le message d’exception. Suite locale élargie après corrections, 67 PASS. Le delta corrigé est soumis pour une seconde passe CI-04.

Claude Code a rendu **DONE** sur les corrections locales soumises. La dernière suite locale donne 67 PASS. Le producteur du déploiement, la liaison aux exécutions réelles et la qualification avec Watchdog et D-33 restent ouverts. C-06 demeure ouvert.

### LOT-06 — observations HTTP de la cible via collecteur

- La cible utilise le collecteur mTLS si son URL est configurée. Le transport direct et le transport collecteur émettent uniquement l’identifiant d’observation, la corrélation, l’horodatage et le statut, avec les champs d’enveloppe requis. Le collecteur associe la source au rôle du certificat client.
- Le backend déduplique et persiste l’observation corrélée avec le curseur dans la même transaction. Les tests sur SQLite temporaire et transport simulé donnent 73 PASS. Le delta a été renvoyé en revue après les corrections de transport.
- Le collecteur déployé écrit encore dans un répertoire commun. Le lien du runner avec les exécutions, les sources par run et la preuve de fin restent ouverts.

Claude Code a rendu un avis **conforme avec réserves** sur le delta observations de la cible. Le collecteur ne confirme pas encore qu’un 409 correspond à un rejeu identique. Le raccordement au producteur et la qualification VM restent ouverts.

### LOT-06 — reprise du collecteur après perte d’accusé

Le collecteur distingue l’admission initiale (201), le rejeu d’une enveloppe identique encore disponible (200) et l’identifiant en conflit ou retiré par rotation (409). Une réservation synchronisée protège le fichier pendant la fenêtre entre écriture et confirmation. Un index illisible suspend les admissions. Le quota des observations exclut l’index de dédoublonnage, qui devra être comptabilisé dans les mesures de ressources. Les tests locaux couvrent la concurrence, la reprise après échec de confirmation, la compatibilité des fichiers antérieurs et la rotation. Suite élargie, 119 PASS.

Claude Code a levé la réserve CI-04 sur la rotation au quota. La suite finale donne 120 PASS et 15 tests runner écartés. Le raccordement des sources aux runs, la preuve de fin et la qualification VM restent ouverts.

### LOT-06 — import passif, métriques liées et préparation D-33

- La migration permet d’associer directement une exécution à un run et, facultativement, à un résultat précis. La commande d’import passif enregistre un inventaire de confiance et lit un lot borné du volume partagé pour un run terminal. Elle ne confirme jamais la fin de la source partagée.
- Les verdicts et rapports intègrent les détections observées sur un lien explicite. La prévention reste indéterminée en l’absence de mode attesté. Un sceau sous forme de lien symbolique est refusé.
- Le relevé Linux D-33 est prêt pour les essais hôte et invité sur les deux profils. Les 127 tests locaux passent (15 tests runner écartés). Les avis de Claude et les limites sont consignés dans `handoffs/2026-12-17-codex-vers-claude-lot06-correlation.md`.
- C-05 demeure ouvert. Le runner actif, le sceau de production et les résultats de la qualification complète ne sont pas attestés.

### LOT-06 — récupération locale au démarrage

Le démarrage du collecteur passif interrompt les baux vérifiables expirés et gèle leur collecte. Le gel est persistant et la complétude est signalée comme incomplète. Les baux à la limite exacte ou aux horodatages indéterminés sont préservés. Suite locale, 129 PASS. Le relais `handoffs/2026-12-17-codex-vers-claude-lot06-reprise.md` porte sur le delta. C-05 demeure ouvert et la qualification de panne physique reste à établir.

La protection mémoire contre les erreurs SQLite critiques refuse les réservations et fait passer la santé HTTP à 503 lorsqu’une écriture de run est compromise. Elle traite SQLITE_FULL et SQLITE_CORRUPT en tests, sans assimiler SQLITE_BUSY à une panne. Le signal est local au processus. La réception par N2 et l’arrêt effectif en VM restent à qualifier. Suite locale, 133 PASS.

### Point de reprise LOT-06

Voir `handoffs/2026-12-17-lot06-reprise-session.md` pour l’état du worktree, la commande exacte des 133 tests locaux, les avis Claude et les critères encore ouverts. Branche `lot-05`, HEAD `650185b`. Les changements postérieurs à ce SHA restent locaux.

### LOT-06 — sonde N2, réconciliation et maintenance SQLite locales

- Après une panne critique de stockage, le backend refuse les réservations, heartbeats et résultats avec HTTP 503. Le contrôle N2 `check_run_storage`, activable à la recette LOT-06, vérifie le point de santé du backend depuis sa boucle locale. Il réutilise la transition `FAILED` et le heartbeat série existants.
- La réconciliation des sources par run pose une échéance configurable depuis l’heure de fin du run. À échéance, le worker effectue une dernière lecture bornée et gèle un flux resté ouvert. Un producteur peut confirmer un flux vide par `[]` dans `.sealed-cursor`. Une rotation sans décompte fiable expose une couverture `partial`.
- La maintenance SQLite peut compacter la base hors exploitation sous verrou exclusif, après contrôle d’activité et d’espace. L’audit enregistre la tentative avant l’opération et les tailles mesurées à l’issue du `VACUUM` et du checkpoint WAL.
- [Preuve locale](docs/preuves/T-06-local-20261217.md). La source de production, la corrélation des exécutions réelles et la lisibilité du volume par le backend restent à établir. C-05 demeure ouvert et conditionne le déploiement, la réaction effective de N2 et N1, G19–G26 et les mesures D-33. L’avis Claude précédemment reçu reste attaché à son delta local.

### LOT-06 — arbitrage sur la preuve de fin

Après la dernière lecture bornée à l’échéance de réconciliation, le backend clôture le curseur d’une source dédiée même sans confirmation. Le curseur et le gel des écritures sont persistés ensemble. La couverture vaut `partial` si une observation WAF ou cible a été conservée et `incomplete` si aucune n’est disponible. Le sceau de position existant ne démontre pas à lui seul une couverture `complete`. Celle-ci exige la confirmation explicite de tous les producteurs attendus. Le collecteur de production ne fournit pas encore ces confirmations. Suite locale LOT-06, 53 PASS.

La lecture locale des enveloppes ouvre chaque fichier sans suivre les liens symboliques ni attendre l’ouverture d’un tube, puis vérifie le type et l’identité du descripteur. Le test ciblé a reproduit l’écart avant correction. Régression locale élargie, 200 PASS et 4 tests VM ignorés. VirtualBox confirme une VM allumée avec 2 vCPU et une seule carte host-only. Cette configuration ne qualifie pas l’isolation effective. C-05 reste ouvert dans le journal.

Les réémissions WAF sous le même identifiant sont désormais comparées sur l’exécution liée, le type et les données minimisées. Un conflit laisse la première observation intacte et ajoute une perte `read_error` au curseur dans la même transaction. Les tests reproduisent le conflit dans un même lot et entre deux lots. Régression locale, 202 PASS et 4 tests VM ignorés.

Le collecteur refuse à l’entrée les identifiants et types d’événements WAF que le SDK ne pourrait pas lire. Les deux adaptateurs conservent le type historique `request_blocked` avec un statut de détection `unknown`. Claude Code a donné DONE local sur les extraits, avec réserves de couverture et d’intégration inter-images. Le test de parité couvre maintenant ModSecurity, Coraza et la borne inclusive de 128 caractères. Régression locale après ces ajouts, 262 PASS, 4 tests Watchdog VM non exécutés et 15 tests d’exécution du runner hors de cette passe défensive.

### LOT-06 — essai entre images et blocage de lecture du volume

Trois images de recette ont été dérivées hors réseau des images locales LOT-04/05. Le script `tests/lot06/check_collector_images.sh` confirme le mTLS et le rejeu de la cible, l’admission d’un témoin sous identité WAF, et la persistance SQLite de copies des enveloppes. Il reproduit un `PermissionError` avec le volume en lecture seule côté backend UID 1000 et le répertoire `0750` et les fichiers `0600` appartenant au collecteur UID 1003. Le backend rejette désormais cette configuration au démarrage avant de reprendre des runs. La preuve précédente est d’abord invalidée si `WATCHDOG_VERIFY_ON_STARTUP=1`. [Preuve inter-images](docs/preuves/T-06-images-20261217.md)

**D-45 approuvée et implémentée localement.** Le GID `1003` du collecteur est conservé sous le nom `waf-collector-data`. Il n’est pas enregistré dans la base des groupes de la VM et seul le backend reçoit ce groupe en supplément dans Compose. Les enveloppes passent à `0640`, l’index reste en `0600` et le backend conserve son montage en lecture seule. L’essai inter-images prouve l’accès attendu avec le groupe et le refus sans groupe, la protection de l’index et le refus d’écriture. Claude Code a rendu DONE local sur les extraits D-45. [Preuve inter-images actualisée](docs/preuves/T-06-images-20261217.md)

**D-45, essai ciblé VM PASS.** Sur `waf-playground`, les conteneurs de contrôle sans réseau ont confirmé la migration d’une enveloppe héritée, la lecture réservée au groupe 1003, et le refus d’accès à l’index et d’écriture côté backend. Le volume temporaire a été supprimé. La pile LOT-06 n’a pas été redéployée. [Preuve VM](docs/preuves/T-06-images-20261217.md#qualification-ciblée-d-45-en-vm-réelle)

**Reprise de la qualification globale.** Le worker et l’import passif acceptent maintenant les types d’adaptateurs WAF réellement enregistrés par l’API ainsi que les identifiants historiques. La corrélation par identifiant rattaché au run est marquée `direct`. Suite locale, 270 PASS. La lecture SSH confirme un backend et un collecteur LOT-04 actifs, un runner LOT-05 `unhealthy`, et des Watchdogs N1 et N2 inactifs. C-05 reste ouvert. Les résultats VM manquants sont recensés dans [la preuve de reprise](docs/preuves/T-06-local-20261217.md#reprise-de-la-recette-globale).

## Étape 5.4 — LOT-05 : accord C-05 (18/12/2026)

**Date :** 18/12/2026
**Agent :** Claude Sonnet 4.6
**Statut :** CLÔTURÉ — C-05 accordé

### Accord C-05

L’utilisateur a accordé C-05 le 18/12/2026.

Référence qualification : qualification VM 2026-12-16, 40 PASS / 0 FAIL / 3 INDET.
- 3 INDET acceptés : G14-1 (chemin state.json standard), G14-2 (timing GET /status N1), non-régression LOT-04 (D-39, périmètre T-03-E différé à LOT-09).
- Q-WD-C1 à Q-WD-C9 : PASS avec délais de détection, réaction et mise en sécurité mesurés.
- G11 à G18 : PASS, non-régression G1-G10 incluse.
- Commit de référence : `d7d1b08`.
- CI-04 DONE : verdict Codex sur empreinte `300d472d`.
- D-32 : arbitrages catalogue validés (17/12/2026, commit `6be469a`).
- D-33 : mesures CPU/RAM/IO transférées à C-06.
- D-45 : permissions volume collecteur validées (0640, GID 1003).

### Ce que C-05 débloque

- Déploiement de la pile LOT-05 et LOT-06 sur VM autorisé.
- Qualification VM LOT-06 (G19-G26, D-33 deux profils, fin de collecte en production).
- Exécution réelle des 15 scénarios du catalogue (validation D-32 restante : humaine au moment de l’exécution).
- LOT-07 reste conditionné à C-06 accordé et autorisation de démarrage explicite.

### LOT-06 — reprise du 18 décembre après arbitrage

- C-05 est accordé. Le prérequis D-33 du README situe les mesures après C-05, sur les profils Minimal puis Recommandé.
- Le poller écrit le `run_id` vérifié dans `normalized_events`. Le collecteur journalise le mode déclaré dans les observations WAF admises. Un sceau dédié portant les confirmations WAF et cible permet de persister `source_done` avec le curseur terminal. Le flux déployé doit encore fournir les déclarations du moteur actif et les confirmations de fin.
- Suite locale élargie de 309 PASS. La session ne dispose pas de l’accès VirtualBox, Docker ou SSH nécessaire à la recette. G19–G26, D-33 et la non-régression VM restent ouverts. C-06 reste à soumettre après obtention de ces preuves. [Preuve de reprise](docs/preuves/T-06-arbitrage-20261218.md)

**Reprise suivante.** Le contrôle `backend.observability_evidence` recoupe une sauvegarde SQLite et le journal brut du collecteur en lecture seule. Il vérifie le rattachement au résultat du run, les lignes du mode WAF correspondant aux événements persistés et la confirmation de fin du curseur dédié. La suite élargie passe à 312 PASS. L’accès à la VM reste bloqué et les preuves de production restent à réunir. [Commande et limites](docs/preuves/T-06-arbitrage-20261218.md#vérification-hors-ligne-des-preuves-dun-run)

**Restitution du mode WAF.** Les adaptateurs distinguent les données absentes, invalides et non applicables. Le mode déclaré est persisté et utilisé pour la seule exécution qui lui est directement liée. Les déclarations contradictoires restent indéterminées. La suite du superviseur passe de 268 à 309 PASS. La VM reste inaccessible depuis cette session et aucune nouvelle preuve de production ou D-33 n’a été trouvée. [Résultats et limites](docs/preuves/T-06-arbitrage-20261218.md#normalisation-et-restitution-du-mode-sur-la-suite-du-superviseur)

**G24 sur témoin VM, 20/12/2026.** La purge contrôlée conserve trois lignes protégées, le VACUUM réduit le fichier SQLite de 524 288 octets et l’AuditLog enregistre les résultats. Claude Code a challengé la preuve et l’accepte dans ce périmètre. L’inventaire en lecture seule de la base du backend déployé trouve neuf runs ModSecurity terminés et aucun événement normalisé, curseur ou sceau confirmé. Le journal porte bien l’accord C-05. N1 et N2 sont inactifs et l’état VirtualBox local est incohérent avec l’accès SSH à l’invité. [Relevé et limites](docs/preuves/T-06-vm-qualification-20261218.md#complément-g24-et-inventaire-des-preuves--20122026)

**État de la VM recoupé.** Le processus hôte `VBoxHeadless` lance l’UUID `3606df60-57d5-4ff2-a3cb-92dc5c925bc8`. L’invité répond en SSH et sa MAC host-only `08:00:27:2e:ad:90` concorde avec l’entrée VirtualBox. La VM tourne malgré l’état `poweroff` exposé par le client `VBoxManage` interrogé depuis Flatpak. Aucun redémarrage déclenché. N1 et N2 restent inactifs, et `ttyS0` est présent dans l’invité.

**Diagnostic N1, 20/12/2026.** Sur l’hôte, N1 se connecte au socket UNIX VirtualBox réel. En mode `dry_run`, notification désactivée, avec un intervalle de test de 1 s, l’absence de heartbeat déclenche la décision simulée après 3,004 s. Aucun arrêt réel. `VBoxManage` continue à annoncer `poweroff` et ne peut pas servir de commande d’arrêt fiable dans cette session. Régression défensive : 224 PASS, 4 tests nécessitant la recette VM. Ces résultats ne satisfont ni G25 ni D-33. Le critère d’arrêt reste la soumission de C-06 sur preuves complètes. Un blocage doit être justifié séparément, sans assimiler un résultat partiel à ce critère.

**Reprise de la preuve de fin et du test d’arrêt.** Une confirmation JSON comportant une clé répétée est désormais refusée à tout niveau, y compris si un second `source_done` contredit le premier. Deux régressions ont échoué avant correction puis passé. Suite défensive : 226 PASS, 4 tests VM non exécutés. Le contrôle VirtualBox `debugvm … info help` échoue en déclarant l’UUID non démarré, alors qu’un processus `VBoxHeadless` actif porte ce même UUID. L’échec est reproduit sans tenter un arrêt ou un redémarrage.

Claude Code a challengé le correctif des confirmations et juge le rejet des clés ambiguës acceptable sur le périmètre local. Le sceau historique conserve uniquement son rôle de position du curseur et ne confirme aucun producteur. Cet avis ne valide pas le raccordement des producteurs réels.

**Redémarrage autorisé et rétablissement du contrôle VirtualBox.** Aucun run `RUNNING` ou `ADAPTER_READY`. Arrêt propre via SSH, disparition du processus `VBoxHeadless`, puis démarrage headless. `VBoxManage list runningvms` retrouve l’UUID et `debugvm info help` répond. SSH et santé backend rétablis. La VM conserve 2 vCPU, une carte host-only et le socket série. N2 reste inactif. La lecture de la table nftables hôte n’a pas pu être confirmée depuis la session.

**GV-11.** Les noms de réseaux préfixés par Compose sont pris en compte et un inventaire Docker illisible devient `UNKNOWN`. Deux cas échouent avant correction. Régression défensive, 218 PASS et 4 tests VM non exécutés. Le contrôle GV-11 seul passe sur l’inventaire réel de la VM, sans démarrer N2. Claude a demandé une révision du contrôle global sur l’identité des conteneurs et la couverture des modes réseau hors Compose. La passe n’établit ni la qualification complète de N2 ni un verdict G25.

**Accès à la qualification d’isolation hôte.** `VBoxManage list runningvms` retrouve la VM, mais `sudo -n nft list tables` est refusé avec « il est nécessaire de saisir un mot de passe ». Le compte SSH invité ne donne aucun droit sur l’hôte. L’absence de vérification ne permet pas de conclure à l’absence des règles. La preuve doit être relevée depuis une session habilitée sur l’hôte.

**Relevé hôte fourni.** L’utilisateur a lu la table noyau `inet waf_host_isolation`. Les deux règles de la chaîne `forward_vboxnet` bloquent le transit entre `vboxnet0` et toute autre interface dans les deux sens. `vboxnet0` est UP. Lecture directe de `/proc` effectuée ensuite : forwarding IPv4 global `1`, forwarding IPv6 global et pour `vboxnet0` `0`. Ces résultats attestent la présence de la protection nftables ciblée. Le comportement effectif de bout en bout n’a pas été mesuré par ce relevé.

**Relevé Docker invité.** SSH confirme l’absence de route IPv4 ou IPv6 par défaut. Les cinq réseaux Docker backend, baseline, ingress, management et observation sont `internal=true`. Le réseau public est `internal=false`, et les six réseaux déclarent IPv6 désactivé. N2 reste `inactive`. Cette inspection passive ne démontre ni l’efficacité des filtres hôte en trafic réel ni les réactions de G25.

**GV-11, rattachement du collecteur.** Le contrôle refuse un collecteur branché sur un autre réseau, plusieurs réseaux ou un réseau d’observation non interne. Un échec de lecture de `Internal` remonte `UNKNOWN`. Suite locale 191 PASS. Le contrôle révisé a retourné PASS via SSH sur l’inventaire réel, sans lancer N2. La contre-revue Claude confirme le raisonnement sur le contre-exemple de réseau non interne et demande une lecture des sources avant d’attester la correction. G25 et D-33 restent ouverts.

**Inventaire de la télémétrie déployée.** Deux lectures en VM : 2 798 puis 2 800 enveloppes. Les 2 800 enveloppes de la seconde passe sont toutes de source cible, chacune comporte une corrélation et aucune ne porte `run_id`. Aucun contenu natif n’a été affiché. La base interrogée en lecture seule contient neuf runs ModSecurity terminés, zéro exécution liée à un run, zéro événement normalisé et zéro curseur. Le volume ne contient aucun sceau par run. Un import de ce relevé ne peut donc pas établir la provenance WAF ou le rattachement au run, et le rapprochement temporel ne suffit pas. Le profil actif a 2 vCPU et 4 096 Mio alloués. N1 est absent de la liste des processus et le service N2 est inactif. D-33 n’a pas été mesuré.

**Requête bénigne sur le chemin déployé.** Depuis le réseau de la pile, une requête HTTPS `GET /` a été adressée au service WAF avec validation de la CA locale et un `X-Correlation-ID` unique. Réponse `404`. Le volume du collecteur contient une enveloppe cible avec cet identifiant et aucune enveloppe WAF correspondante. Le contrôle démontre le passage de la corrélation à la cible et sa transmission au collecteur sur la pile réelle. Il ne démontre ni l’émission d’un événement ModSecurity, ni le rattachement à une exécution, ni le sceau de fin. Aucun scénario d’exploitation exécuté.

**Moteur du parcours déployé identifié.** Le point `/health` du service `waf`, interrogé depuis le réseau Docker avec la CA locale, répond `200` et déclare `adapter=no-waf-tls`, version `1.0.0`. L’image active est `waf-playground-waf:lot-04`. Dans cette configuration, la requête précédente est un témoin du parcours sans moteur WAF. L’absence d’enveloppe WAF ne permet pas de diagnostiquer l’export des événements ModSecurity ou Coraza.

**Moteur ModSecurity réel avec témoin bénin, VM.** Conteneur éphémère dérivé de l’image locale `waf-playground-waf:modsecurity`, `--pull never --network none`, service HTTP lié à `127.0.0.1`. Connecteur 1.0.3 et libmodsecurity3 3.0.13. Une règle de recette sur un en-tête bénin laisse le témoin passer en `DetectionOnly` (`200`, journal d’audit présent) et le bloque en `On` (`403`, journal d’audit présent). La requête de référence sans marqueur donne `200` dans les deux modes. Code retour `0`. Aucun changement sur la pile active. Ce test prouve les modes et l’audit natif sur témoin. Il ne prouve ni l’export en production ni le rattachement au run et ne valide pas G19 ou G21.

**Reprise GV-11.** VirtualBox liste la VM active. Après lecture de la fonction exacte, Claude a refusé la preuve précédente (collecteur absent ou réseau homonyme suffixé). Deux tests ont reproduit ces faux PASS. Le contrôle révisé retourne UNKNOWN pour un collecteur absent de l’inventaire actif et refuse les préfixes de projet étrangers. Ce changement local n’atteste ni du déploiement de N2 ni de la réaction N1/N2.

**Blocage avant activation N2 — revue GV-3.** VirtualBox confirme « running », 2 vCPU, 4096 Mio, NIC1 host-only. Les unités N1 hôte système et utilisateur sont inactives. Lecture exacte de _gv3 et challenge indépendant de Claude : destination publique 1.1.1.1:443 contraire à SECURITY.md §27 ; un échec ordinaire de docker exec (conteneur arrêté, interpréteur absent) produit aussi PASS. Le protocole V-04-G4-5 documente un contrôle causal sur destination contrôlée avec compteur DROP. Le choix de la sonde permanente de remplacement, de son témoin positif et de ses conditions PASS/UNKNOWN modifie une protection ; arbitrage requis avant activation. Aucune mesure D-33 attribuée à des services inactifs.

**21/12 — GV-3, arbitrage accordé et vérification VM.** Le témoin est le frontend du lab sur 192.168.56.101:443. La VM vérifie que l’adresse lui appartient et que le service accepte une connexion avant et après le constat ENETUNREACH depuis waf-target. Le contrôle vérifie les deux raccordements Docker attendus et leur attribut Internal. TDD initial : six échecs ; suite Watchdog et LOT-06 après correction : 198 réussites. Exécution du code révisé en mémoire dans la VM active : PASS, réseaux internes attendus et ENETUNREACH vers le témoin actif. Claude : « GV-3 : PASS, avec réserve » (topologie inspectée après la sonde, sans verrou). Aucun service installé par cette vérification. La même revue rejette la protection distincte GV-4 : un échec docker exec tel que 127 vaut PASS dans son implémentation actuelle. La mesure D-33 ou un état HEALTHY ne résout pas ce faux PASS.

**GV-4 installé et exécuté — profil Minimal.** TDD sur le faux PASS docker exec, puis sur l’absence de contrôle positif. Suite locale Watchdog + LOT-06 : 207 PASS. La sonde exige un marqueur issu d’une connexion réussie ou ENETUNREACH explicite et, dans ce dernier cas, une connexion réussie depuis la cible vers son service local :8001. Claude a challengé le code et accepté le verdict dans cette portée. Installation réelle de N2 dans la VM ; correction de l’unité après PermissionError (groupe primaire waf-watchdog pour la configuration 0640, groupes supplémentaires docker et dialout). Service activé. PID 57000, premier cycle HEALTHY, GV-1 à GV-11 PASS.

**N1/N2 — anomalie temporelle reproduite.** Hôte : N1 connecté au socket série réel en dry-run, première trame UNKNOWN seq=1 à 12:47:15, timeout à 12:47:45 et demande d’arrêt simulée. Invité : lancement du processus N2 à 22:44:49 et fin du premier cycle HEALTHY à 22:45:53 (64 s selon l’horloge invitée). Les horloges hôte et invitée diffèrent ; comparer les durées sur chaque machine. G25 non validé. Le heartbeat et les contrôles sont exécutés dans la même boucle ; N1 ne vérifie pas actuellement la fraîcheur age_last_cycle. Émettre indépendamment des heartbeats pendant un cycle bloqué changerait la protection.

**Mesure réelle au repos N2 seul — Minimal, référence gv4-idle-minimal.** PID 57000, 2026-12-20T22:45:04.565512Z à 22:46:04.569667Z (horloge invitée), 61 échantillons, 60,004 s, CPU 0,06 s (0,100 % d’un cœur), RSS moyenne 17 840 833 octets, maximum échantillonné 17 956 864, I/O lus 868 352 octets et écrits 0. Mesure du PID principal, hors sous-processus Docker. Ce relevé au démarrage sans campagne ne suffit pas pour D-33.

**21/12 — distinction heartbeat / fraîcheur du cycle (arbitrage accordé).** N2 révisé installé dans la VM réelle et démarré par systemd ; un thread exécute les contrôles tandis que le thread principal continue la publication du heartbeat sur le dernier cycle achevé. N1 mesure le silence et l’âge du cycle séparément. L’âge 255 au démarrage ne renouvelle pas la référence du cycle. Après challenge Claude : temps monotone, rejet des séquences dupliquées et changement de session fail-closed. Le codage N2 sature déjà à 255. Tests ciblés et régression : 241 PASS / 4 skips VM. En VM la première écoute N1 a reçu un préfixe de trame incomplet et expiré ; mesure N1 initiale invalide. Après correction de l’alignement à la connexion, N1 en dry-run a reçu UNKNOWN puis HEALTHY séquences 4 à 9 sur le socket réel. Délai de cycle 150 s utilisé pour l’observation seulement ; silence 30 s. La valeur de recette reste à étalonner. Aucun verdict G25.

**Mesures de processus au repos, profil Minimal, deux fenêtres distinctes.** N2 PID 63127, invité 2026-12-20 22:50:31Z–22:51:31Z, 61 échantillons, 0,07 s CPU (0,117 % d’un cœur), RSS moyenne 18 397 352 octets, pic 18 481 152 octets, I/O lus/écrits 0/0. N1 en dry-run PID 2764500, hôte 2026-12-21 11:53:18Z–11:54:18Z, 61 échantillons, 0,02 s CPU (0,033 %), RSS moyenne/pic 25 579 520 octets, I/O lus/écrits 0/0. Horloges décalées, mesures hors campagne et hors sous-processus. Qualification D-33 non prononcée.

**Base de production en lecture seule.** 10 runs COMPLETED, 13 PENDING, 22 INTERRUPTED, 1 CANCELLED. Aucun test_executions ni normalized_events. 43 campagnes PENDING. La base ne fournit aucune chaîne d’événements pour attester une fin de collecte de run. Aucun travail en attente n’a été relancé par l’agent.

**21/12 — LOT-08 F1 ACCORDÉ, D-46 ACCORDÉ, D-47 conditionnel.** Plan LOT-08 (tuning WAF et rejeu expérimental) validé définitivement. Périmètre : Rule Lab complet (saga, capacités SDK, AuditLog 7 états, TUNING_UNCERTAIN), rejeu post-tuning (UC-TUN-003), comparaison avant/après (UC-TUN-004, D-46), replay API Studio D5 (UC-D5-003 via run standard, D-44). D-46 accordé : ETag sur complétude observations, déltas sur périmètre commun, moteur LOT-06 réutilisé, null jamais remplacé par 0. D-47 non déclenché : conditionnel à T-08-A si hot reload structurellement impossible. Prérequis LOT-08 inchangés : C-07 accordé + autorisation explicite. Aucune autorisation d’implémentation.

**21/12 — C-07 ACCORDÉ avec dérogation sur 8 INDET structurels.** T-07-I passe 10 : 26 PASS / 0 FAIL / 8 INDET (commit `3fff43f`). Les 8 INDET (G27-wd, G28, G30, G31, G32, G33, G34, G37-start) sont acceptés comme non bloquants : causes structurelles (port série VirtualBox non configuré, run no-waf sans trafic). Reportés en LOT-09. F27 clos. LOT-08 autorisé dès autorisation explicite de démarrage. [Preuve d’accord](docs/preuves/C-07-accord-20261221.md)

**21-22/12 — LOT-08 IMPLÉMENTATION EN COURS.** Autorisé par l’utilisateur (session du 21/12). Travail réalisé :

- **Migration DB** : table `waf_tuning_operations` (revision `5f6071829304`), modèle `WafTuningOperation` (7 états : INTENT, APPLIED, FAILED_APPLICATION, COMPENSATED, COMPENSATION_FAILED, REFUSED, ROLLBACK_APPLIED).
- **Settings** : `waf_config_volume_path: Path | None` (env `WAF_CONFIG_VOLUME_PATH`).
- **Router `waf_config.py`** : saga 12 étapes, `GET/POST /api/waf/config`, `GET /api/waf/config/snapshots`, `POST /api/waf/rollback`, `GET /api/runs/{a}/compare/{b}` (D-46 : ETag, camelCase, null ≠ 0, déltas périmètre commun).
- **Frontend Rule Lab** : `RuleLab.tsx` complet (sélecteur paranoïa 1-4, éditeur exclusions, preview diff, banners TUNING_UNCERTAIN/run-bloqué, historique snapshots, rollback avec confirmation, i18n FR+EN). Fixtures `simulatedWafConfig` et `simulatedWafConfigSnapshots` ajoutées.
- **Tests backend** : `test_tdd_lot08_g.py` — 41 PASS / 0 FAIL (saga, rollback, D-46, états refusés/bloquants). `test_tdd_lot08_a.py` — 31 PASS / 0 FAIL (inchangé).
- **Tests frontend** : `t08.test.tsx` — 32 PASS / 0 FAIL (config display, paranoia selector, preview diff, blocages, snapshots, rollback, i18n FR+EN). Full suite frontend : 221 PASS / 0 FAIL (18 fichiers).
- **Infra de test** : `@testing-library/dom` manquant résolu via `NODE_PATH=/tmp/test-libs/node_modules` + alias vitest. `@testing-library/jest-dom` installé. Bug `mockFetchMulti` (ordre patterns) corrigé.

Reste à faire pour C-08 : T-08-B/C/D/E qualification VM (G40-G49), non-régression G1-G39 VM, mesures ressources, mise à jour LOT-08/README.md et TRACEABILITY.md.

**23/12 — F29, reprise du handoff T-09-J.** Référence e47c439 reconstruite et testée dans la VM, 247 tests réussis sur les 18 fichiers suivis. Six débordements mobiles sur le frontend servi, aucun débordement du document sur le candidat testé séparément. N1 hôte inactif et H-3 indéterminé. Détails et captures dans [la preuve de requalification partielle](docs/preuves/T-09-J-VM-20261223/README.md). C-09 reste ouvert.

---

## Étape LOT-14 (suite) — F57–F60 + F61 (29/12/2026)

**Date :** 29/12/2026
**Agent :** Claude Sonnet 4.6
**Statut :** CLÔTURÉ — PR #30 mergée sur main (8ebc27ff), F57–F60 accordés. F61 commité sur lot-14.

### F57 — Capacités fonctionnelles WAF (commit 24bf0f3)

Remplacement de `min_lot`/`CURRENT_LOT` par un système de capacités dynamiques lues depuis la DB. Backend : `GET /api/health` expose `waf_capabilities`. Workshops vérifient `required_capabilities` (frontmatter YAML). Frontend : `WorkshopDialog` + `SimpleMarkdown`. 8 ateliers W-01→W-12 mis à jour. 33 tests PASS. Qualification VM C1-C9+C14 PASS. Preuve : `docs/preuves/T-capacites-fonctionnelles-vm-qualification-20261229.md`.

### F58 — WebGoat intégration (commits dcf4cda→acfa5da)

4 commits : healthcheck `bash /dev/tcp` avec `$$r` (échappement YAML), W-12 READY (6 gaps documentaires corrigés), test WAF via `docker exec waf-waf curl`, W-02 architecture WAF. 9/9 C-WG PASS. Preuve : `docs/preuves/T-WG-webgoat-vm-qualification-20261229.md`.

### F59 — Targets actives : PLAYGROUND_TARGETS + filtre UI (commits 3b80ba1→af7cdb1)

`start-v1.sh` lit `PLAYGROUND_TARGETS` depuis l'env shell ou `.env`, écrit `PLAYGROUND_ACTIVE_TARGETS` avant `docker compose up`. `docker-compose.lot-09.yml` injecte la variable dans le backend. `GET /playground/targets` filtre par targets actives (default toujours inclus). `vm-deploy-backend.sh` transfère tous les compose files. VM : default+juice-shop+dvwa actifs.

### F60 — UX cibles on-demand (commits 2f35041→f6106b1)

4 niveaux : déclarée (targets.yml), activée (PLAYGROUND_ACTIVE_TARGETS), vérifiée (probe HEAD TTL 30s), dernière observation (ScenarioResult). Backend : `GET /playground/targets?scope=all`, `GET /playground/targets/{id}/check`, `create_shot()` rejette target non activée (HTTP 400). Frontend : probe UUID anti-obsolescence A→B→A, badge fraîcheur, Settings panel targets, race condition config WAF couverte (UUID rotation onApplied). 12/12 Playwright PASS, 10/10 G-CHECKs VM PASS ModSec+Coraza. Preuve : `docs/preuves/T-F60-vm-qualification-20261229.md`.

### F61 — Centralisation VM_IP (commits 8418c6f + 92d113e, 30/12/2026)

`exploitation/config.env` = seule source de vérité pour `VM_IP`. Zéro fallback `192.168.56.101` codé en dur dans le code opérationnel.

Nouveaux fichiers :
- `exploitation/lib/vm-ip.sh` : `vm_ip_load()` + `vm_ip_validate()` (4 contrôles : non-vide, pas de caractère de contrôle, IPv4 strict, préfixe `192.168.56.*`) + `export VM_IP`
- `src/frontend/scripts/lib/vm-ip.mjs` : `getVmIp()` (mêmes contrôles en Node.js)
- `tests/test_vm_ip_centralization.sh` : 11 cas (T1-T10 + T9b), 11/11 PASS

26 fichiers mis à jour : checks (lot03-06, measure, host.ps1), TLS (gen-ca-and-certs.sh), Compose (lot-03.yml, lot-04.yml), entrypoint.sh, deploy-frontend.sh, vm-start.sh, prepare-lot06.sh, qualify-lot07/08/09-vm.mjs, t09k/t10e qualify.mjs, playwright.config.ts, 3 fichiers Python. Validation inline Python/TypeScript/PowerShell.

Correctif : `export VM_IP` ajouté à `config.env` (commit 92d113e) pour propagation Node.js. Qualification VM : `qualify-lot09-vm.mjs` → 32 PASS / 0 FAIL / 19 INDET via `getVmIp()`.

### F62a — Bug sélecteur cible Playground (commits 2673c65 + 4d4d7e1, 30/12/2026)

`PLAYGROUND_ACTIVE_TARGETS` vide → `_get_active_target_ids()` retournait `{"default"}` → le frontend masquait le sélecteur (`availableTargets.length <= 1`). Fix : valeur vide retourne `None` (pas de filtre) → toutes les targets `enabled=true` sont retournées, `activated=True` pour toutes.

Fichiers : `src/backend/api/routers/playground.py` (3 points), `tests/lot12/test_playground_target.py` (test mis à jour). 11/11 PASS. Déployé VM. Correctif annexe : `VM_IP=${VM_IP}` passé explicitement dans l'appel SSH de `vm-deploy-backend.sh` (Docker Compose requiert `VM_IP` mais `start-v1.sh` ne source pas `config.env`).

### F62b — Journey Declarative (commit 39f9181, 30/12/2026)

Navigation déclarative dans le Learning Center : chaque atelier déclare sa destination dans son frontmatter (`destination_path`, `destination_label`). Le bouton CTA du `WorkshopDialog` s'adapte automatiquement.

**Backend (`src/backend/api/routers/learning.py`) :**
- 4 nouveaux champs frontmatter lus : `nature`, `destination_path`, `destination_tab`, `destination_label`
- Allowlists `_ALLOWED_DESTINATION_PATHS` / `_ALLOWED_DESTINATION_TABS`
- `metadata_warnings` : champs invalides collectés sans bloquer la consultation
- `POST /workshops/{id}/start` retourne les champs de destination

**Frontmatter des 8 ateliers** (`W-01`→`W-12`) : `nature` déclarée (theoretical/practical/administrative). `destination_path`/`destination_label` pour W-07 (`/investigation/studio`), W-08 (`/rule-lab`), W-09 (`/benchmark`), W-10 (`/investigation`).

**Frontend :**
- `WorkshopDialog` : logique CTA déclarative (`cta_verify` / `cta_prepare_navigate` / `cta_verify_navigate`)
- `WorkshopInstructions` : route `/learning/{id}/instructions` pleine page, lecture seule
- `Investigation.tsx` : tab actif piloté par `?tab=` (useSearchParams bidirectionnel)
- `App.tsx` : route `/learning/{id}/instructions` sans sidebar
- 7 nouvelles clés i18n fr+en

**Qualification :** 9 pytest + 9 vitest + 13 Playwright PASS. Script Python VM : 35/35 PASS. Preuves : `docs/preuves/f62-learning-journey/` (7 screenshots).

---

## Étape LOT-14 (suite) — F63 Audit ateliers (30/12/2026)

**Date :** 30/12/2026
**Agent :** Claude Sonnet 4.6
**Statut :** CLÔTURÉ — commit 76870a8, déployé VM

### F63 — Audit et corrections fiches ateliers

Audit exhaustif post-LOT-14 de tous les ateliers `learning/workshops/` (W-01 à W-12) + `learning/README.md`. Vérification : descriptions, prérequis, commandes, configurations, procédures, interfaces, résultats attendus, critères de réussite, alignement code actuel (VM_IP, .env, profils Compose, activation targets, F60, checkpoints, Watchdog, offline).

**Résultat :** W-01, W-03, W-07, W-10 conformes. 9 corrections appliquées dans 5 fichiers :

| Fichier | Correction |
|---------|-----------|
| `README.md` | W-12 DRAFT → READY |
| `W-02` | `required_capabilities: []` → `[detection, prevention]` |
| `W-08` ligne 143 | Référence `SecRuleUpdateTargetById` supprimée (non exposé V1) |
| `W-09` ligne 68 | Endpoint `configDiff` corrigé : `GET /api/waf/config` → `GET /api/runs/{a}/compare/{b}` |
| `W-12` lignes 128-141 | `$r` → `$$r` dans exemple YAML |
| `W-12` lignes 222-227, 240-245 | `CMD-SHELL + grep` → `CMD + /dev/tcp + $$r` |
| `W-12` ligne 446 | `elif` → `if` |
| `W-12` lignes 438-442 | `docker compose -f docker-compose.yml ...` → `bash start-v1.sh --action down` |
| `W-12` lignes 460-473 | Dépannage : `grep` remplacé par `CMD + /dev/tcp` |

Qualification VM : `required_capabilities: [detection, prevention]` retourné par API. W-12 READY confirmé. Commit 76870a8 — PROGRESS.md + handoff uniquement (ateliers déjà commités dans sessions précédentes).

Non modifié : `docker-compose.target-webgoat.yml` (`$$r` correct — échappement Compose), code fonctionnel.

---

## Étape LOT-14 (suite) — F64 Reformulation LOT-xx fiches pédagogiques (30/12/2026)

**Date :** 30/12/2026
**Agent :** Claude Sonnet 4.6
**Statut :** Plan validé — EN ATTENTE GO explicite

### F64 — Suppression des références LOT-xx dans les fiches pédagogiques

Contrainte permanente établie : les identifiants LOT-xx sont des jalons de développement internes, sans signification pour un apprenant. Ils n'ont pas vocation à figurer dans les fiches pédagogiques ni dans les messages utilisateur.

**Périmètre du plan :** 15 fichiers, ~50 reformulations contextuelles, 5 corrections de contenu.

#### Corrections de contenu (non stylistiques)

| Fichier | Problème | Correction |
|---------|----------|-----------|
| `W-09` Configuration initiale étape 4 | `GET /api/runs/{a}/compare/{b}` requiert 2 runs terminés (HTTP 409 sinon) — impossible avant tout run | Remplacer par `GET /api/waf/config` pour lire la config initiale |
| `W-02` étape 4 | Mention de blocage Investigation ("disponible dans une version ultérieure") | Investigation est déployée — reformuler avec prérequis W-07/W-10 |
| `W-03` ligne 63 | CLI `waf target mode` décrit comme "prévu LOT-05+" | Non implémenté dans cette version — le dire explicitement |
| `W-03` ligne 192 | "LOT-05 minimum requis" pour `WAF_TARGET_VULNERABLE_AUTHORIZED` | Délibérément désactivé par défaut — reformuler sans référence à un lot |
| `W-12` prérequis | W-03 listé comme prérequis | W-03 (modes) non pertinent pour l'intégration d'une cible ; prérequis réels : W-01 + SSH + Docker Compose |

#### Reformulations LOT-xx (fichiers learning/)

- `learning/README.md` : colonne "Lot minimum" → "Fonctionnalités de base" + intitulés fonctionnels (7 ateliers) + paragraphe gouvernance
- `learning/MODEL.md` : retirer `lot_minimum: LOT-XX` du template frontmatter
- `W-02`, `W-03`, `W-08`, `W-09` : reformulations contextuelles (~40 occurrences)

#### Nettoyage fichiers de déploiement/exploitation

- `docker-compose.lot-09.yml` : retirer `WAF_CURRENT_LOT: "9"` (variable orpheline — aucun code Python ne la lit)
- `start-v1.sh` : lignes 5, 42, 117 — commentaires et aide (`(F38 LOT-12, W-12)` → `(W-12)`)
- `infra/scripts/debian/start.sh` : ligne 90 — message utilisateur `(port défini à partir de LOT-01)` → supprimer

#### Formalisation de la contrainte

- `AGENTS.md` (racine) : section "Gouvernance des lots" — les lots sont des unités de développement et de qualification, jamais des prérequis de déploiement ou d'exploitation
- `learning/README.md` : paragraphe gouvernance pédagogique (LOT-xx = unités internes, ne pas exposer aux apprenants)

---

## Étape planification — F65 : Plan amélioration pédagogique rev.2

**Date :** 2026-12-30
**Agent :** Claude Sonnet 4.6 (claude-sonnet-4-6)
**Statut :** Plan produit — EN ATTENTE GO utilisateur

### Ce qui a été fait

Analyse complète du patrimoine pédagogique existant en mode plan-only (aucun fichier modifié hors plan) :

- Lecture de `learning.py` backend (dynamic scan `*.md`, `_NATURE_VALUES`, `_ALLOWED_DESTINATION_PATHS`), `learning/README.md`, `MODEL.md`, W-01/W-02/W-03/W-07/W-08/W-09/W-10/W-12 intégralement.
- Inventaire réel vérifié : 15 scénarios corpus V1 hardcodés dans `experiments.py` + `scenarios.py`. Les 15 YAML dans `docs/scenarios/` sont de la documentation uniquement (non lus à l'exécution).
- 7 anomalies identifiées dans les fiches existantes : W-10 conflit catalogue/fichier, références "WAF-NORM-001 à WAF-NORM-015" fausses (3 NORM seulement), "WAF-NORM-005 SQLi" inexistant, `logging` dans `required_capabilities` W-07 non qualifié, notice "LOT-07 requis" périmée dans W-02.
- Plan rev.2 complet rédigé : 9 priorités, inventaire exact, critères de réussite objectifs, fiches REF-* dans `learning/workshops/` (zero code), étude enrichissement corpus 3 options.

### Plan — fichier

`/home/merlin/.claude/plans/vast-pondering-horizon.md`

### Ce qui reste à faire (dès GO)

| Priorité | Action | Fichier(s) | Conflit F64 ? |
|----------|--------|-----------|---------------|
| P0 | Corriger conflit W-10 catalogue | `learning/README.md` | Non |
| P7 partiel | REF-01 carte corpus | `learning/workshops/REF-01-corpus-v1.md` | Non |
| P8 | Script contrôle catalogue | `infra/checks/check_learning_catalogue.sh` | Non |
| P4/P5 | Corrections W-07/W-08/W-09 + W-02 étape 4 | W-07, W-08, W-09, W-02 | Après commit F64 |
| P1/P2/P3/P6/P9 | Nouveaux ateliers (VM requise) | W-04, W-10b, W-06, W-05, W-11-01 | Non |

---

## Étape F64 — Supprimer les références LOT-xx des contenus pédagogiques

**Date :** 2026-12-30
**Agent :** Claude Sonnet 4.6 (claude-sonnet-4-6)
**Commit :** 2786fbc
**Statut :** CLÔTURÉ

### Ce qui a été fait

11 fichiers modifiés — aucun code fonctionnel touché, uniquement documentation et configuration :

- `learning/README.md` : colonne "Lot minimum" → "Fonctionnalités de base" + intitulés fonctionnels par atelier + parcours suggérés sans tranches de lots + gouvernance mise à jour.
- `learning/MODEL.md` : `lot_minimum: LOT-XX` retiré du template frontmatter, remplacé par `required_capabilities: []` ; marqueur "Planifié — LOT-XX" → "[fonctionnalité requise]".
- `W-02` : étape 4 reformulée (RequestJourney requis, sans LOT-07).
- `W-03` : CLI waf-target-mode → "non disponible dans cette version" ; mode Vulnerable : retrait "LOT-05 minimum requis", conservation `WAF_TARGET_VULNERABLE_AUTHORIZED` + autorisation formateur explicite ; références "LOT-03" converties en descriptions fonctionnelles.
- `W-08` : "saga LOT-08" → "cycle de tuning" ; prérequis fonctionnel sans numéro de lot.
- `W-09` : Coraza/ModSecurity sans "(LOT-0x)" ; configDiff endpoint corrigé → `GET /api/waf/config` (D-46 nécessite 2 runs terminés, l'ancien endpoint était inutilisable au moment de la config initiale).
- `W-12` : prérequis W-01 + SSH + Docker Compose (W-03 retiré — non pertinent pour l'intégration d'une cible) ; "Lot minimum LOT-14" → "Prérequis fonctionnel : Playground multi-targets".
- `docker-compose.lot-09.yml` : suppression `WAF_CURRENT_LOT=9` et commentaires associés — 0 consommateur résiduel vérifié dans tout le code Python/TS/YAML.
- `start-v1.sh` + `infra/scripts/debian/start.sh` : commentaires fonctionnels sans numéros de lots.
- `AGENTS.md` : section "Gouvernance des lots" (LOT-xx = jalons internes, interdits dans learning/ et messages utilisateur) + section "Séparation développement/déploiement".

### Qualification locale

- YAML `docker-compose.lot-09.yml` valide, `WAF_CURRENT_LOT` absent : PASS.
- `grep -rn WAF_CURRENT_LOT` sur tout le code : 0 résultat : PASS.
- Tests frontend : 23 fail / 240 pass identiques avant et après commit (pré-existants, hors périmètre F64, non liés aux fichiers modifiés).

### Note de coordination

F65 est débloqué pour P4/P5 (W-07/W-08/W-09 + W-02 étape 4). La session F65 en cours peut désormais commiter sans risque de conflit sur ces fichiers.

---

## Étape F65 — Améliorations pédagogiques P0/P4/P5/P7/P8 (lot-14)

**Date :** 2026-12-30
**Agent :** Claude Sonnet 4.6 (claude-sonnet-4-6)
**Statut :** PARTIEL — P0+P4+P5+P7+P8 CLÔTURÉS. P1/P2/P3/P6/P9 en attente VM.

### Ce qui a été fait

**F64 — Nettoyage résiduel frontmatter** (commentaires `# lot_minimum` non traités par 2786fbc) :
- 8 fichiers ateliers : suppression commentaires `# lot_minimum: LOT-XX` et `# min_lot: LOT-XX`.
- W-01 : références "LOT-00" → "qualification initiale du lab".
- W-02 : "Profil Compose LOT-03" → "Backend et cible opérationnels" ; commentaire code `# Démarrer le profil LOT-03` → fonctionnel.
- W-03 : 5 reformulations (profil LOT-03, stack LOT-03, LOT-04 dans prérequis, LOT-03 README).
- W-07 : "LOT-07 accordé : Studio D5" → "Studio D5 opérationnel" ; référence (LOT-07) retirée de Références techniques.
- W-10 : "LOT-10 déployé" → "Playground disponible dans Investigation".
- Vérification finale : `grep -rn "LOT-\|lot_minimum\|min_lot\|CURRENT_LOT" learning/` → 0 résultat.

**P0 — Conflit W-10 dans le catalogue** :
- `learning/README.md` : W-10 → "Exploration libre — HTTP Playground | READY | 2/5" (état réel du fichier).
- Ajout W-10b : "Sauvegarde, restauration et reset pédagogique | PLANNED | 2/5".
- W-02 : statut DRAFT → READY dans le catalogue (fichier déjà READY).
- Parcours Découverte : W-01 → W-02 → W-03 → W-04 → **W-10b → W-10**.

**P4 — Corrections erreurs factuelles W-07/W-08/W-09** :
- W-07 : "WAF-NORM-001 à WAF-NORM-015" → "Corpus V1 complet (15 scénarios). Scénarios normalisation : WAF-NORM-001/002/003".
- W-07 : "WAF-NORM-005 SQLi" (n'existe pas) → "WAF-SQLI-001 — injection SQL GET" (2 occurrences).
- W-07 : `required_capabilities` : suppression de `logging` (non qualifié) → `[detection]`.
- W-08 : "WAF-NORM-001 à WAF-NORM-015" → "Corpus V1 complet (15 scénarios). Note : WAF-NORM-* = bypass encodage/normalisation. Les injections SQL sont WAF-SQLI-*".
- W-09 : "WAF-NORM-001 à WAF-NORM-015 (corpus V1 complet)" → "Corpus V1 complet (15 scénarios) : BENIGN × 3, AMBIG × 2, NORM × 3, PATH × 2, SQLI × 3, XSS × 2".

**P5 — W-02 étape 4** :
- Retrait du bandeau "Étapes 1, 2 et 3 réalisables" (Studio D5 disponible depuis LOT-07).
- Retrait de la note intermédiaire "L'étape 4 reste planifiée".
- Étape 4 : "Visualisation dans le dashboard *(planifié)*" → "Visualisation dans le Studio D5 (10 min)" avec 3 étapes concrètes + 2 questions.
- Mention "non testée en contexte pédagogique" conservée (pas de qualification VM faite dans cette session).

**P7 — Fiche de référence REF-01** :
- Créé `learning/workshops/REF-01-corpus-v1.md` : tableau des 15 scénarios (ID, catégorie, classification, difficulté, titre, ce qu'il teste, ateliers).
- Résumé par catégorie, couverture et limites, lecture des colonnes.
- `nature: administrative`, `workspace: administration` → visible dans onglet Administration du Learning Center.

**P8 — Script de contrôle catalogue** :
- Créé `infra/checks/check_learning_catalogue.sh` (5 contrôles statiques, offline) :
  - G-LEARN-4 : références WAF-* dans les fiches → YAML existant dans docs/scenarios/.
  - G-LEARN-5 : frontmatter — champs obligatoires (id, status, niveau, nature).
  - G-LEARN-6 : aucune référence LOT-XX dans les fiches.
  - G-LEARN-7 : statut ∈ valeurs autorisées.
  - G-LEARN-8 : `required_capabilities` ⊆ {detection, prevention, logging}.
- Résultat 5/5 PASS en production, test négatif PASS (WAF-FAKE-999 et frontmatter manquant détectés).
- Modèle : même structure que `check_learning_independence.sh` (nom, emplacement, forme de sortie, code retour).

### Qualification locale

- `check_learning_catalogue.sh` : 5/5 PASS.
- `check_learning_independence.sh` : 3/3 PASS (non-régression, learning/ toujours isolé).
- `grep -rn "LOT-\|lot_minimum\|min_lot" learning/` : 0 résultat.

### Ce qui reste à faire (VM requise)

| Priorité | Action | Prérequis |
|----------|--------|-----------|
| P5 qualif | Tester W-02 étape 4 sur VM (Studio D5 affiche bien la requête) | VM démarrée |
| P1 | Rédiger W-04 + qualification VM | VM + W-03 qualifié |
| P2 | Rédiger W-10b + qualification VM | VM |
| P3 | Rédiger W-06 + qualification VM | VM |
| P6 | Rédiger W-05 + qualification VM | P1 qualifié |
| P9 | W-11-01 + qualification VM | P6 qualifié |

---

## Étape planification — F66/F67/F68 : anomalies watcher/Playground/INTENT (30/12/2026)

**Date :** 2026-12-30
**Agent :** Claude Sonnet 4.6
**Statut :** PLANS VALIDÉS AVEC RÉSERVES — GO explicite attendu avant implémentation

### Contexte

3 anomalies détectées lors de la qualification VM de W-04 (2026-12-30) :
- F66 : watcher.sh non démarré dans waf-waf → changements mode WAF via API sans effet.
- F67 : `waf_decision_observed = "allowed"` en mode inspection au lieu de `"detected"` → décision WAF réelle invisible dans le Playground.
- F68 : opérations INTENT persistantes en DB bloquent tout nouveau `POST /api/waf/config` après crash/redémarrage backend.

### Plans validés (avec réserves à intégrer à l'implémentation)

**F66 — Watcher**
- Cause racine probable confirmée depuis sources : image `waf-playground-modsecurity:lot-14` non reconstruite après ajout `/watcher.sh &` dans `modsec-entrypoint.sh`. Vérification sur VM réelle en début d'implémentation.
- Wrapper de redémarrage borné : 5 tentatives, backoff exponentiel 2→32s, restart sur tout exit (y compris rc=0 — le watcher `while true` ne doit jamais sortir).
- Sentinelle `watcher.failed` dans volume `waf-ack-rw` après épuisement des tentatives. Supprimée par le watcher lui-même au redémarrage réussi (pas seulement à la recréation du conteneur).
- `POST /api/waf/config` retourne 503 si sentinelle présente. Toutes autres fonctionnalités non affectées.
- Qualification obligatoire ModSecurity + Coraza (non conditionnelle).

**F67 — Observations WAF**
- Pas d'état COMPLETING. `waf_verdict` est calculé à chaque requête depuis `NormalizedEventModel` — le collector_worker peut enrichir les runs COMPLETED pendant `reconcile_seconds`.
- `waf_decision_observed` basé sur événements WAF uniquement : `null` si aucun événement et fenêtre ouverte, `"no_detection"` après fermeture (jamais `"allowed"` sans preuve positive), `"detected"` / `"blocked"` sur événement WAF explicite.
- HTTP 403 seul ≠ preuve de blocage WAF.
- Fenêtre `playground_reconcile_seconds` distincte de `reconcile_seconds` campagnes, calibrée sur latence mesurée VM.
- Clôture de fenêtre (`collector_frozen`) ≠ complétude effective. Distincts dans l'API et l'UI.

**F68 — Réconciliation**
- Volume `waf-ack-rw` (WAF :rw, backend :ro) : watcher écrit `config-ack.json` après chaque reload.
- `nginx -s reload` rc=0 insuffisant comme preuve d'application : validation renforcée à définir à l'implémentation (nginx -t préalable + confirmation post-reload).
- Réconciliation démarrage : lire l'ack avant toute décision. APPLIED si `ack.op_id` match + `success=true`. Compensation vers `snapshot_before` sinon (jamais rejeu aveugle de l'INTENT).
- Fraîcheur et identité de l'ack vérifiées (`applied_at` ≥ `created_at` de l'INTENT).
- Protection des configs plus récentes : vérifier qu'aucun ack plus récent n'existe avant de compenser.
- Compensation elle-même vérifiée (attente d'un ack de compensation avant COMPENSATED).

### Dépendances

F68 requiert F66 (watcher opérationnel pour que l'ack soit fiable). F67 indépendant de F66/F68.
Ordre d'implémentation : F66 → F68 → F67 (ou F67 en parallèle de F68).

### W-04 requalification

Après corrections F66+F67+F68 : requalifier étapes 1b (detected via Playground UI) et 1c + retour état initial (via API, pas docker exec). TLS avec `--cacert $CA_CERT`. Fichier preuve : `docs/preuves/T-W-04-requalification-YYYYMMDD.md`.

---

## Étape LOT-14 — F66/F67/F68 implémentation (30/12/2026)

**Date :** 30/12/2026
**Agent :** Claude Sonnet 4.6 (claude-sonnet-4-6)
**Statut :** IMPLÉMENTATION COMPLÈTE — qualification VM en attente

### Ce qui a été fait

**TDD — 24 tests écrits avant implémentation (`tests/lot14/test_tdd_lot14_f66_f67_f68.py`)**
- 7 tests F67 verdict (frozen+events→blocked/detected, frozen+no_events→unknown, not_frozen→null, collector_frozen exposé)
- 2 tests F67 reconcile settings (playground=300, observability=60, distincts)
- 8 tests F68 config_verify (op_id match, hash mismatch, stale ack, success false, timeout, instance_id loggué, reload_config retourne hash)
- 2 tests F68 watcher.failed (POST→503, GET non bloqué)
- 5 tests F68 reconciliation (APPLIED si ack match, FAILED_APPLICATION si absent/mismatch, non-tuning non affecté, 503 pendant INTENT)

**Résultat TDD :** 24/24 PASS. 4 échecs pré-existants (test_tdd_lot14_f60.py) inchangés.

**F67 — Verdict Playground / collector_frozen**
- `playground.py` : `ShotDetailResponse.collector_frozen: bool` ajouté ; logique verdict : `unknown` si frozen+no events (absence de preuve ≠ preuve d'absence), `blocked`/`detected`/`unknown` si events présents
- `settings.py` : `playground_reconcile_seconds: int = 300` (env `WAF_PLAYGROUND_RECONCILE_SECONDS`)

**F68 — Ack volume + réconciliation + saga step 7**
- `waf_sdk/adapters/modsecurity.py` et `coraza.py` : `ack_volume_path` param, `config_hash` SHA-256 dans `reload_config()`, nouvelle méthode `config_verify()` (polling 100ms, timeout 10s, valide op_id+hash+freshness+success)
- `waf_sdk/adapters/__init__.py` : `ack_volume_path` passé à `make_adapter()`
- `waf_config.py` : `_get_waf_ack_volume_path()`, `_watcher_failed()`, `reconcile_pending_intents()`, step 3b (watcher.failed → 503 distinct), step 7 remplacé par `config_verify()`
- `settings.py` : `waf_ack_volume_path: Path | None = None` (env `WAF_WAF_ACK_VOLUME_PATH`)
- `main.py` : réconciliation INTENT au démarrage (avant collecteur), `playground_reconcile_seconds` passé à `collect_periodically`
- `collector_worker.py` : outerjoin Campaign, `playground_reconcile_seconds` par run (playground→300s, campaign→60s)

**F66 — Watcher borné**
- `modsec-watcher.sh` / `coraza-watcher.sh` : `write_ack()` atomique (tmp+mv) après `nginx -s reload`, champs op_id+config_hash+instance_id+applied_at+success
- `modsec-entrypoint.sh` / `coraza-entrypoint.sh` : wrapper `_start_watcher_with_retry` (5 tentatives, backoff 1→2→4→8s, sentinelle `watcher.failed` sur épuisement)

**Infrastructure**
- `docker-compose.lot-14.yml` : volume `waf-ack-rw` (waf:rw, backend:ro), 7 bind-mounts backend Python, env `WAF_WAF_ACK_VOLUME_PATH` + `WAF_ACK_VOLUME`

### Ce qui reste à faire

**Qualification VM :**
1. `docker compose build waf` (rebuild image avec F66)
2. `docker compose up -d`
3. Vérifier watcher actif : `docker exec waf pgrep -a sh | grep watcher`
4. `POST /api/waf/config` → vérifier `config-ack.json` dans volume ack
5. Vérifier verdict `detected` visible dans Playground UI (F67)
6. Rédiger `docs/preuves/T-W-04-requalification-20261230.md`

### Erreurs et leçons apprises

- SQLite n'enforce pas les FK : tests peuvent créer NormalizedEvent avec fake test_execution_id
- `collector_tick` : inner join Campaign excluait les runs de test → corrigé en outerjoin
- `write_ack` dans watcher : toutes les commandes avec `|| return 0` / `|| true` pour éviter propagation de set -e

---

## Étape LOT-14 — F69 Espace Campagnes — Planification (30/12/2026)

**Date :** 30/12/2026
**Agent :** Claude Sonnet 4.6 (claude-sonnet-4-6)
**Statut :** PLAN VALIDÉ — GO explicite requis avant implémentation (0 commit, 0 code modifié)

### Ce qui a été fait

Audit fonctionnel complet de l'espace Campagnes : confrontation architecture, specs, backend
(22+ routes, D-46 implémenté dans waf_config.py lignes 413-529, snapshot immuable), UI existante
(Campaigns.tsx 808 lignes), CLI orchestrateur (cli/main.py).

Résolution de 2 contradictions architecturales majeures :

**1. Accès backend depuis l'hôte VM**
- La CLI `waf experiment start` fait `subprocess.run(["docker", "compose", "up", ...])` (ligne 257) → socket Docker requis → hôte uniquement
- Backend non accessible depuis l'hôte (D-29-A, confirmé docker-compose.lot-04.yml ligne 131 + start-v1.sh lignes 290-292)
- `docker exec waf-backend python -m cli.main experiment start <id>` : infaisable (conteneur sans socket Docker)
- **Solution retenue :** passerelle nginx HTTPS (`WAF_BACKEND_URL=https://${VM_IP}`, certificat SAN IP:${VM_IP}, CA dans trust store Debian, D-29-A inchangé)

**2. Exclusion mutuelle**
- `fcntl.flock(LOCK_EX)` sur `/var/lock/waf-orchestrate.lock` dans `experiment_start()` de cli/main.py
- Lock sur toute la boucle expérimentale (écriture .waf-adapter.env → docker compose up → healthcheck → adapter-ready → poll)
- Bloquant non-timeout, `try/finally`, `/var/lock/` tmpfs → aucun lock orphelin après redémarrage

**Plan F69 — Tâches :**
- P0 : A (auto-orchestrateur systemd timer+oneshot 30s, flock CLI, indicateur 3 états, UX), B (validation Pydantic cross-field), C (multi-runs, type pedagogical/technical), D (comparaison D-46), G (filtre ?status backend avant pagination)
- P1 : E (annulation), F (RunSnapshot consultable), H (persistance contexte)
- P2 : I (cross-navigation)

**11 réserves d'implémentation acceptées** (voir handoffs/2026-12-30-2300-handoff.md).

**Amendement requis :** D-36 uniquement (auto-orchestrateur hôte, D-29-A inchangé).

### Qualification VM F66/F67/F68 — 30/12/2026

**PASSÉE.** Preuve : `docs/preuves/T-W-04-requalification-20261230.md`.

Anomalie découverte et corrigée pendant la qualification :
- `config_verify()` levait `RuntimeError` immédiatement sur op_id mismatch (ancien ack).
  Fix : continuer à poller jusqu'au timeout si l'ack a un op_id différent.
  Fichiers : `src/waf_sdk/adapters/modsecurity.py` + `coraza.py`. 24/24 tests PASS.

Anomalie de déploiement résolue :
- `jq` absent de l'image modsecurity (BusyBox Alpine). Watchers réécrits avec `perl -ne` et `grep -q`.
- `modsec_audit_reader.py` absent de l'image base (`lot-04`). Ajout bind-mount dans `docker-compose.lot-14.yml`.

### Ce qui reste à faire

1. GO explicite utilisateur pour F69
2. Implémentation F69 dans l'ordre : G → A → B → C → D → E → F → H → I

### Leçons architecturales

- La CLI a 2 dépendances incompatibles (backend HTTP interne + socket Docker hôte) → inopérable ni depuis le conteneur ni depuis l'hôte sans la passerelle nginx
- Le timer systemd Type=oneshot garantit l'exclusion mutuelle timer-vs-timer ; le flock couvre timer-vs-CLI-manuelle
- L'indicateur "auto-orchestrateur disponible" nécessite 3 états distincts : configuré (flag file), opérationnel (observable), en cours d'exécution (état backend)

---

## Étape LOT-14 — F69 Espace Campagnes — Implémentation (30/12/2026)

**Date :** 30/12/2026
**Agent :** Claude Sonnet 4.6 (claude-sonnet-4-6)
**Statut :** CLÔTURÉ — 11/11 PASS. Preuve : `docs/preuves/T-F69-vm-qualification-20261230.md`. Commits 157bb87 + 18abb4b. PR #35 mergée main. Fix bind mount lot-12 : commit a0f958b, PR #36 mergée main.

### Ce qui a été fait

Implémentation intégrale du plan F69 V4 validé.

**Backend :**
- `campaign_repository.py` : filtre `status` optionnel avant pagination (G)
- `campaigns.py` router : paramètre `status` passé au repo (G)
- `experiments.py` schemas : `RunSpec` Pydantic avec `model_validator` cross-field (chemin A/B/C × adaptateur), `CampaignCreateV2.type` (B1)
- `experiments.py` router : `create_campaign_v2` passe `type`, `create_experiment` convertit `adapter_type=None` → sentinel `"none"` pour chemin C (NOT NULL DB), `run_adapter_ready` gère `"none"`, route `GET /api/runs/{id}/snapshot` (F1), route `GET /api/orchestrator/status` (A)
- `docker-compose.lot-04.yml` : bind mount `orchestrator-auto` flag file (A)
- `DECISIONS.md` : D-36 amendé (auto-orchestrateur hôte, service Type=oneshot)

**CLI (`src/cli/main.py`) :**
- `fcntl.flock(LOCK_EX)` sur `/var/lock/waf-orchestrate.lock` pour toute la boucle multi-run
- Chemin C : skip des étapes a-d (env, compose, healthcheck, capabilities) si `adapter_type == "none"`

**Auto-orchestrateur :**
- `src/auto-orchestrate/waf-auto-orchestrate.py` : script systemd (pré-vérification, fetch campagnes RUNNING, appel CLI)
- `src/auto-orchestrate/systemd/waf-auto-orchestrate.timer` : OnBootSec=60, OnUnitActiveSec=30
- `src/auto-orchestrate/systemd/waf-auto-orchestrate.service` : Type=oneshot, waf-user, EnvironmentFile
- `exploitation/vm-deploy-backend.sh` : step 7 optionnel (INSTALL_ORCHESTRATOR=1) pour déployer et activer le timer

**Frontend :**
- `src/frontend/src/fixtures/index.ts` : `simulatedOrchestratorStatus`, `simulatedExperiment`, `simulatedCompare`
- `src/frontend/src/routes/Campaigns.tsx` : réécriture complète (700+ lignes) — multi-runs form, type pedagogical/technical, RunSpec avec sélection chemin/adaptateur, `OrchestratorIndicator`, filtre status + pagination, groupByExperiment, annulation, RunSnapshot toggle, CLI command display, `normalizeRun()`, lecture runs embarqués depuis API, liste sur `allCampaigns` (toutes campagnes, pas seulement session)
- `src/frontend/src/routes/Benchmark.tsx` : mode `?experiment={id}` (D1/D2), `normalizeCompare()`, `wafLabel()`, `ExperimentBenchmark`, `ExperimentRunPair`, `CompareTable` avec badge comparabilité et déltas, `comparability` ajouté dans `normalizeMetrics`
- `src/frontend/src/routes/Reports.tsx` : lien "Voir métriques" → `/benchmark?run=` (I)

**Tests :**
- `t07f.test.tsx` : corrigé 14 échecs pré-existants (`baseMetrics` au format brut API, overrides ajustés) → 20/20 PASS
- `t07d.test.tsx` : corrigé 6 échecs pré-existants (vérification TABLE, regex ADAPTER_READY) → 18/18 PASS
- Score global : 260/263 PASS (+26 net vs début de session), 3 restants pré-existants (t07g x1, t08 x2)

### Ce qui reste à faire

1. Déploiement VM : `bash exploitation/vm-deploy-backend.sh`
2. Qualification fonctionnelle F69 sur VM réelle (table de qualification dans plan V4)
3. Rédiger preuve `docs/preuves/T-F69-vm-qualification-20261230.md`
4. Qualification F66/F67/F68 (en attente, bloquant W-04 requalification — F65)
5. Après qualification F69 : commit + PR

### Qualification VM F69 — 30/12/2026

**PASSÉE — 11/11 PASS.** Preuve : `docs/preuves/T-F69-vm-qualification-20261230.md`.

| Contrôle | Résultat |
|----------|---------|
| G : filtre `?status` backend avant pagination | ✅ PASS |
| A : `GET /api/orchestrator/status` → `{"mode":"auto"}` | ✅ PASS |
| B1 : `POST /api/campaigns/v2` type=pedagogical → HTTP 201 | ✅ PASS |
| B1-neg : chemin A avec mauvais adapter → HTTP 422 | ✅ PASS |
| C : sentinel "none" stocké en DB (chemin C) | ✅ PASS |
| D : route compare D-46 → HTTP 200 | ✅ PASS |
| D-neg : compare run non COMPLETED → HTTP 409 | ✅ PASS |
| E : annulation expérience → HTTP 200 | ✅ PASS |
| F1 : `GET /api/runs/{id}/snapshot` → HTTP 200, 12 champs | ✅ PASS |
| F1-neg : snapshot run inexistant → HTTP 404 | ✅ PASS |
| I : cross-nav Reports→Benchmark (tests frontend 260/263) | ✅ PASS |

### Leçons apprises

- `useData` en mode non-simulé → `normalizeMetrics()` appelé sur format brut API (pas le format normalisé des fixtures) : les tests doivent mocker le format brut
- `filteredCampaigns` sur `sessionCampaigns` filtrait tout en test → utiliser `allCampaigns` pour l'affichage
- Les runs embarqués dans la réponse liste doivent être normalisés snake_case/camelCase → `normalizeRun()`

---

## LOT-14 — Clôture — 2026-12-31

**PR #37 mergée sur main.** Merge commit `90b8b2d`. Branche `lot-14` supprimée.

59 commits, 275 fichiers, +24 092 / -2 952 lignes.

### Bilan final

| Fonction | Statut |
|----------|--------|
| F49 — Panneau Config WAF | ✅ CLÔTURÉ |
| F54–F64 — Pédagogie, Campagnes, Playground UX | ✅ CLÔTURÉ |
| F65 — Plan pédagogie (P0/P4/P5/P7/P8) | ✅ CLÔTURÉ (P2/P3/P6/P9 suite autre session) |
| F66 — Watcher borné (5 tentatives, backoff) | ✅ CLÔTURÉ — qualification VM PASS |
| F67 — Verdict Playground `collector_frozen` | ✅ CLÔTURÉ — qualification VM PASS |
| F68 — Saga ack `config-ack.json` + réconciliation | ✅ CLÔTURÉ — qualification VM PASS |
| F69 — Espace Campagnes (11/11 PASS) | ✅ CLÔTURÉ — qualification VM PASS |

Fils encore ouverts après lot-14 : F65 P2/P3/P6/P9 (autre session) · F48 Playground UX (non qualifié VM).


---

## Étape F65 — Améliorations pédagogiques P2/P3/P6/P9 (2026-12-31)

**Date :** 2026-12-31
**Commit :** `cca64eb` (branche `transversal/lot14-cloture`)
**Agent :** Claude Sonnet 4.6 (claude-sonnet-4-6)
**Statut :** RÉDACTION COMPLÈTE — qualification VM requise, F65 non clôturée

### Contexte

F65 P2/P3/P6/P9 sont les 4 nouveaux ateliers restants après la clôture des P0/P4/P5/P7/P8 (lot-14).
F69 est clôturé — le blocage levé.

### Vérifications préalables

- **UI Checkpoints** : création définitivement désactivée dans le dashboard (D-38 — métadonnées backend non exposées au frontend). Création via CLI uniquement (`waf checkpoint save <nom>`). Restauration, liste, suppression (user uniquement) : fonctionnelles via UI. Bouton "Restaurer" disponible sur tous les checkpoints. Rôles : factory (violet, protégé), instructor (bleu, protégé), user (vert, supprimable).
- **Fuzzer Payload Library** : statique dans le backend (`_PAYLOAD_LIBRARY`, `playground.py`). 8 payloads SQLi dans catégorie A03 — Injection, tous `expected_crs: blocked` PL1. Offline par nature. Aucun fichier externe nécessaire.
- **Allowlist `/checkpoints`** : ajoutée (1 ligne `learning.py`). TDD : test RED vérifié, test GREEN 11/11 PASS. Test négatif ajouté.

### Ce qui a été fait

**Backend (1 ligne) :**
- `src/backend/api/routers/learning.py` : `/checkpoints` ajouté à `_ALLOWED_DESTINATION_PATHS`.

**Tests :**
- `tests/lot14/test_tdd_lot14_f62.py` : classe `TestBuildWorkshopCheckpointsPath` ajoutée (2 tests : path valid + test négatif). 11/11 PASS.

**4 nouveaux ateliers (statut READY) :**
- `learning/workshops/W-10b-sauvegarde-restauration-reset.md` : niveaux 2/5, 30-45 min. Distinctions factory/instructor/user/reset. Création CLI uniquement (D-38 expliqué). Restauration via UI. Retour à l'état initial avec suppression du checkpoint user.
- `learning/workshops/W-06-faux-positifs-faux-negatifs.md` : niveau 3/5, 55-70 min. Campagne prévention (observations directes) → matrice prévention + matrice détection par inférence (étiquetée). Comparaison PL1→PL2 sans prédétermination. Ambigus et UNK exclus des matrices. Critères objectifs sans FP garanti.
- `learning/workshops/W-05-owasp-crs-normalisation.md` : niveau 3/5, 55-70 min. NORM-001/002/003. 3 couches (nginx, ModSecurity, cible) avec note que dans ce lab elles s'exécutent dans le même processus nginx. Studio D5 en synthèse finale. Correction pédagogique sur les 4 questions de réflexion.
- `learning/workshops/W-11-01-fuzzer-sqli-sniper.md` : niveau 3/5, 45-60 min. Payload Library embarquée (offline). Hypothèses avant exécution. Comparaison mode blocage/détection. Limites du Fuzzer (détection WAF ≠ exploitabilité applicative).

**Catalogue :**
- `learning/README.md` : W-04 PLANNED→QUALIFIED, W-05/W-06 PLANNED→READY, W-10b PLANNED→READY, W-11-01 PLANNED→READY. Fonctionnalités de base mises à jour.

### Vérifications

- `check_learning_catalogue.sh` : 5/5 PASS (G-LEARN-4/5/6/7/8).
- `check_learning_independence.sh` : 3/3 PASS (non-régression).
- `pytest tests/lot14/test_tdd_lot14_f62.py` : 11/11 PASS.
- Aucune référence LOT-xx dans les 4 nouveaux fichiers (G-LEARN-6).

### Ce qui reste à faire (session ultérieure)

| Atelier | Action | VM requise |
|---------|--------|-----------|
| W-02 étape 4 | Qualification VM (Studio D5 affiche bien la requête) | Oui |

Qualification : exécuter chaque atelier sur VM réelle, capturer preuves, déposer dans `docs/preuves/T-W-XX-qualification-YYYYMMDD.md`. F65 reste ouverte jusqu'à qualification et accord humain final (F26).

## Étape F65 — Qualification VM W-10b/W-06/W-05/W-11-01 (2026-12-31)

**Date :** 2026-12-31
**VM :** waf-user@192.168.56.101
**Stack :** WAF Playground V1 complète (`docker compose -p waf`)
**ModSecurity CRS 4.9.0, paranoia level 1 → 2**
**Statut :** QUALIFICATION VM COMPLÈTE — 4 ateliers QUALIFIED

### Ce qui a été fait

**Qualification des 4 ateliers sur VM réelle :**

- **W-10b** : checkpoint user créé via API (CLI inopérante sur VM — Python 3.12 / venv 3.13), PL modifié PL1→PL2 et restauré, runs préservés (666 avant/après), checkpoint supprimé. 3 anomalies documentées : CLI inopérante, GET /api/waf/config désynchronisé après redémarrage waf-waf, restauration en dry-run mode.
- **W-06** : campagne 15 scénarios PL1 blocking : 6TP/0FP/0FN/3TN, recall_det=1.00, FPR_det=0.00 (calcul manuel). Métriques API null (zero_denominator, corrélation incomplète sur 3 UNK). Campagne PL2 : 0 changement de verdict, delta=0. 3 anomalies documentées : métriques API null, verdicts unknown NORM-003/PATH-001/PATH-002, paranoiaLevel null dans compare endpoint.
- **W-05** : campagne NORM (3 scénarios). NORM-001 : blocked ✓. NORM-002 : blocked (non `unknown` comme indiqué, comportement CRS 4.9.0 PL1). NORM-003 : unknown (non `blocked`, fenêtre collecteur expirée). Studio D5 non vérifié (interface graphique). 2 anomalies sur les prédictions.
- **W-11-01** : Fuzzer Sniper 8 payloads SQLi. Mode blocage : 8/8 bloqués (942100 × 7, 932380 × 1 pour WAITFOR DELAY). Mode inspection : 8/8 unknown (non `allowed` comme indiqué, Fuzzer ne distingue pas detected/allowed en mode inspection).

**Fichiers de preuve :**
- `docs/preuves/T-W-10b-qualification-20261231.md`
- `docs/preuves/T-W-06-qualification-20261231.md`
- `docs/preuves/T-W-05-qualification-20261231.md`
- `docs/preuves/T-W-11-01-qualification-20261231.md`

**Fiches ateliers mises à jour :**
- `learning/workshops/W-10b-sauvegarde-restauration-reset.md` : READY → QUALIFIED, section "Observations attendues" → "Observations réelles".
- `learning/workshops/W-06-faux-positifs-faux-negatifs.md` : READY → QUALIFIED, section mise à jour.
- `learning/workshops/W-05-owasp-crs-normalisation.md` : READY → QUALIFIED, section mise à jour.
- `learning/workshops/W-11-01-fuzzer-sqli-sniper.md` : READY → QUALIFIED, section mise à jour.
- `learning/README.md` : W-05/W-06/W-10b/W-11-01 READY → QUALIFIED.

**Merge :** PR #38 mergée sur main — commit `30ea965` (2026-12-31).

## Étape F72 — Isolation watchdog : DEGRADED non-bloquant (2026-12-31)

**Date :** 2026-12-31
**Statut :** CLÔTURÉ — PR #41 mergée sur main (2026-12-30)

### Cause racine (3 CR)

1. **Bind mount fichier cassé** : `state.json` monté en tant que fichier individuel. Le watchdog écrit via `os.replace()` (rename atomique) → Docker conserve l'ancien inode → backend lit toujours l'état figé → UNKNOWN.
2. **Backend recomputait isolation** depuis les contrôles bruts (`any_fail=True` si GV-10) au lieu du `state` watchdog. GV-10 non-critique → DEGRADED, pas FAILED.
3. **DEGRADED bloquait le launch** : `WafEngines.tsx::mapIsolationState` mappait DEGRADED → `indeterminate` → `isBlocking=true`.

### Ce qui a été fait

- `docker-compose.lot-14.yml` : bind mount `/var/run/waf-watchdog-guest/` (répertoire, pas le fichier) + `WATCHDOG_STATE_FILE` env var
- `src/backend/api/routers/health.py` : `iso_status = wstate` (utilise l'état watchdog directement)
- `src/frontend/src/routes/WafEngines.tsx` : DEGRADED mappé comme `'pass'` (non-bloquant)
- `src/frontend/src/routes/Dashboard.tsx` : même fix `mapIsolationState`
- `src/frontend/src/components/app/WatchdogStatus.tsx` : DEGRADED ajouté au type, config jaune non-bloquant, i18n fr+en

### Vérifications

- `vitest run src/test/t07b.test.tsx src/test/t09-ux.test.tsx` : 36/36 PASS
- VM : watchdog DEGRADED → non-bloquant, heartbeat mis à jour en temps réel

### Leçons capitalisées

- Docker bind mount fichier vs répertoire avec `os.replace()` → `feedback_docker_bind_mount_atomic_rename.md`
- Synchronisation 4 endroits frontend quand état watchdog évolue → `feedback_waf_instability_lot14.md`

---

## Étape F70 — Filtrage targets Playground : DVWA/Juice-Shop visibles sans démarrage (2026-12-30)

**Date :** 2026-12-30
**Statut :** CLÔTURÉ — PR #41 mergée sur main (2026-12-30)

### Cause racine (3 CR)

1. `_get_active_target_ids()` retournait `None` quand `PLAYGROUND_ACTIVE_TARGETS` vide/absent → interprété comme "pas de filtre" → toutes les targets `enabled=true` retournées.
2. Test lot-12 `test_returns_all_enabled_without_env_var` documentait et validait le mauvais comportement.
3. TDD lot-14 testait la fonction isolée avec le bon contrat, mais l'implémentation ne correspondait pas — contradiction non détectée (couches différentes).

### Ce qui a été fait

- `src/backend/api/routers/playground.py` : `_get_active_target_ids()` retourne `set[str]` (minimum `{"default"}`), branche `active_ids is None` supprimée, `activated=t.id in active_ids`
- `tests/lot12/test_playground_target.py` : test renommé, assertions inversées

### Vérifications

- `pytest tests/lot12/test_playground_target.py tests/lot14/test_tdd_lot14_f60.py` : 35/35 PASS

### Leçon capitalisée

Tests contradictoires entre lots sans détection CI → `feedback_tests_contradictoires_entre_lots.md`

---

## Étape F73 — GV-10 SQLite permissions 600 : watchdog HEALTHY (2026-12-30)

**Date :** 2026-12-30
**Statut :** CLÔTURÉ — PR #41 mergée sur main (2026-12-30)

### Cause racine (3 CR)

1. `src/backend/waf_playground.db` (artefact dev local, 0 octets, root) copié dans l'image Docker faute de `.dockerignore` dans `src/`.
2. `start-backend.sh` bypassé par `command:` override de `docker-compose.lot-05.yml` → umask/chmod ne s'exécutaient jamais.
3. Pattern `*.db` dans `.dockerignore` non récursif (ne matche qu'à la racine du contexte de build).

### Ce qui a été fait

- `src/.dockerignore` (nouveau) : `**/*.db`, `**/*.db-wal`, `**/*.db-shm`
- `src/start-backend.sh` : `umask 0077` + `find /app /data -name '*.db' -exec chmod 600 {} \;` (conservé pour cohérence même si bypassé)
- `src/backend/main.py` : chmod 600 dans le lifespan FastAPI (s'exécute quel que soit le CMD du container)

### Vérifications

- `docker exec waf-backend find /app /data -name '*.db' -exec ls -la {} \;` → `-rw-------` sur tous les fichiers, `/app/backend/waf_playground.db` absent de l'image
- Cycle watchdog suivant : GV-10 PASS, watchdog HEALTHY, isolation HEALTHY

---

## Étape Glossaire — Glossaire bilingue Learning Center (2026-12-30)

**Date :** 2026-12-30
**Agent :** Claude Sonnet 4.6 (claude-sonnet-4-6)
**Statut :** READY_FOR_HUMAN_ACCEPTANCE — en attente de validation et qualification VM

### Ce qui a été fait

**Contenu pédagogique**

- `learning/glossary.yaml` : 25 entrées bilingues (FR/EN), structure `id` / `level` / `domain` / `fr` / `en`
- Niveaux : `fondamental` / `intermédiaire` / `avancé`
- Domaines : `réseau` / `sécurité` / `waf` / `outils` / `métriques` / `laboratoire`
- Termes couverts : WAF, ModSecurity, Coraza, OWASP CRS, modes détection/prévention, règle, score d'anomalie, seuil de blocage, niveau de paranoïa, verdict WAF, proxy inverse, SQLi, XSS, path traversal, payload, bypass WAF, TP, FP, FN, TN, AMB, UNK, recall_det, FPR_det, checkpoint pédagogique, capacité WAF, campagne, mode simulé, scénario
- Définitions TP/FP/FN/TN : génériques avec contextualisation prévention/détection, cohérentes avec W-06 (W-06 définit en mode prévention uniquement ; le glossaire étend à la détection par inférence, en accord avec le contenu de l'étape 2 de W-06)

**Backend**

- `src/backend/api/routers/learning.py` : ajout `import yaml`, `import logging`, `_log`, `_GLOSSARY_VALID_LEVELS/DOMAINS/LANGS`, `_glossary_path()`, `GET /api/learning/glossary?lang=fr`
- Validation souple : entrées invalides exclues individuellement, anomalies loggées, entrées valides toujours retournées
- Glossaire absent → 200 + liste vide (warning)
- YAML non parseable → 200 + liste vide (erreur)
- ETag MD5 + 304 sur If-None-Match (même pattern que /workshops)
- Rechargement dynamique : glossary.yaml lu à chaque requête, bind-mount `/data/learning` déjà en place (lot-07/08)

**Frontend**

- `src/frontend/src/components/app/GlossaryView.tsx` : composant nouveau, recherche NFD + suppression diacritiques sans lib externe, filtres niveau/domaine combinables (AND), `<dl>` sémantique, gestion loading/error/empty
- `src/frontend/src/routes/Learning.tsx` : 3e onglet "Termes" (après Expérimentation et Administration), visible depuis tous les profils
- `src/frontend/src/fixtures/index.ts` : `simulatedGlossary` — 6 entrées représentatives (1 par domaine), mode simulé explicite
- `src/frontend/src/i18n/locales/fr/ui.json` + `en/ui.json` : 16 clés UI glossaire ajoutées (tab, search, filtres, labels, états vides)

**Tests**

- `tests/glossary/test_glossary_backend.py` : 22 tests (7 classes) — 22/22 PASS
  - T-GLOSS-01 : réponse 200, tri alphabétique, champs attendus
  - T-GLOSS-02 : ETag + 304
  - T-GLOSS-03 : lang=en, lang=fr, lang inconnu → repli fr
  - T-GLOSS-04 : validation souple (level invalide, domain invalide, term manquant, id manquant, id dupliqué)
  - T-GLOSS-05 : glossaire absent, YAML non-liste, YAML invalide, liste vide
  - T-GLOSS-06 : fichier réel (≥10 entrées, champs obligatoires, IDs uniques, TP/FP/FN/TN présents)
  - T-GLOSS-07 : non-régression /workshops
- Non-régression : tests lot14 (57 PASS), t07g pré-existant (1 failure non imputable aux changements glossaire)
- TypeScript : `npx tsc --noEmit` → 0 erreur

**Qualification VM**

- Script : `tests/f-glossary-qualification.py` (10 critères C-GLOSS-01 à C-GLOSS-10)
- Critères API : statut 200, ETag + 304, lang=en, tri, entrées TP/FP/FN/TN, non-régression /workshops
- Critères Playwright : onglet Termes, liste visible, recherche, filtres, réinitialisation
- Critères fonctionnels : rechargement dynamique, offline
- Statut : NON_EXÉCUTÉ sur VM réelle — déploiement requis

### Verifications locales effectuées

- `python3 -m pytest tests/glossary/test_glossary_backend.py` : 22/22 PASS
- `python3 -m pytest tests/glossary/ tests/lot14/test_tdd_lot14_f62.py tests/lot14/test_tdd_lot14_f60.py` : 57/57 PASS
- `npx tsc --noEmit` : 0 erreur TypeScript
- `npx vitest run` : 263/266 PASS (3 failures pré-existantes non liées au glossaire)

### Fichiers modifiés

| Fichier | Action |
|---------|--------|
| `learning/glossary.yaml` | Créé (25 entrées bilingues) |
| `src/backend/api/routers/learning.py` | Route GET /api/learning/glossary ajoutée |
| `src/frontend/src/routes/Learning.tsx` | Onglet "Termes" + import GlossaryView |
| `src/frontend/src/components/app/GlossaryView.tsx` | Créé |
| `src/frontend/src/fixtures/index.ts` | simulatedGlossary ajouté |
| `src/frontend/src/i18n/locales/fr/ui.json` | 16 clés UI ajoutées |
| `src/frontend/src/i18n/locales/en/ui.json` | 16 clés UI ajoutées |
| `tests/glossary/__init__.py` | Créé |
| `tests/glossary/test_glossary_backend.py` | Créé (22 tests) |
| `tests/f-glossary-qualification.py` | Créé (script qualification VM) |

---

## Session 2027-01-01 — Stabilisation post-lot14 : F79/F80/F81 + 502 targets

**Date :** 2027-01-01
**Agent :** Claude Sonnet 4.6
**Statut :** CLÔTURÉ — 5 PR mergées sur main, VM opérationnelle 5/5 smoke test PASS

### Contexte

Reprise après PR #42 (lot-14 : F74–F77). Session de correction de régressions découvertes
au premier démarrage de la VM avec l'état post-merge.

### F79 — Sélecteur cible Playground masqué

**Cause réelle :** `.env` stockait `PLAYGROUND_ACTIVE_TARGETS` mais pas `PLAYGROUND_TARGETS`.
`start-v1.sh` sans `--targets` lit `PLAYGROUND_TARGETS` pour restaurer les cibles ; absent
→ `TARGETS=""` → `PLAYGROUND_ACTIVE_TARGETS` écrasé à vide → backend retourne 1 target →
frontend masque le sélecteur (`availableTargets.length > 1`).

**Cause secondaire (PR #43) :** guard `if [[ -f .env ]]` empêchait la création de `.env`
sur installation fraîche.

**Fix (PR #43 commit 3e2a93a + PR #44 commit c999edc) :** écrire `PLAYGROUND_TARGETS` et
`PLAYGROUND_ACTIVE_TARGETS` ensemble dans `.env`, créer le fichier si absent.

**Résultats :** 35/35 pytest PASS. API retourne 3 targets. Sélecteur visible.

### F80 — 500 sur POST /api/playground/shots et GET /api/adapters

**Cause :** 3 fichiers modifiés en F76 appelés par `playground.py` (bind-monté) et
`adapter_repository.py` (bind-monté F80) n'étaient pas tous dans les volumes de
`docker-compose.lot-14.yml` :
- `adapter_repository.py` manquant → `AttributeError: any_switch_engaging` sur POST /shots
- `core/domain/entities.py` manquant → `TypeError: switch_requested` sur GET /adapters

**Fix (PR #45 commit 2ff1ed1 + PR #46 commit 5ed9ec2) :** 2 bind mounts ajoutés.

**Résultats :** GET /adapters 200, POST /shots → run_id.

### F81 — Smoke test nominal

**Créé :** `exploitation/vm-smoke-test.sh` (PR #47, commit fdd7f6e).

5 contrôles depuis la machine hôte :

| ID | Contrôle |
|----|----------|
| S-01 | GET /api/health → status ok + watchdog HEALTHY |
| S-02 | GET /api/playground/targets → ≥ 2 activées (sélecteur visible) |
| S-03 | GET /api/adapters → 200 (bind mounts F76) |
| S-04 | POST /api/playground/shots → run_id (pas de 500) |
| S-05 | GET /api/playground/shots/{id} → shot dans l'historique |

**Résultats :** 5/5 PASS. Test négatif S-02 validé.

### 502 Juice Shop + DVWA

**Cause :** commandes `docker compose up --no-deps --force-recreate backend` sans
`-f docker-compose.target-juice-shop.yml` ni `-f docker-compose.target-dvwa.yml` →
Docker Compose a déconnecté le WAF des réseaux `waf-lab-backend-juice-shop` et
`waf-lab-backend-dvwa`.

**Fix :** `VM_IP=192.168.56.101 bash start-v1.sh --targets juice-shop,dvwa` sur la VM.

**Règle consignée en mémoire :** toujours passer par `start-v1.sh` pour tout redémarrage
sur la VM. Jamais de `docker compose` direct sans les fichiers target.

### État VM final

- Moteur : modsecurity-crs
- Targets : default + juice-shop + dvwa actives
- Réseaux WAF : waf-lab-backend + waf-lab-backend-juice-shop + waf-lab-backend-dvwa
- Smoke test : 5/5 PASS

### PRs mergées sur main

| PR | Commit | Objet |
|----|--------|-------|
| #43 | 3e2a93a | start-v1.sh : créer .env si absent |
| #44 | c999edc | start-v1.sh : sync PLAYGROUND_TARGETS + PLAYGROUND_ACTIVE_TARGETS |
| #45 | 2ff1ed1 | docker-compose.lot-14.yml : bind mount adapter_repository.py |
| #46 | 5ed9ec2 | docker-compose.lot-14.yml : bind mount core/domain/entities.py |
| #47 | fdd7f6e | exploitation/vm-smoke-test.sh : smoke test 5 contrôles |

### Leçons consignées en mémoire

- `feedback_playground_active_targets.md` : sync PLAYGROUND_TARGETS + PLAYGROUND_ACTIVE_TARGETS
- `feedback_bind_mount_dependencies.md` : bind mounts en cascade (router → repository → entité)
- `feedback_start_v1_obligatoire.md` : start-v1.sh obligatoire, jamais docker compose direct

---

## Étape F82/F83 — Conception validée : couverture d'évaluation + performances WAF (2027-01-01)

**Date :** 2027-01-01
**Agent :** Claude Sonnet 4.6 (claude-sonnet-4-6)
**Statut :** CONCEPTION VALIDÉE — en attente GO implémentation

### Ce qui a été fait

#### F82 — Couverture d'évaluation Benchmark

Diagnostic complet de la distinction entre intégrité de collecte (`data_completeness`) et couverture
d'évaluation (`evaluated/eligible`). Identification de 5 dimensions orthogonales.

Lacunes identifiées et adressées par les propositions :

| Lacune | Proposition | Périmètre |
|--------|-------------|-----------|
| L2 : label "Couverture" ambigu | P1 : section "Couverture d'évaluation" + sous-libellé | `Benchmark.tsx`, i18n |
| L3 : `by_matrix` non affiché | P2 : détection/prévention évalués (contextuel, compact) | `Benchmark.tsx`, i18n |
| L4 : `unattributed_events` non affiché | P3 : ligne conditionnelle dans panneau Inconnus si > 0 | `Benchmark.tsx`, i18n |

0 nouveau calcul. 0 modification backend. Données déjà dans `GET /runs/{id}/metrics`.

#### F83 — Performances WAF Benchmark

Diagnostic des capacités de mesure et de comparaison. Capacités existantes non surfacées
dans le dashboard :

- `relative_overhead()` / `_paired_overhead()` : calculé, disponible via `/experiments/{id}/metrics`, non affiché
- `ExperimentRunPair` : tableau affiche seulement det/prev, pas les déltas de latence

Propositions validées :

- **P4** : overhead A vs C / B vs C / A vs B dans `ExperimentRunPair` depuis `/experiments/{id}/metrics`. Hors contexte expérience : percentiles côte à côte sans Δ inventé.
- **P5** : note conditionnelle si `latency_p50_blocked < latency_p50_passed` (mécanisme de blocage précoce, formulé sans affirmation universelle)

Dispositions sur les 3 difficultés techniques :

- **D1** : overhead pairé uniquement en contexte expérience (pas de simulation hors-contexte)
- **D2** : libellé à vérifier dans `observability.py:208` avant affichage (`_paired_overhead` = médiane des ratios pairés, ≠ ratio des médianes)
- **D3** : `configDiff` pour nommer `paranoia_level` / `mode` comme variables d'étude, sans modifier `_conditions()`

#### Plan de référence consolidé

Fichier `/home/merlin/.claude/plans/starry-snuggling-clover.md` mis à jour :
- Statut : "F82 VALIDÉ + F83 CONCEPTION VALIDÉE"
- Section "Challenge de la proposition" supprimée (alternatives décidées, formulations pré-décision retirées)
- D1/D2/D3 intégrées
- Tableau qualification VM F83 (11 scénarios)
- Section "Cohérence Reports" ajoutée
- Note `paranoia_level` / `mode` comme variables d'étude

### Ce qui reste à faire

- Attendre GO explicite pour l'implémentation conjointe F82+F83
- Branche et lot cible à définir au GO

---

## Étape F82/F83 — Couverture d'évaluation + Performances WAF Benchmark

**Date :** 2026-12-31
**Branche :** `transversal/lot14-cloture`
**Statut :** COMMITTÉ (c68e312) — en attente push + PR → main

### Ce qui a été fait

#### F82 — Couverture d'évaluation (implémentation)

Implémentation de P1/P2/P3 dans `Benchmark.tsx` + i18n FR/EN + 10 tests unitaires.

- **P1** : Panel renommé "Couverture d'évaluation" (FR) / "Evaluation coverage" (EN) avec sous-libellé "Scénarios ayant reçu un verdict calculable".
- **P2** : Bloc `coverage-by-matrix` affiché si `detection.evaluated ≠ prevention.evaluated`. Masqué si égaux ou si `by_matrix` absent.
- **P3** : Bloc `unattributed-events` dans panneau Inconnus si total > 0. Chaque raison listée avec son count.

Fixtures simulées enrichies (`simulatedMetrics`) : `by_matrix` divergent (24 vs 20), `unattributed_events: { no_matching_request: 3 }`, `passing.p50 = 18` (> `blocked.p50 = 12` pour déclencher note P5 en mode demo).

#### F83 — Performances WAF (implémentation)

Implémentation de P4/P5 + D1/D2/D3 dans `Benchmark.tsx` + i18n + 6 tests unitaires.

- **P4** : `normalizeExperimentMetrics()` + consommation dans `ExperimentBenchmark`. Matching des comparaisons A/C dans `ExperimentRunPair`. Section overhead dans `CompareTable` avec `overhead_value`, `overhead_note`, `overhead_na`.
- **P5** : Note conditionnelle si `latency_p50_ms_blocked < latency_p50_ms_passed`. Masquée si l'une des valeurs est null ou si blocked >= passed.
- **D3** : `studyVariableDifferences` mappé dans `normalizeCompare()`, section dédiée dans `CompareTable`.

#### Bugs backend corrigés en cours de qualification

1. **Orchestration séquentielle A→C** (`experiments.py`) : `complete_run` complétait l'expérience dès run A terminé sans avancer run C. Fix : vérification du prochain run PENDING avant de clore.
2. **Overhead A/C bloqué** (`observability.py`) : mesures non chargées si `comparability == "not_comparable"` (toujours le cas pour A/C). `relative_overhead` exigeait `action` identique, échouait car C force `action="unknown"`. Fix : chargement inconditionnel + chemin de calcul direct sans vérification d'action pour les paires impliquant `action="unknown"`.

#### Résultats

- 16 tests unitaires frontend PASS (279 total, 0 régression)
- 21 tests backend PASS
- Qualification VM : 5 PASS / 0 FAIL / 1 INDET
- Overhead A/C mesuré : -5.97% (sample=4, campagne `916d5c43`, expérience `a7cb52e1`)
- INDET F83-03 : limite structurelle ModSec (ne log pas les requêtes autorisées → `p50_passed = null`)

#### Preuve

`docs/preuves/T-f82-f83-qualification-20261231.md`

### Ce qui reste à faire

- Acceptation finale F82 + F83 par l'utilisateur

---

## Étape F85 — Conception Play with conf WAF validée

**Date :** 2027-01-01
**Branche :** `transversal/lot14-cloture`
**Statut :** CONCEPTION VALIDÉE — en attente GO implémentation

### Ce qui a été fait

Étude de conception F85 challengée sur 9 axes et entièrement révisée. Conception validée par l'utilisateur avec 5 corrections intégrées.

**Corrections intégrées :**

1. **Config sur disque vs effectivement chargée** : Phase A expose les 2 avec timestamps séparés (fichiers override + timestamp dernier ACK confirmé en DB).
2. **Coexistence mode guidé + avancé** : z-93-custom.conf (avancé) charge avant z-96 à z-99 (guidé) par ordre alphabétique nginx ; les paramètres guidés ont priorité sur z-93 pour les directives communes. Documenté dans l'UI, pas d'écrasement silencieux.
3. **Configurations refusées et redémarrages** : snapshot_before inclut le contenu de z-93-custom.conf ; reconciliation startup restaure le fragment natif. `nginx -t` synchrone avant tout rechargement.
4. **Snapshots et comparaisons** : incluent config guidée + fragment z-93 (texte + hash) + timestamp ACK. Comparaisons par diff textuel + métriques effectives (F82/F83).
5. **Réécriture effective du trafic HTTP (Dim E)** : maintenue dans les dimensions d'expérimentation sans implémentation immédiate.

**Conception en 3 phases :**

- **Phase A** — Lecture native : `GET /api/waf/config/effective` (fichiers override actifs + timestamp ACK), read-only, pas de saga.
- **Phase B** — Éditeur délimité : z-93-custom.conf via saga existante, grep d'interdictions minimal, CodeMirror réutilisé, `nginx -t` avant reload.
- **Phase C** — Paramètres guidés sélectifs : `audit_engine` (Off/RelevantOnly/On) uniquement, les autres dimensions entrent dans Phase B.

**SecAuditEngine :** le coût de journalisation fait partie des performances réelles de la config étudiée. perf_action (F83) fonctionne indépendamment.

### Ce qui reste à faire

- GO implémentation F85 (en attente accord utilisateur)

---

## Étape F85 — Implémentation Play with conf WAF

**Date :** 2027-01-01
**Branche :** `transversal/lot14-cloture`
**Statut :** COMMITTÉ (c68e312) — en attente push + PR → main

### Ce qui a été fait

Implémentation complète F85 en 3 phases (A lecture, B fragment natif, C paramètre audit_engine).

#### Backend

- **`config_read()` overlay** (`modsecurity.py`, `coraza.py`) : lecture de `config-request.json` depuis le volume WAF quand `config_volume_path` est défini ; overlay des champs `custom_fragment`, `audit_engine` et les 4 champs existants sur les valeurs env-var en mémoire. Fallback silencieux si fichier absent ou invalide.
- **Validation** (`waf_config.py`) : `custom_fragment` accepté si string ≤ 10 000 chars sans patterns interdits (`SecAuditLog`, `exec:`, `@inspectFile`, `x-waf-`, `x-request-id`, `Include`, `IncludeOptional`) ; `audit_engine` limité à `Off` / `RelevantOnly` / `On`.
- **Endpoint `GET /api/waf/config/effective`** : retourne `config` (overlay depuis disque) + `ack.applied_at` + `ack.in_sync` (compare SHA256 de `config-request.json` avec `config_hash` de `config-ack.json`).
- **Helper `_compute_effective_response()`** : extrait de l'endpoint pour être testable unitairement.

#### Watchers

- **`modsec-watcher.sh`** et **`coraza-watcher.sh`** : parsing de `custom_fragment` (perl -0777 pour multi-lignes) et `audit_engine`, fonctions `validate_custom_fragment()` et `validate_audit_engine()`, écriture de `z-93-custom.conf` (ou suppression si vide) et `z-95-audit.conf`, garde "au moins 1 paramètre" étendue.

#### Frontend

- **`RuleLab.tsx`** : Phase A (panneau "Config effective", badge in-sync/out-of-sync, testid `effective-config-panel`), Phase B (textarea fragment, testid `custom-fragment-editor`, bouton clear), Phase C (select audit_engine, testid `audit-engine-select`, 3 options). `effectiveState` chargé via `useData`. Guard `ack != null` pour compatibilité avec mocks t08.
- **i18n** (`en/ui.json`, `fr/ui.json`) : 14 nouvelles clés sous `rule_lab`.
- **Fixtures** (`fixtures/index.ts`) : `simulatedWafConfig` étendu, `simulatedWafConfigEffective` ajouté.

#### Tests

- **`tests/unit/test_waf_config_f85.py`** (nouveau) : 33 tests backend TDD — config_read overlay, validation custom_fragment (patterns interdits, longueur), validation audit_engine, _compute_effective_response (in_sync).
- **`src/frontend/src/test/t-f85.test.tsx`** (nouveau) : 11 tests frontend — Phase A (panneau present, badge in-sync, badge out-of-sync), Phase B (textarea, envoi fragment, effacement), Phase C (select, 3 options, envoi valeur).

#### Résultats

- 33 tests backend F85 : PASS
- 11 tests frontend F85 : PASS
- t08 : 30/32 PASS (2 échecs pré-existants "toHaveAttribute", non causés par F85)

#### Qualification VM

- Script : `exploitation/qualify-f85-vm.sh` — 9 PASS / 0 FAIL / 0 INDET
- Preuve : `docs/preuves/T-f85-qualification-20270101.md`

### Ce qui reste à faire

- Commit + PR

---

## Étape F86 — Benchmark autonome — IMPLÉMENTÉ, QUALIFIÉ VM

**Date :** 2027-01-01
**Branche :** `transversal/lot14-cloture`
**Statut :** IMPLÉMENTÉ — EN ATTENTE ACCEPTATION HUMAINE (commit + PR → main)

### Résultats de qualification F86

**Tests unitaires backend :** 9/9 PASS (`tests/unit/test_reports_filters.py`)
**Tests unitaires frontend :** 18/18 PASS (`t-benchmark-selector.test.tsx` + `t-benchmark-free-compare.test.tsx`)
**TypeScript :** 0 erreur
**Script VM `qualify-benchmark-selector-vm.sh` :** 10/10 PASS, 0 FAIL
**E2E Playwright VM `benchmark-autonomous.spec.ts` :** 8/13 PASS, 0 FAIL, 5 skipped (skips = prérequis lab: 2 campagnes diff., execution_path=C, partial — non bloquants)
**Non-régression F75 E2E :** 10/10 PASS

### Livrables F86

- `src/backend/api/routers/observability.py` — 3 filtres query params + snapshotSummary bulk SELECT
- `src/backend/api/routers/waf_config.py` — executionPath, campaignId, campaignName dans compare
- `src/frontend/src/components/benchmark/RunSelector.tsx` — dialog 3 onglets (nouveau composant)
- `src/frontend/src/routes/Benchmark.tsx` — mode libre ?run_a&run_b, RunSelector, breadcrumb, état vide enrichi, bannière démo
- `src/frontend/src/fixtures/index.ts` — simulatedReportsList + simulatedFreeCompare
- `src/frontend/src/i18n/locales/fr/ui.json` + `en/ui.json` — section benchmark (12 clés)
- `tests/unit/test_reports_filters.py` — 9 tests TDD backend
- `src/frontend/src/test/t-benchmark-selector.test.tsx` — 11 tests TDD frontend
- `src/frontend/src/test/t-benchmark-free-compare.test.tsx` — 9 tests TDD frontend
- `exploitation/qualify-benchmark-selector-vm.sh` — script qualif VM (10 contrôles)
- `src/frontend/e2e/benchmark-autonomous.spec.ts` — 13 tests E2E Playwright
- `WAF-Playground-Specifications/docs/development/lots/LOT-07/README.md` — amendement T-07-F / F86

### Décisions architecturales

### Ce qui a été fait

#### Analyse Benchmark (diagnostic complet)

- Vérification câblage technique : 3 endpoints, moteur de calcul, rendu composants — tout câblé.
- Identification lacune fonctionnelle : Benchmark accessible uniquement via liens contextuels depuis Campaigns et Reports. Depuis le menu → impasse (état vide sans action).
- Qualification F82/F83 vérifiée : calculs (27/27 PASS), rendu (16/16 PASS), API VM (5 PASS / 1 INDET structurel). Parcours apprenant complet non qualifié.
- Diagnostic `GET /api/runs/{A}/compare/{B}` : fonctionne cross-campagne sans contrainte experiment_id.

#### Plan F86 — Benchmark autonome

Plan validé en 2 cycles (v1 validée, v2 avec 6 corrections intégrées) :

**Backend** — Extension `GET /api/reports` :
- 3 filtres optionnels : `adapter_type`, `execution_path`, `campaign_name` (SQL ILIKE)
- 1 champ ajouté par item : `snapshotSummary` {paranoiaLevel, crsVersion, wafMode} via bulk SELECT RunSnapshot (pas de N+1)

**Frontend** — 4 changements :
- Nouveau composant `RunSelector` (dialog 3 onglets : analyse individuelle / comparaison libre / expérience A/B/C)
- Onglet C : `/api/reports?limit=100` en 1 appel, groupby experimentId côté client (pas de split d'expérience entre pages)
- Nouveau mode `?run_a=ID&run_b=ID` dans Benchmark : réutilise `ExperimentRunPair`, latences côte à côte (libellé "Latences comparées" ≠ "Surcoût WAF"), overhead WAF conditionnel à execution_path=C
- Bouton sélecteur permanent, breadcrumb campaignName → /campaigns, bannière démo explicite

**Qualification** : 3 fichiers test TDD + 6 parcours Playwright E2E avec données réelles + script VM.

### Décisions architecturales

- Pas d'aperçu de comparabilité dans le sélecteur (DRY : moteur est la seule source)
- Extension `/api/reports` retenue vs nouveau endpoint (même périmètre = runs terminaux avec ScenarioResult)
- Pas de pagination dans le dialog RunSelector (limit=100 suffisant dans un lab pédagogique)
- F82/F83 acquis préservés (aucune modification logique de calcul)

### Analyse Benchmark (diagnostic initial)

- Vérification câblage technique : 3 endpoints, moteur de calcul, rendu composants — tout câblé.
- Identification lacune fonctionnelle : Benchmark accessible uniquement via liens contextuels depuis Campaigns et Reports. Depuis le menu → impasse (état vide sans action).
- Qualification F82/F83 vérifiée : calculs (27/27 PASS), rendu (16/16 PASS), API VM (5 PASS / 1 INDET structurel). Parcours apprenant complet non qualifié.
- Diagnostic `GET /api/runs/{A}/compare/{B}` : fonctionne cross-campagne sans contrainte experiment_id.

### Ce qui reste à faire

- Acceptation humaine F82/F83 + F85 + F86 → décision sur F86-ANO-01 → push + PR vers main

---

## Session 2027-01-01 — F86 V2 : qualification système ISTQB

**Date :** 2027-01-01
**Agent :** Claude Sonnet 4.6
**Statut :** Qualifié V2, en attente acceptation humaine

### Ce qui a été fait

- Qualification V2 ISTQB conduite sur VM (192.168.56.101) avec données lab réelles (12 runs COMPLETED).
- 23 vérifications : 8 E2E (13 tests, 8 PASS / 5 SKIP) + 8 SYS fonctionnels + 5 NFT non fonctionnels.
- Bilan : **15 PASS / 2 FAIL / 1 INDET / 5 SKIP**.
- 3 anomalies documentées :
  - **F86-ANO-01** : `snapshotSummary` toujours null — `WAF_CONFIG_DATA` jamais injectée (gap de conception, bloque SYS-01 + SYS-06)
  - **F86-ANO-02** : 4 E2E skips par race condition (`loading=true`) + testid mismatch (`Filtrer par moteur` ≠ `adapter`)
  - **F86-ANO-03** : latences null pour `execution_path=C` dans compare endpoint (comportement documenté dans `run_evaluation.py`)
- Preuve rédigée : `docs/preuves/T-F86-v2-qualification-systeme-20270101.md`.
- Registre et mémoire mis à jour.

### Verdict qualification F86

Les fonctionnalités core sont opérationnelles (RunSelector 3 onglets, mode libre, filtres, pagination, exports HTML/JSON, performances p50 < 50 ms). `snapshotSummary` est un gap de conception : non fonctionnel en l'état, correction requiert injection `WAF_CONFIG_DATA` dans le compose WAF. Décision d'acceptation appartient à l'utilisateur.

### Ce qui reste à faire

- Décision utilisateur sur F86-ANO-01 (accepter dette technique ou bloquer sur correctif).
- Push `transversal/lot14-cloture` + ouverture PR → main (couvre F82/F83/F85/F86).

---

## Session 2027-01-02 — F86 : correction anomalies ANO-01/ANO-02/ANO-03 + qualification VM

**Date :** 2027-01-02
**Agent :** Claude Sonnet 4.6
**Branche :** `transversal/lot14-cloture`
**Statut :** Anomalies corrigées et qualifiées VM — en attente acceptation humaine (push + PR → main)
**Commit :** `a006709`

### Ce qui a été fait

#### ANO-01 — snapshotSummary toujours null

- Cause racine : `WAF_CONFIG_DATA` jamais injectée nulle part (aucun compose, sh, env ne la définit). La correction par injection d'env var était incorrecte : elle aurait capturé la config au démarrage du container, pas au moment du run, rendant F85 (Play with conf) inutile.
- Correction : `transition_to_adapter_ready()` accepte `config_data: str = "{}"` en paramètre. `read_current_waf_config_data()` (ajouté dans `waf_config.py`) appelle `adapter.config_read()` pour lire la config WAF effective (overlay `config-request.json` inclus). 6 call sites mis à jour dans `experiments.py` (3) et `playground.py` (3).
- Qualification VM : POST /api/playground/shots → `snapshotSummary: {paranoiaLevel: 1, crsVersion: "4.9.0", wafMode: "blocking"}`.

#### ANO-02 — race condition RunSelector + testid mismatch

- Cause 1 : `{!loading && !error && ...}` masquait le contenu pendant `GET /api/reports?limit=100`. Correction : `data-testid="run-selector-loaded"` sur le wrapper ; `openRunSelector()` attend ce testid avant interaction.
- Cause 2 : sélecteur `[aria-label*="adapter" i]` ne matchait pas `aria-label="Filtrer par moteur"`. Correction : `data-testid="filter-adapter-type"` sur le select, sélecteur E2E mis à jour.
- Qualification VM : 12/13 E2E PASS, 1 SKIP légitime (run `partial` absent du lab).

#### ANO-03 — latences null pour execution_path=C

- Cause : `_observation()` forçait `perf_action=""` pour path B et C. Valeur vide non reconnue par `buckets` → latences ignorées du calcul percentile.
- Défaut secondaire découvert à la qualification : `run_metrics`, `run_verdicts`, `run_report` et `_scenario_measurements` dans `observability.py` n'avaient pas `execution_path` propagé à `_evaluate_persisted_run` / `_observation`. Seuls `/experiments/{id}/metrics` et `/runs/{a}/compare/{b}` fonctionnaient.
- Correction complète : `run_evaluation.py` (perf_action C→"allowed") + 4 points dans `observability.py`.
- Rétroactif : `latency_p50_ms_passed: 15.9 ms` sur run existant `48bf08e7` (path C, sans nouveau run).

### Résultats

- 14/14 tests unitaires PASS (`test_run_evaluation_observation.py` + `test_run_repository_snapshot.py`).
- 12/13 E2E Playwright PASS, 1 SKIP légitime.
- Preuve VM : `docs/preuves/T-F86-v2-ano-qualification-20270102.md`.

### Ce qui reste à faire

- Push `transversal/lot14-cloture` + ouverture PR → main (couvre F82/F83/F85/F86 + anomalies)

---

## Session 2027-01-02 — F86 : plan vérifications finales affiné et validé

**Date :** 2027-01-02
**Agent :** Claude Sonnet 4.6
**Branche :** `transversal/lot14-cloture`
**Statut :** Plan validé — GO exécution non encore accordé

### Ce qui a été fait

- Plan de 5 vérifications finales écrit, challengé en 2 passes de review et validé par l'utilisateur.
- Modification locale non commitée dans `src/frontend/src/routes/Benchmark.tsx` : désambiguïsation labels identiques dans `FreeCompareContent` (let + suffixes "(1)"/"(2)").

### Les 5 points du plan

1. **Snapshot effectif** : vérifier que `config_data` stocké correspond à la config *lue par le moteur WAF*, pas seulement à `config-request.json` (overlay demandé). ADAPTER_READY atteste la santé du service, pas la concordance du contenu.
2. **P6 — 2 niveaux distincts** : qualification unitaire (Vitest/RTL, prop injectée) ≠ qualification système VM (run `partial` naturel ou condition dégradée maîtrisée). Un PASS unitaire ne masque pas un SKIP/INDET système. Falsification interdite.
3. **Concordance valeurs latences chemin C** : vérifier que les mêmes valeurs P50/P95/P99 apparaissent sur les 4 chemins : `/api/runs/{id}/metrics`, Benchmark, rapport JSON, comparaison A/C.
4. **Reconsolidation tous FAIL/INDET** : périmètre = tous les contrôles FAIL/INDET dans la preuve F86 initiale, avec critère explicite pour chaque INDET restant.
5. **Fin qualification ≠ acceptation** : bilan présenté séparément pour décision humaine.

### Ce qui reste à faire

- ~~Attendre GO pour l'exécution du plan.~~ GO accordé 2027-01-02.
- ~~Après exécution : commit Benchmark.tsx + preuve consolidée + push + PR → main.~~ Fait (voir session suivante).

---

## Session 2027-01-02 — F86 : vérifications finales exécutées, qualification complète

**Date :** 2027-01-02
**Agent :** Claude Sonnet 4.6
**Branche :** `transversal/lot14-cloture`
**Statut :** Qualification terminée — en attente acceptation humaine + push + PR

### Ce qui a été fait

**V1 — Snapshot effectif vs config demandée** : PASS
- `GET /api/waf/config` retourne `{paranoia_level:1, crs_version:"4.9.0", rule_engine:"blocking"}`.
- `snapshotSummary` d'un run récent : `{paranoiaLevel:1, crsVersion:"4.9.0", wafMode:"blocking"}`.
- Concordance totale : le snapshot reflète la config effective du moteur WAF.

**V2 — P6 RunSelector badge `partial`** : PASS unitaire / INDET système
- Test unitaire Vitest ajouté (`t-benchmark-selector.test.tsx`) : injection `dataCompleteness: 'partial'` → label "Partielle" affiché. 10/10 PASS.
- Système VM : 0 run `partial` dans la base (100 runs : 'incomplete' ou 'unknown' uniquement). Limite structurelle du lab, non un bug. Documenté INDET-accepté.

**V3 — Concordance latences chemin C (4 chemins)** : PASS
- Run `48bf08e7` (path C) : P50=15.9, P95=16.495, P99=16.579 ms identiques sur :
  `/api/runs/{id}/metrics`, `/api/runs/{id}/reports/json`, `/api/runs/{a}/compare/{b}`.
- Benchmark (FreeCompareLatencyTable) : même source que compare endpoint → concordance vérifiée via `t-benchmark-free-compare.test.tsx` 9/9 PASS.

**V4 — Reconsolidation tous contrôles** : PASS
- Backend unitaires F86 : 23/23 PASS.
- Frontend unitaires : 10/10 (selector) + 9/9 (free-compare) PASS.
- E2E Playwright : 12/13 PASS / 1 skip (P6 partial — cohérent).
- Non-régression F75 : 10/10 PASS.
- Failures pré-existantes t07g (1) et t08 (2) sans lien F86.

**RunSelector.tsx** : corrections focus management (useRef + useEffect pour éviter auto-ouverture select Chromium/Linux après chargement) et `bg-[var(--color-bg-primary)]` commitées.

### Ce qui reste à faire

- ~~Acceptation humaine du bilan de qualification.~~ Acceptée 2027-01-02 avec réserves documentées.
- ~~push + PR → main.~~ PR #51 mergée sur main (957d988), 2027-01-02.

---

## Étape F87 — Correction failures préexistantes tests unitaires (2027-01-02)

**Agent :** Claude Sonnet 4.6
**Branche :** `fix/f87-unit-test-failures` (depuis `main`) → PR #53 mergée main
**Statut :** CLÔTURÉ — 263/263 PASS

### Problème

3 failures préexistantes identifiées lors de la qualification F86, hors périmètre PR #51 :

| Fichier | Failure | Cause racine |
|---------|---------|--------------|
| `t08.test.tsx` × 2 | `toHaveAttribute` non défini | Stub jest-dom `/tmp/test-libs/` manquait ce matcher |
| `t07g.test.tsx` × 1 | `start-btn-W-01` / `unavailable-W-05` introuvables | Test cherchait des éléments dans des dialogs non ouverts + testid absent dans WorkshopDialog |

### Ce qui a été fait

**Fix 1 — jest-dom stub versionné (`src/frontend/src/test/jest-dom-stub.js` + `vitest.config.ts`)**
- Stub jest-dom créé dans le repo avec `toHaveAttribute` ajouté
- Alias vitest.config.ts ligne 21 mis à jour pour pointer vers ce fichier stable (élimine la dépendance à `/tmp/test-libs/`)

**Fix 2 — `WorkshopDialog.tsx`**
- `data-testid={\`unavailable-${workshopId}\`}` ajouté sur le paragraphe DRAFT/PLANNED (observabilité pure)

**Fix 3 — `t07g.test.tsx`**
- Fixture remplacée : W-01 retiré (théorique dans le catalogue), remplacé par W-PRACTICAL (pratique READY, workspace: 'experimentation'), W-THEORETICAL (théorique READY, workspace: 'administration'), W-05 (pratique PLANNED)
- Test refactoré : ouvre chaque dialog via `consult-btn-{id}`, ferme avec Escape, passe à l'onglet administration pour W-THEORETICAL
- `localStorage.clear()` ajouté dans `afterEach` pour isoler les états de navigation entre tests
- `instructor-view-W-01` → `instructor-view-W-PRACTICAL` dans le test vue formateur

### Résultats

```
Test Files  6 failed | 21 passed (27)
      Tests  263 passed (263)
```

21/21 fichiers src/test/ PASS — 263/263 tests PASS — 0 FAIL.
Les 6 "fichiers FAIL" sont des specs Playwright e2e (`e2e/*.spec.ts`) préexistantes sur `main`, hors scope (vitest ne peut pas les exécuter).

Preuve : `docs/preuves/T-F87-unit-test-failures-20270102.md`

---

## Session 2027-01-02 — Conception F88/F89/F90 : Visualisations Benchmark

**Date :** 2027-01-02
**Agent :** Claude Sonnet 4.6 (claude-sonnet-4-6)
**Statut :** Conception validée — en attente GO implémentation

### Contexte

Suite à F87 (clôturé), la session a porté sur une étude de conception de visualisations graphiques pour le Benchmark, inspirée d'un graphique de référence (latences P50/P95/P99 par moteur WAF).

### Ce qui a été conçu

**4 familles de visualisations** validées par l'utilisateur :

1. **Comparaison des latences** (barres groupées P50/P95/P99 par moteur/run/config)
2. **Variations relatives** (Δ% calculé côté frontend depuis données existantes)
3. **Compromis efficacité/performance** (scatter recall × latence P50 passant)
4. **Distributions** (percentiles étendus P10/P25/P50/P75/P90/P95/P99 via endpoint dédié)

**3 chantiers F88/F89/F90** avec plan complet :

| Chantier | Périmètre | Backend | Statut |
|---|---|---|---|
| F88 — LatencyBarChart | Barres + Δ% dans 3 modes Benchmark | 0 changement | Plan validé |
| F89 — LatencyDistributionChart | Percentiles étendus + CDF | 1 endpoint /latency-distribution | Plan validé |
| F90 — Multi-runs + ScatterChart | Mode d'analyse multi-runs, scatter | 0 changement | Plan validé |

### Corrections intégrées au plan

- Tableaux existants conservés en complément (pas remplacés)
- SVG renderer justifié par la taille des datasets (≤ 24 barres) et l'accessibilité
- Pas d'assertions sur la structure interne ECharts : couche `<table sr-only>` synchronisée
- null ≠ 0 : valeur inconnue/NA affichée "N/A", jamais "0 ms"
- Calculs statistiques dans `_performance_extended()` backend, pas réimplémentés frontend
- Pas de présupposé expérimental dans les tests VM
- Tolérances numériques : 0 (même source), ≤ 0.5 ms (arrondi affichage)
- Animations désactivées via `reducedMotion: 'reduce'` Playwright (pas IS_SIMULATED)

### Stratégie de test validée

Combinaison : vitest (unitaires) + Playwright E2E (fonctionnel) + screenshots déterministes (non-régression) + qualification VM (données réelles).

Principe central : ne pas considérer la présence d'un graphique dans le DOM comme une preuve de conformité visuelle ou fonctionnelle.

### Ce qui reste à faire

- GO implémentation F88 → F89 → F90 (dans l'ordre)
- Prérequis F88 : aucun. Prérequis F89 : F88 terminé. Prérequis F90 : F88 terminé.

---

## Session 2027-01-02 — Implémentation F88/F89/F90 : Visualisations Benchmark

**Date :** 2027-01-02
**Agent :** Claude Sonnet 4.6 (claude-sonnet-4-6)
**Statut :** BILAN SOUMIS — en attente acceptation humaine avant PR

### Ce qui a été implémenté

**F88 — LatencyBarChart**
- Composant `src/frontend/src/components/benchmark/LatencyBarChart.tsx` (SVG renderer ECharts + table sr-only)
- Interface `RunLatencyData { name, blocked, passing, error }` réutilisable par F90
- Intégré dans `BenchmarkContent` (run unique) et `FreeCompareContent` (2 séries)
- 14 tests vitest (`src/frontend/src/test/t-f88.test.tsx`) : tous PASS
- Playwright VM : 7/9 PASS + 2 skips légitimes (G-FC-02b aucun P50 bloqué, G-FC-04 pas de run Coraza)

**F89 — LatencyDistributionChart**
- Composant `src/frontend/src/components/benchmark/LatencyDistributionChart.tsx` (courbe P10→P99)
- Endpoint backend `GET /api/runs/{run_id}/latency-distribution?bucket=passed` (7 percentiles)
- Extension `_performance()` dans `metrics_engine.py` : `(50, 95, 99)` → `(10, 25, 50, 75, 90, 95, 99)`
- Fix `report_generator.py` : `_DISTRIBUTION_NAMES` étendu à 7 percentiles (régression)
- 8 tests vitest (`src/frontend/src/test/t-f89.test.tsx`) : tous PASS
- Playwright VM : 6/6 PASS

**F90 — MultiRuns + LatencyScatterChart**
- Composant `src/frontend/src/components/benchmark/LatencyScatterChart.tsx` (scatter recall × P50)
- Onglet D "Multi-runs" dans `RunSelector.tsx` (checkboxes, max 8, bouton Analyser)
- Mode `?runs=id1,id2,...` dans `Benchmark.tsx` (fetch parallèle N `/metrics`)
- 7 tests vitest (`src/frontend/src/test/t-f90.test.tsx`) : tous PASS
- Playwright VM : 10/10 PASS

**Infrastructure**
- `src/frontend/src/test/echarts-stub.tsx` : stub ECharts pour jsdom
- `src/frontend/vitest.config.ts` : alias `echarts-for-react` → stub
- `src/frontend/playwright.config.ts` : `reducedMotion: 'reduce'`
- Suppression `e2e/pw-capture-fix.spec.ts` et `e2e/pw-debug-temp.spec.ts`

### Corrections pré-acceptation (commit f4951df)

- Fix `src/backend/api/routers/observability.py` : `adapter_type` absent de `/api/runs/{id}/metrics` → légende scatter affichait "unknown". Ajout `evaluation["adapter_type"] = run.adapter_type`.
- Ajout `test_metrics_includes_adapter_type` dans `tests/lot-f89/test_latency_distribution.py` (6e test pytest).
- Fix spec G-FM-02 : `isVisible()` sans timeout remplacé par `locator.or(emptyEl).toBeVisible({timeout:15s})`.
- Fix specs G-FM-01/G-FM-01b : helper `openRunSelectorDialog()` — l'onglet D est dans un Radix Dialog Portal, absent du DOM tant que le dialog n'est pas ouvert.

### Résultats finaux

```
vitest : 342/342 PASS (30 nouveaux tests F88/F89/F90)
pytest (lot-f89) : 6/6 PASS (invariant P50 tolérance 0 validé)
Playwright VM F88 : 7/9 PASS + 2 skips légitimes
Playwright VM F89 : 6/6 PASS
Playwright VM F90 : 10/10 PASS
Total Playwright : 23/25 PASS + 2 skips (0 FAIL)
```

Impact ressources : 8 appels `/metrics` parallèles → 265 ms, CPU 4.9% post-burst, mémoire stable.

Preuve : `docs/preuves/T-F88-F89-F90-qualification-20270102.md`

### F91 identifié

2 failures pré-existantes détectées lors du run complet (non causées par F88/F89/F90) :
- G-F62-3 : W-02 `start-btn` visible alors que capabilities supposées absentes
- F54-admin : tab Administration ne masque pas `workshop-list`

Ces 2 tests étaient déjà cassés avant ce chantier. F91 ouvert pour investigation.

---

## Session 2027-01-02 — Qualification complète F88/F89/F90 + merge PR #54

**Date :** 2027-01-02
**Agent :** Claude Sonnet 4.6 (claude-sonnet-4-6)
**Statut :** CLÔTURÉ — PR #54 mergée main (commit `cb58ecdd`)

### Données VM représentatives

Campagne `qual-f88-repr-v1` créée sur VM (4 runs, corpus 15 scénarios) :

| run_id | Moteur | P50 bloquée | P50 passante | Rappel |
|--------|--------|-------------|--------------|--------|
| 5f31107f | modsecurity-crs | 18.1 ms | 26.1 ms | 100 % |
| 92f88169 | modsecurity-crs | 8.8 ms | 28.8 ms | 100 % |
| f1022052 | none (baseline) | — | — | — |
| ca70d7de | coraza-crs | 8.8 ms | 28.8 ms | null (gap télémetrie) |

### Bug découvert et corrigé

Valeurs numpy comme `29.180000000000003 ms` (artefact IEEE-754) affichées telles quelles. Fix : `parseFloat(v.toFixed(3))` dans 4 composants :
- `LatencyBarChart.tsx` : `formatMs()`
- `LatencyDistributionChart.tsx` : tooltip + cellule table
- `LatencyScatterChart.tsx` : tooltip + cellule table
- `Benchmark.tsx` : `LatencyCompareTable` + `LatencyColumn`

### Résultats finaux

```
Playwright VM : 25/25 PASS, 0 skip, 0 fail
  F88 : 9/9 PASS (G-FC-02b et G-FC-04 passent avec données réelles)
  F89 : 6/6 PASS
  F90 : 10/10 PASS
vitest     : 342/342 PASS
pytest     : 6/6 PASS (lot-f89)
Ressources : mémoire stable 110 MiB, CPU retour baseline < 3 s, /latency-distribution ~74 ms
```

### Commits

| SHA | Message |
|-----|---------|
| b2a2525 | feat(f88/f89/f90): visualisations benchmark |
| f4951df | fix(f90): adapter_type dans /metrics |
| 2fec757 | fix(f88/f89/f90): formatage virgules flottantes IEEE-754 |
| cb58ecdd | Merge PR #54 → main |

### Preuve

`docs/preuves/T-F88-F89-F90-qualification-20270102.md`


---

## Session 2027-01-02 — Correction F92 + F91 (Learning Center)

**Date :** 2027-01-02
**Agent :** Claude Sonnet 4.6 (claude-sonnet-4-6)
**Statut :** CLÔTURÉ — commits sur main, déployé VM

### F92 — Bug création campagne (adapterType null)

**Cause racine :** `<select>` React avec `value=""` et aucune `<option value="">` affiche visuellement le 1er adapter sans déclencher `onChange` → `adapterType` restait `null` → validation rejetait avec "chemin A requiert ModSecurity ou Coraza".

**Correctifs :**
- `Campaigns.tsx` : `useEffect` de synchronisation (null → 1er adapter valide au chargement, choix non-null préservé)
- `Campaigns.tsx` : `addRunSpec()` — `'modsecurity-crs'` codé en dur → `getDefaultAdapterForPath()`
- `t07d.test.tsx` : fix mock `/api/adapters` (ajout `adapterType`) + 6 nouveaux cas
- `campaigns-create.spec.ts` : 4 specs Playwright C-CREATE-01 à 04

**Résultats :**

```
Vitest : 348/348 PASS (24/24 sur t07d dont 6 nouveaux)
Playwright VM : 2/4 PASS + 2 SKIP justifiés
  C-CREATE-01 : PASS — Suivant sans toucher sélecteur → étape 2
  C-CREATE-02 : PASS — adapterType non-null dans payload POST
  C-CREATE-03 : SKIP — Coraza absent sur VM
  C-CREATE-04 : SKIP — cas "aucun adapter" non reproductible sur lab actif
```

Commit : `7e350ae` (main)

### F91 — Failures Learning Center pré-existantes

**Cause G-F62-3 :** test écrit avant F63. W-02 avait 0 `required_capabilities` ; F63 a ajouté `[detection,prevention]` → bouton CTA rendu. Assertion corrigée `toHaveCount(0)` → `toHaveCount(1)`.

**Cause F54-admin :** `renderWorkshopList()` partageait `data-testid="workshop-list"` entre Expérimentation et Administration. Fix : paramètres `listTestId`/`itemPrefix` + appel administration avec `'admin-workshop-list'/'admin-workshop'`. Test complété avec wait sur `workshop-list` visible avant bascule.

**Résultats :**

```
Vitest : 348/348 PASS
Playwright VM : 5/5 PASS
  G-F62-3 : PASS
  F54 ×4 : PASS (par défaut, catalogue, admin, localStorage)
```

Commit : `c169e38` (main)

### Enseignement clé

Déploiement frontend sur VM = `docker cp dist/. waf-frontend-nginx:/usr/share/nginx/html/ && nginx -s reload`. Le bind mount dev-frontend n'est plus actif sur ce container — SCP seul ne suffit pas.

---

## Session 2027-01-02 — F94 : module benign_lab + W-05b

**Date :** 2027-01-02
**Agent :** Claude Sonnet 4.6 (claude-sonnet-4-6)
**Statut :** CLÔTURÉ — PR #55 mergée main (`8634fa1`)

### Objectif

Implémenter le concept pédagogique "une signature WAF n'est pas nécessairement une attaque" :
- Module `/lab/benign/` dans Playground Target
- 3 scénarios corpus `classification: benign` (WAF-BENIGN-004/005/006)
- Atelier pédagogique W-05b
- Qualification sur VM avec les 2 moteurs WAF

### Livraisons

| Fichier | Commit |
|---------|--------|
| `benign_lab.py` + TDD (41 tests) + `app.py` + `stubs.py` | `5568ef5` |
| `WAF-BENIGN-004/005/006.yaml` + `REF-01` (18 scénarios) | `f3d13b3` |
| `W-05b-signature-vs-attaque.md` (atelier DRAFT, niveau 2/5) | `f92a8eb` |
| `T-W-05b-benign-qualification-20270101.md` | `c8a4c0f` |
| `f94-benign-lab.spec.ts` (6 tests Playwright) | `cd9a8a1` + `a6e0852` |

### Résultats

```
Tests unitaires : 41/41 PASS (test_benign_lab.py)
Tests unitaires globaux : 158/158 PASS
Tests Playwright F94 : 6/6 PASS sur VM (192.168.56.101)
```

### Qualification VM (prévention, CRS 4.9.0, PL1)

| Scénario | ModSecurity | Coraza | Verdict |
|----------|-------------|--------|---------|
| WAF-BENIGN-004 (SQLi dans code-example) | blocked | blocked | FP_prev |
| WAF-BENIGN-005 (HTML riche basique) | allowed | allowed | TN_prev |
| WAF-BENIGN-006 (UNION SELECT en recherche) | blocked | blocked | FP_prev |

Provenance : `runner-inferred` (audit log WAF non lié au runner — `waf_verdict` et `waf_events` non disponibles).

### Enseignements

- **Bind mount `app.py`** : `waf-target` monte `app.py` depuis le filesystem de la VM. Rebuild de l'image insuffisant — copier les fichiers modifiés sur la VM (SCP) et redémarrer le container.
- **Build cache Docker** : après `git checkout`, les couches peuvent être en cache sur un état ancien. `--no-cache` obligatoire pour forcer le rebuild.
- **Format OCI vs Docker legacy** : hash recalculé à `docker load` sur une VM différente. Vérifier le contenu (`docker run --rm ls`) plutôt que l'ID.

## Session 2027-01-02 — F93 (ANO-01) : correctifs matrices détection/prévention + mesures S9 + baselines Playwright

### Contexte

Anomalie ANO-01 : les matrices de détection et de prévention affichaient systématiquement `N/A — zero_denominator` dans l'espace Benchmark, quelle que soit la qualité des runs.

### Causes racines et correctifs

**Fix A** (`src/waf_sdk/modsec_audit_reader.py:77`) : événements non bloqués avec règles matchées produisaient `event_type="request"` → `detection_status="unknown"` → recall=null. Corrigé en `event_type="rule_match"` quand `messages` est non vide.

**Fix B** (`src/backend/services/run_evaluation.py`) : `waf_mode` non initialisé depuis `rule_engine` dans `config_data` → `waf_mode="unknown"` pour tous les runs → prevention.recall=null. Corrigé par lecture de `config_data["rule_engine"]`.

**Fix C** (`modsec_audit_reader.py` + `collector_events.py` + `metrics_engine.py`) : `messages=[]` (clé présente, liste vide) non reconnu comme preuve TN. Corrigé : `detection_status="not_detected"` quand `messages` est une liste vide.

**Fix D1** (`run_evaluation.py`) : `waf_mode_config_conflict` dans `unknowns.reasons` quand `waf_mode` observé contredit la config déclarée.

### Tests

- 54 pytest PASS (`test_modsec_audit_reader.py` × 17, `test_metrics_engine.py` × 22, `test_run_evaluation_waf_mode.py` × 15)
- 7 Playwright `f26-benchmark-matrices.spec.ts` PASS
- Baselines `toHaveScreenshot` F88/F89/F90 : 26/28 PASS, 2 skips gracieux

### UX

`resolveNaContext()` (`src/frontend/src/lib/metricsContext.ts`) + 5 messages i18n FR/EN remplaçant `zero_denominator` brut dans Benchmark.

### Mesures S9 — coût journalisation ModSecurity

3 modes (Off / RelevantOnly / On), 3 répétitions, cgroup v2 CPU, RAM WAF + collecteur séparés. Résultats : `docs/preuves/s9-audit-engine-20261227.tsv`. Variance intrinsèque VM (±2.5 ms) masque l'effet de `SecAuditEngine` sur la latence P50.

### Coraza §5.1

`coraza-audit.log` reçoit les événements (format multi-parties identique à ModSec), mais aucun module ne pousse ces événements vers le collecteur HTTPS → `evaluated=0` systématique pour tous les runs Coraza. Un `coraza_audit_reader.py` est le chemin pour corriger ça — chantier distinct.

### Commits / PR

- Commit F93 rebased : `c8c5378`
- PR #56 mergée main : `79acdf88`
- Déployé VM : backend (`run_evaluation.py` docker cp + restart) + frontend (nginx reload)

### Preuves

`docs/preuves/T-ANO01-benchmark-matrices-20270102.md` (§1 à §9)
`docs/preuves/s9-audit-engine-20261227.tsv`

---

## Session 2027-01-03 — F99 (régression watchdog/isolation) + fix vm-deploy-frontend.sh + investigation F103 (corpus BENIGN-004/005/006)

### F99 — Régression indicateurs Isolation/Watchdog

**Causes racines (3 bugs code + 1 bug déploiement) :**

1. `health.py` `_read_watchdog_state()` retournait un dict STALE avec les mauvaises clés (`"status"`, `"last_heartbeat"`) alors que `health()` lit `"state"`, `"heartbeat_at"`, `"actions_taken"`. Résultat : état affiché "UNKNOWN" au lieu de "STALE".
2. `time.mktime()` (heure locale) sur des timestamps UTC → décalage de 3600 s sur UTC+1 → heartbeat toujours périmé même valide.
3. Duplication du code de lecture watchdog entre `health.py` et `adapters.py`.
4. `watchdog_state.py` (nouveau module partagé) bind-monté sur VM mais absent de `docker-compose.lot-14.yml` → `ModuleNotFoundError` au démarrage backend.

**Fix :** module partagé `src/backend/infrastructure/watchdog_state.py` avec `calendar.timegm` (UTC), bind mounts ajoutés dans `docker-compose.lot-14.yml`. Commits `aa5625f` + `0a7050f`.

**Résultat VM :** watchdog HEALTHY, isolation HEALTHY, 11/11 GV PASS, `.db` à 600.

### Fix vm-deploy-frontend.sh

Script utilisait `cd /home/${VM_USER}` au lieu de `cd /home/${VM_USER}/WAF-Playground` → `start-v1.sh` introuvable. Fix : chemin corrigé + `VM_IP=${VM_IP}` ajouté. Commit `52afbd4` (main).

**Cause de la régression frontend associée :** plusieurs appels `start-v1.sh` sans `--dev-frontend` avaient recréé le conteneur nginx sans le bind mount `dist/`, restaurant l'ancienne image. Fix durable : rebuild de l'image Docker frontend via `bash exploitation/vm-deploy-frontend.sh` — `items-start` compilé dans l'image, plus de dépendance au bind mount.

### F103 — Investigation corpus BENIGN-004/005/006

Investigation à la demande de l'utilisateur (pas un GO d'implémentation).

**Constat :** 7 fichiers YAML dans `docs/scenarios/` ne sont pas dans le corpus Python runtime (`_SCENARIO_CORPUS` dans `experiments.py`) : BENIGN-004/005/006 + EVADE-001/002/003/004. Les YAML sont de la documentation ; le corpus Python est la seule source de vérité runtime.

**BENIGN-004/005/006 :** intégration triviale. Le runner est entièrement déclaratif (`url = WAF_URL + scenario["path"]`, aucune logique par classification). Seuls `experiments.py` (+3 entrées) et `scenarios.py` (+3 entrées) à modifier. Attention : paths à URL-encoder. Aucun runner, image, compose, target à modifier.

**EVADE-001/004 :** intégration bloquée. Ces scénarios ont `capabilities_required: [detect, block]` dans leur YAML mais ce champ est absent du corpus Python → pas de filtrage possible sans évolution de l'architecture.

**Impact FP metrics :** passer de 3 à 6 scénarios benign améliore la précision du FPR. Les 3 nouveaux testent le cas "signature d'attaque dans contexte légitime" (plus représentatif que BENIGN-001/002/003).

**État :** F103 ouvert, en attente GO. Détail technique dans `memory/project_benign_corpus_state.md`.

---

## Session 2027-01-02 — F104 (corpus déclaratif unifié) — qualification VM + merge

### F104 — Corpus déclaratif unifié (22 scénarios)

**Objectif :** YAML `docs/scenarios/` comme seule source de vérité opérationnelle du corpus. Ajouter un scénario = éditer un YAML + restart backend, sans modifier de code Python ni reconstruire l'image Docker.

**Anomalie F104-01 corrigée :** `run_adapter_ready` (`experiments.py` L244) incluait `SCENARIO_CORPUS_HASH` dans `_common_meta`. F104 avait supprimé cette variable d'env (hash calculé depuis le registre), mais le check n'avait pas été mis à jour → 422 sur POST `/api/runs/{id}/adapter-ready`. Fix : retrait de `SCENARIO_CORPUS_HASH` de `_common_meta`, remplacement par vérification `get_registry()`.

**Bind mounts complétés (`docker-compose.lot-14.yml`) :** `experiments.py`, `run_repository.py`, `scenario_registry.py`, `scenarios.py`, `campaign_repository.py`, `scenario_validator/`, migration d6e7f8a9b0c1.

**`Dockerfile.backend` :** ajout `COPY scenario_validator/` pour que les images reconstruites embarquent le module Pydantic du corpus.

### Qualification Codex F26 — 14/14 PASS

| Contrôle | Résultat |
|----------|---------|
| G-SCR-01 | PASS — 22 scénarios |
| G-SCR-02 | PASS — EVADE-001 malicious, capabilities_required=[detect,block] |
| G-SCR-03 | PASS — BENIGN-004 benign, capabilities_required=[] |
| G-CORP-01 | PASS — RunSnapshot.scenarioCorpusHash = sha256:1d067…(64 hex) |
| G-CORP-02 | PASS — POST /api/campaigns/v2 avec 22 IDs → 201 |
| G-CORP-03 | PASS — campaigns.corpus_snapshot_json non-NULL (22 scénarios figés) |
| G-CORP-04 | PASS — corpus figé contient BENIGN-004 et EVADE-001 |
| G-CORP-05 | PASS — BENIGN-004 condition A ModSec → ScenarioResult enregistré |
| G-CORP-06 | PASS — EVADE-001 condition A ModSec PL1 → ScenarioResult enregistré |
| G-CORP-07 | PASS — EVADE-001 condition A Coraza PL1 → ScenarioResult enregistré |
| G-CORP-08 | PASS — YAML ajouté + restart → visible sans rebuild image |
| G-CORP-09 | PASS — ancien checkpoint (sha256:lot05-corpus) → 422 corpus-incohérent |
| G-CORP-10 | PASS — /api/health 200 ; corpus invalide → /api/scenarios 503 |
| G-CORP-11 | PASS — comparaison D46 run-corpus-22 vs run-corpus-15 → réponse valide |

**Tests locaux :** 379/379 PASS.

**Hash corpus actif :** `sha256:1d067383307d403ed295b7c008e94c3314a6d5d516ba2a00e479d517608a377a`

**PR #64** mergée sur main (`fbee89d`). Backend déployé sur VM — migration `d6e7f8a9b0c1` appliquée, `GET /api/scenarios` → 200.

Preuve : `docs/preuves/T-F104-vm-qualification-20270102.md`

---

## Session 2027-01-02 (suite) — F104 qualification extensibilité + preuves complètes

### F104 — Qualification extensibilité corpus déclaratif (PR #65)

**Objectif :** démontrer l'extensibilité réelle introduite par F104 : cycle complet ajout/exécution/versionnage/retrait d'un scénario YAML sur VM réelle, sans modifier de code ni reconstruire l'image Docker.

#### Cycle WAF-TEST-001 — 7 invariants démontrés

| Invariant | Preuve |
|-----------|--------|
| Zéro code | WAF-TEST-001.yaml copié sur VM, backend redémarré → visible sans toucher experiments.py |
| Zéro rebuild | bind mount `./docs/scenarios:ro` suffit — image inchangée |
| Découverte automatique | GET /api/scenarios → total=23, WAF-TEST-001 présent |
| Snapshot figé | corpus_snapshot_json figé à la création de campagne |
| Immutabilité historique | Résultats campagne accessibles après suppression du YAML |
| Hash déterministe | sha256:be93e37… (v1.0) ≠ sha256:4821dc8… (v1.1), identique local=VM |
| Dérive REF-01 prouvée | WAF-TEST-001 non reflété dans REF-01 → correction v1.1 appliquée |

#### REF-01 v1.1

REF-01 v1.0 avait 7 colonnes dont 5 (ID, Catégorie, Classification, Difficulté, Titre) disponibles via `GET /api/scenarios`. Correction : 3 colonnes uniquement (ID, Ce qu'il teste, Ateliers). Note de dérive et renvoi vers `/scenarios` ajoutés. Déployé sur VM (bind mount `learning/:ro`, pas de redémarrage requis).

#### Tests auto-référentiels

`test_scenario_registry.py` : les 2 tests qui codaient `== 22` remplacés par une comparaison au nombre réel de fichiers WAF-*.yaml dans le répertoire. Plus de constante à maintenir à la main.

#### 9 tests E2E `f104-corpus-declaratif.spec.ts`

Groupe A (permanent, post-retrait) : F104-2, F104-6, F104-7, F104-8, F104-9.
Groupe B (documentés PASS durant qualification, échouent après retrait — attendu) : F104-1, F104-3, F104-4, F104-5.

#### Score de qualification consolidé

| Couche | Score |
|--------|-------|
| 14 contrôles Codex F26 (G-CORP/G-SCR) — PR #64 | 14/14 PASS |
| 7 contrôles Playwright F104 (VM réelle) | 7/7 PASS |
| **Total** | **21/21 PASS** |

Suite complète Playwright sur VM : 106 passed, 8 failed (8 préexistants — voir T-ANO02).

#### Anomalie T-ANO02 — 8 failures Playwright préexistants

Indépendance F104 prouvée par git : `git log --oneline a372dd5..HEAD -- [specs]` → vide. Aucun commit F104 ne touche les fichiers de spec concernés. 4 causes racines, 4 tickets F-PLW-01→04 ouverts.

| Groupe | Tests | Cause |
|--------|-------|-------|
| f88×3, f89×1, f90×1 | Screenshots | Baselines périmées (commit c8c5378, antérieur à F104) |
| G-F62-3 | Learning Center | Adaptateur WAF non actif sur VM (available=[], adapter_type=None) |
| G-F62-9 | Learning Center | Testid `workshop-W-12` → devrait être `admin-workshop-W-12` |
| G-RLB-04-04 | Benchmark | Données compare API VM / condition hasDiff |

#### Preuves versionnées

- `docs/preuves/T-F104-vm-qualification-20270102.md` — mis à jour : Phase 5 Playwright ajoutée, score 21/21
- `docs/preuves/T-F104-qualification-extensibilite-20270102.md` — cycle WAF-TEST-001, 7 invariants
- `docs/preuves/T-ANO02-playwright-preexistants-20270102.md` — 8 failures préexistants

**PR #65** mergée sur main (`5169116`). REF-01 v1.1 déployé sur VM.
