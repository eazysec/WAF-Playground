# Qualification de la prévisualisation React D5

12 décembre 2026 · LOT-01 · Codex · `main` · base Git `5dd3342` et copie de travail locale.

**Prévisualisation locale** · [Cyber Investigation Studio](http://127.0.0.1:41739/investigation/studio). La route `/investigation` conserve son parcours historique et propose un lien vers la prévisualisation. Le Studio comporte quatre boutons de démonstration. Dans « Bloqué », le sélecteur permet de comparer quatre positions ou niveaux de certitude du blocage.

## Comparaison visuelle

Le [comparatif D5](captures/comparatif-d5.jpg) présente, de gauche à droite et de haut en bas, le PNG officiel, le React historique capturé pendant l’audit, le prototype HTML D5 et le React D5 qualifié à 1366 × 768. Les captures historiques restent archivées avec le [rapport d’audit](../audit-lot-01-d5-20261212/README.md). La [référence originale](../../design/cyber-investigation-studio-d5-reference.png) et le [prototype D5](../../design/mockups/d5-cyber-investigation-studio.html) sont inchangés.

| État | 1280 × 720 | 1366 × 768 | 1920 × 1080 | 2560 × 1440 |
|---|---|---|---|---|
| Bloqué | [Capture](../../archives/2026-12-12/preuves/reprise-lot-01-d5-20261212/captures/1280x720-blocked.jpg) | [Capture](captures/1366x768-blocked.jpg) | [Capture](../../archives/2026-12-12/preuves/reprise-lot-01-d5-20261212/captures/1920x1080-blocked.jpg) | [Capture](../../archives/2026-12-12/preuves/reprise-lot-01-d5-20261212/captures/2560x1440-blocked.jpg) |
| Détecté | [Capture](../../archives/2026-12-12/preuves/reprise-lot-01-d5-20261212/captures/1280x720-detected.jpg) | [Capture](captures/1366x768-detected.jpg) | [Capture](../../archives/2026-12-12/preuves/reprise-lot-01-d5-20261212/captures/1920x1080-detected.jpg) | [Capture](../../archives/2026-12-12/preuves/reprise-lot-01-d5-20261212/captures/2560x1440-detected.jpg) |
| Autorisé | [Capture](../../archives/2026-12-12/preuves/reprise-lot-01-d5-20261212/captures/1280x720-allowed.jpg) | [Capture](captures/1366x768-allowed.jpg) | [Capture](../../archives/2026-12-12/preuves/reprise-lot-01-d5-20261212/captures/1920x1080-allowed.jpg) | [Capture](../../archives/2026-12-12/preuves/reprise-lot-01-d5-20261212/captures/2560x1440-allowed.jpg) |
| Inconnu | [Capture](../../archives/2026-12-12/preuves/reprise-lot-01-d5-20261212/captures/1280x720-unknown.jpg) | [Capture](captures/1366x768-unknown.jpg) | [Capture](../../archives/2026-12-12/preuves/reprise-lot-01-d5-20261212/captures/1920x1080-unknown.jpg) | [Capture](../../archives/2026-12-12/preuves/reprise-lot-01-d5-20261212/captures/2560x1440-unknown.jpg) |

Les seize [captures d’étapes en pleine résolution](../../archives/2026-12-12/preuves/reprise-lot-01-d5-20261212/captures) sont archivées avec le suffixe `-rejeu`. La [planche rejeu](captures/rejeu-quatre-etats.jpg) montre la décision de blocage, la transmission en mode détection, la réception du HTTP 200 et le HTTP 403 dont l’origine est inconnue. Les captures additionnelles documentent les blocages [après transmission](captures/1366x768-afterForward.jpg), [en phase de réponse](captures/1366x768-onResponse.jpg) et [de phase inconnue](captures/1366x768-phaseUnknown.jpg), le [graphe causal](captures/1366x768-graphe-causal.jpg), le [passage en anglais](captures/1366x768-anglais.jpg) et le [reflow à 320 px](captures/320x720-reflow.jpg).

La revue visuelle en navigateur a guidé le remplacement des points du canal par des chevrons, le raccourcissement des libellés de chronologie, l’alignement des marqueurs de rejeu et deux corrections de largeur à 320 px. Les principales différences résiduelles avec le PNG sont la rangée de sélecteurs de simulation, le dessin SVG des appareils et leurs reflets, les étapes supplémentaires de preuve, les textes système et le cadrage initial en vue d’ensemble. Le rejet avant transmission possède un arrêt visible et un retour propre au WAF. L’état inconnu montre la réception au Runner tout en laissant l’origine indéterminée. La validation artistique reste humaine.

## Anomalies reprises

| Audit | Résultat dans le prototype |
|---|---|
| P0 F1, F2, F3 | **PASS, SIMULÉ**. Décision, détection, score, position du blocage, transport et origine sont indépendants. 930130 contribue 5 points dans la fixture. 949110 représente l’évaluation du seuil. Le moteur générique tolère l’absence de score. La transformation observée est distinguée de la transformation théorique. Les certitudes sont qualifiées relativement à la simulation. Les diagnostics trompeurs et la contribution en double de la route historique ont également été corrigés. |
| P1 G1, F4, F5 | **PASS** pour la bascule des vues du prototype, la géométrie des cartouches, les directions, la sélection, la chronologie, le graphe causal et les commandes de rejeu dans le périmètre Chrome testé. Un événement non documenté reste explicite. La topologie historique demeure disponible et conserve son cadrage d’origine. |
| P1 A1, A2 | **PASS** pour les parcours clavier et les règles WCAG testées automatiquement dans Chrome, le français et l’anglais, la réduction des animations, le plein écran et le reflow à 320 px CSS. La recette manuelle complète avec lecteur d’écran et une seconde famille de navigateurs reste **NON_EXÉCUTÉE**. |
| P1 S3 | **PASS** pour l’échappement DOM, les limites d’affichage, le masquage d’en-têtes sensibles et l’absence de requête ajoutée par le rejeu. La prévisualisation utilise des fixtures typées, l’import de traces réelles et la validation de données à cette frontière relèvent des lots d’intégration. |
| P2 T1, T2 | **PASS** pour le modèle D5 partagé, ses tokens locaux, les tests automatisés et la commande de qualification reproductible. Les anciennes duplications globales et l’avertissement historique de chunk dépassant 500 kB restent présents. |
| P0 S1 et S2 | H-3 reste **INDÉTERMINÉ** pour les règles effectives. La correction et la requalification d’isolation restent **NON_EXÉCUTÉES**. Les autres contrôles signalés dans l’audit restent à revoir avec le chantier d’isolation. |

[Suivi de l’anomalie H-3](../../../WAF-Playground-Specifications/docs/security/H3-QUALIFICATION.md)

## Tests et sécurité

- **RED.** Les tests du nouveau contrat ont été écrits avant son ajout. La première exécution a échoué à l’import du modèle absent. Les deux tests de la route historique ont ensuite reproduit des défauts de contenu existants, ce qui a donné des échecs d’assertion. [RED modèle](red.txt) · [RED route historique](red-route-historique.txt)
- **GREEN et refactorisation.** TypeScript, build Vite, 19 tests Vitest sur 6 suites et lint sans erreur ni avertissement. Les neuf tests de l’audit sont conservés. [GREEN modèle](green-modele.txt) · [Qualification frontend](qualification-frontend.txt)
- **Playwright.** 14 routes avec contenu et HTTP 200, 116 sélections de rejeu sur les quatre résolutions, et 10 groupes de vérifications réussis. Les quatre phases de blocage, le passage FR/EN, le clavier, les échanges entre vues, le plein écran, la pause, la vitesse, le mouvement réduit et le reflow sont exercés. Zéro erreur JS/console, valeur `[object Object]` ou tentative externe dans le parcours enregistré. L’interception du navigateur n’autorise que les serveurs loopback de la recette. [Résultats bruts](navigateur.json)
- **Contrastes.** axe-core 4.10.3 ne rapporte aucune violation dans les sept vérifications WCAG automatisées. Il laisse des paires à examiner manuellement, notamment sur fonds dégradés. Les contrôles automatisés et la revue visuelle ne constituent pas une certification WCAG.
- **Hors ligne.** Les ressources d’exécution sont servies localement et le rejeu n’ajoute aucune requête, même locale. Aucun scénario moteur, campagne ou trafic vers une cible réelle n’a été exécuté. Paquet transférable, installation depuis ce paquet et mesures d’exploitation dans la VM de référence **NON_EXÉCUTÉS**.

## Mesures comparatives

Chrome 156 headless sur l’hôte Debian 13, i7-1065G7, huit processeurs logiques, environ 15 Gio visibles. Viewport 1920 × 1080, DPR 1, serveurs Vite loopback, sans limitation CPU ajoutée. Les scénarios détecté et bloqué sont sélectionnés successivement dans chaque version. Trois fenêtres d’environ 2,1 s après chauffe ont été échantillonnées par parcours. Pour le rejeu D5 ×4, la charge est distincte. Le temps de disponibilité initial est une observation par parcours. La latence d’action inclut Playwright et l’attente du premier callback rAF. Le CPU agrège les processus de rendu Chrome, le tas ne représente qu’une partie de la mémoire navigateur.

Consulter la [liste des mesures et des ressources](mesures.md) et les [données CDP/rAF brutes](navigateur.json). La VM de référence reste **NON_EXÉCUTÉE**. Les mesures de l’hôte se rapportent uniquement à cette prévisualisation.

## Fichiers et décision

| Zone | Fichiers |
|---|---|
| Contrat, projections, fixtures | [studioJourney.ts](../../../src/frontend/src/lib/studioJourney.ts) |
| Route et navigation | [InvestigationStudio.tsx](../../../src/frontend/src/routes/InvestigationStudio.tsx), [App.tsx](../../../src/frontend/src/App.tsx), [Investigation.tsx](../../../src/frontend/src/routes/Investigation.tsx) |
| Visuels, preuve et événements | [Topologie](../../../src/frontend/src/components/studio/StudioTopology.tsx), [Chronologie et graphe](../../../src/frontend/src/components/studio/StudioTimeline.tsx), [Inspecteur](../../../src/frontend/src/components/studio/StudioInspector.tsx), [Textes](../../../src/frontend/src/components/studio/studioText.ts), [Styles](../../../src/frontend/src/routes/InvestigationStudio.css) |
| Correctifs historique | [RequestJourney.tsx](../../../src/frontend/src/components/app/RequestJourney.tsx), [journey.ts](../../../src/frontend/src/lib/journey.ts) |
| Tests | [Contrat](../../../src/frontend/src/test/StudioJourney.test.ts), [Inspecteur](../../../src/frontend/src/test/StudioInspector.test.tsx), [Historique](../../../src/frontend/src/test/LegacyInvestigation.test.tsx), [Qualification navigateur](../../../src/frontend/scripts/qualify-studio.mjs) |

Le modèle et ses tests ont été traités avant la prévisualisation. L’écriture des RED a précédé l’implémentation pour permettre une comparaison observable. Au premier essai, la topologie historique sous React Flow cadrait les nœuds, ce qui laissait la courbe de réponse hors cadre dans la mesure de l’audit. Pour la scène D5, la comparaison a porté sur ces mêmes quatre formats et sur l’inclusion du trajet complet dans la scène. L’approche SVG/HTML regroupe la géométrie, les socles et l’arrêt dans un seul repère et garde les cartouches de face. React Flow reste utile pour le graphe causal qui doit zoomer et se déplacer. Un cadrage React Flow spécifique à la topologie pourrait aussi prendre en compte toutes les extrémités, avec un travail de couches et de recalage supplémentaires.

**Recommandation.** Soumettre la prévisualisation et la comparaison de rendu à la recette humaine. Conserver React Flow pour le graphe causal et retenir la topologie SVG/HTML si la revue visuelle confirme la direction. La bascule définitive, T-01-I et la sortie C-01 demandent des décisions explicites.
