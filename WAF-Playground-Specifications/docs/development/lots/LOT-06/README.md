# LOT-06 — Observabilité
Statut : non commencé. Dépendances : LOT-05 validé (ordre proposé, ajustable après accord).
Objectif et périmètre : Corrélation, verdicts et métriques. Exclusions : fonctionnalités V2/V3, publication et tout changement hors périmètre approuvé.
Références : [document pertinent](../../../features/OBSERVABILITY.md), [sécurité](../../../security/SECURITY.md), [processus](../../DEVELOPMENT.md).
Risques : couplage, régression, isolation, preuves incomplètes ; préciser les risques spécifiques avant accord.
Plan proposé : revue des exigences et prérequis, tests RED, réalisation minimale GREEN, refactor, régression, documentation. Pour conception/infrastructure, documenter les limites du TDD et les vérifications manuelles.
Critère C-06 : 403 non suffisant, inconnus, dénominateurs et preuves.
Test T-06 : vérifier le critère avec preuves datées et résultats réels ; détailler cas positifs/négatifs avant implémentation. Régression applicable et contrôles obligatoires de sécurité.
Livrables : artefacts du périmètre, tests, preuves, documentation, progression, rapport des risques résiduels. Sortie : tous critères vérifiés et accord humain explicite avant fusion et lot suivant. Aucun test exécuté.

## Critères de maîtrise des ressources à planifier dans LOT-06

Ces critères seront détaillés lors de la rédaction du plan LOT-06, sur la base des mesures réelles LOT-05 :

- Croissance cumulative des observations HTTP (volume par campagne, par heure, sur profil Minimal).
- Rotation et rétention des logs observabilité : politique et vérification de son effectivité.
- Contention SQLite sous charge soutenue (observations + campagne active simultanées) : latences I/O mesurées.
- Comportement en cas de disque plein pendant l'écriture d'observations : fail-closed, aucune perte silencieuse.
- Maintien effectif des Watchdogs et protections pendant une phase de charge soutenue.
- Efficacité de la rétention : vérification que les données expirées sont effectivement supprimées sans biais sur les données actives.

Seuils et budgets à déduire des mesures LOT-05 (profils Minimal et Recommandé), non fixés arbitrairement.

## Impact pédagogique

LOT-06 débloque W-07 (Investigation et corrélation) : PLANNED → READY quand corrélation, verdicts et métriques sont qualifiés.
