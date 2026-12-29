# Stratégie de tests et qualification

## Tests Claude Code (TDD)

TDD et validation selon DEVELOPMENT (DEV-003 à DEV-005). Tests unitaires (schémas, métriques, erreurs), intégration (SDK, API, stockage, TLS), architecture (absence imports moteur, second adaptateur), sécurité (destinations, imports, échappement, privilèges), isolation (hyperviseur manuel, IPv4/IPv6, DNS, routes, forwarding, ports, NAT, hôte, multiréseaux), E2E (campagne, investigation, tuning, rejeu, rapport), UI/accessibilité, performance (chauffe, répétitions), non-régression. Contrôles actifs uniquement sur fixtures réseau contrôlées. Les cas T-00 à T-09 sont les familles de recette initiales, à détailler avant accord de chaque lot.

## Qualification fonctionnelle indépendante (Codex)

Voir [FUNCTIONAL-QUALIFICATION.md](FUNCTIONAL-QUALIFICATION.md) — F26.

Codex prend en charge la qualification fonctionnelle indépendante de l'ensemble des UC du catalogue [docs/use-cases/INDEX.md](../use-cases/INDEX.md). Cette qualification est complémentaire au TDD Claude Code : elle vérifie les UCs contre les spécifications, et non contre le comportement de l'implémentation.

Responsabilités Codex : challenge de la couverture UC, conception et implémentation des tests fonctionnels, qualification des interfaces CLI/API/UI, vérification des parcours nominaux/alternatifs/négatifs, non-régression fonctionnelle, gestion des anomalies via GitHub Issues, brief opérationnel pour Claude.

Le critère QUA-N (revue Codex DONE) étendu par F26 inclut la qualification fonctionnelle UC en plus de la revue de contrat d'interface.

## Niveaux d'exécution

7 niveaux progressifs (voir FQ-03 dans FUNCTIONAL-QUALIFICATION.md) : tests rapides, CLI/API, VM réelle, UI automatisée, bout en bout, non-régression ciblée, qualification V1 globale.

## Statuts

PASS, FAIL, SIMULÉ, INDÉTERMINÉ, NON_EXÉCUTÉ, BLOQUÉ(cause), NON_APPLICABLE, OBSOLÈTE. Définis dans FUNCTIONAL-QUALIFICATION.md § FQ-04. Hérités de QUA-02 (ARCHITECTURE-QUALIFICATION.md).
