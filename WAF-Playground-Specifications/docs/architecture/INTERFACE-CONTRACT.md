# Contrat d'interface Claude Code / Codex

**Statut : ADOPTÉ** — Validé par l'utilisateur sur SHA `fcb5093` le 2026-12-13. Pilote local Claude Code → Codex → Claude Code réalisé (4 relais).
Référence gouvernance : AGENT-GOVERNANCE.md (GOV-01 à GOV-06), DEVELOPMENT.md (DEV-001 à DEV-005).
Vérifier que ces documents sont eux-mêmes versionnés avant d'adopter ce contrat.

---

## CI-01 — Objet et portée

Ce contrat régit la collaboration entre Claude Code et Codex en tant qu'agents de développement sur WAF-Playground. Il s'applique à tous les lots V1 et V2.

**Périmètre** : processus de développement entre agents. Ce contrat ne concerne pas l'architecture produit (le produit reste mono-agent V1/V2 — décision produit indépendante). DEV-001 régit le processus de développement : 1 seul agent actif à la fois sur le code.

**Hiérarchie** : ce contrat opérationnalise AGENT-GOVERNANCE.md. En cas de contradiction, AGENT-GOVERNANCE.md fait autorité. Toute révision suit CI-08.

**Principe fondamental** : Claude Code produit le contrat d'interface applicatif en amont de chaque lot. Codex peut le contredire ou proposer des alternatives. Si aucun consensus n'est trouvé après 1 échange, l'arbitrage revient à l'utilisateur — ni l'un ni l'autre ne tranche seul.

---

## CI-02 — Périmètres de responsabilité

Les rôles d'auteur et de relecteur sont attribués par tâche, pas de façon permanente. Le tableau ci-dessous donne la répartition par défaut.

| Domaine | Auteur par défaut | Relecteur principal |
|---|---|---|
| Architecture, ADR, décisions structurantes | Claude Code | Codex (droit de contradiction) |
| Contrat d'interface applicatif (endpoints, schémas, erreurs) | Claude Code | Codex (droit de contradiction) |
| Spécifications et critères de qualification | Claude Code | — |
| Documentation normative (AGENTS.md, PROGRESS.md, DECISIONS.md, INDEX.md) | Claude Code | — |
| Implémentation ciblée (backend, CLI, runner) | Codex | Claude Code |
| UI / frontend | Claude Code | Codex (relecteur principal) |
| Tests unitaires liés à l'implémentation Codex | Codex | Claude Code |
| Preuves de qualification | Claude Code | — |

**Règle** : aucun agent ne prend de décision structurante seul (voir GOV-02).

**Fichiers ownership Claude Code — non modifiables par Codex sans accord explicite** :
- `AGENTS.md`, `CLAUDE.md`, `PROGRESS.md`, `CONTEXT.md`
- `WAF-Playground-Specifications/docs/governance/*`
- `WAF-Playground-Specifications/docs/INDEX.md`
- Ce fichier (`INTERFACE-CONTRACT.md`)

---

## CI-03 — Brief de relais (agent sortant → agent entrant)

Obligatoire à chaque passage de main. Le brief de relais est un fichier Markdown dans `handoffs/`, lisible et produisible par les 2 agents. Claude Code peut l'initier avec le skill natif `/handoff` (génère `handoffs/AAAA-MM-JJ-HHMM-handoff.md`) et compléter avec les champs WAF-Playground ci-dessous. Codex produit ce fichier directement, sans skill.

**Relais local** (même machine, SHA partagé via l'arbre Git local) : vérifier la branche, `HEAD` et les modifications existantes avant d'écrire. Préserver tout travail présent. En cas d'écart de SHA ou d'état ambigu, suspendre et signaler à l'utilisateur.

**Relais publié** (machines ou sessions distinctes) : l'agent sortant pousse sa branche (sous réserve de l'autorisation de publication applicable — CI-06) et poste l'URL du handoff en commentaire sur l'issue GitHub (sous réserve de l'accord de l'utilisateur pour cette action). L'agent entrant vérifie le SHA remote avant d'écrire (voir CI-06).

Le brief nomme explicitement l'agent sortant, l'agent entrant et la mission autorisée.

**Extension WAF-Playground à ajouter après `/handoff` :**

