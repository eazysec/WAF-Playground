# UC-WAF — Adaptateur WAF

**Domaine :** Adaptateur WAF (SDK et instances)
**Lots de référence :** LOT-04
**Acteurs :** Admin, Chercheur, Développeur
**Version du document :** 1.0

---

## UC-WAF-001 — Déclarer les capacités d'un adaptateur

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Développeur |
| Objectif | Exposer les capacités d'un adaptateur aux 3 niveaux : déclarées, constatées, qualifiées |
| Exigences | FUN-001, D-02, ARC-01, UX-006 |
| Lots | LOT-04 |
| Interfaces | API |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | PRÉVU |
| Testable dès | LOT-04 |
| Bloquant pour | UC-WAF-007, UC-CAMP-002 |

**Critères d'acceptation :**
1. L'adaptateur expose un endpoint `capabilities` retournant les capacités constatées à l'exécution (pas seulement par produit).
2. Le manifeste de l'adaptateur déclare les capacités annoncées (niveau déclaré).
3. Les tests de conformité SDK documentent les capacités qualifiées (niveau qualifié).
4. La distinction entre `unsupported` (opération non implémentée), `unknown` (résultat non déterministe) et `not_applicable` est respectée.
5. Les capacités constatées sont vérifiables par instance, pas uniquement par type de produit.
6. Les extensions CRS namespacées (`crs.paranoia_level` 1-4, anomaly threshold, identifiants de règles) sont déclarées si présentes.

**Tests associés :** T-04-C, T-04-G
**Qualification :** NON_EXÉCUTÉ

---

## UC-WAF-002 — Vérifier la santé d'un adaptateur

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Contrôler que l'adaptateur actif répond sur son endpoint `/health` SDK |
| Exigences | FUN-001, D-02, ARC-01 |
| Lots | LOT-04 |
| Interfaces | API, Bash |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | PRÉVU |
| Testable dès | LOT-04 |
| Bloquant pour | UC-WAF-007, UC-CAMP-002 |

**Critères d'acceptation :**
1. L'endpoint `/health` du SDK retourne un résultat indiquant l'état de l'adaptateur (`healthy`, `degraded` ou `failed`).
2. Le healthcheck Docker configuré dans le profil Compose `lot-04` utilise cet endpoint.
3. Un adaptateur non joignable ou en état `failed` bloque le lancement d'un run (vérification préalable obligatoire).
4. Le test négatif est couvert : un adaptateur arrêté ou corrompu retourne un état d'erreur explicite, pas un timeout silencieux.

**Tests associés :** T-04-G
**Qualification :** NON_EXÉCUTÉ

---

## UC-WAF-003 — Lire la configuration active d'un adaptateur

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin, Chercheur |
| Objectif | Consulter la configuration effective de l'adaptateur actif (paranoia level, règles actives, exclusions) |
| Exigences | FUN-001, D-02, ARC-01, ARC-02 |
| Lots | LOT-04 |
| Interfaces | API, CLI |
| Version cible | V1 |
| Criticité | Normale |
| Maturité | PRÉVU |
| Testable dès | LOT-04 |
| Bloquant pour | — |

