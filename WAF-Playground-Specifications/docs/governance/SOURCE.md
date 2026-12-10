# WAF Playground — Prompt de consolidation documentaire

## 1. Mission

À partir de l’intégralité de notre conversation, produis un dossier exhaustif, autonome et exploitable par Codex ou Claude Code. Ne développe aucun code applicatif à ce stade. Ne résume pas au détriment des détails : conserve exigences, exemples, décisions, schémas, captures, propositions et questions ouvertes. Les dernières décisions explicitement validées prévalent. Distingue obligations, décisions, hypothèses et recommandations. Signale toute information inaccessible ou contradictoire sans inventer. Le dossier doit permettre de travailler sans accès à la conversation originale.

## 2. Vision et versions

Plateforme pédagogique, expérimentale et comparative de WAF, modulaire, agnostique, maintenable, reproductible, attractive et potentiellement open source.

- V1 : laboratoire sécurisé hors ligne, socle fonctionnel, investigation, tuning, rejeu, comparaison avant/après, challenges guidés, cartographie OWASP/CWE, exports HTML/JSON, format standard de scénarios. Développement mono-agent.
- V2 : packs communautaires avancés, gamification, rapports PDF personnalisables, comparaisons approfondies. Toujours mono-agent.
- V3 : envisager le développement multi-agents (Git Worktrees, responsabilités, revues croisées, intégration contrôlée), uniquement si le bénéfice justifie la coordination. Ce n’est pas une fonctionnalité du produit. Ne rien implémenter de spécifique au multi-agent en V1/V2.\
  Le cycle pédagogique central de la V1 est : campagne, investigation, ajustement, rejeu, preuve mesurable de l’amélioration. Limiter le volume initial de scénarios et challenges sans réduire les exigences de sécurité.

## 3. Architecture et fonctions

Étudier Linux, Docker Compose, FastAPI, SQLite, frontend web, runner, adaptateurs WAF, cibles, collecte et corrélation. Justifier les choix non validés. Nginx/ModSecurity/OWASP CRS constitue la première référence, sans couplage du cœur à ce moteur. Définir contrats d’adaptateurs, capacités, normalisation des événements, santé, configuration, validation, fonctionnalités non supportées. Les Paranoia Levels, seuils et identifiants CRS restent spécifiques à l’adaptateur.\
Application cible maison instrumentée, endpoints reproductibles, données fictives, réponses maîtrisées, preuves de réception et corrélation. Préférer les simulations contrôlées aux vulnérabilités réelles lorsque possible. Juice Shop complète les tests réalistes.\
Documenter la terminaison TLS, le rechiffrement, les certificats, le routage et l’adresse IP cliente. Illustrer également l’intégration WAF en SI : accès interne via VIP WAF, externe via reverse proxy DMZ puis WAF, applications non directement accessibles, VLAN dédié et filtrage strict ; distinguer ces exemples de l’architecture du laboratoire.\
Bibliothèque de scénarios : SQLi, XSS, traversal, LFI, injection de commandes, anomalies HTTP, méthodes, secrets fictifs, signatures de scanners, uploads, REST, JSON, XML, formulaires, TLS et routage. Inclure trafic malveillant de test, légitime normal et légitime ambigu. Chaque scénario possède ID, catégorie, difficulté, objectif pédagogique, préconditions, requête, comportement attendu indépendant du moteur, attentes de détection et blocage selon profil, métadonnées moteur, résultats, preuves et critères d’acceptation. Cibles exclusivement autorisées. Format versionné et extensible ; associer OWASP/CWE lorsque pertinent.\
Campagnes manuelles et automatisées, sélection, historique, comparaison, rejeu et rapports. Enregistrer versions exactes des moteurs, règles, configurations, scénarios, cibles et conditions de mesure. Signaler si une reproduction exacte est impossible.\
Observabilité : requêtes, autorisations, blocages, alertes, sévérités, familles, chronologie, règles, TP/FP/TN/FN, taux de détection et blocage, faux positifs/négatifs, latence et performances. Définir dénominateurs et limites. Distinguer détection, déclenchement de règle, blocage et réception effective par la cible ; ne pas déduire un blocage du seul code HTTP.\
Configurations : découverte détection seule, standard blocage, renforcé et expert ; profils CRS PL1 à PL4 selon pertinence, exclusions, seuils, historique, diff, validation et rollback. Pas de shell arbitraire depuis l’UI ; actions prédéfinies à moindre privilège.\
Explain My Request : preuves disponibles, règles, transformations et scores lorsque exposés par le moteur ; ne pas inventer de causalité.\
Tuning Lab : configuration initiale, analyse des faux positifs, ajustement, rejeu et comparaison mesurable.\
Avant/après WAF : chemin de référence strictement interne, contrôlé et autorisé, sans exposition de la cible ni contournement de l’isolation.\
Challenges guidés avec critères objectifs ; exports HTML/JSON locaux, données fictives et contenu non fiable échappé.

