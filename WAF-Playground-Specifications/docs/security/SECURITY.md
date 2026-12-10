# Sécurité et exploitation hors ligne (bloquant)

Les clauses ci-dessous sont normatives sauf propositions explicitement signalées. Les documents spécialisés précisent leur mise en œuvre sans les remplacer.

## SEC-001

VM Linux dédiée, aucune connectivité LAN/Internet en exploitation. Aucun bridge externe, NAT externe, passerelle de sortie, routage ou accès entrant externe. Console privilégiée ; host-only uniquement après validation explicite et contrôle de l’absence de relais par l’hôte.

## SEC-002

Segmenter management, WAF, cible et observation ; documenter interfaces, sources, destinations, ports, protocoles, matrice de flux et refus par défaut. Aucun accès direct non autorisé aux cibles. Vérifier Linux et Docker indépendamment : IPv4/IPv6, DNS, forwarding, NAT, publications de ports, interfaces virtuelles, conteneurs multiréseaux, communication hôte. Pas de conteneur privilégié, réseau hôte ou socket Docker exposé aux composants applicatifs.

## SEC-003

Runner : liste fermée de cibles, validation des destinations, DNS et redirections, filtrage indépendant, limites de durée et ressources ; interdiction de cibler hôte, LAN et Internet. Traiter scénarios, logs et imports comme données non fiables.

## SEC-004

Préparer dépendances et images dans un environnement distinct autorisé ; transfert contrôlé, versions, intégrité, licences, paquet d’installation et mises à jour hors ligne. Aucune reconnexion temporaire du laboratoire. Ressources graphiques, polices, JS et icônes locales ; aucun CDN, API externe ni télémétrie.

## SEC-005

Distinguer environnement de développement éventuellement connecté et VM d’exploitation isolée. Ne pas exécuter de scénarios vulnérables dans un environnement connecté.

## SEC-006

Vérifier hyperviseur, Linux, Docker et application avant déploiement des cibles vulnérables et campagnes. Contrôles actifs uniquement sur destinations de test contrôlées, sans scanner LAN réel ni Internet. Identifier les vérifications manuelles/hyperviseur. Fail-closed : contrôle obligatoire absent, non vérifié ou échoué = campagnes interdites. Rejouer les contrôles en non-régression ; ne pas prétendre certifier l’hyperviseur depuis un conteneur.
