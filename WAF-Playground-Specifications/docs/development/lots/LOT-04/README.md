# LOT-04 — Abstraction WAF et TLS

**Statut :** CLÔTURÉ — C-04 accordé 13/12/2026. Qualification locale : 54P / 4 INDET acceptés. (Mise à jour rétroactive 2026-12-29 — README resté au statut "AUTORISÉ À IMPLÉMENTER" par oubli.)
**Fonctionnalités introduites :** Abstraction WAF (adaptateur ModSecurity), TLS frontend, proxy nginx, certificats
Bloquants levés : C-03 accordé (13/12/2026) + F20 clôturé (13/12/2026) + F14 validé (13/12/2026).

---

## Orientations validées

**D-14 — Coraza second moteur V1 :**
Adaptateur ModSecurity implémenté en premier. Coraza selon le même contrat d'interface (sans imposer de mécanisme RPC).
Compatibilité OWASP CRS vérifiée pour les 2 moteurs. Différences de comportement documentées, non masquées.
Scores propriétaires : aucune équivalence supposée.

**D-15 — TLS et CA locale :**
CA auto-générée à l'installation, hors ligne, unique par installation. Clé privée CA : jamais distribuée aux conteneurs, jamais en git.
Option d'import de certificats personnalisés hors ligne. Renouvellement et détection d'expiration.
Import CA dans le trust store VM et navigateur hôte (Debian + Windows).

**D-30 — Watchdog invité :**
Conception validée en LOT-03 (WATCHDOG-GUEST-DESIGN.md). Implémentation en LOT-04. Qualification globale en LOT-05.

**Option B — Collecteur :**
Volume dédié monté en lecture seule côté backend. Pas de partage SQLite principal.
Validation des données, écritures atomiques, permissions, quotas, rotation, gestion des doublons, reprise après interruption.

---

## Tâches

### T-04-A — Infrastructure Docker + réseau LOT-04

Compose profil `lot-04` : 5 réseaux internes (management, ingress, backend, baseline, observation), tous `internal: true`.

| Réseau | Services membres |
|--------|-----------------|
| waf-lab-management | frontend-nginx, backend, runner |
| waf-lab-ingress | runner, waf |
| waf-lab-backend | waf, target |
| waf-lab-baseline | runner, target-baseline |
| waf-lab-observation | waf, target, collecteur |

7 services : frontend-nginx, backend, runner, waf, target, target-baseline, collecteur.
Port publié : `192.168.56.101:443` (frontend-nginx uniquement). Port 8000 backend : non publié.
Healthchecks, volumes, ordre de démarrage. Conformité ADR-001, B2, PKG-06, D-29-A, D-29-C.
Non-régression profil lot-03.
Analyse transit multi-réseaux documentée en tête de fichier Compose (risques de bypass runner, waf, target, backend).

### T-04-B — TLS et CA locale (D-15)

Script d'initialisation : CA auto-signée hors ligne, certificats par service.
Clés privées : `.gitignore` + hook pre-commit vérifiable. Clé CA : non distribuée aux conteneurs.

2 sessions TLS séparées et distinctes :
- runner → WAF (waf-lab-ingress)
- WAF → target / WAF → target-baseline (waf-lab-backend / waf-lab-baseline)

Vérification SAN, chaînes de confiance, noms de service Docker.
Import CA dans trust store VM et navigateur hôte (Debian + Windows), procédure documentée.
Renouvellement et détection d'expiration (certificats proches ou expirés).

Tests TLS positifs et négatifs :
- Certificat valide → connexion établie
- Certificat expiré → connexion refusée
- CA non approuvée → connexion refusée
- SAN incorrect → connexion refusée
- Aucun contournement silencieux de la validation TLS (pas de `verify=False` ni équivalent)

### T-04-C — SDK contrat d'adaptateur

Module `waf_sdk` (Python) : contrat versionné sans imposer de mécanisme RPC.

Obligatoire : metadata (id, version produit, version SDK), capabilities, health, endpoint (destination autorisée), erreurs typées.
Optionnel : config (read/validate/apply/export), mode, règles, exclusions, reset, events(cursor), normalize.
Opérations absentes → `unsupported` ; `unknown` distinct de `unsupported`.

3 niveaux de capacités distingués :
- **Déclarées** : ce que l'adaptateur annonce (manifeste)
- **Constatées** : ce que l'instance retourne à l'exécution (capabilities endpoint)
- **Qualifiées** : ce qui est couvert par des tests de conformité

