# Avis du pair Codex — Contrat d’interface, deuxième revue

## Référence

- Date · 13 décembre 2026
- Issue · #8 / F17
- Branche · `transversal/agent-contract`
- SHA livré et vérifié · `3c428f1ccd0726af8ea7fefcff6e748013a7127c`
- Avis précédent · [CI-04 du premier relais](2026-12-13-codex-ci04-interface-contract.md), commit `b66b20b`.

## Verdict

- [ ] DONE
- [x] Révision requise
- [ ] Contradiction bloquante — escalade après un échange

## Points à corriger

1. **CI-04, CI-06 et CI-07 — transitions et fermeture.** CI-04 place `In Progress` à la reprise de l’auteur, puis CI-04 et CI-07 demandent au relecteur d’effectuer cette transition dès son verdict. CI-06 prescrit encore la fermeture à la fusion alors que CI-04 autorise une fermeture après `DONE` par délégation. **Résolution** · Décrire une seule règle. L’auteur passe à `In Progress` quand il reprend. Le relecteur consigne le verdict sur le SHA dans le brief local, puis le reporte sur GitHub si l’action est autorisée. Une issue ordinaire peut être fermée sur délégation après `DONE`. La fermeture de #8 suit CI-08. Faire renvoyer CI-06 et CI-07 à cette règle.
2. **CI-03 et CI-06 — procédures de relais et autorisation.** Le relais local est désormais possible. Les instructions du relais publié demandent encore un push et un commentaire GitHub sans rappeler l’accord applicable au point d’action. L’exemple de push cible uniquement `lot/N`, alors que CI-06 prévoit les branches `transversal/*`. Enfin, `/recap` reste formulé comme obligatoire pour Claude. **Résolution** · Conditionner explicitement push et commentaire à l’autorisation correspondante. Appliquer la procédure publiée à la branche annoncée dans le brief et permettre aux deux agents de reprendre par lecture du Markdown. `/recap` peut rester une aide facultative.
3. **CI-01 et CI-08 — références et révision d’adoption.** CI-01 attribue encore une contrainte produit à DEV-001 tout en précisant que DEV-001 porte sur les agents de développement. Le document versionné contient aussi GOV-06, alors que le contrat borne ses références à GOV-01–GOV-05. **Résolution** · Citer DEV-001 pour le relais de développement. Référencer `AGENT-GOVERNANCE.md` et `DEVELOPMENT.md` par leur nom dans CI-08 et harmoniser la portée de la référence à GOV-06. Le prochain brief de reprise doit citer le nouveau SHA et rappeler que l’accord humain et le pilote précèdent la fermeture de #8.

## Ce qui a été vérifié

- Le SHA annoncé résout vers le SHA complet ci-dessus et correspond au `HEAD` initial de la branche. Les deux fichiers du contrat et de la gouvernance correspondent aux objets Git soumis à revue. L’index était vide et des modifications étrangères à la revue étaient présentes dans le worktree.
- Le relais local repose désormais sur la branche, le SHA et la préservation des modifications. Le brief Markdown est commun aux deux agents. CI-06 précise que le worktree en HEAD détachée reste accessible en écriture.
- CI-04 distingue le verdict de la fermeture GitHub et réserve #8 à CI-08. CI-07 rend la qualification réciproque et confie la validation du lot et de la fusion à l’utilisateur.
- `AGENT-GOVERNANCE.md` et `DEVELOPMENT.md` sont présents dans l’arbre du commit revu. CI-08 exige un avis sur la révision, un accord humain et un pilote.

## Ce qui n’a pas été vérifié

- Pilote complet avec SHA divergent et session interrompue · cette deuxième revue porte sur la révision documentaire.
- Actions GitHub et hooks Claude Code · cette mission est limitée à l’avis et à son commit local.
