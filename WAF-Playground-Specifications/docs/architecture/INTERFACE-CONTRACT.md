# Contrat d'interface Claude Code / Codex

**Statut : PROPOSÉ** — En attente de validation humaine sur le SHA de la révision finale.
Référence gouvernance : AGENT-GOVERNANCE.md (GOV-01 à GOV-05), DEVELOPMENT.md (DEV-001 à DEV-005).
Vérifier que ces documents sont eux-mêmes versionnés avant d'adopter ce contrat.

---

## CI-01 — Objet et portée

Ce contrat régit la collaboration entre Claude Code et Codex en tant qu'agents de développement sur WAF-Playground. Il s'applique à tous les lots V1 et V2.

**Périmètre** : processus de développement entre agents. Ce contrat ne concerne pas l'architecture produit (le produit reste mono-agent V1/V2 conformément à DEV-001).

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

Obligatoire à chaque passage de main. L'agent sortant commence par exécuter le skill natif `/handoff` de Claude Code (génère `handoffs/AAAA-MM-JJ.md` avec goal, status, decisions, artifacts, next). Il complète ensuite ce fichier avec les champs WAF-Playground ci-dessous, puis le pousse et poste l'URL en commentaire sur l'issue GitHub.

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

**À la reprise**, l'agent entrant exécute `/recap` pour recharger le contexte depuis le fichier handoff, puis vérifie le SHA remote (voir CI-06).

---

## CI-04 — Avis du pair (relecteur → auteur)

Après chaque livraison. Format structuré obligatoire. Le relecteur vérifie **le même SHA** que celui déclaré dans le brief. Chaque nouvelle livraison de l'auteur indique son SHA ; le relecteur repart de ce SHA.

Les itérations restent sur la même issue et la même branche de lot, dans le worktree partagé à tour de rôle. L'issue repasse à **In Progress** quand l'auteur reprend, puis à **In Review** à la livraison suivante.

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

**Actions du relecteur selon le verdict :**
- **DONE** : met l'issue à Done. Peut la fermer si l'utilisateur a délégué cette action GitHub pour le lot en cours.
- **Révision requise** : remet l'issue à In Progress, pose l'avis en commentaire. L'auteur itère sur la même issue et la même branche.
- **Contradiction bloquante** : met l'issue à Blocked, escalade à l'utilisateur.

---

## CI-05 — Arbitrage

**Cycles ordinaires de correction** : autonomes entre agents (CI-04 Révision requise → itération → review). Aucune intervention humaine requise.

**Désaccord bloquant** :
1. Le relecteur signale via CI-04 (verdict : Contradiction bloquante).
2. L'auteur répond en 1 échange : maintien ou révision argumentée.
3. Si pas de consensus : chaque agent documente sa position (constat · argument · risque) en commentaire sur l'issue. L'utilisateur arbitre. Sa décision est définitive.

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
- **Worktree de lecture** : HEAD détachée au SHA livré pour examiner une livraison sans risque d'écriture.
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

**Push obligatoire avant tout handoff.** L'agent sortant pousse sa branche sur origin avant de rendre la main. Le remote est la seule source de vérité partagée entre les 2 agents. Un état local non poussé est invisible pour l'agent entrant.

```bash
# Avant tout relais — vérifier qu'il ne reste rien en local
git status            # doit retourner "nothing to commit"
git push origin lot/N # puis pousser
```

**Vérification du SHA remote au démarrage.** L'agent entrant compare le SHA du brief avec le SHA remote avant d'écrire quoi que ce soit. Si les 2 divergent, il s'arrête et signale l'écart à l'utilisateur — il ne tente pas de résoudre seul.

```bash
# Au démarrage de chaque session
git fetch origin
git log origin/lot/N --oneline -1   # doit correspondre au SHA livré du brief
```

**Pas de session simultanée.** Aucun mécanisme automatique ne détecte si l'autre agent est actif. La règle DEV-001 (1 seul agent actif à la fois) repose sur toi : ne pas ouvrir les 2 sessions en même temps. En cas de doute sur l'état du dépôt, inspecter en lecture seule avant d'écrire.

### Commits
- Commits cohérents, référencés par `Refs #N`.
- Message conventionnel : `type(scope): description — Refs #N`.

### Publication
- **Le dépôt est public** : tout commit poussé est immédiatement indexé. Vérifier le contenu (secrets, données sensibles, fichiers de base de données) avant tout commit destiné à être poussé.
- Premier push sur une branche : accord explicite de l'utilisateur requis.
- Push aux jalons convenus après accord. Pas de push autonome.
- Merge sur `main` : après revue et validation humaine uniquement. Issues clôturées à la fusion.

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
- si DONE : atteste sur le SHA vérifié, met l'issue à Done. Peut la fermer si l'utilisateur a délégué cette action GitHub pour le lot.
- si Révision requise : remet l'issue à In Progress. L'auteur itère sur la même issue, la même branche.
- si Contradiction bloquante : escalade selon CI-05.

Dès qu'une issue est DONE, l'auteur peut reprendre une autre tâche du périmètre approuvé sans attendre.

**Accord humain requis** :
- Clôture du lot (toutes les issues DONE ne suffisent pas — l'accord reste explicite)
- Fusion sur `main`
- Passage au lot suivant
- Pushes : selon les jalons et autorisations de publication convenus

**Qualification** : Claude Code signe les PASS sur les preuves de qualification. Codex ne signe pas sa propre qualification. Aucun PASS sans preuve exécutée et citée.

---

## CI-08 — Adoption et mise à jour

### Adoption initiale
Ce contrat est **PROPOSÉ**. La révision du contrat est elle-même un changement structurant (CI-05) : accord humain préalable requis avant commit et clôture de l'issue #8.

Pour passer en **ADOPTÉ** :
1. Avis CI-04 de Codex consigné (rendu dans cette session).
2. Accord humain explicite sur le SHA de la révision finale.
3. Pilote du relais local Claude Code → Codex → Claude Code sur cette révision.
   - Vérifier qu'un SHA inattendu bloque la reprise en écriture.
   - Vérifier qu'une session interrompue reprend sans écraser le travail présent.
4. Mise à jour du statut en tête de document.
5. Indexation dans `WAF-Playground-Specifications/docs/INDEX.md`.

### Mises à jour ultérieures
1. L'agent proposant la modification soumet un avis CI-04 ciblant la clause concernée.
2. L'autre agent confirme ou contredit.
3. Validation humaine requise.
4. Commit : `docs: update INTERFACE-CONTRACT CI-XX — motif — Refs #N`.
