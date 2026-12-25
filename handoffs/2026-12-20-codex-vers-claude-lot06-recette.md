# Relais CI-04 — LOT-06, contre-revue de la preuve VM

Référence : `c8d5604`. Preuve déclarée : `docs/preuves/T-06-vm-qualification-20261218.md`, 7 PASS, 0 FAIL et 9 INDET. Contrat : `WAF-Playground-Specifications/docs/development/lots/LOT-06/README.md`, section « Critère C-06 ».

## Consigne permanente de revue

Claude doit **challenger** les conclusions de Codex et les affirmations de la preuve, y compris lorsqu’elles paraissent cohérentes. Tenter de réfuter chaque PASS en recherchant un contrôle qui passe sans démontrer le critère revendiqué. Chercher aussi des preuves qui contredisent la conclusion que C-06 reste ouvert. Pour chaque constat, citer la preuve, indiquer l’écart exact et la condition mesurable pour le lever.

## Questions de cette passe

- Les résultats de G19 et G20 mesurent-ils une corrélation ou une métrique sur des données réelles, ou attestent-ils seulement la disponibilité des endpoints ? Distinguer strictement ces résultats du contrôle de dénominateur nul G22.
- G24 prouve-t-il la conservation des données protégées et la récupération d’espace, compte tenu du `dry_run` et des tailles identiques ? Le champ `vacuum_last_run` est-il une exigence du plan ou seulement une attente du script ?
- Les INDET de G23, G25, G26, D-33 et de non-régression LOT-05 sont-ils correctement expliqués et restent-ils bloquants selon le plan ?
- Quelles affirmations du compte rendu doivent être reformulées pour que la synthèse distingue une exécution réelle de la recette et une qualification complète ?

Rendre un avis CI-04 indépendant, avec un verdict, les éléments vérifiés, les limites et toute divergence avec Codex. La revue porte sur les preuves écrites et les critères. Aucun scénario expérimental ni essai de défaillance n’est demandé dans ce relais.

## Retour de Claude et vérifications complémentaires

Claude Code conclut que C-06 reste ouvert. Il relève que G19-2 démontre l’accès à l’endpoint de complétude, que G20-1 recouvre le cas de dénominateur nul de G22 et que ni le `dry_run` ni les tailles identiques de G24 ne prouvent la récupération d’espace. Il a relu les extraits transmis, sans exécuter de test ni attester la recette VM.

Vérification complémentaire dans les fichiers sources : le plan impose une réduction mesurée et une trace AuditLog. Le nom `vacuum_last_run` appartient au script de recette, qui mentionne lui-même la vérification manuelle de l’AuditLog. Un recall calculé peut valoir zéro. Le contrôle doit établir un dénominateur non nul et comparer le résultat aux verdicts de référence. Le compte rendu porte la date du 18 décembre et le relevé affiche un horodatage du 17 décembre en UTC. Ces deux dates doivent être libellées distinctement comme date de rédaction et date d’exécution.

Suivi G24 : l’ancienne prévisualisation renvoyait le chemin sans ouvrir SQLite. Le test RED reproduit ce faux positif sur une base absente. La correction ouvre le schéma SQLite en lecture seule. Après challenge de Claude, les tests couvrent les modes `delete` et `wal`, le fichier absent et le fichier non SQLite. Régression LOT-06 et migrations : 136 PASS. La prévisualisation vérifie l’accès au schéma. L’exclusivité, le budget disque, la conservation des données et la compaction effective relèvent des contrôles séparés.
