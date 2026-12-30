# Learning Lab — WAF Playground

Patrimoine pédagogique du WAF Playground : ateliers pratiques, parcours de formation et futurs challenges CTF.

## Principe d'organisation

Les ateliers (`workshops/`) réutilisent les scénarios techniques par identifiant stable (ex. `WAF-NORM-001`). Aucune duplication des requêtes, fixtures ou configurations. Le moteur technique (backend, WAF, cible) fonctionne indépendamment de ce dossier : une modification pédagogique ne modifie ni le code métier ni les images Docker.

Dépendance unidirectionnelle : `learning/` consomme les capacités déclarées du moteur, le moteur ignore `learning/`.

## Statuts

| Statut | Signification |
|--------|--------------|
| `PLANNED` | Identifié dans le catalogue, non rédigé |
| `DRAFT` | Rédaction en cours, prérequis partiellement disponibles |
| `READY` | Complet, prérequis disponibles, qualification pédagogique non encore effectuée |
| `QUALIFIED` | Exécuté et vérifié sur le lab réel, preuves datées disponibles |
| `TO_REVALIDATE` | Impacté par une évolution technique ou pédagogique significative |

La qualification d'un lot technique ne constitue pas automatiquement la qualification d'un atelier. Un atelier n'est QUALIFIED qu'après exécution réelle en contexte pédagogique avec preuves.

## Catalogue

| ID | Titre | Statut | Lot minimum | Niveau |
|----|-------|--------|-------------|--------|
| W-01 | Découverte du laboratoire et de son isolation | READY | LOT-00 | 1/5 |
| W-02 | Comprendre le parcours d'une requête HTTP | DRAFT | LOT-04 | 2/5 |
| W-03 | Découverte des modes applicatifs de la cible | READY | LOT-03 | 1/5 |
| W-04 | Fonctionnement et décisions d'un WAF | PLANNED | LOT-04 | 2/5 |
| W-05 | OWASP CRS et normalisation | PLANNED | LOT-05 | 3/5 |
| W-06 | Faux positifs et faux négatifs | PLANNED | LOT-05 | 3/5 |
| W-07 | Investigation et corrélation | READY | LOT-07 | 3/5 |
| W-08 | Configuration, exclusions et tuning | READY | LOT-08 | 3/5 |
| W-09 | Comparaison A/B/C et benchmark multi-WAF | READY | LOT-05 | 4/5 |
| W-10 | Sauvegarde, restauration et reset pédagogique | PLANNED | LOT-05 | 3/5 |
| W-11 | Diagnostic et résolution de problèmes | PLANNED | LOT-07 | 4/5 |
| W-11-01 | Fuzzer SQLi — Sniper | PLANNED | LOT-11 | 3/5 |
| W-11-02 | Bypass par encodage | PLANNED | LOT-11 | 3/5 |
| W-11-03 | Comparaison niveaux de paranoïa | PLANNED | LOT-11 | 2/5 |
| W-12 | Intégration d'une nouvelle cible — WebGoat | DRAFT | LOT-14 | 3/5 |
| CTF-01 | Futurs challenges offensifs et défensifs | PLANNED | LOT-09+ V2 | 5/5 |

Ce catalogue est une base évolutive. Les dépendances par lot sont indicatives ; un atelier peut être rédigé avant la qualification de son lot minimum si son statut est explicite.

## Modalités d'utilisation

Un même atelier peut être utilisé selon plusieurs modalités. Consulter la section **Déroulement** de chaque atelier pour les adaptations.

| Modalité | Description |
|----------|-------------|
| **Guidée** | Formateur accompagne chaque étape |
| **Semi-guidée** | Consignes disponibles, indices débloquables à la demande |
| **Autonome** | Apprenant travaille seul avec l'atelier complet |
| **Évaluation** | Critères de réussite vérifiés, section correction masquée par le formateur |
| **CTF** *(futur V2)* | Scoring, challenges chronométrés — non implémenté |

Les corrections pédagogiques sont publiques dans ce dépôt. Une évaluation formelle nécessite une organisation externe par le formateur.

## Parcours suggérés

**Parcours Découverte** (niveaux 1-2, LOT-00 à LOT-04) :
W-01 → W-02 → W-03 → W-04

**Parcours Analyste** (niveaux 2-4, LOT-05 à LOT-07) :
W-04 → W-05 → W-06 → W-07

**Parcours Expert** (niveaux 3-5, LOT-05 à LOT-08) :
W-05 → W-09 → W-08 → W-11

Les parcours seront enrichis et formalisés au fur et à mesure de la qualification des ateliers.

## Validation automatisée

Le script `infra/checks/check_learning_independence.sh` vérifie que le moteur technique ne dépend pas de `learning/` (3 contrôles : src/, Dockerfiles, Compose). À intégrer au check de non-régression de chaque lot dès LOT-04.

Futures validations à prévoir dans les lots concernés (non implémentées) :
- Conformité des métadonnées et unicité des identifiants d'ateliers.
- Résolution des références de scénarios (identifiant YAML existant dans le catalogue).
- Cohérence des dépendances de lot (lot_minimum ≤ lot courant qualifié).

Ces contrôles sont proportionnés à la maturité du projet et ne justifient pas de nouvelle infrastructure maintenant.

## Gouvernance

Avant la clôture de chaque lot technique, les ateliers concernés sont enrichis ou actualisés. Voir `WAF-Playground-Specifications/AGENTS.md` — section Gouvernance pédagogique par lot.

Une évolution pédagogique nécessitant une nouvelle capacité technique est identifiée comme demande fonctionnelle distincte, non comme modification du moteur.

## Références

- Spécification feature : `WAF-Playground-Specifications/docs/features/LEARNING.md`
- Scénarios techniques (seeds) : `WAF-Playground-Specifications/docs/scenarios/`
- Modèle d'atelier : `learning/MODEL.md`
