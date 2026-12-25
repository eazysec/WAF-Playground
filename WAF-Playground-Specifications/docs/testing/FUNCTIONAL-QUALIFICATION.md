# Qualification fonctionnelle indépendante — Protocole Codex

**Version :** 1.0
**Date :** 2026-12-14
**Statut :** ADOPTÉ — F26
**Références :** INTERFACE-CONTRACT.md (CI-02, CI-09), TESTING.md, docs/use-cases/INDEX.md

---

## FQ-01 — Objet et portée

Ce document décrit les responsabilités de Codex pour la qualification fonctionnelle indépendante du WAF Playground. Il complète les tests unitaires et d'intégration produits par Claude Code (TDD) par une vérification externe des UC contre les spécifications.

**Principe fondamental :** Codex vérifie les UC contre les *spécifications*, pas contre le comportement de l'implémentation Claude. Les specs `docs/use-cases/` et `docs/features/` sont la source de vérité commune.

**Périmètre :**
- Challenge de la couverture UC (exhaustivité, critères, testabilité).
- Conception, implémentation et exécution des tests fonctionnels indépendants.
- Qualification des interfaces CLI, API, UI selon leur disponibilité par lot.
- Vérification des parcours nominaux, alternatifs et négatifs.
- Non-régression fonctionnelle entre lots.
- Gestion des anomalies et boucle de correction avec Claude.

**Hors périmètre :** tests unitaires liés à l'implémentation Claude (Claude les produit dans le cadre du TDD), décisions architecturales, modifications du contrat d'interface sans arbitrage.

---

## FQ-02 — Responsabilités de Codex

### Qualification UC

Pour chaque UC du catalogue `docs/use-cases/INDEX.md`, Codex :
1. Vérifie que les critères d'acceptation sont complets, indépendants de l'implémentation et testables.
2. Conçoit au moins 1 test nominal, 1 test alternatif et 1 test négatif pour les UC Criticité Haute ou Critique.
3. Définit les données de test, préconditions et postconditions à partir des specs.
4. Implémente les tests automatisables (pytest, scripts bash, CLI calls).
5. Exécute les tests et consigne les résultats avec preuves datées.

### Challenge de couverture

À chaque gate C-XX, Codex signale :
- Les exigences (FUN/SEC/UX/DEV) sans UC associé.
- Les UC sans tests fonctionnels identifiables.
- Les UCs qualifiés sur une seule dimension alors que d'autres sont obligatoires.
- Les régressions par rapport au lot précédent.

### Réutilisation des tests existants

Codex peut réutiliser les tests existants (pytest, preuves T-XX-Y) si :
1. Le test a été exécuté sur un SHA compatible : identique, ou ultérieur si les évolutions intermédiaires sont documentées sans impact sur le périmètre qualifié. Codex justifie explicitement la compatibilité ; toute modification susceptible d'affecter le résultat déclenche une requalification ciblée.
2. Le résultat est une preuve indépendante, pas une assertion sur le comportement de l'auteur.
3. La portée du test couvre le critère d'acceptation UC concerné.

Codex ne duplique pas systématiquement les tests existants — il les référence ou les complète.

---

## FQ-03 — Niveaux d'exécution

Les tests fonctionnels sont exécutés selon 7 niveaux progressifs :

| Niveau | Description | Outils | Prérequis |
|---|---|---|---|
| 1 | Tests rapides et ciblés (import, schémas, critères) | pytest | Local |
| 2 | Tests fonctionnels CLI/API | pytest, curl, typer CLI | Services up localement |
| 3 | Tests comportementaux sur VM réelle | bash, pytest | VM Docker Compose |
| 4 | Tests UI automatisés | Playwright | Dashboard disponible (LOT-07+) |
| 5 | Tests de bout en bout (parcours PJ-XXX) | pytest, bash | Stack complète |
| 6 | Non-régression ciblée | Tests des UC impactés | Après chaque correction |
| 7 | Qualification fonctionnelle globale V1 | Niveaux 1-5 complets | Tous lots clôturés |

