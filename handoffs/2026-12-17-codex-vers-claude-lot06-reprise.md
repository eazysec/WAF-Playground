# LOT-06 — récupération des baux au démarrage

Le backend équipé du collecteur passif contrôle les baux au démarrage, avant d’ouvrir la boucle de collecte. La transaction SQLite interrompt les runs dont le dernier heartbeat est antérieur à la date d’expiration. Elle utilise la date de réservation si aucun heartbeat n’est enregistré. Un horodatage invalide ne permet pas de déduire une expiration. La transition gèle le curseur de collecte sans le finaliser. Les lectures passives périodiques et directes respectent le gel, et l’API annonce une complétude `incomplete`. Un retour de migration refusé protège les gels déjà enregistrés.

La suite locale compte 129 PASS et 15 tests du runner écartés. Elle couvre un bail valide, la limite exacte, un bail expiré avec ou sans heartbeat, un horodatage indéterminé, le gel après redémarrage logique et le refus de perte de ce gel au downgrade.

L’interruption locale est persistée dans SQLite. Le scénario de panne physique de SQLite et la réaction Watchdog sans écriture restent à qualifier. Les essais VM restent soumis à C-05.

En l’absence à la fois de heartbeat et de date de réservation, la récupération prend la date de création, obligatoire dans le schéma. Les dates restent des colonnes TEXT et utilisent le même ISO UTC que le dépôt LOT-05.

## Erreurs critiques de stockage

Avec le collecteur passif configuré, le backend mémorise un incident lorsqu’un accès critique aux runs échoue avec un code SQLite de disque plein, d’entrée-sortie, de lecture seule ou de corruption. Le code primaire distingue ces défaillances d’une attente ordinaire sur un verrou. Le signal est posé avant le rollback. Une écriture d’audit supplémentaire est évitée sur ce chemin d’erreur. Le contrôle `/api/health` et les réservations répondent 503 après l’incident. Le signal vit dans la mémoire du processus backend. Sa propagation à N2, l’arrêt effectif des services et le maintien de la protection après redémarrage restent à qualifier sur le déploiement.

Suite locale élargie, 133 PASS et 15 tests du runner écartés. Les tests injectent SQLITE_FULL et SQLITE_CORRUPT pendant le heartbeat, contrôlent le refus de réserver et confirment qu’un SQLITE_BUSY ne lève pas le signal. Une seconde passe CI-04 porte sur le traitement des erreurs DBAPI de corruption et d’un rollback indisponible.

Claude Code a validé le filtre DBAPI et le maintien du 503 si le rollback échoue, sans nouveau blocage local. L’activation de cette protection et le chemin Watchdog restent à vérifier en qualification.