## 4. Sécurité et exploitation hors ligne (bloquant)

VM Linux dédiée, aucune connectivité LAN/Internet en exploitation. Aucun bridge externe, NAT externe, passerelle de sortie, routage ou accès entrant externe. Console privilégiée ; host-only uniquement après validation explicite et contrôle de l’absence de relais par l’hôte.\
Segmenter management, WAF, cible et observation ; documenter interfaces, sources, destinations, ports, protocoles, matrice de flux et refus par défaut. Aucun accès direct non autorisé aux cibles. Vérifier Linux et Docker indépendamment : IPv4/IPv6, DNS, forwarding, NAT, publications de ports, interfaces virtuelles, conteneurs multiréseaux, communication hôte. Pas de conteneur privilégié, réseau hôte ou socket Docker exposé aux composants applicatifs.\
Runner : liste fermée de cibles, validation des destinations, DNS et redirections, filtrage indépendant, limites de durée et ressources ; interdiction de cibler hôte, LAN et Internet. Traiter scénarios, logs et imports comme données non fiables.\
Préparer dépendances et images dans un environnement distinct autorisé ; transfert contrôlé, versions, intégrité, licences, paquet d’installation et mises à jour hors ligne. Aucune reconnexion temporaire du laboratoire. Ressources graphiques, polices, JS et icônes locales ; aucun CDN, API externe ni télémétrie.\
Distinguer environnement de développement éventuellement connecté et VM d’exploitation isolée. Ne pas exécuter de scénarios vulnérables dans un environnement connecté.\
Vérifier hyperviseur, Linux, Docker et application avant déploiement des cibles vulnérables et campagnes. Contrôles actifs uniquement sur destinations de test contrôlées, sans scanner LAN réel ni Internet. Identifier les vérifications manuelles/hyperviseur. Fail-closed : contrôle obligatoire absent, non vérifié ou échoué = campagnes interdites. Rejouer les contrôles en non-régression ; ne pas prétendre certifier l’hyperviseur depuis un conteneur.

## 5. UX/UI et identité

Interface moderne entre SOC, observabilité, banc d’essai et apprentissage. Inspirations à étudier : Grafana, Wazuh, GoTestWAF, Juice Shop, PortSwigger Web Security Academy, cyber ranges, shadcn/ui. Ne pas copier marques ou ressources protégées ; distinguer références vérifiées et concepts.\
Design system : identité, thèmes clair/sombre, typographie, icônes, composants, navigation, états, sévérités, accessibilité, responsive ; ne pas utiliser uniquement la couleur. Animations utiles, option de réduction des mouvements.\
Dashboard : état du lab et isolation, moteur/profil, campagnes, métriques, tendances, couverture, événements et drill-down filtrable.\
Visualisation interactive du trajet runner → WAF → cible : autorisé, détecté, bloqué, attaque atteignant cible, FP/FN ; détails HTTP, logs, règles, scores, réponse et preuves. Animation fondée sur événements observés, inconnues explicitement signalées.\
Comparateur côte à côte : matrices de confusion, histogrammes, radar si pertinent, latence, familles, capacités et conditions comparables. Pas de classement arbitraire.\
Learning Lab : progression, modules, difficulté, exercices, explications et validation des acquis ; priorité à la compréhension.\
Étudier React/TypeScript, Vite, Tailwind, shadcn/ui, ECharts, React Flow, Monaco, Lucide, Playwright ; propositions non imposées, justifier maturité, licences, accessibilité, performance, tests et fonctionnement hors ligne.\
Wireframes, maquettes, parcours, navigation, états vides/erreur/chargement et interactions à valider humainement avant implémentation frontend. Prévoir README visuel, captures, GIF, démo fictive identifiée, guides contributeurs/adaptateurs/scénarios. Publication externe uniquement après autorisation.

## 6. Développement mono-agent et validations

Un seul agent actif à la fois en V1/V2, Codex ou Claude Code. Changement séquentiel possible grâce à Git et documentation commune. Lots cohérents plutôt que multiplication de user stories. Pour chaque lot : objectifs, périmètre/exclusions, exigences, dépendances, références, risques, prérequis, plan, tests, critères mesurables, livrables et conditions de sortie.\
Avant chaque lot : lire instructions, progression, documents pertinents et code ; présenter plan, stratégie de tests, risques, hypothèses et arbitrages ; attendre accord explicite avant implémentation. Autonomie dans le périmètre approuvé ; changement significatif soumis à validation.\
TDD RED (test écrit avant code, échec attendu vérifié), GREEN (minimum nécessaire), REFACTOR (améliorer puis rejouer). Ne pas affaiblir assertions ou désactiver tests pour réussir. Documenter limites pour infrastructure et conception.\
Tests unitaires, intégration, fonctionnels, architecture, sécurité, isolation, E2E, UI, accessibilité, performance et non-régression selon pertinence. Relier tests et exigences. Fin de lot : tests spécifiques et régression complète applicable, sécurité/isolation, critères, documentation, traçabilité, progression, rapport réel des résultats, échecs et risques résiduels. Attendre accord explicite avant fusion et passage au lot suivant. Aucun lot terminé si contrôle obligatoire échoue ou reste non vérifié. Ne jamais inventer une exécution de test.\
Git : commits cohérents, branches, rollback, versions, décisions, aucun secret, aucune publication externe sans accord.

