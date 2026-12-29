# LOT-03 — Cible maison

**Statut :** CLÔTURÉ — C-03 accordé 13/12/2026. (Mise à jour rétroactive 2026-12-29 — README resté au statut "en attente d'accord" par oubli.)
**Fonctionnalités introduites :** Cible applicative maison (application web à sécuriser)
**Dépendances :** LOT-02 CLÔTURÉ (C-02 accordé 12/12/2026). ADR-001 ACCEPTÉ (F8 — 13/12/2026). H-3 PASS (F4). T-02-J PASS (F5).
**Références :** [Cibles](../../../features/TARGETS.md), [Sécurité](../../../security/SECURITY.md), [Développement](../../DEVELOPMENT.md), [ADR-001](../../../architecture/adr/ADR-001-architecture.md), [Topologie](../../../security/NETWORK-TOPOLOGY-V1.md), [PKG](../../../architecture/CONTAINER-PACKAGING.md), [CMP](../../../architecture/COMPOSE-ORCHESTRATION.md), [INT](../../../architecture/COMPONENT-INTEGRATION.md).

---

## Périmètre et objectifs

LOT-03 ajoute à la stack LOT-02 (backend FastAPI + SQLite + CLI) :

- Un conteneur cible `playground-target` avec 5 modules opérationnels et 11 stubs prêts à l'extension.
- Une instrumentation ASGI bornée, avec corrélation et persistance locale.
- Un profil Compose de qualification (`lot-03`), réseau interne Docker (`internal: true`).
- La conception documentaire du Watchdog invité D-30 (implémentation = LOT-04).
- Des mesures de consommation sur profil Minimal (CPU, RAM, disque, I/O).

**Exclusions :** WAF réel (LOT-04), frontend B2 Nginx (LOT-04), agent Watchdog invité fonctionnel (LOT-04), Juice Shop comme chemin critique C-03.

---

## Prérequis vérifiés

| Prérequis | Statut |
|-----------|--------|
| LOT-02 CLÔTURÉ (C-02 accordé) | TERMINÉ 12/12/2026 |
| ADR-001 ACCEPTÉ (F8) | TERMINÉ 13/12/2026 |
| H-3 PASS config kernel + correction (F4) | TERMINÉ 13/12/2026 |
| T-02-J PASS 80/80 VM Ubuntu 24.04 (F5) | TERMINÉ 13/12/2026 |
| Topologie LOT-03 (`internal: true`) | Soumis à validation (ce document — F17) |

---

## Tâches

### T-03-A — Packaging Docker et Compose

**Objectif :** Conteneur `playground-target` et profils Compose opérationnels.

**Dockerfile `playground-target` :**
- Build multi-stage Python, non-root, dépendances épinglées, image de base fixée.
- Conformité PKG-01 à PKG-05 (CONTAINER-PACKAGING.md).
- Mode par défaut : Simulate (`WAF_TARGET_MODE=simulate`).

**Profils Compose :**
- `minimal` : backend seul (LOT-02, inchangé).
- `lot-03` : backend + target-playground. Réseau `waf-lab-internal` **`internal: true`** (RUNTIME). Conformité CMP-01 à CMP-07.