**Critères d'acceptation :**
1. L'opération `config read` du SDK (optionnelle selon l'adaptateur) retourne la configuration active.
2. Si l'opération est absente de l'adaptateur, la réponse est `unsupported` (pas d'erreur générique).
3. La configuration retournée est cohérente avec le `ConfigurationSnapshot` associé au run en cours ou au dernier checkpoint.
4. Aucune valeur secrète (token, clé privée) n'est incluse dans la configuration retournée.

**Tests associés :** T-04-C, T-04-G
**Qualification :** NON_EXÉCUTÉ

---

## UC-WAF-004 — Appliquer une modification de configuration

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin, Chercheur |
| Objectif | Valider puis appliquer une modification de configuration sur l'adaptateur actif |
| Exigences | FUN-001, D-02, ARC-01, ARC-02 |
| Lots | LOT-04 |
| Interfaces | API, CLI |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | PRÉVU |
| Testable dès | LOT-04 |
| Bloquant pour | UC-WAF-006 |

**Critères d'acceptation :**
1. L'opération passe par 2 étapes : `validate` (vérification sans application) puis `apply` (application effective).
2. Une configuration invalide est rejetée à l'étape `validate` avec un message d'erreur précisant la cause.
3. L'application d'une configuration valide déclenche un rechargement natif de l'adaptateur via `reload_config()` du SDK, sans couplage à Nginx ou à une technologie particulière.
4. Aucune modification de configuration n'est possible pendant un run `RUNNING`.
5. Un `ConfigurationSnapshot` est créé après chaque application réussie.

**Tests associés :** T-04-C, T-04-G
**Qualification :** NON_EXÉCUTÉ

---

## UC-WAF-005 — Exporter la configuration courante

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin, Chercheur |
| Objectif | Exporter la configuration active de l'adaptateur dans un format réutilisable |
| Exigences | FUN-001, D-02, ARC-01 |
| Lots | LOT-04 |
| Interfaces | API, CLI |
| Version cible | V1 |
| Criticité | Faible |
| Maturité | PRÉVU |
| Testable dès | LOT-04 |
| Bloquant pour | — |

**Critères d'acceptation :**
1. L'opération `config export` du SDK retourne la configuration au format JSON ou YAML.
2. L'export est cohérent avec la configuration active lue via UC-WAF-003.
3. L'export ne contient aucune valeur secrète.
4. Si l'opération est absente de l'adaptateur, la réponse est `unsupported`.

**Tests associés :** T-04-C
**Qualification :** NON_EXÉCUTÉ

---

## UC-WAF-006 — Réinitialiser la configuration WAF

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin, Formateur |
| Objectif | Remettre la configuration WAF à l'état d'un checkpoint via le SDK, sans couplage Nginx |
| Exigences | FUN-001, D-02, D-38, ARC-01 |
| Lots | LOT-04, LOT-05 |
| Interfaces | CLI, API |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | PRÉVU |
| Testable dès | LOT-05 |
| Bloquant pour | UC-CKPT-002 |

**Critères d'acceptation :**
1. Si la configuration cible est identique à l'adaptateur actif (même adaptateur, même image), le reset utilise `reload_config()` du SDK sans recréation Docker.
2. Si l'adaptateur ou le fichier `.waf-adapter.env` a changé, le reset utilise `docker compose up -d --pull never --no-build waf` (recréation, pas `restart`).
3. Si l'image Docker a changé, la restauration est bloquée avec un message explicatif : c'est une opération de BUILD + HARDEN, pas un reset runtime.
4. `docker compose restart waf` n'est jamais utilisé pour les changements d'adaptateur.
5. `--pull never` et `--no-build` sont obligatoires lors de la recréation en VM offline.

**Tests associés :** T-05-I
**Qualification :** NON_EXÉCUTÉ

---

## UC-WAF-007 — Basculer vers un autre adaptateur entre 2 runs

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Changer l'adaptateur WAF actif entre 2 runs d'une expérience via la CLI Typer et `.waf-adapter.env` |
| Exigences | FUN-001, D-02, D-36, ARC-01, ARC-02 |
| Lots | LOT-05 |
| Interfaces | CLI |
| Version cible | V1 |
| Criticité | Critique |
| Maturité | PRÉVU |
| Testable dès | LOT-05 |
| Bloquant pour | UC-CAMP-003 |

**Préconditions :**
- Aucun run en état `RUNNING` sur le service WAF.
- La CLI Typer est exécutée sur la VM (hors conteneur, avec accès Docker natif).
- L'adaptateur cible est disponible dans les images pré-chargées offline.

**Parcours nominal :**
1. La CLI lit l'état de l'expérience via `GET /api/experiments/{id}` pour identifier le prochain run en PENDING.
2. La CLI écrit `.waf-adapter.env` avec le nom et la version de l'adaptateur requis par ce run.
3. La CLI exécute `docker compose up -d --pull never --no-build waf` (recréation du conteneur si l'env_file a changé).
4. La CLI attend le healthcheck WAF (timeout configurable).
5. La CLI vérifie les capacités de l'adaptateur via le SDK `waf_sdk` : si les capacités sont incompatibles avec les scénarios du run, la CLI lève une erreur bloquante et n'appelle pas `adapter-ready`.
6. Si les capacités sont compatibles, la CLI appelle `POST /api/runs/{id}/adapter-ready`.
7. Le backend passe le run en `ADAPTER_READY`.
8. La CLI journalise chaque étape avec horodatage (nom de l'action, état avant/après, verdict).

**Cas d'erreur :**
- Healthcheck WAF KO après timeout : la CLI lève une erreur bloquante, attend une intervention manuelle. Aucun fallback automatique vers un adaptateur no-WAF.
- Capacités incompatibles avec les scénarios : la CLI ne signale pas `adapter-ready`, loggue l'incompatibilité, attend une intervention manuelle.
- Adaptateur non trouvé dans les images locales : erreur immédiate, pas de pull réseau (`--pull never` obligatoire).
- Bascule demandée pendant un run `RUNNING` : la CLI refuse et logue le refus.
- Interruption de la CLI en cours d'orchestration : l'état de l'expérience et des runs reste cohérent ; l'utilisateur relance `waf experiment start` pour reprendre à partir du premier run non `COMPLETED`.

**Contraintes de sécurité :**
- Aucun accès au socket Docker pour le runner ni le backend : seule la CLI a cet accès.
- Aucun fallback automatique vers no-WAF : toute erreur de bascule requiert une intervention manuelle.
- `--pull never` et `--no-build` sont obligatoires pour interdire tout téléchargement ou build réseau en VM offline.
- `docker compose restart waf` est interdit pour les changements d'adaptateur (ne prend pas en compte les changements d'env_file).

**Postconditions :**
- L'adaptateur requis est actif, qualifié par le healthcheck et les capacités vérifiées.
- Le run est en état `ADAPTER_READY`.
- L'AuditLog trace la bascule et son résultat.

**Tests associés :** T-05-D, T-05-G, T-05-H (G17)
**Qualification :** NON_EXÉCUTÉ

---

## UC-WAF-008 — Comparer les comportements de ModSecurity et Coraza sur un même scénario

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Chercheur, Analyste |
| Objectif | Exécuter le même scénario avec ModSecurity puis avec Coraza et observer les différences de comportement |
| Exigences | FUN-001, D-02, D-14, ARC-01, ARC-02 |
| Lots | LOT-04, LOT-05 |
| Interfaces | UI, API, CLI |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | PRÉVU |
| Testable dès | LOT-05 |
| Bloquant pour | — |

**Critères d'acceptation :**
1. ModSecurity et Coraza partagent le même contrat d'interface SDK, avec les mêmes méthodes obligatoires (metadata, capabilities, health, endpoint).
2. Les différences de comportement entre les 2 moteurs (règles CRS communes avec écart documenté, règles présentes dans l'un et absentes dans l'autre) sont documentées explicitement, pas masquées.
3. Les scores propriétaires de chaque moteur ne sont pas transposés entre eux.
4. ModSecurity et Coraza ne tournent jamais simultanément : la comparaison est toujours séquentielle (inter-runs ou inter-campagnes).
5. Les résultats comparatifs des 2 moteurs sur le même corpus sont accessibles via `GET /api/experiments/{id}/results`.

**Tests associés :** T-04-D, T-04-E, T-04-G
**Qualification :** NON_EXÉCUTÉ
