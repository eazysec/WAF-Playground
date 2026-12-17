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