Extensions namespacées CRS : `crs.paranoia_level` 1-4, anomaly threshold inbound/outbound, identifiants de règles.
Capacités constatées par instance (pas seulement par produit).
Événements natifs et leur provenance préservés (pas de normalisation avec perte).
Agnosticisme WAF : contrat extensible à des moteurs non-CRS sans modification du Core/UI/scénarios.

### T-04-D — Adaptateur ModSecurity + OWASP CRS (référence)

Conteneur ModSecurity (version épinglée dans le manifeste offline).
CRS (version épinglée). Paranoia levels 1-4 configurables.
Rechiffrement TLS runner → WAF → target (2 sessions TLS séparées, T-04-B).

Cycle de vie et activation sélective documentés (démarrage, arrêt, rechargement de règles).
Logs natifs préservés avec provenance. Capacités déclarées exactes.

### T-04-E — Adaptateur Coraza + OWASP CRS (second moteur)

Conteneur Coraza (version épinglée). Même contrat d'interface que ModSecurity (D-14).
Activation sélective : Coraza et ModSecurity ne tournent pas simultanément par défaut.

Différences de comportement et de capacités documentées explicitement (pas masquées, pas supposées équivalentes) :
- Règles CRS communes : comportement identique ou écart documenté
- Règles ou extensions présentes dans l'un, absentes de l'autre
- Scores propriétaires : aucune transposition entre moteurs

### T-04-F — Collecteur (Option B — volume dédié)

Volume dédié monté en lecture seule côté backend. Pas de partage de la base SQLite principale.
Collecteur écrit dans le volume (Option B) ; backend lit sans rejoindre waf-lab-observation.

**Authentification des producteurs (défense en profondeur) :**
Le réseau interne `waf-lab-observation` limite les membres (WAF et target uniquement) : c'est un premier niveau de filtrage. Il ne suffit pas seul : Docker peut réattribuer les adresses IP au redémarrage des conteneurs. Second niveau : mTLS avec la CA locale créée en T-04-B — chaque producteur autorisé présente un certificat client signé par la CA du labo.
- 1 certificat client par service producteur (WAF, target), jamais versionné, jamais tracé en clair dans les logs
- Refus strict : certificat absent ou invalide → connexion rejetée, pas de fallback silencieux
- Qualification obligatoire : changement d'adresse IP Docker, certificat manquant, certificat invalide, tentative depuis un service non membre de waf-lab-observation, redémarrage du collecteur

Garanties obligatoires :
- Validation des données à l'entrée (schéma, types)
- Écritures atomiques (pas de lecture partielle côté backend)
- Permissions (révision du 17/12/2026, D-45) : répertoire `0750`, enveloppes `0640`, index de dédoublonnage `0600`. Le GID `1003` (`waf-collector-data`) est réservé au collecteur et au backend. Le montage du volume côté backend reste en lecture seule. La règle initiale des enveloppes `0600` est remplacée.
- Quotas : taille maximale du volume ; comportement défini si dépassé (refus ou rotation)
- Rotation : archivage ou suppression des entrées les plus anciennes
- Gestion des doublons (observationId déjà présent → rejeté ou ignoré silencieusement avec log)
- Reprise après interruption : données incomplètes écartées, pas de corruption

Hors périmètre LOT-04 : observabilité complète, dashboards, corrélation graphique (LOT-06).

### T-04-G — Tests TDD

