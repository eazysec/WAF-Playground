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

## Gouvernance pédagogique par lot
Avant la clôture de chaque lot, examiner les usages pédagogiques rendus possibles par ses fonctionnalités. Enrichir ou actualiser `learning/` en conséquence. Identifier les ateliers impactés et les requalifications nécessaires. Identifier les besoins fonctionnels révélés par les usages pédagogiques comme demandes fonctionnelles distinctes, non comme modifications du moteur. Le moteur technique fonctionne indépendamment de `learning/` : une modification pédagogique ne modifie ni le code métier ni les images Docker. Dépendance unidirectionnelle : `learning/` consomme les capacités déclarées du moteur, le moteur ignore `learning/`. Ajouter une section `## Impact pédagogique` au README de chaque lot.

## Catalogue UC et qualification fonctionnelle (F26)

Le catalogue de cas d'utilisation (`docs/use-cases/INDEX.md`) est la référence pour la traçabilité Exigence → UC → Critère d'acceptation → Test → Preuve → Recette. Chaque identifiant UC est stable et jamais réutilisé. Lire `docs/testing/FUNCTIONAL-QUALIFICATION.md` (FQ-01 à FQ-10) pour le protocole de qualification Codex. L'outil `tools/check-uc-coverage.sh` détecte les incohérences de couverture. La qualification fonctionnelle Codex est un critère obligatoire de chaque gate C-XX (FQ-08) : un UC Criticité Critique non qualifié bloque la clôture du lot.

## Maîtrise des ressources
La consommation des ressources (CPU, RAM, disque, I/O, contention SQLite) doit être mesurable, prévisible, bornée et maîtrisable pour chaque composant. Budgets déterminés par mesures réelles sur profil Minimal, non arbitrairement. Aucune opération de maintenance ne supprime silencieusement des preuves protégées, des historiques d'expériences ou des checkpoints conservés explicitement. En situation de saturation : alerter, réguler les nouvelles activités, préserver les Watchdogs et les preuves essentielles. Ne jamais affaiblir les exigences fail-closed pour améliorer les performances ou poursuivre une activité pédagogique. Les choix de persistance résultent d'un arbitrage argumenté, pas d'une prescription systématique.
