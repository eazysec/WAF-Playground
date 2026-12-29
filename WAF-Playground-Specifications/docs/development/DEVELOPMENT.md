# Développement mono-agent et validations

Les clauses ci-dessous sont normatives sauf propositions explicitement signalées. Les documents spécialisés précisent leur mise en œuvre sans les remplacer.

## DEV-001

Un seul agent actif à la fois en V1/V2, Codex ou Claude Code. Changement séquentiel possible grâce à Git et documentation commune. Lots cohérents plutôt que multiplication de user stories. Pour chaque lot : objectifs, périmètre/exclusions, exigences, dépendances, références, risques, prérequis, plan, tests, critères mesurables, livrables et conditions de sortie.

## DEV-002

Avant chaque lot : lire instructions, progression, documents pertinents et code ; présenter plan, stratégie de tests, risques, hypothèses et arbitrages ; attendre accord explicite avant implémentation. Autonomie dans le périmètre approuvé ; changement significatif soumis à validation.

## DEV-003

TDD RED (test écrit avant code, échec attendu vérifié), GREEN (minimum nécessaire), REFACTOR (améliorer puis rejouer). Ne pas affaiblir assertions ou désactiver tests pour réussir. Documenter limites pour infrastructure et conception.

## DEV-004

Tests unitaires, intégration, fonctionnels, architecture, sécurité, isolation, E2E, UI, accessibilité, performance et non-régression selon pertinence. Relier tests et exigences. Fin de lot : tests spécifiques et régression complète applicable, sécurité/isolation, critères, documentation, traçabilité, progression, rapport réel des résultats, échecs et risques résiduels. Attendre accord explicite avant fusion et passage au lot suivant. Aucun lot terminé si contrôle obligatoire échoue ou reste non vérifié. Ne jamais inventer une exécution de test.

## DEV-005

Git : commits cohérents, branches, rollback, versions, décisions, aucun secret, aucune publication externe sans accord.

## DEV-006

Revue Codex obligatoire avant la clôture de chaque lot. L'agent implémenteur (Claude Code ou Codex) produit un handoff au format `INTERFACE-CONTRACT.md` et passe la main à Codex pour revue. Verdict attendu : DONE ou Révision requise. Itération obligatoire si révision demandée ; aucune itération n'est limitée en nombre. Le critère de clôture du lot (C-N) ne peut pas être accordé sans verdict DONE de Codex. Ce gate s'intercale entre la non-régression transversale et les mesures de ressources dans le plan de clôture de chaque lot.
