# LOT-03 — Cible maison
Statut : non commencé. Dépendances : LOT-02 validé (ordre proposé, ajustable après accord).
Objectif et périmètre : Modules déterministes, instrumentation, reset. Exclusions : fonctionnalités V2/V3, publication et tout changement hors périmètre approuvé.
Références : [document pertinent](../../../features/TARGETS.md), [sécurité](../../../security/SECURITY.md), [processus](../../DEVELOPMENT.md).
Risques : couplage, régression, isolation, preuves incomplètes ; préciser les risques spécifiques avant accord.
Plan proposé : revue des exigences et prérequis, tests RED, réalisation minimale GREEN, refactor, régression, documentation. Pour conception/infrastructure, documenter les limites du TDD et les vérifications manuelles.
Critère C-03 : réception corrélée, fixtures et reset reproductibles.
Test T-03 : vérifier le critère avec preuves datées et résultats réels ; détailler cas positifs/négatifs avant implémentation. Régression applicable et contrôles obligatoires de sécurité.
Livrables : artefacts du périmètre, tests, preuves, documentation, progression, rapport des risques résiduels. Sortie : tous critères vérifiés et accord humain explicite avant fusion et lot suivant. Aucun test exécuté.
