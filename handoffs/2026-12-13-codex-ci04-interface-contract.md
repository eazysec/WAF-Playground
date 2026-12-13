# Avis du pair Codex — Contrat d’interface Claude Code / Codex

## Référence

- Date de la revue · 13 décembre 2026
- Issue GitHub · #8
- Branche · `transversal/agent-contract`
- SHA livré et vérifié · `d68418a15bc190c8572f9a2dcd50136e10a08113`
- Mission · revue documentaire et commit local de cet avis.

## Verdict

- [ ] DONE
- [x] Révision requise
- [ ] Contradiction bloquante — escalade après un échange

## Points à corriger

1. **CI-03 et CI-06 — relais local et publication.** CI-03 impose un push et un commentaire GitHub. CI-06 fait du remote l’unique référence et exige une copie de travail propre. Le pilote prescrit par CI-08 dispose du commit dans le worktree partagé et prévoit une reprise avec du travail local à préserver. Le push obligatoire contredit aussi les autorisations de publication définies dans CI-06. **Résolution** · Prévoir un relais local à partir du brief et du SHA annoncé, vérifier la branche et `HEAD`, puis inspecter et préserver les modifications existantes. En cas d’écart de SHA ou d’état ambigu, suspendre l’écriture concernée. Utiliser le SHA distant pour un relais publié après l’accord applicable.
2. **CI-03 et CI-06 — procédure commune aux deux agents.** Le texte exige les commandes `/handoff` et `/recap` de Claude Code dans les deux sens. Le worktree en HEAD détachée reste accessible en écriture. **Résolution** · Rendre le brief Markdown et les vérifications Git utilisables par les deux agents. Présenter les commandes propres à Claude comme aides facultatives et préciser que l’usage en lecture seule du worktree de revue relève de la procédure.
3. **CI-04, CI-06 et CI-07 — statuts et clôture.** CI-04 fait passer l’issue à `In Progress` tantôt au retour de l’auteur, tantôt dès le verdict du relecteur. Les clauses permettent aussi bien une fermeture après `DONE` par délégation qu’à la fusion. **Résolution** · Fixer `In Review` à la livraison et `In Progress` à la reprise de l’auteur. Distinguer le verdict `DONE`, rattaché à un SHA, de la fermeture GitHub. Permettre la fermeture d’une issue ordinaire sur délégation et réserver l’adoption de #8 à l’accord explicite de CI-08. Appliquer les autorisations correspondantes aux actions GitHub.
4. **CI-02 et CI-07 — qualification indépendante.** CI-07 confie à Claude Code la signature des PASS alors que CI-02 lui attribue par défaut les spécifications et les preuves. **Résolution** · L’auteur consigne les résultats et leurs preuves. Le pair vérifie la même révision et rend l’avis quelle que soit l’identité de l’auteur. L’utilisateur valide la clôture du lot et la fusion selon GOV-04.
5. **CI-01 et CI-08 — référence normative et adoption.** CI-01 rattache DEV-001 au périmètre produit alors que la règle concerne les agents de développement. Au SHA revu, `DEVELOPMENT.md` est dans l’arbre Git et `AGENT-GOVERNANCE.md` est présent uniquement dans la copie de travail. Le brief sortant indique aussi que `DONE` suffirait à adopter, indexer et fermer #8, alors que CI-08 exige un accord humain et un pilote. **Résolution** · Rattacher DEV-001 au relais de développement, inclure la gouvernance versionnée dans la révision soumise à l’adoption et aligner la consigne de reprise sur les étapes de CI-08, avec l’accord humain rattaché au SHA revu.

## Ce qui a été vérifié

- Le SHA court `d68418a` annoncé dans `handoffs/2026-12-13-0046-handoff.md` résout vers le SHA complet ci-dessus et correspond au `HEAD` initial de `transversal/agent-contract`.
- Contrat lu depuis l’objet Git livré. La copie de travail du contrat correspond à cette révision. L’index était vide et la copie de travail contenait des modifications étrangères à cette revue.
- Le modèle du brief, les trois verdicts, la branche par lot ou chantier transversal, le relais séquentiel, l’autonomie dans le périmètre approuvé et l’arbitrage des changements structurants figurent dans le contrat.
- Les contrôles de `.claude/settings.json` sont déclarés dans `PreToolUse` pour `Bash` de Claude Code. La vérification Git de cette reprise Codex a été réalisée localement.

## Ce qui n’a pas été vérifié

- Pilote complet sur SHA divergent et session interrompue · cette reprise établit le parcours local sur le SHA attendu. Les deux cas négatifs restent à exercer sur la révision proposée à l’adoption.
- Exécution des hooks dans Claude Code et opérations GitHub · la mission porte sur la revue et le commit local.
