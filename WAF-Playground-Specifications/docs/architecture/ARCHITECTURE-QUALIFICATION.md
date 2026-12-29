# Qualification transversale de l’architecture et du packaging

## QUA-01 — Matrice de recette
| ID | Contrôle | Preuve attendue |
|---|---|---|
| QUA-A | Frontières architecturales | Tests de dépendances/imports et revue |
| QUA-B | Packaging autonome | Construction/import et démarrage documentés |
| QUA-C | Compose modulaire | Configuration résolue et combinaisons supportées |
| QUA-D | Contrats | Tests de compatibilité et capacités |
| QUA-E | Isolation | Contrôles effectifs hôte/VM/Docker, IPv4/IPv6 |
| QUA-F | Offline | Installation propre sans cache implicite ni réseau externe |
| QUA-G | Cycle de vie | Arrêt, redémarrage, persistance, reset et erreurs |
| QUA-H | Ressources | CPU, RAM, disque, démarrage, charge et conditions |
| QUA-I | Sécurité | Analyse statique, dépendances, secrets et tests comportementaux |
| QUA-J | Non-régression | Suites pertinentes des lots précédents |
| QUA-K | Documentation | ADR, diagrammes, manifestes et preuves |
| QUA-L | Validation | Accord humain avant fusion/passage de lot |
| QUA-N | Revue Codex | Verdict DONE de Codex (handoff INTERFACE-CONTRACT.md) avant C-N |

## QUA-02 — Preuves
Pour chaque contrôle : date, environnement, versions, configuration, commande, code retour, résultat attendu/réel, artefacts et limites. Statuts PASS, FAIL, SIMULÉ, INDÉTERMINÉ, NON_EXÉCUTÉ. Ne pas assimiler présence d’un fichier de configuration à application effective. Un grep ou un test réussi isolé ne démontre pas à lui seul la sécurité.

## QUA-03 — Ressources
Comparer le socle minimal et les profils expérimentaux pertinents, au repos et sous charge contrôlée. Distinguer mesures hôte et VM. Référence indicative : 4 vCPU, 8 Go RAM, 60 Go disque ; profils minimal et confort selon documentation approuvée. Définir les seuils après mesures et validation humaine, pas arbitrairement.

## QUA-04 — Blocages
L’anomalie H-3 nftables signalée lors de l’audit D5 reste INDÉTERMINÉE jusqu’à preuve contraire. Vérifier son statut réel. Aucune campagne réelle avant qualification effective de l’isolation applicable. Les travaux sur données simulées restent possibles dans un environnement autorisé. Ne jamais modifier les protections hôte ni reconnecter la VM d’exploitation sans respecter les décisions de sécurité approuvées.

## QUA-05 — Adoption progressive
Auditer l’existant, comparer les options, produire ADR et plan de transition, puis demander approbation avant refonte. Intégrer les contrôles applicables à chaque lot sans exiger prématurément des services futurs. Les critères non applicables doivent être justifiés ; les contrôles obligatoires non exécutés ne permettent pas de déclarer le lot qualifié.

## QUA-M — Qualification spécifique frontend (dashboard)

**Statut :** ÉTUDE — applicables à partir du lot où le packaging frontend indépendant sera décidé.

| Contrôle | Méthode | Preuve |
|---------|---------|--------|
| Build Vite produit dist/ sans erreur | `npm run build` + exit 0 | Sortie build |
| Image Docker construite (taille < seuil) | `docker image inspect` | Taille en Mo |
| Conteneur démarre et répond /health | `docker run --rm ... wget /health` | HTTP 200 |
| Proxy /api renvoie vers backend | Test d’intégration Compose | Réponse /api/health |
| Données simulées identifiées explicitement | Grep JSON + revue | Résultat grep |
| Studio D5 accessible (route /investigation/studio) | Playwright smoke test | Capture / résultat |
| Import image offline sans pull | `docker load -i frontend.tar` + démarrage | Sortie docker load |
| npm ci --offline dans VM (build reproducible) | Commande dans VM | Sortie npm ci |
| Mêmes composants UI entre mode demo et production | Revue code + build commun | Revue |
| Pas de communication réseau externe au démarrage | Test réseau | 0 connexion sortante |

Ces contrôles complètent QUA-B (packaging autonome) et QUA-F (offline) pour le composant frontend.
Statuts applicables : PASS, FAIL, SIMULÉ, INDÉTERMINÉ, NON_EXÉCUTÉ.
