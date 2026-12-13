# Instructions communes obligatoires — WAF Playground

## Lecture initiale obligatoire
Lire systématiquement avant tout lot :
- [Sécurité](docs/security/SECURITY.md) et [isolation réseau](docs/security/NETWORK-ISOLATION.md)
- [Processus](docs/development/DEVELOPMENT.md)
- [Progression](docs/governance/PROGRESS.md) et [décisions](docs/governance/DECISIONS.md)
- [Index documentaire](docs/INDEX.md)
- [Gouvernance des agents](docs/architecture/AGENT-GOVERNANCE.md) — GOV-01 à GOV-05
- [Principes d'architecture](docs/architecture/ARCHITECTURE-PRINCIPLES.md) — ARC-01 à ARC-05
- [Packaging](docs/architecture/CONTAINER-PACKAGING.md) — PKG-01 à PKG-05
- [Orchestration Compose](docs/architecture/COMPOSE-ORCHESTRATION.md) — CMP-01 à CMP-06
- [Intégration des composants](docs/architecture/COMPONENT-INTEGRATION.md) — INT-01 à INT-06
- [Qualification transversale](docs/architecture/ARCHITECTURE-QUALIFICATION.md) — QUA-01 à QUA-05

## Règles de gouvernance
Un seul agent actif. Avant chaque lot : proposer plan, risques, tests, hypothèses et attendre accord explicite. RED vérifié, GREEN minimal, REFACTOR et régression ; ne jamais affaiblir les tests. Aucun résultat inventé. Aucun secret, publication, fusion ou passage au lot suivant sans accord. Contrôle de sécurité absent ou non vérifié : interdit de lancer les campagnes. Aucun code applicatif dans ce dossier. Consigner les preuves, limites, commits et état réel. En cas de conflit, dernière décision utilisateur explicite prioritaire ; demander arbitrage si ambigu.

## Principes transversaux
Appliquer les principes communs de gouvernance, architecture, packaging, orchestration, intégration et qualification référencés dans docs/INDEX.md. Challenger les choix uniquement lorsque pertinent et soumettre les décisions structurantes à validation humaine. Préserver les contraintes de sécurité, le périmètre approuvé et les preuves. Ne pas dupliquer les règles communes dans les instructions propres à chaque agent.
