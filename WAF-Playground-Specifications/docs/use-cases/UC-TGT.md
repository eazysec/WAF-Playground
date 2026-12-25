# UC-TGT — Cible maison

**Domaine :** Cible maison (`playground-target`)
**Lots de référence :** LOT-03
**Acteurs :** Admin, Développeur, Chercheur
**Version du document :** 1.0

---

## UC-TGT-001 — Enregistrer une cible dans le backend

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Déclarer une instance `playground-target` dans le backend via l'API |
| Exigences | FUN-002, D-01, D-39 |
| Lots | LOT-03 |
| Interfaces | API, CLI |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | PRÉVU |
| Testable dès | LOT-03 |
| Bloquant pour | UC-TGT-002, UC-TGT-003, UC-TGT-005 |

**Critères d'acceptation :**
1. L'appel `POST /api/targets` avec les paramètres requis (nom, URL interne Docker) crée une entrée en base.
2. L'entrée créée est consultable via `GET /api/targets/{id}`.
3. Tenter d'enregistrer une cible avec un nom ou une URL déjà existant retourne une erreur explicite (pas de doublon silencieux).
4. L'URL de la cible est restreinte aux noms de service Docker internes : aucune URL publique ni adresse externe acceptée.

**Tests associés :** T-03-D
**Qualification :** NON_EXÉCUTÉ

---

## UC-TGT-002 — Vérifier la disponibilité et la santé d'une cible

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin, Développeur |
| Objectif | Contrôler que la cible répond et que son healthcheck passe |
| Exigences | FUN-002, D-01 |
| Lots | LOT-03 |
| Interfaces | API, Bash |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | PRÉVU |
| Testable dès | LOT-03 |
| Bloquant pour | UC-TGT-003 |

**Critères d'acceptation :**
1. `GET /health` sur la cible retourne HTTP 200 avec un corps JSON indiquant l'état.
2. Le healthcheck Docker configuré dans le profil Compose `lot-03` passe avant que la cible soit déclarée prête.
3. Si la cible est indisponible, le backend et le runner reçoivent une erreur explicite, pas un timeout silencieux.
4. La cible n'est jamais accessible depuis l'interface host-only (aucun port publié sur 192.168.56.101).

**Tests associés :** T-03-D, T-03-E (V-LOT03-1, V-LOT03-2)
**Qualification :** NON_EXÉCUTÉ

---

## UC-TGT-003 — Envoyer une requête vers un module opérationnel

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Chercheur, Développeur |
| Objectif | Envoyer une requête vers l'un des 5 modules opérationnels (HTTP, SQL, XSS, Files, Commands) et recevoir une réponse déterministe |
| Exigences | FUN-002, D-01 |
| Lots | LOT-03 |
| Interfaces | API, CLI |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | PRÉVU |
| Testable dès | LOT-03 |
| Bloquant pour | UC-CAMP-002 |

**Critères d'acceptation :**
1. Chacun des 5 endpoints (`/lab/http/`, `/lab/sql/`, `/lab/xss/`, `/lab/files/`, `/lab/commands/`) répond correctement selon le mode actif.
2. En mode `simulate` (défaut), les réponses sont déterministes : le même payload produit toujours le même résultat.
3. Aucun module n'exécute de commande système réelle (`subprocess`, `eval`) dans aucun mode.
4. Aucun module n'accède au système de fichiers réel hors du répertoire contrôlé, dans aucun mode.
5. L'instrumentation ASGI capture le `X-Correlation-ID` et génère un `ObservationId` unique par observation.

**Tests associés :** T-03-D
**Qualification :** NON_EXÉCUTÉ

---

## UC-TGT-004 — Envoyer une requête vers un stub

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Développeur |
| Objectif | Vérifier qu'un stub retourne HTTP 501 avec le corps `capabilities` JSON attendu |
| Exigences | FUN-002, D-01 |
| Lots | LOT-03 |
| Interfaces | API |
| Version cible | V1 |
| Criticité | Faible |
| Maturité | PRÉVU |
| Testable dès | LOT-03 |
| Bloquant pour | — |

**Critères d'acceptation :**
1. Chacun des 11 stubs (`/lab/uploads/`, `/lab/json/`, `/lab/xml/`, `/lab/graphql/`, `/lab/auth/`, `/lab/session/`, `/lab/protocol/`, `/lab/business/`, `/lab/response/`, `/lab/benign/`, `/lab/performance/`) retourne HTTP 501.
2. Le corps de la réponse est `{"status": "not_implemented", "capabilities": [...]}` avec une liste non vide de comportements prévus.
3. Les stubs ne génèrent aucun effet de bord (pas d'écriture en base, pas d'observation générée).

**Tests associés :** T-03-D
**Qualification :** NON_EXÉCUTÉ

---

## UC-TGT-005 — Changer le mode de la cible

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin, Chercheur |
| Objectif | Basculer la cible entre les modes `observe`, `simulate`, `vulnerable` et `secure` |
| Exigences | FUN-002, SEC-003, D-01 |
| Lots | LOT-03 |
| Interfaces | API, CLI |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | PRÉVU |
| Testable dès | LOT-03 |
| Bloquant pour | UC-TGT-007 |

**Critères d'acceptation :**
1. Les 4 modes (`observe`, `simulate`, `vulnerable`, `secure`) sont accessibles via l'API et/ou la variable d'environnement `WAF_TARGET_MODE`.
2. Le mode actif est retournable via `GET` sur un endpoint d'état de la cible.
3. La transition vers le mode `vulnerable` sans `WAF_TARGET_VULNERABLE_AUTHORIZED=1` est refusée (voir UC-TGT-007).
4. En mode `observe`, aucun effet simulé n'est appliqué : seul l'enregistrement de la requête est effectué.
5. En mode `secure`, les validations strictes bloquent les payloads anormaux.