```markdown
## Relais [Agent sortant] → [Agent entrant] — [LOT-0X · Titre]

### Référence
- Issue GitHub : #N
- Lot / chantier : LOT-0X
- Branche : lot/N (ou transversal/nom-du-chantier)
- SHA de base (point de départ de ce relais) : abc1234
- SHA livré (dernier commit de l'agent sortant) : def5678
- Date : AAAA-MM-JJ

### Mission autorisée
<!-- Ce que l'agent entrant est autorisé à faire, précisément borné. -->

### Contrat d'interface applicatif
<!-- Endpoints, signatures, schémas, erreurs, conventions de nommage applicables. -->

### Décisions applicables
<!-- Références aux décisions D-XX pertinentes. -->

### Contraintes non négociables
<!-- Sécurité, isolation, offline, conventions actées. Ne pas contourner. -->

### Hors périmètre — ne pas toucher ni décider seul
<!-- Fichiers, modules, décisions hors mission. -->

### Questions ouvertes — escalader si elles émergent
<!-- Questions qui nécessitent arbitrage humain. -->

### Vérifications faites par l'agent sortant
<!-- Liste des points vérifiés avant de passer la main. -->

### Ce qui reste à faire
<!-- État explicite de ce qui n'est pas terminé. -->

### Critères de qualification
<!-- Tests à produire, seuils, preuves attendues, commandes de vérification. -->
```

**À la reprise**, les 2 agents relisent le fichier Markdown du handoff pour recharger le contexte. Claude Code peut utiliser `/recap` comme aide facultative (commande native Claude Code, non disponible pour Codex). Les 2 agents vérifient le SHA avant d'écrire (voir CI-06).

---

## CI-04 — Avis du pair (relecteur → auteur)

Après chaque livraison. Format structuré obligatoire. Le relecteur vérifie **le même SHA** que celui déclaré dans le brief. Chaque nouvelle livraison de l'auteur indique son SHA ; le relecteur repart de ce SHA.

Les itérations restent sur la même issue et la même branche de lot, dans le worktree partagé à tour de rôle. L'issue passe à **In Review** à chaque livraison de l'auteur, et à **In Progress** quand l'auteur reprend après un verdict non-DONE.

```markdown
## Avis du pair [Agent relecteur] — [LOT-0X · Titre]

### Référence
- Issue GitHub : #N
- SHA vérifié : def5678

### Verdict
- [ ] DONE — accord sans réserve (relecteur atteste sur ce SHA)
- [ ] Révision requise (voir Points à corriger)
- [ ] Contradiction bloquante — escalade requise après 1 échange (voir Points contestés)

### Points à corriger (si Révision requise)
1. Fichier/critère : `chemin/vers/fichier` ou critère concerné
   Constat : [observation vérifiable]
   Condition de résolution : [ce qui doit être vrai pour lever ce point]
2. ...

### Points contestés (si Contradiction bloquante)
| Point | Constat vérifiable | Argument technique | Risque si ignoré |
|---|---|---|---|

### Ce qui a été vérifié
<!-- Liste explicite. -->

### Ce qui n'a pas été vérifié
<!-- Liste explicite avec la raison. -->
```

**Règle d'autorisation GitHub.** L'avis consigné localement sur le SHA est suffisant pour poursuivre le relais. Les actions GitHub ci-dessous (commentaire, changement de statut, fermeture) sont conditionnées à l'autorisation applicable pour le lot en cours. Sans autorisation, l'agent consigne son avis dans le fichier handoff.

**Actions du relecteur selon le verdict :**
- **DONE** : atteste sur le SHA vérifié. Si autorisé : met l'issue à Done. La fermeture GitHub est distincte du verdict : pour une issue ordinaire, possible par délégation ; l'issue #8 suit CI-08.
- **Révision requise** : l'auteur remet l'issue à In Progress quand il reprend, puis itère sur la même issue et la même branche. Si autorisé : pose l'avis en commentaire sur l'issue.
- **Contradiction bloquante** : escalade à l'utilisateur. Si autorisé : met l'issue à Blocked et documente sa position en commentaire.

---

## CI-05 — Arbitrage

**Cycles ordinaires de correction** : autonomes entre agents (CI-04 Révision requise → itération → review). Aucune intervention humaine requise.

**Désaccord bloquant** :
1. Le relecteur signale via CI-04 (verdict : Contradiction bloquante).
2. L'auteur répond en 1 échange : maintien ou révision argumentée.
3. Si pas de consensus : chaque agent documente sa position (constat · argument · risque) dans le handoff, et en commentaire sur l'issue si autorisé (voir CI-04). L'utilisateur arbitre. Sa décision est définitive.

**Accord humain préalable obligatoire** — même en cours de lot, interrompre et demander avant de poursuivre :
- Changement de contrat d'interface ou de périmètre approuvé
- Changement touchant la sécurité ou l'isolation
- Toute décision structurante au sens de GOV-02