**Offline :** Playwright et toute dépendance de test doivent fonctionner en VM sans accès réseau. Vérifier la compatibilité offline avant de retenir un outil de test.

---

## FQ-04 — Statuts de qualification

### Statut d'un test individuel

Statuts hérités de QUA-02 (ARCHITECTURE-QUALIFICATION.md), étendus :

| Statut | Définition |
|---|---|
| `PASS` | Test exécuté, critères d'acceptation satisfaits, preuve disponible |
| `FAIL` | Test exécuté, critères non satisfaits |
| `SIMULÉ` | Test simulé, pas de preuve réelle. Ne constitue pas une qualification |
| `INDÉTERMINÉ` | Résultat impossible à déterminer (état ambigu) |
| `NON_EXÉCUTÉ` | Test conçu mais pas encore exécuté |
| `BLOQUÉ(cause)` | Test impossible à exécuter pour cause externe nommée (ex: BLOQUÉ(H-3), BLOQUÉ(VM absente)) |
| `NON_APPLICABLE` | Hors périmètre V1 ou de la plateforme/interface considérée |
| `OBSOLÈTE` | Qualification devenue caduque après évolution (requalification requise) |

**Règle :** jamais assimiler NON_EXÉCUTÉ, BLOQUÉ ou SIMULÉ à PASS.

### Dimensions de qualification d'un UC

Un UC peut être qualifié sur plusieurs dimensions indépendantes :

| Dimension | Valeurs possibles |
|---|---|
| Interface | CLI, API, UI |
| Plateforme | Debian, Windows |
| Profil VM | Minimal (2 vCPU / 3,8 Go), Recommandé (4 vCPU / 8 Go) |
| Environnement | Local, VM réelle |

Un UC dont toutes les dimensions obligatoires n'ont pas atteint PASS ne peut pas être déclaré QUALIFIÉ. Le statut global dans INDEX.md reflète la dimension la plus restrictive.

### Requalification

Un UC passe en `OBSOLÈTE` lorsque :
- Une décision architecturale modifie ses préconditions ou ses interfaces.
- Un lot impacte son comportement attendu.
- Plus de 2 lots se sont écoulés sans réexécution du test.

---

## FQ-05 — Gestion des anomalies

### Principe général

Codex gère les anomalies fonctionnelles détectées lors de la qualification. Une anomalie est un écart entre le comportement observé et les critères d'acceptation définis dans les specs.

Codex ne crée pas systématiquement une issue par test en échec. Il consolide, déduplique et priorise avant toute création d'issue.

### Classification des anomalies

| Type | Description |
|---|---|
| `bug` | Comportement incorrect de l'implémentation |
| `regression` | Comportement correct dans un lot précédent, incorrect maintenant |
| `spec-gap` | Critère d'acceptation absent, incomplet ou contradictoire dans les specs |
| `test-infrastructure` | Défaut dans le test lui-même (fixture incorrecte, précondition manquante) |
| `env-issue` | Problème d'environnement (VM indisponible, service non démarré) |

Codex identifie le type avant de créer une issue. Un `test-infrastructure` ou `env-issue` ne génère pas d'issue vers Claude sauf si la cause est dans l'implémentation.

### Déduplication et consolidation

Avant toute création d'issue, Codex :
1. Vérifie si une issue équivalente est déjà ouverte (`gh issue list --label functional-test`).
2. Regroupe les échecs partageant la même cause racine dans 1 seule issue.
3. Met à jour l'issue existante plutôt que d'en créer un doublon.
4. Distingue les causes corrélées des causes indépendantes.

### Labels GitHub

Labels proposés (à créer sur le dépôt si absents) :