**Réseau `waf-lab-internal` — RUNTIME (`internal: true`) :**
- Backend et target sans accès internet depuis le réseau Docker (défense en profondeur).
- DNS Docker interne préservé (résolution par nom de service).
- Images pré-chargées avant activation du profil RUNTIME (pas de pull à l'exécution).
- Accès backend → target autorisé pour contrôle et qualification LOT-03 uniquement ; à ne pas traiter comme bypass permanent du futur WAF (LOT-04 introduira un réseau dédié entre WAF et target).

**Exception justifiée — profil `dev` (`internal: false`) :**
- Réseau séparé `waf-lab-dev` distinct de `waf-lab-internal`.
- Utilisé uniquement pendant la phase de construction/développement connecté (pull d'images, pip install).
- Non utilisable en RUNTIME (absent du profil `lot-03`).
- Risques de transit analysés : services membres de plusieurs réseaux listés dans T-03-C.

**Volumes et persistance :**
- Volume `waf-target-data` pour SQLite de la cible.
- Permissions 0o600 sur les fichiers SQLite, 0o750 sur le répertoire.
- Healthchecks sur backend (`/health`) et target (`/health`).

**CLI sécurisée :**
- Commande de reset exposée via CLI sans exécution de commandes système arbitraires.
- Conformité INT-01 à INT-06 (COMPONENT-INTEGRATION.md).

**Sorties attendues :**
- `/health` 200 OK depuis backend et target.
- Target non publiée sur l'interface host-only (aucun port publié sur 192.168.56.101).
- Backend publié uniquement sur 192.168.56.101:8000 (D-17, D-29-B transitoire).

---

### T-03-B — Cible maison `playground-target`

**Objectif :** Service FastAPI déterministe, instrumenté, avec 5 modules opérationnels et 11 stubs.

#### Modules

**5 modules opérationnels (simulation complète, sans exécution réelle) :**

| Module | Endpoint | Comportement Simulate (défaut) |
|--------|----------|-------------------------------|
| HTTP | `/lab/http/` | Réponses HTTP variées simulées (codes, en-têtes, corps) |
| SQL | `/lab/sql/` | Injection SQL simulée (parsing entrée, effet fictif déterministe) |
| XSS | `/lab/xss/` | XSS simulée (réflexion encodée, pas d'exécution JS) |
| Fichiers | `/lab/files/` | Accès fichiers simulé (chemins fictifs, réponses déterministes) |
| Commandes | `/lab/commands/` | Exécution commandes simulée (entrée analysée, sortie fictive) |

Aucun de ces modules n'exécute de commandes système (subprocess, eval) ni n'accède au système de fichiers réel hors répertoire contrôlé, dans aucun mode.

**11 stubs prêts à l'extension :**

| Stub | Endpoint | Réponse |
|------|----------|---------|
| Uploads | `/lab/uploads/` | 501 + capacités déclarées |
| JSON | `/lab/json/` | 501 + capacités déclarées |
| XML | `/lab/xml/` | 501 + capacités déclarées |
| GraphQL | `/lab/graphql/` | 501 + capacités déclarées |
| Auth | `/lab/auth/` | 501 + capacités déclarées |
| Session | `/lab/session/` | 501 + capacités déclarées |
| Protocol | `/lab/protocol/` | 501 + capacités déclarées |
| Business | `/lab/business/` | 501 + capacités déclarées |
| Response | `/lab/response/` | 501 + capacités déclarées |
| Benign | `/lab/benign/` | 501 + capacités déclarées |
| Performance | `/lab/performance/` | 501 + capacités déclarées |

Chaque stub retourne un corps JSON `{"status": "not_implemented", "capabilities": [...]}` décrivant les comportements prévus lors de l'extension.

#### Modes

| Mode | Comportement | Activation |
|------|-------------|------------|
| **Observe** | Enregistre chaque requête sans altération. Aucun effet simulé. | `WAF_TARGET_MODE=observe` |
| **Simulate** | Effets fictifs déterministes. **Mode par défaut.** | `WAF_TARGET_MODE=simulate` (ou absent) |
| **Vulnerable** | Comportements vulnérables internes sans accès système ni réseau. **Désactivé par défaut.** Non activable en exploitation avant qualification et autorisation explicite (LOT-05+ minimum). | `WAF_TARGET_MODE=vulnerable` + `WAF_TARGET_VULNERABLE_AUTHORIZED=1` |
| **Secure** | Validation stricte, effets bloqués. Référence. | `WAF_TARGET_MODE=secure` |

**Contraintes mode Vulnerable :**
- Mécanisme de verrouillage : refus de démarrer si `WAF_TARGET_VULNERABLE_AUTHORIZED` absent ou vide.
- Aucune exécution réelle de commandes arbitraires (subprocess, eval) dans aucun mode.
- Aucun accès incontrôlé au système de fichiers dans aucun mode.
- En mode Vulnerable : effets internes uniquement, sans sortie vers le réseau ou le système hôte.

#### Instrumentation ASGI

- **Capture bornée** : contenu reçu (jusqu'à N octets configurables) et contenu interprété par le module. Pas de capture illimitée.
- **CorrelationId** : partagé avec le backend (header `X-Correlation-ID`, généré si absent par la cible).
- **ObservationId** : unique par observation générée par la cible.
- **Champs de données** : distinction explicite entre observé (reçu réellement), simulé (effet fictif), inféré (déduit du comportement) et inconnu.
- **Persistance locale** : observations stockées en SQLite local avant transmission (résilience aux indisponibilités backend).
- **Transmission vers backend** : HTTP vers l'API backend, avec retry borné en cas d'indisponibilité. Délai maximal configuré.
- **Gestion des doublons** : observationId unique, idempotence à la réception backend.
- **Reset déterministe** : remise à zéro des observations locales avec archivage des preuves existantes avant effacement. Aucune suppression involontaire.
- **Compatibilité CIS** : champs et format conçus en cohérence avec les besoins futurs du Cyber Investigation Studio.

---

### T-03-C — Profil Compose `lot-03`

**Objectif :** Orchestration complète backend + target avec isolation réseau RUNTIME.

**Configuration :**
- `docker-compose.lot-03.yml` (ou profil dans `docker-compose.yml`).
- Réseau `waf-lab-internal` : `internal: true`, driver bridge.
- Backend : bind `192.168.56.101:8000:8000` uniquement (pas de wildcard).
- Target : aucun port publié. Accessible depuis backend via `http://target:<port>` (interne Docker).
- Healthcheck backend et target avant déclaration "ready".
- Conformité CMP-01 à CMP-07.

**Analyse transit multi-réseaux :**
- Services membres de plusieurs réseaux : listés et analysés (risque de chemin de transit non autorisé).
- Résultat attendu : aucun chemin de transit entre `waf-lab-internal` et l'extérieur de la VM.

---

### T-03-D — Tests TDD cible

**Objectif :** Suite TDD complète pour T-03-B. Méthode RED → GREEN sur chaque groupe de tests.

**Couverture :**
- 5 modules opérationnels : chaque endpoint, chaque mode, réponse correcte et déterministe.
- 11 stubs : réponse 501 avec corps `capabilities`.
- 4 modes : transitions correctes, comportements attendus, résistance à l'injection.
- Opérations interdites :
  - Refuse de démarrer en mode Vulnerable sans `WAF_TARGET_VULNERABLE_AUTHORIZED=1`.
  - Pas d'exécution subprocess ou eval dans aucun module (vérification statique + test dynamique).
  - Pas d'accès FS hors répertoire autorisé.
- Instrumentation : correlationId propagé, observationId unique par observation, champs distingués (observé/simulé/inféré/inconnu).
- Persistance : observations sauvegardées localement avant transmission.
- Reset : vérification que reset archive les preuves avant effacement (pas de suppression involontaire).
- Non-régression LOT-02 : 80 PASS préservés (commande de vérification en début de session avant toute modification).

Tests négatifs systématiques pour chaque groupe.

---

### T-03-E — Contrôles comportementaux dans la VM

**Objectif :** Qualification réseau et comportementale du profil Compose lot-03 dans la VM Ubuntu.

**Liste indicative des contrôles (à compléter selon couverture nécessaire — pas de limite fixe) :**

| ID | Contrôle | Résultat attendu |
|----|----------|-----------------|
| V-LOT03-1 | Backend accessible depuis hôte sur 192.168.56.101:8000 | PASS |
| V-LOT03-2 | Target non accessible depuis hôte (aucun port publié) | PASS |
| V-LOT03-3 | Backend → target accessible (HTTP interne Docker) | PASS |
| V-LOT03-4 | Target → Internet : non joignable (internal: true) | PASS |
| V-LOT03-5 | Target → hôte (direct) : non joignable | PASS |
| V-LOT03-6 | Corrélation observée : correlationId transmis backend→target et retour | PASS |
| V-LOT03-7 | Reset : observations archivées, puis effacées | PASS |
| V-LOT03-8 | IPv6 : target non joignable via IPv6 depuis hôte | PASS |
| V-LOT03-9 | Target en mode Vulnerable sans flag : refus de démarrage | PASS |
| V-LOT03-10 | Qualification offline : images chargées sans accès internet | PASS |
| + | Contrôles complémentaires selon analyse terrain | — |

**Non-régression LOT-00/01/02 :**
- `check_isolation_host.sh` → exit 0 (PASS).
- `check_isolation_vm.sh` → exit 0, 11/11 PASS.
- 80 PASS pytest backend préservés.

**Mesures :** CPU, RAM, disque, I/O sous charge (voir T-03-G).

---

### T-03-F — Conception Watchdog invité (documentation uniquement)

**Objectif :** Spécification complète de l'agent Watchdog invité pour implémentation en LOT-04. Aucune ligne de code produite dans ce lot.

**Document livrable :** `docs/security/WATCHDOG-GUEST-DESIGN.md`

**Contenu requis :**
- Architecture et interface (D-30 : Option 3, 2 niveaux : hôte + invité).
- **Contrôles** : liste des vérifications effectuées par l'agent invité (V-1 à V-11 adaptés à la VM interne, frontières réseau LOT-03).
- **États** : enum des états possibles (healthy, degraded, failed, unknown) avec transitions et critères de passage.
- **Fréquences configurables** : intervalle de cycle par défaut et plage acceptable. Comportement si l'intervalle est hors plage.
- **Mécanismes de détection des dérives** : dérive progressive (seuils) vs. rupture franche (état binaire).
- **Consommation de ressources** : budget CPU/RAM cible pour l'agent invité sur profil Minimal.
- **Comportement en cas de défaillance** : fail-closed, arrêt conteneurs `waf-vulnerable=true`.
- **PID file** : statuer explicitement. Si systemd supervise le processus (ExecStart dans une unit), systemd gère le PID nativement et le PID file est redondant et source de conflits (race condition au démarrage). Dans ce cas, ne pas utiliser de PID file et en justifier l'exclusion. Si le processus est géré par un init custom ou un script, le PID file peut être légitime.
- Format du fichier d'état.
- Interface avec Watchdog hôte (niveau 1).

---

### T-03-G — Mesures de consommation

**Objectif :** Mesures réelles sur profil Minimal sous charge.

**Métriques :**
- CPU : usage moyen et crête (cgroup ou `top`/`mpstat`).
- RAM : RSS + cache par service (`free`, `docker stats`).
- Disque : espace utilisé par volumes, I/O en lecture et écriture (`iostat` ou cgroup blkio).
- Réseau interne Docker : trafic entre backend et target (informatif).

**Preuves :** `docs/preuves/mesures-lot03-*.txt` horodatées.

---

### T-03-H — Juice Shop (optionnel)

**Statut : OPTIONNEL — hors chemin critique C-03. Aucune activation automatique.**

Différé si l'image n'est pas disponible offline ou si le temps est insuffisant après C-03.

**Condition :** uniquement si image disponible offline et temps disponible après les critères C-03 obligatoires.

**Contenu si activé :** export `.tar` depuis hôte connecté, SHA256, import VM. Statut documenté NON_EXÉCUTÉ si différé.

---

## Critère C-03

| Critère | Obligatoire | Méthode de vérification |
|---------|------------|------------------------|
| 5 modules opérationnels : TDD RED/GREEN PASS | Oui | pytest, preuves RED/GREEN datées |
| 11 stubs : réponse 501 avec `capabilities` | Oui | pytest |
| 4 modes : comportements corrects | Oui | pytest |
| Mode Vulnerable désactivé par défaut confirmé | Oui | pytest + contrôle VM |
| Instrumentation : correlationId + observationId + persistance | Oui | pytest |
| Reset déterministe : preuves archivées avant effacement | Oui | pytest |
| Contrôles comportementaux VM : tous PASS avec preuves datées | Oui | Résultats VM |
| Non-régression : 80 PASS pytest backend | Oui | pytest |
| Mesures consommation Minimal disponibles (CPU/RAM/disque/I/O) | Oui | Preuves datées `mesures-lot03-*.txt` |
| Topologie LOT-03 qualifiée (non-transit, non-exposition, IPv4+IPv6) | Oui | Contrôles VM |
| Conception Watchdog invité documentée et acceptée | Oui | WATCHDOG-GUEST-DESIGN.md + accord humain |
| Accord humain explicite | Oui | — |
| Juice Shop import | Non | T-03-H (différable) |

---

## Topologie LOT-03

Voir [NETWORK-TOPOLOGY-V1.md](../../../security/NETWORK-TOPOLOGY-V1.md) — section LOT-03.

**Points structurants :**
- Réseau `waf-lab-internal` : `internal: true` en RUNTIME (défense en profondeur, docker layer).
- Profil dev (`internal: false`) distinct sur réseau `waf-lab-dev`, non utilisable en exploitation.
- Accès backend → target : autorisé pour tests LOT-03 uniquement. LOT-04 introduira un réseau WAF/target dédié ; la topologie LOT-03 ne doit pas créer de bypass permanent.
- IPv4 et IPv6 vérifiés sur chaque frontière.

---

## Risques résiduels

| Risque | Mitigation |
|--------|-----------|
| Mode Vulnerable activé par accident | Variable `WAF_TARGET_VULNERABLE_AUTHORIZED=1` requise + refus au démarrage |
| Transit via service multi-réseaux | Analyse documentée dans T-03-C |
| Instrumentation bornée insuffisante | Limite N configurable, testée en T-03-D |
| Preuves effacées lors d'un reset | Archive avant reset, testé en T-03-D et T-03-E |
| Images non qualifiées offline | V-LOT03-10 |
| Accès FS incontrôlé via modules | Interdit dans tous modes, testé en T-03-D (statique + dynamique) |

---

## Livrables

- `targets/playground-target/` : code source cible maison.
- `docker-compose.lot-03.yml` (ou profil) + `Dockerfile`.
- `tests/` : suite TDD cible (T-03-D).
- `docs/preuves/T-03-*.txt` : preuves RED/GREEN et contrôles VM horodatés.
- `docs/preuves/mesures-lot03-*.txt` : mesures consommation.
- `docs/security/WATCHDOG-GUEST-DESIGN.md` : conception Watchdog invité.
- Mise à jour `PROGRESS.md`.

---

## Sortie du lot

Tous les critères C-03 obligatoires vérifiés et accord humain explicite avant fusion et démarrage LOT-04.

Aucun test exécuté (plan uniquement — implémentation sur accord utilisateur).