**Tests associés :** T-03-D
**Qualification :** NON_EXÉCUTÉ

---

## UC-TGT-006 — Réinitialiser les observations d'une cible

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin, Formateur |
| Objectif | Remettre à zéro les observations locales de la cible en archivant les preuves existantes avant effacement |
| Exigences | FUN-002, D-01, D-38 |
| Lots | LOT-03 |
| Interfaces | CLI, API |
| Version cible | V1 |
| Criticité | Normale |
| Maturité | PRÉVU |
| Testable dès | LOT-03 |
| Bloquant pour | — |

**Critères d'acceptation :**
1. L'opération de reset archive les observations existantes dans un fichier horodaté avant tout effacement.
2. Après le reset, la base SQLite locale de la cible ne contient plus d'observations de la session précédente.
3. L'archive des preuves est consultable après le reset.
4. L'opération est idempotente : 2 appels successifs produisent le même état final sans erreur.
5. Aucune suppression involontaire ne se produit si l'archivage échoue : l'opération est fail-closed.

**Tests associés :** T-03-D, T-03-E (V-LOT03-7)
**Qualification :** NON_EXÉCUTÉ

---

## UC-TGT-007 — Autoriser le mode vulnérable

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Activer le mode `vulnerable` de la cible de façon contrôlée, via le flag obligatoire `WAF_TARGET_VULNERABLE_AUTHORIZED=1` |
| Exigences | FUN-002, SEC-003, D-01 |
| Lots | LOT-03 |
| Interfaces | Bash, CLI |
| Version cible | V1 |
| Criticité | Critique |
| Maturité | PRÉVU |
| Testable dès | LOT-03 |
| Bloquant pour | — |

**Préconditions :**
- L'utilisateur a explicitement décidé d'activer le mode vulnérable et en comprend les implications.
- La qualification de sécurité du lab (LOT-05 minimum) a été réalisée.
- La variable `WAF_TARGET_VULNERABLE_AUTHORIZED=1` est positionnée dans l'environnement du conteneur.

**Parcours nominal :**
1. L'admin positionne `WAF_TARGET_VULNERABLE_AUTHORIZED=1` dans le fichier d'environnement du service `target`.
2. L'admin démarre ou redémarre le conteneur `playground-target` avec cette variable.
3. L'admin positionne `WAF_TARGET_MODE=vulnerable`.
4. La cible accepte le mode et retourne un indicateur clair confirmant que le mode vulnérable est actif.
5. L'AuditLog trace l'activation avec horodatage.

**Cas d'erreur :**
- `WAF_TARGET_VULNERABLE_AUTHORIZED` absent ou vide : la cible refuse de démarrer avec un message d'erreur explicite.
- `WAF_TARGET_MODE=vulnerable` positionné sans le flag : refus immédiat, pas de démarrage partiel.
- Tentative d'activation via l'API sans le flag en place : rejetée avec HTTP 403 et message explicatif.

**Contraintes de sécurité :**
- En mode `vulnerable`, les effets sont internes uniquement : aucune exécution de commande système réelle (`subprocess`, `eval`), aucun accès incontrôlé au système de fichiers, aucune sortie réseau vers l'hôte.
- La cible n'est jamais publiée sur l'interface host-only, même en mode vulnérable.
- Le mode vulnérable n'est pas activable en RUNTIME sans qualification préalable (LOT-05 minimum).
- Le Watchdog invité surveille l'état des conteneurs `waf-vulnerable=true` et déclenche un arrêt fail-closed si une protection critique est perdue.

**Postconditions :**
- La cible tourne en mode `vulnerable` avec effets internes uniquement.
- Le mode actif est lisible via l'endpoint d'état.
- Le Watchdog est actif et surveille le conteneur.

**Tests associés :** T-03-D, T-03-E (V-LOT03-9)
**Qualification :** NON_EXÉCUTÉ

---

## UC-TGT-008 — Consulter les observations instrumentées d'une requête

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Chercheur, Analyste |
| Objectif | Lire les données d'instrumentation ASGI d'une requête : corrélation, observation, champs distingués (observé/simulé/inféré/inconnu) |
| Exigences | FUN-002, D-01, D-39 |
| Lots | LOT-03 |
| Interfaces | API |
| Version cible | V1 |
| Criticité | Normale |
| Maturité | PRÉVU |
| Testable dès | LOT-03 |
| Bloquant pour | UC-CAMP-005 |

**Critères d'acceptation :**
1. Chaque observation stockée contient un `CorrelationId` (partagé avec le backend via `X-Correlation-ID`) et un `ObservationId` unique.
2. Les champs de données distinguent explicitement : `observed` (reçu réellement), `simulated` (effet fictif), `inferred` (déduit du comportement), `unknown` (non déterminable).
3. La capture est bornée : le contenu reçu est tronqué à N octets configurables, pas de capture illimitée.
4. Les observations sont persistées localement dans SQLite avant transmission au backend (résilience aux indisponibilités).
5. La transmission vers le backend utilise un retry borné ; le délai maximal est configuré.
6. Les doublons (`ObservationId` déjà présent) sont gérés en idempotence côté backend : rejet sans erreur silencieuse.

**Tests associés :** T-03-D, T-03-E (V-LOT03-6)
**Qualification :** NON_EXÉCUTÉ
