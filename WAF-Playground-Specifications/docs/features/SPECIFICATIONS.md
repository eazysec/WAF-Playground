# Architecture et fonctions

Les clauses ci-dessous sont normatives sauf propositions explicitement signalées. Les documents spécialisés précisent leur mise en œuvre sans les remplacer.

## FUN-001

Étudier Linux, Docker Compose, FastAPI, SQLite, frontend web, runner, adaptateurs WAF, cibles, collecte et corrélation. Justifier les choix non validés. Nginx/ModSecurity/OWASP CRS constitue la première référence, sans couplage du cœur à ce moteur. Définir contrats d’adaptateurs, capacités, normalisation des événements, santé, configuration, validation, fonctionnalités non supportées. Les Paranoia Levels, seuils et identifiants CRS restent spécifiques à l’adaptateur.

## FUN-002

Application cible maison instrumentée, endpoints reproductibles, données fictives, réponses maîtrisées, preuves de réception et corrélation. Préférer les simulations contrôlées aux vulnérabilités réelles lorsque possible. Juice Shop complète les tests réalistes.

## FUN-003

Documenter la terminaison TLS, le rechiffrement, les certificats, le routage et l’adresse IP cliente. Illustrer également l’intégration WAF en SI : accès interne via VIP WAF, externe via reverse proxy DMZ puis WAF, applications non directement accessibles, VLAN dédié et filtrage strict ; distinguer ces exemples de l’architecture du laboratoire.

## FUN-004

Bibliothèque de scénarios : SQLi, XSS, traversal, LFI, injection de commandes, anomalies HTTP, méthodes, secrets fictifs, signatures de scanners, uploads, REST, JSON, XML, formulaires, TLS et routage. Inclure trafic malveillant de test, légitime normal et légitime ambigu. Chaque scénario possède ID, catégorie, difficulté, objectif pédagogique, préconditions, requête, comportement attendu indépendant du moteur, attentes de détection et blocage selon profil, métadonnées moteur, résultats, preuves et critères d’acceptation. Cibles exclusivement autorisées. Format versionné et extensible ; associer OWASP/CWE lorsque pertinent.

## FUN-005

Campagnes manuelles et automatisées, sélection, historique, comparaison, rejeu et rapports. Enregistrer versions exactes des moteurs, règles, configurations, scénarios, cibles et conditions de mesure. Signaler si une reproduction exacte est impossible.

## FUN-006

Observabilité : requêtes, autorisations, blocages, alertes, sévérités, familles, chronologie, règles, TP/FP/TN/FN, taux de détection et blocage, faux positifs/négatifs, latence et performances. Définir dénominateurs et limites. Distinguer détection, déclenchement de règle, blocage et réception effective par la cible ; ne pas déduire un blocage du seul code HTTP.

## FUN-007

Configurations : découverte détection seule, standard blocage, renforcé et expert ; profils CRS PL1 à PL4 selon pertinence, exclusions, seuils, historique, diff, validation et rollback. Pas de shell arbitraire depuis l’UI ; actions prédéfinies à moindre privilège.

## FUN-008

Explain My Request : preuves disponibles, règles, transformations et scores lorsque exposés par le moteur ; ne pas inventer de causalité.

## FUN-009

Tuning Lab : configuration initiale, analyse des faux positifs, ajustement, rejeu et comparaison mesurable.

## FUN-010

Avant/après WAF : chemin de référence strictement interne, contrôlé et autorisé, sans exposition de la cible ni contournement de l’isolation.

## FUN-011

Challenges guidés avec critères objectifs ; exports HTML/JSON locaux, données fictives et contenu non fiable échappé.
