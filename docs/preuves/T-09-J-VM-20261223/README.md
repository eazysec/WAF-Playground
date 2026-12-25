# LOT-09 · Requalification partielle du 23 décembre

Référence du handoff `e47c439`. Les sources suivies ont été exportées avec `git archive e47c439 src/frontend` dans le répertoire invité `/tmp/t09j.aXZa4v`. Dépendances et moteur Node transférés hors ligne. La VM de déploiement ne contient pas de checkout Git dans ~/WAF-Playground.

## Deux séries de mesures

- Version en service sur HTTPS : navigation Chromium sur 14 routes plus la 404 applicative, à 390 et 1440 px. Voir navigation.json et les captures à la racine. Le JS principal servi est index-CU67yxeB.js.
- Candidat reconstruit dans la VM avec Vite en mode réel : index-BPXHdJOr.js. Chromium a chargé ses fichiers statiques par interception locale, en laissant les requêtes /api aller vers la VM en HTTPS. Les résultats et captures figurent dans candidat/. Cette méthode mesure le rendu du candidat avec les données réelles. Elle ne qualifie pas sa livraison par nginx. Le commit ultérieur F30 n'est pas inclus dans le candidat.
- Vitest dans l’invité : depuis /tmp/t09j.aXZa4v/src/frontend, NODE_PATH=/tmp/test-libs/node_modules /tmp/t09j.aXZa4v/node node_modules/vitest/vitest.mjs run --maxWorkers=1. 247 PASS sur 18 fichiers, 0 échec. La référence Git contient 18 fichiers de test. L'arbre de travail hôte contient aussi debug-t07d.test.tsx, non suivi, avec un test. Le journal contient des avertissements de traduction.

| Contrôle | Verdict et portée |
|---|---|
| Largeur du document à 390 px | Déployé FAIL sur campagnes (445), investigation (700), atelier de règles (448), apprentissage (487), paramètres (417), checkpoints (406). Candidat PASS sur cette mesure aux deux largeurs. La mesure ne détecte pas les éléments enfants masqués ou rognés. |
| G35 | PASS sur le candidat pour les quatre routes du protocole. Après deux Tab, un lien porte :focus-visible. |
| G39 | Titres témoins FR/EN et persistance au rechargement vérifiés. Les avertissements de clés absentes et les textes de repli demandent une vérification de traduction complète. |
| G27-wd / G51 | Service invité actif, journal HEALTHY, unités hôte système et utilisateur inactives. GET /api/health ne publie ni heartbeat ni isolation. Fraîcheur de bout en bout INDET. |
| G28 / G50 | Absence de route par défaut IPv4/IPv6 dans l’invité. H-3 INDET : sudo non interactif hôte refusé. Voir isolation-hote.txt. |
| G30–G34 / G54 | Requalification fonctionnelle ouverte. Les largeurs d’écran ne vérifient ni chronologie des événements, ni graphe, ni complétude, ni métriques. |
| G52 / G53 | Injection de panne et essais comportementaux Coraza non rejoués. Le script global arrête le watchdog invité. La pile observée utilise ModSecurity. |
| G37-start / G55 | Liste PASS, six ateliers, W-09 READY. Démarrage et validation de l'environnement INDET, aucun atelier lancé pendant cette passe. |
| G56 | 12 runs COMPLETED ModSecurity et 3 Coraza. GET compare renvoie 200 et les neuf champs requis, avec comparable_with_reservations. L'alternance n'a pas été vérifiée. |

F29 ouvert. La qualification de l'image servie et les contrôles d'intégration restent à terminer. C-09 non soumis.
