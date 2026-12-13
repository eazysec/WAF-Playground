# Cyber Investigation Studio D5

La prévisualisation se trouve à `/investigation/studio`. Le lien de la route `/investigation` et le retour depuis le Studio permettent de comparer les expériences. Le [PNG officiel](cyber-investigation-studio-d5-reference.png) fait foi pour le rendu. Le [prototype HTML](mockups/d5-cyber-investigation-studio.html) et les [itérations antérieures archivées](../archives/2026-12-12/mockups) restent consultables.

## Composition et interactions

- En bureau, la scène et la chronologie occupent trois quarts de l’espace, l’inspecteur occupe le dernier quart. L’en-tête partage le contexte de la trace et le rejeu s’étend sous les deux panneaux.
- Le Runner, le WAF et la cible sont dessinés en SVG avec faces, volumes et socles. Les cartouches HTTP sont composés en HTML, de face. Les canaux continus et chevrons signalent un flux parcouru. Un trait discontinu et un libellé signalent un état futur, indéterminé ou interrompu. Le parcours sortant en cas de réponse interrompue garde la distinction entre rejet et atteinte de la cible.
- Les trois couloirs se lisent selon l’ordre séquentiel. Lorsqu’une étape est choisie, la scène, le graphe causal, l’inspecteur et le rejeu partagent le même identifiant d’événement. Les onglets d’inspection et de navigation permettent d’examiner les détails sans déplacer le curseur. Le passage à un autre scénario revient à la synthèse de la nouvelle trace.
- Les commandes de rejeu sont utilisables au clavier. Une fois la barre au focus, les flèches déplacent l’étape et Home/End vont aux bornes. Le plein écran restitue le focus à sa sortie. Le bouton d’animation et la préférence système ne suppriment aucun contenu d’inspection.
- Aux largeurs étroites, l’inspecteur s’empile, les cartouches de flux passent sous le visuel et les événements disposent d’une liste HTML. Les faits de la scène restent accessibles dans les cartes et l’inspecteur. La chronologie contient des libellés courts, tandis que le journal et les noms accessibles exposent les titres détaillés.

## Tokens locaux proposés

| Rôle | Valeur ou mécanisme |
|---|---|
| Fond et surfaces | `--d5-bg` #05111e, `--d5-panel` #0a192a, `--d5-raised` #10233a |
| Texte et séparations | `--d5-text` #f0f5ff, `--d5-muted` #a9bed7, bordures `--d5-line` #294663 et `--d5-line-strong` #406488 |
| Requête et verdicts | Cyan #63d3ff, blocage #ff8291, autorisation #8ae5b3, détection #ffcd72, incertitude #b7c8e0. Associer texte, forme ou contour à chaque état. |
| Typographie | Pile système hors ligne pour la lecture, monospace système pour méthode, URI, identifiants et extraits. |
| Profondeur | Gradients séparant les faces. Éclairage des socles et des canaux au service de l’orientation. |
| Interactions | Focus à contour cyan, sélection textuelle et visuelle, simulations explicitement identifiées. |

Le périmètre d’application de ces tokens est la prévisualisation. Les règles d’accessibilité de qualification reprennent WCAG 2.2 AA applicables, y compris le reflow et l’accessibilité au clavier. [Design system V1](design-system-v1.md) · [Preuves de qualification](../preuves/reprise-lot-01-d5-20261212/README.md)

## Données et choix de rendu

Le [modèle Studio](../../src/frontend/src/lib/studioJourney.ts) sépare résultat moteur, détection, décision, transmission, réception de cible, origine HTTP et éléments de preuve. Les fixtures sont des exemples simulés. Une observation dans le jeu de données qualifie le récit de cette simulation. Les durées de lecture sont uniquement des réglages d’interface. Aucun échange HTTP avec un moteur ou une cible n’est exécuté par le rejeu.

React Flow reste utilisé pour le graphe causal panoramique et pour la topologie historique. Pour la scène D5, un SVG à coordonnées maîtrisées associe équipements, zones et trajets. Le HTML fournit les cartouches et commandes. Cette approche a été comparée au cadrage du React Flow historique, dont le retour sort du viewport aux quatre résolutions. La prévisualisation sert à évaluer cette projection avant toute décision de bascule. [Comparaison et limites](../preuves/reprise-lot-01-d5-20261212/README.md)
