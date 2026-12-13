# Principes d’architecture et d’évolutivité

## ARC-01 — Orientation V1 proposée
Privilégier un monolithe modulaire pour API, services applicatifs et domaine métier, associé à des services expérimentaux indépendants. Cette orientation reste à confirmer par audit et ADR. Ne pas transformer chaque module en microservice. V1 et V2 restent mono-agent ; une éventuelle architecture multi-agent relève de V3 et d’un arbitrage distinct.

## ARC-02 — SOLID pragmatique
- S : responsabilités explicites et cohésion des modules.
- O : extension des intégrations WAF/cibles sans réécriture du cœur.
- L : implémentations substituables respectant les contrats et capacités déclarées.
- I : interfaces ciblées, sans imposer des capacités non disponibles.
- D : domaine dépendant d’abstractions ; infrastructure et adaptateurs implémentent les ports.
Appliquer également KISS, DRY et YAGNI ; éviter les abstractions spéculatives.

## ARC-03 — Frontières
Séparer présentation, API, services applicatifs, domaine, persistance, adaptateurs WAF, adaptateurs de cibles, runner, instrumentation et administration. Le domaine ne dépend pas de FastAPI, de Docker ni d’un moteur WAF particulier. La CLI réutilise les services applicatifs ou leurs contrats. Les composants expérimentaux ne partagent pas directement les repositories ou fichiers SQLite du cœur.

## ARC-04 — Contrats et données
Versionner les contrats intercomposants. Documenter propriétaires des données, schémas, erreurs, capacités, compatibilité et migrations. Préserver les conventions API approuvées. Distinguer observation, inférence, simulation et information inconnue. Préserver les preuves et identifiants de corrélation.

## ARC-05 — Évolution
Comparer monolithe modulaire, hybride et microservices selon sécurité, coût, ressources, testabilité et exploitation. N’extraire un service que si une frontière de confiance, un cycle de vie, un besoin de ressources ou une indépendance de déploiement le justifie. Documenter la transition et le retour arrière.

## Livrables
Diagrammes de contexte, composants, déploiement, flux de données et contrôle, frontières de confiance ; matrice de dépendances autorisées ; ADR des décisions structurantes. Les noms et chemins définitifs suivent l’organisation réelle du dépôt.