Aucun agent ne passe outre l'autre, ni ne cherche un faux consensus pour éviter l'escalade.

---

## CI-06 — Flux Git et worktrees

### Branches
- `main` : reçoit uniquement les changements validés par l'utilisateur.
- `lot/N` : 1 branche par lot, partagée séquentiellement (DEV-001 — 1 seul agent actif à la fois).
- `transversal/nom` : pour les chantiers transversaux validés (ex. `transversal/agent-contract`).

### Worktrees
- **Worktree d'écriture** : 1 seul, réutilisé à chaque relais. L'agent entrant vérifie branche, SHA et modifications locales avant d'écrire.
- **Worktree de lecture** : HEAD détachée au SHA livré pour examiner une livraison. La détachée ne protège pas techniquement contre l'écriture ; la convention est de n'y rien écrire et de supprimer ce worktree après review.
  ```bash
  git worktree add ../WAF-Playground-review --detach def5678
  # après review :
  git worktree remove ../WAF-Playground-review
  ```
- En cas de reprise ambiguë : inspecter l'état Git en lecture seule avant toute écriture.
  ```bash
  git status && git log --oneline -5 && git diff
  ```

### Règles anti-collision (aucune exception)

**Relais local (même machine).** L'agent entrant vérifie branche, `HEAD` et état de travail avant d'écrire. Si le SHA local correspond au brief et l'état est propre ou attendu, il peut travailler sans push préalable.

```bash
# Au démarrage d'un relais local
git status && git log --oneline -3 && git diff --stat
# branche et HEAD doivent correspondre au brief CI-03
# tout travail présent est préservé, pas écrasé
```

**Relais publié (machines ou sessions distinctes).** L'agent sortant pousse sa branche sur origin avant de rendre la main. Le remote est la source de vérité partagée. Un état local non poussé est invisible pour l'agent entrant.

```bash
# Avant tout relais publié
git status            # doit retourner "nothing to commit"
git push origin <branche-du-brief> # lot/N ou transversal/nom selon CI-06
```

**Vérification du SHA au démarrage.** L'agent entrant compare le SHA du brief avec le SHA local (relais local) ou remote (relais publié). Si les 2 divergent, il s'arrête et signale l'écart à l'utilisateur — il ne tente pas de résoudre seul.

```bash
# Au démarrage d'un relais publié
git fetch origin
git log origin/<branche-du-brief> --oneline -1   # doit correspondre au SHA livré du brief
```

**Pas de session simultanée.** Aucun mécanisme automatique ne détecte si l'autre agent est actif. La règle DEV-001 (1 seul agent actif à la fois) repose sur toi : ne pas ouvrir les 2 sessions en même temps. En cas de doute sur l'état du dépôt, inspecter en lecture seule avant d'écrire.

### Commits
- Commits cohérents, référencés par `Refs #N`.
- Message conventionnel : `type(scope): description — Refs #N`.

### Publication
- **Le dépôt est public** : tout commit poussé est immédiatement indexé. Vérifier le contenu (secrets, données sensibles, fichiers de base de données) avant tout commit destiné à être poussé.
- Premier push sur une branche : accord explicite de l'utilisateur requis.
- Push aux jalons convenus après accord. Pas de push autonome.
- Merge sur `main` : après revue et validation humaine uniquement. Les issues ordinaires peuvent être fermées avant la fusion, sur verdict DONE avec délégation (CI-04). L'issue #8 suit CI-08.

### Accès `gh` (note technique)
- Codex accède à `gh` via `flatpak-spawn --host gh`.
- Claude Code : `gh` natif.
- Les 2 agents utilisent le compte `merlintchoffo` — l'affectation GitHub est facultative ; la note de relais (CI-03) fait foi pour identifier qui travaille.

### Guards git — asymétrie Claude Code / Codex
Les hooks PreToolUse dans `.claude/settings.json` (bloc commit sur `main`, bloc `git add -A`, avertissement amend) ne s'appliquent qu'aux commandes lancées par Claude Code via son outil Bash. Codex s'exécute dans son propre environnement et ne passe pas par ce mécanisme.

**Règle compensatoire pour Codex** : avant toute écriture, inspecter l'état Git en lecture seule sans exception :
```bash
git status && git log --oneline -3 && git diff --stat
```
Vérifier que la branche et le SHA correspondent au brief CI-03. Si l'état est ambigu ou inattendu, s'arrêter et signaler avant d'écrire.

---

## CI-07 — Autonomie, clôture et accord humain

