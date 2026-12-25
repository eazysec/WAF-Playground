# UC-SCN — Scénarios

**Domaine :** Catalogue de scénarios
**Lots de référence :** LOT-05
**Acteurs :** Chercheur, Formateur, Développeur
**Version du document :** 1.0

---

## UC-SCN-001 — Valider un scénario YAML contre le schéma JSON

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Développeur, Chercheur |
| Objectif | Vérifier qu'un fichier YAML de scénario est conforme au schéma JSON versionné du module `scenario_validator` |
| Exigences | FUN-003, SEC-003, D-32 |
| Lots | LOT-05 |
| Interfaces | CLI, API |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | PRÉVU |
| Testable dès | LOT-05 |
| Bloquant pour | UC-SCN-002, UC-SCN-004 |

**Critères d'acceptation :**
1. Le chargement utilise `yaml.safe_load` : aucune exécution de code arbitraire, aucun constructeur YAML non standard accepté.
2. Les champs obligatoires sont vérifiés : `id` (format `WAF-CAT-NNN`), `version` (sémantique), `category`, `classification` (`malicious` / `benign` / `ambiguous`), `request` (method + path), `expected_waf_behavior`, `capabilities_required`.
3. Tout champ inconnu est rejeté : aucun passthrough silencieux.
4. `request.path` est un chemin relatif uniquement : aucune URL absolue, aucun schéma réseau.
5. `fixture` contient uniquement des données statiques : aucun code exécutable, aucun chemin absolu local.
6. La distinction `unsupported` / `unknown` / `not_applicable` est vérifiée par type, pas par valeur de chaîne seule.
7. Un scénario valide retourne un résultat PASS. Un scénario invalide retourne le motif de rejet précis.

**Tests associés :** T-05-A, T-05-G
**Qualification :** NON_EXÉCUTÉ

---

## UC-SCN-002 — Enregistrer un scénario dans le catalogue

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Chercheur, Formateur |
| Objectif | Ajouter un scénario validé au catalogue (`docs/scenarios/`) en garantissant l'unicité de son `id` |
| Exigences | FUN-003, D-32 |
| Lots | LOT-05 |
| Interfaces | CLI, API |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | PRÉVU |
| Testable dès | LOT-05 |
| Bloquant pour | UC-SCN-003, UC-SCN-005 |

**Critères d'acceptation :**
1. L'enregistrement est refusé si le scénario ne passe pas la validation UC-SCN-001.
2. L'enregistrement est refusé si l'`id` du scénario existe déjà dans le catalogue (doublon).
3. Le fichier YAML est stocké dans `docs/scenarios/` avec le nom correspondant à son `id`.
4. L'`id` reste stable après enregistrement : il ne change pas lors des modifications ultérieures (voir UC-SCN-004).

**Tests associés :** T-05-A, T-05-G
**Qualification :** NON_EXÉCUTÉ

---

## UC-SCN-003 — Consulter le catalogue

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Chercheur, Formateur, Apprenant |
| Objectif | Lister et filtrer les scénarios du catalogue par catégorie, difficulté et classification |
| Exigences | FUN-003, D-32 |
| Lots | LOT-05 |
| Interfaces | API, UI |
| Version cible | V1 |
| Criticité | Normale |
| Maturité | PRÉVU |
| Testable dès | LOT-05 |
| Bloquant pour | UC-CAMP-001 |

**Critères d'acceptation :**
1. L'API expose un endpoint de liste des scénarios avec filtres sur `category`, `classification` et `difficulty` (1-5).
2. Les 15 scénarios du corpus D-32 sont tous consultables une fois le catalogue initialisé.
3. Chaque scénario retourné expose au minimum : `id`, `version`, `category`, `classification`, `difficulty`, `meta.title`, `capabilities_required`.
4. Un scénario non validé humainement (D-32) est lisible mais identifié comme non utilisable dans un atelier qualifié.

**Tests associés :** T-05-B, T-05-G
**Qualification :** NON_EXÉCUTÉ

---

## UC-SCN-004 — Modifier un scénario existant

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Chercheur, Développeur |
| Objectif | Mettre à jour un scénario en conservant son `id` stable et en incrémentant sa version sémantique |
| Exigences | FUN-003, D-32 |
| Lots | LOT-05 |
| Interfaces | CLI, API |
| Version cible | V1 |
| Criticité | Normale |
| Maturité | PRÉVU |
| Testable dès | LOT-05 |
| Bloquant pour | — |

**Critères d'acceptation :**
1. L'`id` du scénario reste inchangé après modification.
2. La version sémantique est incrémentée pour toute modification du contenu.
3. Le scénario modifié passe la validation UC-SCN-001 avant d'être enregistré.
4. Les runs ayant utilisé une version antérieure conservent un snapshot de la version utilisée : la modification d'un scénario ne rétroagit pas sur les résultats existants.

**Tests associés :** T-05-A, T-05-G
**Qualification :** NON_EXÉCUTÉ

---

## UC-SCN-005 — Vérifier qu'aucun scénario ne contient de destination libre non contrôlée

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Développeur |
| Objectif | Contrôler que les scénarios YAML ne définissent aucune destination réseau libre, pour éviter le SSRF depuis le runner |
| Exigences | FUN-003, SEC-003, D-32 |
| Lots | LOT-05 |
| Interfaces | CLI |
| Version cible | V1 |
| Criticité | Critique |
| Maturité | PRÉVU |
| Testable dès | LOT-05 |
| Bloquant pour | UC-CAMP-002 |

**Critères d'acceptation :**
1. Aucun scénario ne contient un champ `request.url`, `destination`, `host` ou équivalent définissant une URL absolue ou une adresse réseau.
2. `request.path` est toujours un chemin relatif : toute URL absolue dans ce champ cause un rejet à la validation.
3. La destination réseau effective est définie exclusivement par la configuration du runner (D-31), jamais par les données YAML du scénario.
4. Un test de non-régression vérifie ce contrôle sur l'ensemble du catalogue à chaque ajout de scénario.

**Tests associés :** T-05-A, T-05-G
**Qualification :** NON_EXÉCUTÉ

---

## UC-SCN-006 — Vérifier la cohérence du corpus initial D-32

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Formateur, Chercheur |
| Objectif | Confirmer que les 15 scénarios D-32 sont présents, valides, répartis selon la classification attendue, et ont reçu une validation humaine |
| Exigences | FUN-003, D-32 |
| Lots | LOT-05 |
| Interfaces | CLI |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | PRÉVU |
| Testable dès | LOT-05 |
| Bloquant pour | UC-CAMP-003 |

**Critères d'acceptation :**
1. Le catalogue contient exactement les 15 scénarios D-32 : `WAF-NORM-001` à `003`, `WAF-SQLI-001` à `003`, `WAF-XSS-001` à `002`, `WAF-PATH-001` à `002`, `WAF-BENIGN-001` à `003`, `WAF-AMBIG-001` à `002`.
2. Les 3 seeds de normalisation (`WAF-NORM-001` à `003`) sont présents et conformes à leur définition dans `docs/scenarios/normalization-bypass.md`.
3. Chaque scénario passe la validation UC-SCN-001.
4. La validation humaine du catalogue (D-32) est tracée et préalable à toute exécution réelle : aucun scénario non validé humainement ne peut être utilisé dans un run réel.
5. La répartition effective par classification est documentée (nombre de `malicious`, `benign`, `ambiguous`).

**Tests associés :** T-05-B, T-05-G
**Qualification :** NON_EXÉCUTÉ