## 7. Lotissement proposé

Affiner selon dépendances, sans engager l’implémentation :

- 00 infrastructure et isolation (bloquant avant cibles et campagnes).
- 01 UX/UI, design system, maquettes.
- 02 socle API et données.
- 03 cible maison instrumentée.
- 04 abstraction WAF, adaptateur initial, TLS.
- 05 scénarios et runner.
- 06 observabilité, corrélation, indicateurs.
- 07 frontend, investigation et visualisations.
- 08 configurations, tuning, rollback, rejeu et comparaison avant/après.
- 09 Juice Shop, comparaison, performances, challenges, exports et qualification finale.\
  Répartir si nécessaire les lots trop importants ; assurer des incréments testables et la validation humaine de chaque lot. Ne pas rendre les fonctionnalités V2/V3 bloquantes pour V1.

## 8. Référentiel documentaire modulaire

Produire une arborescence intelligente avec chemins relatifs, index, identifiants stables et liens. Une seule source normative par exigence, références plutôt que duplication. Adapter et justifier l’arborescence suivante :

- README.md : vision, navigation, état et démarrage.
- AGENTS.md : instructions communes, sécurité, TDD, validations, navigation, reprise.
- CLAUDE.md : renvoi explicite aux instructions communes, sans duplication contradictoire.
- PROMPT.md : prompt de démarrage court demandant lecture des instructions, état et documents pertinents, puis proposition du premier lot sans coder.
- docs/INDEX.md : carte documentaire par sujet et lot, ordre de lecture.
- docs/architecture/ : ARCHITECTURE.md, DATA-MODEL.md, API.md, WAF-ADAPTERS.md, schémas.
- docs/security/ : SECURITY.md, NETWORK-ISOLATION.md, FLOW-MATRIX.md, OFFLINE-DEPLOYMENT.md, modèle de menaces.
- docs/features/ : SPECIFICATIONS.md, SCENARIOS.md, CAMPAIGNS.md, OBSERVABILITY.md, TUNING.md, LEARNING.md, REPORTING.md.
- docs/design/ : UI-UX.md, DESIGN-SYSTEM.md, USER-JOURNEYS.md, maquettes.
- docs/development/ : DEVELOPMENT.md, ROADMAP.md, lots/LOT-00/ etc. Chaque lot possède fiche, références précises, critères, plan de tests et dépendances.
- docs/testing/ : TESTING.md, stratégie et catalogue de tests, critères d’isolation et non-régression.
- docs/governance/ : DECISIONS.md, TRACEABILITY.md, PROGRESS.md, questions ouvertes.
- docs/assets/ : captures et schémas originaux accessibles, index des ressources.\
  Les noms sont indicatifs ; fournir l’arborescence finale et expliquer les écarts. Prévoir une navigation ciblée permettant à l’agent de ne charger que les documents pertinents, tout en lisant systématiquement les règles communes et de sécurité. PROGRESS.md indique dernier lot validé, état réel, tests, décisions, blocages, prochaine étape ; initialiser sans prétendre que du développement a été effectué.

## 9. Captures, traçabilité et contrôle qualité

Récupérer les captures et schémas originaux accessibles dans la conversation, conserver leur qualité, les référencer par liens relatifs, légender et expliquer les fonctions illustrées. Distinguer inspiration et exigence. Inventorier précisément les images non accessibles et demander leur fourniture ; ne pas prétendre les avoir récupérées.\
Attribuer des identifiants uniques aux exigences, décisions et tests. Matrice exigences → sources conversationnelles disponibles → documents → lots → critères → tests. Vérifier couverture exhaustive, cohérence, liens, absence de contradictions et de doublons normatifs. Identifier questions ouvertes, hypothèses et arbitrages, notamment choix frontend, hyperviseur et modalités d’accès. Ne pas inventer de validation humaine.

## 10. Livrable final

Générer réellement une archive WAF-Playground-Specifications.zip contenant les fichiers Markdown complets et ressources accessibles, pas seulement une liste de fichiers. Vérifier l’intégrité de l’archive, son inventaire et les liens relatifs. Fournir le lien de téléchargement, le bilan de couverture, les ressources manquantes et décisions restant à valider. Si une capacité manque, le signaler clairement et fournir les éléments réalisables sans prétendre avoir créé l’archive.\
À ce stade, produire uniquement les spécifications et instructions de développement. Ne lancer aucune implémentation, aucun déploiement, aucune campagne ni publication. Attendre ma validation du dossier avant toute suite.
