# Vision et versions

Les clauses ci-dessous sont normatives sauf propositions explicitement signalées. Les documents spécialisés précisent leur mise en œuvre sans les remplacer.

## VISION-001

Plateforme pédagogique, expérimentale et comparative de WAF, modulaire, agnostique, maintenable, reproductible, attractive et potentiellement open source.

## VISION-002

- V1 : laboratoire sécurisé hors ligne, socle fonctionnel, investigation, tuning, rejeu, comparaison avant/après, challenges guidés, cartographie OWASP/CWE, exports HTML/JSON, format standard de scénarios. Développement mono-agent.

## VISION-003

- V2 : packs communautaires avancés, gamification, rapports PDF personnalisables, comparaisons approfondies. Toujours mono-agent.

## VISION-004

- V3 : envisager le développement multi-agents (Git Worktrees, responsabilités, revues croisées, intégration contrôlée), uniquement si le bénéfice justifie la coordination. Ce n’est pas une fonctionnalité du produit. Ne rien implémenter de spécifique au multi-agent en V1/V2.

## VISION-005

Le cycle pédagogique central de la V1 est : campagne, investigation, ajustement, rejeu, preuve mesurable de l’amélioration. Limiter le volume initial de scénarios et challenges sans réduire les exigences de sécurité.

## VISION-006

Le WAF Playground est un **moteur d’expérimentation reproductible**. Le benchmark WAF, la formation, le tuning et le CTF (offensif, défensif, mixte) en sont des usages distincts, non des fonctionnalités séparées. L’architecture doit permettre à l’utilisateur de définir un protocole expérimental, de le lancer et d’obtenir des résultats comparatifs sans orchestration manuelle. L’automatisation reste déterministe, observable et auditable. Les extensions futures (scoring CTF, gamification, multi-utilisateurs) s’appuient sur ce socle sans en modifier les invariants de sécurité et d’isolation.
