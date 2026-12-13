# Reprise Codex — revue indépendante du LOT‑02

## Mission et méthode

À la prochaine session, challenger les développements réellement livrés par Claude Code pour le LOT‑02 (API et données). Commencer par lire les instructions applicables, le plan LOT‑02, `PROGRESS.md` et le registre des fils. Examiner l’état Git, le diff, les contrats, les migrations et les tests. Recouper les déclarations avec le code et les preuves, puis rejouer les contrôles non destructifs utiles. Distinguer les défauts confirmés, les risques et les essais non exécutés. Une demande de revue autorise les inspections et tests applicables, et le périmètre des corrections dépendra de la demande de la nouvelle session.

Dans un périmètre approuvé, enchaîner de façon autonome diagnostic, corrections, tests, relances et preuves. Solliciter l’utilisateur pour les orientations, l’architecture structurante, les changements de périmètre et les contraintes de sécurité explicites. Traiter les améliorations non bloquantes par itérations. Garder le registre par lot comme détail des actions, `PROGRESS.md` comme synthèse et la mémoire du projet comme support des règles durables. Respecter le travail existant et la règle mono-agent. Éviter les réécritures sans bénéfice démontré.

## Repères utiles

- `PROGRESS.md` consigne désormais le LOT‑01 comme clôturé, les deux essais hors ligne F6 en VM comme PASS et F7/F8 comme accordés. Lors de la reprise, rattacher ces statuts aux preuves et vérifier le périmètre approuvé pour le LOT‑02. [Progression](../PROGRESS.md)
- Le Studio D5 de Codex se trouve sur `/investigation/studio`. Son rendu a été accepté. `/investigation` reste la vue historique. La bascule est suivie dans F9. Les exports statiques se trouvent dans `docs/design/mockups/Codex-UI/`. [Conception D5](../docs/design/studio-d5.md) · [Qualification](../docs/preuves/reprise-lot-01-d5-20261212/README.md)
- H‑3 reste INDÉTERMINÉ pour les règles nftables effectives. La présence d’un fichier n’établit pas l’application du filtrage. Ce point relève du chantier de sécurité distinct. Respecter le fail-closed avant toute campagne réelle et préserver les protections hôte/VM. [Anomalie H‑3](../WAF-Playground-Specifications/docs/security/H3-QUALIFICATION.md)
- Registre Claude indiqué dans la progression : `/home/merlin/audit/registre-fils-ouverts.md`. Pour une reprise inter-agent, se fier à la progression et aux preuves récentes si un ancien handoff décrit encore D5 comme une maquette HTML à reprendre.

## Points à vérifier au LOT‑02

Comparer l’API et le stockage livrés au périmètre et aux critères approuvés. Examiner en priorité la validation des entrées, les erreurs, les migrations et la conservation des données, la provenance et les états inconnus, l’indépendance vis-à-vis des moteurs WAF, les ressources hors ligne et le traitement des données sensibles. Vérifier les tests négatifs et la reproductibilité, y compris les différences entre résultats sur l’hôte et dans la VM. Classer les constats selon leur impact et les critères de sortie applicables.
