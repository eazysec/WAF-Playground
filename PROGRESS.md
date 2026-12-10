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
