# Packaging des composants

## PKG-01 — Unités de déploiement proposées
| Composant | Packaging V1 à étudier |
|---|---|
| Frontend React | Image dédiée, ressources locales |
| API + backend core | Image commune, modules internes distincts |
| SQLite principale | Volume dédié, pas de serveur SQLite séparé |
| CLI | Point d’entrée du package backend ou outil local contrôlé |
| Runner | Image dédiée |
| ModSecurity / Coraza | Une intégration et image par moteur |
| Cible maison / Juice Shop / futures cibles | Packaging indépendant par application |
| Reporting | Module interne sauf justification d’extraction |
| Watchdog | Placement dicté par ses responsabilités de sécurité, pas par une obligation Docker |

## PKG-02 — Contrat de packaging
Chaque unité déployable documente image et version, Dockerfile ou image amont, dépendances, configuration, interfaces, ports internes/publiés, réseaux, volumes, healthcheck, ressources, démarrage/arrêt, sauvegarde/reset, tests, licences et limites. Utiliser des builds multi-stage lorsque utiles, un utilisateur non root lorsque possible, et des images minimales compatibles avec les besoins.

## PKG-03 — Sécurité
Pas de mode privilégié, socket Docker ou montages sensibles dans les composants expérimentaux. Réduire capacités Linux et permissions ; lecture seule lorsque compatible. Limiter CPU, mémoire, processus et stockage. Aucun port de cible publié par défaut. Toute exception est justifiée, approuvée et qualifiée. Une écoute interne sur 0.0.0.0 ne vaut pas autorisation d’exposition externe.

## PKG-04 — Distribution offline
Épingler images de base et dépendances directes/transitives. Produire inventaire/SBOM, licences, manifestes SHA-256 et provenance des artefacts. Préparer les bundles dans un environnement connecté distinct ; transférer et vérifier avant exploitation. Tester import et démarrage sans pull ni téléchargement implicite. Distinguer reconstruction reproductible et identité binaire, qui doit être démontrée si revendiquée.

## PKG-05 — Cycle de vie
Définir installation, construction, démarrage, arrêt, état, mise à jour, sauvegarde, restauration, reset et désinstallation. Les commandes reflètent les résultats réels. Préserver les données persistantes et prévoir un retour arrière. Ne pas imposer de réorganisation immédiate du dépôt.

## PKG-06 — Packaging du dashboard frontend

**Statut :** ÉTUDE — voir [FRONTEND-PACKAGING-STUDY.md](FRONTEND-PACKAGING-STUDY.md). Décision requise avant LOT-04.

Le dashboard React (Cyber Investigation Studio) peut être packagé de 3 façons :
1. **Mode développement :** serveur Vite (port 5173, D-24). Ne pas utiliser en production.
2. **Mode démonstration :** image Nginx + build Vite + données simulées statiques. Pas de backend.
3. **Mode production :** image Nginx + build Vite + proxy `/api` vers backend interne (non publié).

Règles communes aux modes 2 et 3 :
- Build multi-stage : étage Node.js pour le build, étage Nginx pour l'exploitation.
- Image finale : Nginx alpine, sans Node.js, sans sources.
- 1 seul conteneur frontend (pas 1 par écran ni par module).
- Données simulées explicitement identifiées (champ `"_simulated"` ou commentaire HTML).
- Mêmes composants React entre mode demo et production. Pas de fork du Studio D5.
- Healthcheck sur `/health` (endpoint Nginx statique).
- Distribution offline : `frontend.tar` (image Nginx exportée), bundle npm ci offline.

Transition LOT-02 → LOT-04 : StaticFiles FastAPI (transitoire) → image Nginx indépendante.
La décision de transition est enregistrée comme D-29-A (à arbitrer). Sans décision, StaticFiles reste en place.

Préserver les acquis LOT-01 (Studio D5, graphe React Flow, inspecteur, chronologie).
Ne pas engager de refonte frontend sans validation humaine spécifique.
