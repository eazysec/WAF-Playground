# REX LOT-02 — API FastAPI, SQLite, Alembic, CLI Typer

## Anomalies rencontrées et résolues

- `Real` → `Float` dans SQLAlchemy 2.0 : changement d'API silencieux entre versions ; toutes les dépendances auraient dû être épinglées dès LOT-00.
- Click épinglé à 8.1.8 : l'incompatibilité entre Typer 0.15.1 et Click ≥ 8.2 n'est pas documentée upstream et n'a été détectée que par les tests d'intégration.
- Restauration WAL-safe : le rename doit précéder la suppression des fichiers WAL/SHM ; l'ordre est documenté dans le code, pas seulement dans les tests.

## Décisions révisées en cours de lot

- T-02-J (qualification bundle Python offline dans VM Ubuntu 24.04) différé à LOT-09 : `pip --target` a été utilisé à la place de venv, absent sur la VM.

## Points de vigilance pour les lots suivants

- Épingler toutes les dépendances (y compris les dépendances transitives critiques) dès le début du lot, pas en réaction à une incompatibilité.