**Principe général.** Dans le périmètre approuvé, les agents sont autonomes : ils prennent les décisions courantes, diagnostiquent les échecs, corrigent les problèmes récupérables, relancent les vérifications et consignent les preuves. Ils reprennent les tâches autorisées dès que leurs dépendances sont levées. Le travail reste séquentiel (DEV-001).

**L'auteur fournit** : brief CI-03 complet (SHA de base, SHA livré, mission, contraintes, critères), implémentation, tests et preuves.

**Le relecteur** vérifie sur le même SHA, rend l'avis CI-04 et :
- si DONE : atteste sur le SHA vérifié. Pour les actions GitHub (statut, fermeture), voir CI-04.
- si Révision requise : pour les actions GitHub, voir CI-04. L'auteur remet l'issue à In Progress quand il reprend, puis itère sur la même issue, la même branche.
- si Contradiction bloquante : escalade selon CI-05.

Dès qu'une issue est DONE, l'auteur peut reprendre une autre tâche du périmètre approuvé sans attendre.

**Accord humain requis** :
- Clôture du lot (toutes les issues DONE ne suffisent pas — l'accord reste explicite)
- Fusion sur `main`
- Passage au lot suivant
- Pushes : selon les jalons et autorisations de publication convenus

**Qualification** : l'auteur consigne les résultats et leurs preuves. Le pair vérifie la même révision et rend l'avis CI-04 quelle que soit l'identité de l'auteur. Aucun PASS sans preuve exécutée et citée. L'utilisateur valide la clôture du lot et la fusion conformément à GOV-04.

---

## CI-09 — Qualification fonctionnelle indépendante (F26)

Ce contrat intègre les responsabilités de Codex issues du chantier transversal F26 (patrimoine UC et qualification fonctionnelle).

### Extension de CI-02

Le tableau des responsabilités (CI-02) est complété :

| Domaine | Auteur par défaut | Relecteur principal |
|---|---|---|
| Catalogue UC (docs/use-cases/) | Claude Code | Codex (challenge couverture) |
| Critères d'acceptation UC | Claude Code | Codex (indépendance vs. implémentation) |
| Tests fonctionnels indépendants | Codex | Claude Code |
| Anomalies fonctionnelles (GitHub Issues) | Codex | Claude Code (correction) |
| Brief de qualification (FQ-06) | Codex | — |
| Requalification après correction | Codex | — |

### Protocole de qualification

Le protocole complet est dans [docs/testing/FUNCTIONAL-QUALIFICATION.md](../testing/FUNCTIONAL-QUALIFICATION.md). Les points-clés pour les relais CI-03 :

1. Chaque handoff Claude → Codex doit indiquer les UC impactés par la mission et les tests fonctionnels attendus.
2. Chaque avis CI-04 de Codex inclut une section sur la couverture UC atteinte et les anomalies bloquantes.
3. Le critère `QUA-N` (revue Codex DONE) est satisfait uniquement quand la qualification fonctionnelle des UC Criticité Critique est PASS ou BLOQUÉ(cause documentée).

### Continuité des responsabilités existantes

Les responsabilités de contre-expertise technique et de sécurité de Codex (vérification des contrats d'interface, des schémas, des décisions architecturales) sont inchangées.

---

## CI-08 — Adoption et mise à jour

### Adoption initiale
Ce contrat est **PROPOSÉ**. La révision du contrat est elle-même un changement structurant (CI-05) : accord humain préalable requis avant commit et clôture de l'issue #8.

Pour passer en **ADOPTÉ** :
1. `AGENT-GOVERNANCE.md` (GOV-01 à GOV-06) et `DEVELOPMENT.md` (DEV-001 à DEV-005) sont versionnés dans la branche et couverts par le SHA soumis à revue.
2. Avis CI-04 de Codex consigné sur la révision incluant ces documents.
3. Accord humain explicite sur le SHA de la révision finale — toutes les issues DONE ne suffisent pas.
4. Pilote du relais local Claude Code → Codex → Claude Code sur cette révision.
   - Vérifier qu'un SHA inattendu bloque la reprise en écriture.
   - Vérifier qu'une session interrompue reprend sans écraser le travail présent.
5. Mise à jour du statut en tête de document.
6. Indexation dans `WAF-Playground-Specifications/docs/INDEX.md`.

### Mises à jour ultérieures
1. L'agent proposant la modification soumet un avis CI-04 ciblant la clause concernée.
2. L'autre agent confirme ou contredit.
3. Validation humaine requise.
4. Commit : `docs: update INTERFACE-CONTRACT CI-XX — motif — Refs #N`.