Suite de conformité SDK pour les 4 adaptateurs :
- Manifeste (metadata, version, capabilities) : PASS
- Opérations absentes → `unsupported` : PASS
- `unknown` vs `unsupported` : PASS
- Événements : provenance présente, pas de normalisation avec perte
- Absence de flux réseau externe (test d'isolation)
- no-WAF et Generic HTTP démarrent sans CRS

Tests TLS (T-04-B) :
- Positifs (connexion établie avec certificat valide)
- Négatifs (expiré, CA non approuvée, SAN incorrect)

Tests flux réseau :
- runner → target direct : refusé (target absent de ingress et management)
- runner → WAF → target : autorisé
- runner → target-baseline : autorisé
- target → management : refusé
- waf → management : refusé

Comparabilité des 2 instances target : même image, même version, même fixtures, même mode, même configuration au démarrage.

Non-régression 164 PASS LOT-00/01/02/03.

### T-04-H — Runner minimal

Script Python sans service FastAPI supplémentaire. Aucun port exposé. Structure modulaire et testable, réutilisable en LOT-05.

**Communication backend ↔ runner :**
- runner → backend : runner poll `/api` pour récupérer la configuration et reporter les résultats (HTTP sur waf-lab-management).
- Sens inverse impossible : runner n'expose aucun port, backend ne contacte pas runner.
- Port 8001 supprimé du plan. Le pilotage de campagnes complet (backend déclenche runner) est prévu en LOT-05 avec un mécanisme adapté (file de jobs, endpoint runner, ou autre — à définir).

**Comportements obligatoires :**
- Destinations strictement définies par configuration : waf:443 et target-baseline:8001 (`WAF_TARGET_PORT`, source unique) uniquement. Jamais target en direct.
- Validation TLS : vérification de la chaîne de certification, sans bypass (`verify=True`, jamais de `--insecure`).
- Timeouts configurables (connexion et lecture).
- Corrélation : X-Correlation-ID injecté sur chaque requête.
- Résultats baseline collectés directement par runner (réponses reçues) — pas de canal séparé vers collecteur.

**Hors périmètre LOT-04 :** scénarios d'attaque, orchestration de campagnes, déclenchement par backend (LOT-05).

### T-04-I — Adaptateur no-WAF (baseline) + Generic HTTP

**no-WAF :** pass-through explicite, niveau L1 Black Box, démarrage sans OWASP CRS.
Rôle : instance de référence sans filtrage, baseline pour comparaison.

**Generic HTTP :** proxy HTTP sans logs natifs, niveau L1.
Distinct de no-WAF : un proxy HTTP peut avoir des comportements (re-écriture headers, keepalive) qui n'existent pas en pass-through pur.

Distinction fonctionnelle documentée entre les 2 adaptateurs.

### T-04-J — Watchdog invité (D-30 / F20)

Implémentation systemd conforme à WATCHDOG-GUEST-DESIGN.md (F20 accordé avant démarrage).

**Périmètre :**
- Service systemd unit `waf-watchdog-guest.service` dans la VM
- Contrôles GV-1 à GV-11 (définis dans WATCHDOG-GUEST-DESIGN.md §2)
- Si gVisor retenu (T-04-L) : contrôles GV-12 à GV-15 ajoutés (§12.5 du design)
- Fichier d'état `state.json` avec écriture atomique (rename, format §10 du design)
- États UNKNOWN / HEALTHY / DEGRADED / FAILED et transitions (§3 et §4)
- Profils configurables (économique / équilibré / renforcé / personnalisé, §5)
- Fail-closed : conteneurs `waf-vulnerable=true` arrêtés en FAILED

**Canal hôte/invité — LOT-04 (§11.3 du design) :**
- **Port série VirtualBox (invité→hôte) :** heartbeat compact — trame fixe 26 octets (version, session ID anti-redémarrage, séquence anti-rejeu, timestamp fraîcheur, état, âge-dernier-cycle, bitmask contrôles, CRC-16/CCITT). L'hôte ouvre le pipe en lecture seule, parseur borné (lecture exacte 26 octets, rate-limiting, rejet trame invalide). Limites du CRC documentées : corruption accidentelle couverte, falsification intentionnelle non (HMAC différé V2).
- **Guest Properties (hôte→invité) : différé V2.** Besoin absent en LOT-04 : N1 agit indépendamment via VBoxManage, sans signal vers N2. Guest Additions non requises pour le canal Watchdog en V1.
- Fallback N1 : si le canal est rompu (pipe absent), N1 passe en fail-closed et arrête la VM via VBoxManage.

**Tests de qualification TDD (Q-WD-1 à Q-WD-13 — §13 du design) :**

| Test | Scénario |
|------|----------|
| Q-WD-1 | Protection critique perdue → FAILED en < 1 cycle, arrêt conteneur |
| Q-WD-2 | Watchdog tué (kill -9) → N1 détecte absence heartbeat |
| Q-WD-3 | Watchdog bloqué (sleep infini) → N1 action fail-closed |
| Q-WD-4 | Fichier d'état périmé (3 × intervalle) → N1 traite comme FAILED |
| Q-WD-5 | Fichier d'état falsifié (state=HEALTHY, contrôles=FAIL) → N1 détecte incohérence |
| Q-WD-6 | Fichier d'état corrompu (JSON invalide) → UNKNOWN → fail-closed |
| Q-WD-7 | Canal série rompu (pipe absent) → N1 détecte absence heartbeat |
| Q-WD-8 | Docker daemon arrêté → Watchdog passe en FAILED |
| Q-WD-9 | docker stop retourne erreur → journalisation + escalade N1 |
| Q-WD-10 | Redémarrage inattendu d'un conteneur expérimental → détecté au cycle suivant |
| Q-WD-11 | CPU/RAM/I/O Watchdog + enfants dans les budgets (§7 du design) |
| Q-WD-12 | Reprise automatique après FAILED : interdit (N2 reste FAILED) |
| Q-WD-13 | Configuration invalide → démarrage refusé |

Mesures consommation : CPU < 2 % cycle, idle < 0,1 % ; RAM RSS < 25 Mo ; I/O < 2 Mo/h (budgets §7 du design, profil Minimal 2 vCPU / 3,8 Go).

Qualification globale (Watchdog hôte + invité, coordination, fail-closed end-to-end) : LOT-05.

### T-04-K — Packaging frontend B2 (D-29-A, PKG-06, D-29-C)

Dockerfile multi-stage : frontend (build Vite) + Nginx Gateway dans la même unité de déploiement.
Backend via `/api` (proxy interne Nginx → backend:8000, non publié sur l'hôte).
Mode dev Vite/HMR : préservé hors Compose (séparé du profil lot-04).
Mode démo autonome : données simulées explicitement marquées comme telles ; composants UI identiques entre démo et exploitation.
Ressources entièrement offline : polices system-ui, assets locaux, aucune CDN.
Non-régression D5 : maquette Cyber Investigation Studio rendue correctement.

### T-04-L — Expérimentation gVisor Systrap

L'étude est déjà réalisée (WATCHDOG-GUEST-DESIGN.md §12, accordé via F20).
Conclusions §12.6 : gVisor Systrap pertinent pour les cibles vulnérables, conditionné à des mesures comparatives runc/runsc et à une validation humaine.

**Périmètre LOT-04 :**
- Conteneur `playground-target` uniquement (composant le plus exposé aux payloads d'attaque)
- Profil de test dédié, isolé du profil lot-04 principal
- Mesures comparatives runc vs runsc : latence par requête, débit I/O SQLite, CPU, RAM (Sentry)
- Compatibilité vérifiée : réseau Docker `internal: true`, volumes SQLite, instrumentation ASGI (tous conformes §12.3)

**Contraintes non négociables :**
- Réversibilité garantie : aucune modification du profil lot-04 principal
- Conteneurs WAF : jamais sous gVisor (biaiserait les mesures WAF — §12.4)
- Watchdog invité : hors gVisor (reste sous systemd, en dehors de tout conteneur — §12.2)
- Pas de fallback silencieux vers `runc` : si `runsc` manque, le conteneur ne démarre pas
- Protections existantes (nftables, iptables, `internal: true`) : non affaiblies

Si gVisor est retenu, les contrôles GV-12 à GV-15 sont ajoutés au Watchdog invité (T-04-J).
Binaire `runsc` (~100 Mo) inclus dans le bundle offline si l'expérimentation est validée.

Aucune adoption définitive sans validation humaine sur les mesures produites.

### T-04-M — Contrôles comportementaux VM

Script `check_isolation_lot04.sh` couvrant les groupes G1 à G10 définis dans NETWORK-TOPOLOGY-V1.md (section "Vérifications comportementales LOT-04").
Résultats bloquants pour C-04 (pas différés).

**Périmètre couvert par le script :**
- G1 : point d'entrée frontend-nginx:443 (TLS valide, TLS invalide refusé, proxy /api)
- G2 : isolation backend (port 8000 non publié, aucun wildcard IPv4/IPv6)
- G3 : flux runner autorisés (backend, waf, target-baseline) et interdits (target direct, frontend)
- G4 : isolation target (management, hôte, Internet IPv4/IPv6, waf retour)
- G5 : isolation WAF (management, runner)
- G6 : isolation baseline (target-baseline ↔ target, collecteur)
- G7 : isolation collecteur (sources autorisées, volume RO backend, aucune connexion sortante)
- G8 : TLS (certificat valide, expiré, SAN incorrect — test positif + négatif par frontière)
- G9 : filtrage effectif (iptables/ip6tables actifs, aucun bind wildcard 0.0.0.0 ni ::)
- G10 : cohérence Watchdog (GV-5/GV-8/GV-9/GV-11, contrôle positif de bout en bout)

**Contraintes de qualification :**
- Chaque test négatif a un test positif correspondant (chemin autorisé fonctionne).
- Distinguer : refus réseau / erreur DNS / erreur TLS / service indisponible (causes différentes).
- Tester noms DNS et adresses IP directes.
- IPv4 et IPv6 sur chaque frontière pertinente.
- TLS vérifié sans désactivation de la validation (jamais --insecure).
- Preuve causale iptables (G4-5, G4-6) : 4 étapes — identifier la passerelle Docker (joignable naturellement sans règle), remettre les compteurs à zéro, curl vers cette passerelle, vérifier que le compteur DROP est > 0. RFC 5737 (192.0.2.1) et 2001:db8::1 en complément facultatif.
- Vérifier iptables/ip6tables effectifs, pas uniquement ss ou docker compose ps.

---

## Critère C-04

| Critère | Bloquant |
|---------|---------|
| G1 à G10 PASS sur VM (45+ tests comportementaux, IPv4 + IPv6) | Oui |
| TLS positif PASS (certificat valide, 2 sessions) | Oui |
| TLS négatif PASS (expiré, CA non approuvée, SAN incorrect) | Oui |
| 4 adaptateurs conformes SDK (manifeste, capacités, erreurs, events) | Oui |
| no-WAF + Generic HTTP démarrent sans CRS | Oui |
| Collecteur Option B fonctionnel (validation, permissions, quotas, rotation, doublons, reprise) | Oui |
| Watchdog invité GV-1 à GV-11 PASS | Oui |
| Tests de défaillance Watchdog PASS | Oui |
| Packaging frontend B2 offline + non-régression D5 | Oui |
| Qualification offline 7 services (images, WAF, CRS, certificats, frontend) | Oui |
| Mesures ressources profil Minimal disponibles et datées | Oui |
| Non-régression 164 PASS LOT-00/01/02/03 | Oui |
| Accord humain explicite | Oui |

---

## Prérequis et gouvernance

- C-03 accordé 13/12/2026. ✓
- F20 (WATCHDOG-GUEST-DESIGN.md) clôturé 13/12/2026. ✓
- F14 (NETWORK-TOPOLOGY-V1.md section LOT-04) validé 13/12/2026. ✓
- Contrat d'interface Claude Code / Codex (INTERFACE-CONTRACT.md) : applicable à tous les lots V1.
- DEV-001 : 1 seul agent actif à la fois sur le code.
- Aucune décision structurante sans accord humain (GOV-02).
- Aucun flux réseau externe pendant les tests de conformité.

---

## Impact pédagogique

LOT-04 débloque les ateliers pédagogiques suivants dans `learning/` :

| Atelier | Statut après LOT-04 |
|---------|---------------------|
| W-02 — Comprendre le parcours HTTP | READY (chemins A/B/C disponibles via profil lot-04) |
| W-04 — Fonctionnement et décisions d'un WAF | READY (ModSecurity + Coraza + TLS qualifiés) |

W-02 passe de DRAFT à READY quand LOT-04 est qualifié : le chemin WAF actif (chemin A) est disponible, permettant de montrer l'interception effective d'une requête.
W-04 devient rédigeable et qualifiable : modes blocage/détection/permissif, profils WAF, TLS, différences ModSecurity vs Coraza sur les mêmes requêtes.

Les ateliers consomment les capacités déclarées du contrat SDK (T-04-C) et l'API backend existante. Aucun atelier ne modifie le code métier ni les images Docker.

---

## Références

- Topologie réseau : [NETWORK-TOPOLOGY-V1.md](../../../security/NETWORK-TOPOLOGY-V1.md)
- Contrat d'adaptateur : [WAF-ADAPTERS.md](../../../architecture/WAF-ADAPTERS.md)
- Intégration composants : [COMPONENT-INTEGRATION.md](../../../architecture/COMPONENT-INTEGRATION.md)
- Watchdog invité (conception) : `docs/security/WATCHDOG-GUEST-DESIGN.md` (projet)
- Watchdog étude : [WATCHDOG-STUDY.md](../../../security/WATCHDOG-STUDY.md)
- Contrat d'interface agents : [INTERFACE-CONTRACT.md](../../../architecture/INTERFACE-CONTRACT.md)
- Processus : [DEVELOPMENT.md](../../DEVELOPMENT.md)
- Sécurité : [SECURITY.md](../../../security/SECURITY.md)
