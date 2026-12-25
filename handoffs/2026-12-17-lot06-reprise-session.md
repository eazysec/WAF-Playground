# Reprise de session — WAF Playground · LOT-06 · F22

## Point de départ

Branche `lot-05`. HEAD `650185b`, dernier SHA déjà attesté. La suite du LOT-06 est dans le worktree et comprend des fichiers suivis modifiés et des fichiers non suivis. Les revues suivantes s’appliquent aux extraits locaux soumis, sans nouvelle attestation par SHA. Le worktree contient aussi des changements d’autres chantiers. Relire `AGENTS.md`, `PROGRESS.md` et le README LOT-06 avant de reprendre. Préserver les changements locaux existants.

## Acquis

- Collecte passive, observations HTTP minimisées, transport configuré mTLS, traitement atomique des lots et des curseurs, dédoublonnage du collecteur avec reprise après perte d’accusé.
- Import passif d’un inventaire de corrélations, rattachement explicite aux résultats, métriques, verdicts et rapports HTML/JSON. Une source partagée ne fournit pas de preuve de fin.
- Quota SQLite et purge logique hors activité, en aperçu par défaut, avec inventaire explicite et audit transactionnel. L’effacement physique et la charge réelle restent à établir.
- Au démarrage, interruption persistante des baux expirés vérifiables et gel de leur collecte. Une erreur SQLite critique pendant une opération sur un run pose un signal mémoire local au processus backend. La santé HTTP et les nouvelles réservations passent à 503. Le signal ne prouve ni la réception N2 ni l’arrêt des services.
- Outil Linux de relevé D-33 prêt. Essai local sur un processus Python uniquement.

## Dernière preuve locale

133 PASS et 15 tests du runner écartés. Aucune campagne ni recette VM lancée pour ce relevé.

```sh
PYTHONPATH=src src/.venv/bin/python -m pytest -q -p no:cacheprovider --disable-warnings \
  tests/lot06 tests/integration tests/architecture \
  tests/target/test_collector_transmission.py tests/lot04/test_tdd_lot04.py \
  -k 'not TestRunner' --tb=short
git diff --check
```

Claude Code a validé le dernier correctif local de traitement DBAPI et de maintien du 503 si le rollback échoue. Les décisions et limites sont détaillées dans les relais `2026-12-17-codex-vers-claude-lot06-suite.md`, `2026-12-17-codex-vers-claude-lot06-correlation.md` et `2026-12-17-codex-vers-claude-lot06-reprise.md`.

## Reste ouvert

- Le flux déployé doit fournir un lien documenté entre les exécutions réelles et les sources de télémétrie, puis une preuve de fin émise par les producteurs. Le mode WAF reste indéterminé sans preuve vérifiée.
- La propagation du signal de stockage à N2, les essais de défaillance, la maintenance physique SQLite, la qualification VM et les mesures D-33 Minimal et Recommandé restent à établir.
- C-05 est toujours ouvert dans le registre. Il conditionne le déploiement et la qualification VM du LOT-06. C-06 reste ouvert. Reprendre par l’inventaire des critères C-06 dans le README et vérifier les preuves avant de déclarer un critère satisfait.
