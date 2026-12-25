# Audit de navigation V1 — demande de correction à Claude Code

## Périmètre et preuves

Arbre de travail local basé sur 09a7f0b, avec modifications locales. Navigation directe dans Chrome headless, frontend Vite en mode simulé sur loopback, fenêtres 1440 × 900 et 390 × 900, langue initiale française. Les 15 routes d’App.tsx ont été ouvertes ainsi qu’une URL inconnue. Les constats portent sur les vues initiales et la lecture des composants. Les interactions de bout en bout, le lecteur d’écran, les données VM réelles et la traduction anglaise complète restent à vérifier. Références de recette : WAF-Playground-Specifications/docs/design/UI-UX.md, docs/design/design-system-v1.md, décisions D-22 et D-43.

| Route | Observation à reproduire |
|---|---|
| / | Sur 390 px, largeur du document 485 px. |
| /engines | 428 px. Le titre « Sécurité et état » ne permet pas de reconnaître immédiatement la destination moteurs WAF. |
| /scenarios | La navigation aboutit à « Scenarios / Stub T-01-F ». |
| /campaigns | 445 px. La complétude apparaît sous la forme « Complétude : complete ». |
| /monitor | « Aucun élément » seul. L’apprenant ignore ce qui doit apparaître et dans quelles conditions. |
| /events | « Events / Stub T-01-F ». |
| /investigation | 557 px. L’étiquette interne « Prototype T-01-G » est exposée. Conserver l’indication de données simulées. |
| /investigation/studio | Vue spécifique accessible directement, titre d’onglet générique comme dans le reste du site. Requalifier le retour vers Investigation et la navigation interne après correction. |
| /benchmark | 397 px. Même mélange de langues pour la complétude. |
| /rule-lab | 495 px. La configuration effective doit rester lisible à largeur réduite. |
| /learning | 487 px. Statut « READY » sur une carte française. Le bouton Démarrer en simulation aboutit à une erreur prévue par handleStart ; en mode réel la branche succès ne fournit aucune confirmation dans le composant (lecture du code). |
| /reports | « Complétude : partial » et « Complétude partielle » pour le même rapport. |
| /adapters | 418 px. La restitution textuelle accole le moteur et la version (« ModSecurityv3.0.12 »). |
| /settings | « Settings / Stub T-01-F ». Le choix FR/EN prévu par D-43 est indisponible sur cet écran. |
| /checkpoints | 406 px. Route disponible par URL et absente du menu principal. |
| URL inconnue | Le cadre de navigation reste affiché avec un contenu vide. |

## Corrections et critères d’acceptation

1. **Priorité haute — navigation clavier et responsive (UX-002).** Dans Sidebar.tsx, replier le menu supprime le texte des 13 liens et les icônes sont masquées aux technologies d’assistance. Le bouton de repli porte le même nom « Tableau de bord » dans les deux états. Donner à chaque lien un nom accessible permanent, nommer l’action et exposer son état. Prévoir un menu adapté aux petites fenêtres ; à 390 px, vérifier les neuf dépassements mesurés ci-dessus. Les diagrammes ou tableaux larges peuvent défiler dans leur propre région. Vérifier également à 320 px et au clavier, menu ouvert et fermé.
2. **Priorité haute — trois destinations inachevées (UX-003, UX-008, D-43).** Rendre le choix de langue accessible et persistant depuis Paramètres. Donner aux pages Scénarios et Événements un contenu conforme au périmètre approuvé ou expliquer leur disponibilité et offrir une destination utile. Vérifier chaque lien depuis le menu. Faire arbitrer tout enrichissement fonctionnel dépassant la présentation.
3. **Priorité haute — parcours apprenant (UX-006).** Pour les cartes d’atelier, rendre le statut et la prochaine étape intelligibles. En simulation, indiquer avant le clic quelles actions sont disponibles. Rendre perceptibles attente, succès et erreur du démarrage dans les états pris en charge. Tester la vue apprenant et la vue formateur sur fixtures.
4. **Priorité normale — repérage (UX-002, UX-008).** Donner un titre d’onglet distinct à chaque écran (actuellement « frontend »), rendre Points de contrôle découvrable et aligner noms de destinations et titres. Ajouter un écran de route inconnue avec retour au tableau de bord. Tester liens directs, historique précédent/suivant et retour depuis le Studio.
5. **Priorité normale — langue et restitution.** Le document initial déclare en dans index.html alors que l’interface démarre en français ; seul le Studio synchronise explicitement cet attribut. Le synchroniser avec la langue active au démarrage et après changement. Localiser statuts et complétude pour l’affichage en préservant les identifiants de données. Séparer moteur et version de façon lisible et accessible. Retirer les numéros de tâches des libellés destinés aux apprenants.
6. **Priorité normale — état vide (UX-008).** Dans Surveillance en direct, expliquer quel événement est attendu et proposer une orientation disponible en lecture seule. Distinguer une liste réellement vide, un chargement et une source indisponible.

## Direction demandée

Claude Code, inspire-toi de la lisibilité des parcours de TryHackMe et de PortSwigger Web Security Academy : objectif d’atelier immédiatement visible, difficulté et durée au même endroit, progression compréhensible et prochaine étape explicite. Ce sont des pistes à étudier. Proposer une présentation originale conforme au design system V1, avec ressources locales. Soumettre les maquettes des parcours modifiés à la validation prévue par UX-008.

## Condition de livraison — absence de régression

Établir la référence avant modification sur la même révision et dans le même environnement. Le bilan communiqué est de 227 Vitest et 376 pytest réussis, avec deux exclusions pytest à identifier. Après correction, exécuter les mêmes suites et le build de production, conserver commandes, versions, exclusions et résultats avant/après. Ajouter des tests ciblés pour chaque défaut corrigé. Rejouer les 15 routes en français et anglais sur bureau et petit écran, navigation clavier et focus, changement de langue avec rechargement, états vide/chargement/erreur et données simulées. Contrôler les états de blocage, confirmations, provenance et inconnues sur fixtures, puis requalifier les parcours concernés en VM selon la procédure autorisée. Joindre captures avant/après et résultats par route. Toute nouvelle régression doit être corrigée et retestée ; consigner les vérifications impossibles comme indéterminées. La revue d’interface contribue au dossier de qualification ; C-09 relève de l’accord humain.
