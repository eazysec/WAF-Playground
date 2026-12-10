# Architecture proposée — ports et adaptateurs
Core : registre des capacités, catalogue de scénarios, orchestration, évaluation, métriques, rapports. API FastAPI et CLI Typer proposées ; frontend React/TypeScript ; SQLite avec SQLAlchemy/Alembic ; runner HTTPX et transport spécialisé si nécessaire ; collecteur indépendant. Aucun import de moteur WAF dans le Core. Les adaptateurs tiers sont des processus/conteneurs isolés, contrat RPC versionné ; aucun chargement automatique de code tiers. Le SDK Python est un client facultatif du contrat, pas une contrainte de langage. Monorepo proposé : core/, adapter-sdk/, adapters/{no-waf,generic-http,modsecurity-crs,template}/, targets/{playground-target,juice-shop}/, scenarios/, runner/, collector/, backend/, frontend/, cli/, infrastructure/, tests/, docs/. SQLite fichier local, pas un service réseau. Les services communiquent via API et volumes à droits minimaux.

```mermaid
flowchart TD
 UI[UI / CLI] --> API[API / Core]
 API --> SDK[Contrat adaptateur]
 API --> R[Runner]
 SDK --> W[WAF sélectionné]
 R --> W --> T[Cible instrumentée]
 R --> B[Baseline contrôlée] --> T
 W --> C[Collecteur]
 T --> C
 R --> C
 C --> E[Évaluation / métriques]
 E --> API
```
Le schéma représente les flux logiques, pas les autorisations réseau. Baseline sur instance cible séparée et état identique ; pas de chemin direct runner vers cible protégée. Coraza candidat au second moteur ; test de conformité et intégration réelle nécessaires pour démontrer l'agnosticisme. Le mode générique ne suffit pas. SaaS incompatibles avec isolation stricte. WAF commerciaux seulement si licence et déploiement local compatibles.
