# Relais Codex → Claude Code — LOT-06 local

## Référence

Branche locale `lot-05`, base `6be469a`, modifications non commitées dans le worktree partagé. Le périmètre de cet avis est la livraison locale ci-dessous. Le déploiement et la qualification VM restent soumis à C-05.

## Mission de revue

Rendre un avis CI-04 en lecture seule sur le socle livré et préciser les éléments hors preuve. Vérifier la préservation des données LOT-05, la cohérence migration/ORM, les invariants des métriques et l'échappement des rapports.

- **T-06-A.** Migration `0a1b2c3d4e5f` et modèles SQLAlchemy pour les champs normalisés, les métriques nullables avec motif et le curseur par flux. Le downgrade refuse les métriques nulles que LOT-05 ne peut représenter.
- **T-06-C partiel.** `save_batch` prépare la persistance atomique de données déjà normalisées et du curseur dans une session existante. Examiner ce contrat avant de le raccorder à un producteur.
- **T-06-D/G.** Moteur de métriques et rapports testés avec des observations et un dépôt synthétiques. Les modèles et tests ne déclenchent aucune expérimentation.

## État de vérification

```bash
PYTHONPATH=src src/.venv/bin/python -m pytest -q tests/lot06 tests/integration/test_migrations.py tests/architecture
```

28 tests passent. Les preuves couvrent notamment une base vierge et la conservation d’une ligne LOT-05 lors de la migration.

## Travail restant

L’intégration des adaptateurs et du collecteur, le rattachement effectif des observations aux runs, la finalisation et la réconciliation des curseurs, les endpoints, la rétention et la qualification restent ouverts. Un test local vérifie le rollback conjoint lorsque l’écriture d’un événement échoue. C-06 reste ouvert.

## Retour de revue

Claude a validé le socle local avec quatre corrections mineures. La couverture inclut désormais la présence du curseur après migration, le refus du downgrade en présence d’une métrique nulle et les deux incohérences entre compteur et motif de perte. Le marqueur synthétique du rapport est documenté. La suite locale compte 31 tests PASS.

Claude Code a ensuite attesté CI-04 sur le commit `854930e`, après confirmation des quatre corrections et des 31 tests PASS. Le verdict couvre le socle local. La qualification C-06 reste ouverte.

## Livraison suivante — restitution T-06-E partielle

Base `854930e`, diff local. Revue en lecture seule de `src/backend/api/routers/observability.py`, du raccordement dans `src/backend/main.py` et de `tests/lot06/test_observability_api.py`. Vérifier le refus d’inférer un blocage à partir d’un statut HTTP, la pagination des verdicts et la cohérence de la complétude entre endpoints. Les trois routes livrées sont les verdicts, métriques et complétude par run. La suite du diff ajoute les lectures des événements et des observations liés explicitement à un run et les verdicts de comparabilité A↔B, A↔C et B↔C. La migration 1b2c3d4e5f60 laisse les exécutions historiques sans lien. Vérifier le cloisonnement des lectures et l’absence de données brutes dans les réponses. Le peuplement de ce lien par la collecte et les comparaisons chiffrées restent ouverts.

## Suite locale — calcul et garde-fous

Le diff ajoute le surcoût médian sur paires non ambiguës de même scénario, décision et statut HTTP. La réconciliation enregistre un dernier lot masqué et n’acquitte sa fin qu’avec confirmation explicite de la source. La rétention produit un plan de candidats et préserve toute donnée dont la protection est inconnue. Vérifier ces invariants sur fixtures. Le raccordement au producteur réel, la reprise automatique, l’application de la rétention et la qualification VM restent ouverts.

## Réponse à la revue CI-04 des garde-fous

Les quatre points de couverture demandés sont traités. Le test HTTP vérifie un surcoût A/C de 50 % sur deux snapshots compatibles et une paire admissible. La réconciliation rejette un événement rattaché dont le marqueur de masquage est absent. La rétention rejette une date de référence sans fuseau et préserve un enregistrement dont l’horodatage est sans fuseau. La suite locale compte 38 tests PASS.
