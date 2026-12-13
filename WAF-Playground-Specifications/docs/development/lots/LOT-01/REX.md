# REX LOT-01 — UX/UI, frontend React/TypeScript, bundle offline

## Limites des check scripts

- Le check bundle offline passe même si les polices WOFF2 locales sont absentes : la police se charge silencieusement depuis le CDN en RUNTIME isolé, ce qui n'est pas détecté.
- La recette Orca et le parcours Tab ne sont pas exécutables sans session GUI interactive : différés à LOT-09.

## Anomalies rencontrées et résolues

- Node 20.20.0 avait été oublié dans le bundle offline initial ; il a été ajouté en cours de lot : toujours vérifier la cohérence complète du bundle avant l'accord de lot.

## Décisions révisées en cours de lot

- Le chunk Vite supérieur à 500 Ko a été signalé et différé à LOT-07 : non bloquant en V1, mais à traiter avant les campagnes.
- L'intégration des polices WOFF2 locales est différée à LOT-07.

## Points de vigilance pour les lots suivants

- Établir une checklist de cohérence bundle (binaires, assets, polices) et la valider avant chaque accord de lot.