| Label | Usage |
|---|---|
| `functional-test` | Toute issue issue de la qualification fonctionnelle Codex |
| `bug` | Défaut fonctionnel de l'implémentation |
| `regression` | Régression par rapport à un lot précédent |
| `security` | Anomalie à impact sécurité ou isolation |
| `spec-gap` | Lacune ou ambiguïté dans les spécifications |
| `test-infrastructure` | Défaut du test lui-même |
| `blocking` | Bloquant pour la clôture du lot concerné |
| `needs-retest` | Correction déclarée, requalification Codex attendue |
| `needs-arbitration` | Désaccord entre agents, arbitrage humain requis |
| `lot-XX` | Lot concerné (ex: `lot-05`, `lot-06`) |
| `priority-high` | Impact critique, traitement prioritaire |
| `priority-medium` | Impact notable, à corriger avant clôture |
| `priority-low` | Impact mineur, planifiable |

Vérifier les labels existants avant d'en créer de nouveaux.

### Contenu minimal d'une issue fonctionnelle

```markdown
## Anomalie fonctionnelle — [UC-XXX-NNN] [titre court]

### Référence
- UC : UC-XXX-NNN
- Tests concernés : T-XX-Y, T-XX-Z
- Exigences : FUN-XXX, D-XX
- Lot : LOT-XX
- Branche : lot-05
- SHA testé : abc1234
- Environnement : VM Debian / profil Minimal / Docker Compose LOT-05

### Préconditions
<!-- État requis pour reproduire -->

### Procédure de reproduction
1. ...
2. ...

### Résultat attendu
<!-- Critère d'acceptation UC concerné -->

### Résultat observé
<!-- Ce qui s'est passé réellement -->

### Preuves disponibles
<!-- Logs, captures, sortie de commande — jamais de secrets ni de native_data non masquées -->

### Gravité et caractère bloquant
<!-- Bloquant pour C-XX ? Impact sécurité ? -->

### Critères de résolution
<!-- Ce qui doit être vrai pour clôturer cette issue -->

### Non-régressions attendues après correction
<!-- Tests à rejouer -->
```

**Données sensibles :** ne jamais publier de tokens, clés, native_data non masquées ni traces de protocoles internes. Pour une vulnérabilité sensible, utiliser les mécanismes de divulgation confidentielle GitHub (Security Advisory).

---

## FQ-06 — Brief opérationnel pour Claude

À l'issue d'une session de qualification, Codex produit un brief de relais (CI-03) complété par une section de qualification fonctionnelle :

```markdown
## Qualification fonctionnelle — [LOT-XX] [périmètre]

### Périmètre et SHA testés
- Lot : LOT-XX
- SHA : abc1234
- Profil VM : Minimal / Recommandé
- Interface(s) testée(s) : CLI, API

### Résultats par statut
- PASS : N UC (liste ou référence)
- FAIL : N UC (références issues GitHub)
- BLOQUÉ : N UC (causes)
- NON_EXÉCUTÉ : N UC (raisons)

### Couverture fonctionnelle atteinte
<!-- % UC qualifiés sur périmètre testé, par criticité -->

### Anomalies bloquantes (priorité de correction)
1. #NNN — [titre] — LOT-XX — [criticité]

### Anomalies non bloquantes
1. #NNN — [titre]

### Conditions de requalification
<!-- Ce que Claude doit produire pour que Codex puisse rejouer -->
```

Le brief ne recopie pas le contenu des issues. Il y renvoie par numéro. Il réutilise le format CI-03.

---

## FQ-07 — Boucle de correction

### Responsabilités

| Étape | Responsable |
|---|---|
| Détection, analyse, reproduction de l'anomalie | Codex |
| Création et mise à jour des issues GitHub | Codex |
| Production du brief pour Claude | Codex |
| Analyse de la cause racine | Claude Code |
| Correction TDD (RED → GREEN → REFACTOR) | Claude Code |
| Référencement des issues dans les commits (`Fixes #NNN`) | Claude Code |
| Requalification indépendante après correction | Codex |
| Clôture de l'issue (critères de résolution satisfaits) | Codex |

**Règle :** un commit de correction ne ferme pas automatiquement une issue. La clôture intervient après requalification PASS par Codex.

**Itérations :** en cas d'échec persistant, Codex met à jour l'issue existante et produit un nouveau brief ciblé. Il ne crée pas d'issue dupliquée.

### Accord humain

Codex sollicite l'utilisateur uniquement pour :
- Une anomalie qui nécessite de modifier un critère de clôture C-XX.
- Un désaccord bloquant avec Claude sur la cause racine ou la correction proposée (CI-05).
- Une anomalie de sécurité critique hors périmètre courant.

---

## FQ-08 — Intégration aux gates C-XX

À chaque gate C-XX, la qualification fonctionnelle Codex est un critère obligatoire :

| Critère | Condition |
|---|---|
| UC Criticité Critique | Tous PASS ou BLOQUÉ(cause documentée) · aucun FAIL ouvert |
| UC Criticité Haute | Tous PASS, BLOQUÉ ou NON_APPLICABLE · FAIL planifiés avec issue ouverte |
| UC Criticité Normale / Faible | NON_EXÉCUTÉ accepté si justifié · FAIL avec issue ouverte |
| Anomalies bloquantes | Toutes résolues ou dépriorisées avec accord humain |
| Non-régressions | Suites des lots précédents exécutées, aucun FAIL sur UC antérieurement PASS |

Une anomalie bloquante non résolue empêche la validation du périmètre concerné.

Le critère `QUA-N` (revue Codex DONE) étendu par F26 inclut désormais la qualification fonctionnelle UC en plus de la revue de contrat d'interface.

---

## FQ-09 — Automatisation et offline

### Collecte automatisée

Le script `tools/check-uc-coverage.sh` détecte :
- Les ID UC dupliqués dans les fichiers de domaine.
- Les exigences FUN/SEC/UX sans UC valide dans TRACEABILITY.md (les exigences de processus avec UC="—" intentionnel sont exclues du contrôle).
- Les UC sans tests fonctionnels identifiables (`Tests associés : —` ou `NON_EXÉCUTÉ`).

La génération automatique de la matrice de couverture est à prévoir en LOT-06+ (compatible avec les outils pytest existants et les preuves docs/preuves/).

### Contrainte offline

Toutes les interactions GitHub (création d'issues, mise à jour de statut) interviennent depuis l'environnement de développement connecté de l'agent. La VM d'exploitation isolée ne se connecte jamais à GitHub. Les résultats de test peuvent être préparés localement et synchronisés ultérieurement sans duplication.

**Indisponibilité GitHub :** si GitHub est temporairement inaccessible, Codex consigne les anomalies dans un fichier local (`docs/preuves/anomalies-lot-XX-YYYYMMDD.md`, même format que l'issue template FQ-05) et synchronise dès que l'accès est rétabli. Avant toute création d'issue, vérifier qu'aucune issue équivalente n'a été créée entre-temps (`gh issue list --label functional-test`).

### Reproductibilité

Chaque preuve de qualification porte : date, environnement, version des specs (SHA Git), version des UC (numéro de version dans le fichier), commande exécutée, code retour, résultat attendu et résultat réel.

---

## FQ-10 — Gouvernance permanente

Pour chaque nouveau lot ou évolution fonctionnelle, avant le démarrage de l'implémentation :
1. Identifier les UC nouveaux ou impactés (Claude Code).
2. Rédiger les critères d'acceptation (Claude Code, avec challenge Codex si disponible).
3. Définir les tests fonctionnels Codex à produire (Codex).
4. Identifier les non-régressions à rejouer (Codex).
5. Planifier l'intervention Codex : phase de qualification prévue dans le handoff CI-03.

Cette démarche s'applique y compris aux lots dont l'implémentation est déjà commencée : les critères sont rédigés avant la prochaine revue Codex, même si l'implémentation est en cours.
