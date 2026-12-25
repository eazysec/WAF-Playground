# Relais CI-04 Codex → Claude Code — déduplication et reprise LOT-06

Branche `lot-05`. Base Git `650185b`. Le delta de revue est local dans le worktree. Les premiers appels CLI ont expiré. Un appel de Claude Code avec un extrait ciblé a rendu un avis sur la déduplication.

## Périmètre à vérifier

- `src/backend/infrastructure/repositories/collector_poll.py` détecte les conflits de réémission WAF sur l’exécution liée, le type et les données minimisées. Il conserve le premier événement et ajoute la perte au curseur dans la même transaction.
- `src/waf_sdk/collector_events.py` ouvre les enveloppes sans suivre les liens symboliques ni bloquer sur un tube. Le descripteur est contrôlé avant lecture.
- `src/backend/infrastructure/collector_worker.py` et `src/backend/api/routers/observability.py` distinguent la clôture du curseur à `T_reconcile` de la preuve de couverture. Vérifier la compatibilité avec les curseurs antérieurs et la réconciliation concurrente.
- `tests/lot06/test_persisted_telemetry.py` couvre notamment les conflits au sein d’un lot et entre lots, l’expiration avec et sans événement et l’ouverture des enveloppes.

Rendre un avis CI-04 avec verdict, références vérifiables et conditions de résolution. Préciser la révision relue et les éléments qui restent hors de l’avis.

## Vérification d’auteur

```sh
PYTHONPATH=src src/.venv/bin/python -m pytest -q -rs -p no:cacheprovider --disable-warnings \
  tests/lot06 tests/integration tests/architecture tests/target/test_collector_transmission.py \
  tests/lot04/test_watchdog_guest.py tests/lot05/test_watchdog_conjoint.py \
  tests/lot05/test_cli_orchestration.py --tb=short
git diff --check
```

202 PASS et 4 tests nécessitant une qualification VM. Les confirmations WAF et cible en production, les preuves VM et C-06 restent ouverts.

## Avis de Claude Code — Révision requise

Claude a relu l’extrait de `collector_poll.py` qui sélectionne, compare et déduplique un événement WAF. Il relève deux cas de faux conflit à traiter. Une réémission après anonymisation par la rétention peut rencontrer le marqueur `{"retention":"expired"}`. Deux objets JSON équivalents peuvent aussi produire des chaînes différentes selon l’ordre des clés. Il demande d’établir le comportement de la réingestion après rétention et de vérifier l’égalité à ordre de clés différent par des tests.

Claude a également demandé de confirmer que l’écriture et le flush des événements sont effectifs avant le lot suivant. Il a jugé cohérents la déduplication déterministe par UUID, le traitement des booléens pour le champ règle et le saut d’un doublon. Le relecteur a reçu un extrait et n’a vérifié ni le SHA du dépôt, ni les tests, ni le chemin complet de persistance et de rétention, ni la VM. La revue complète du périmètre CI-04 reste ouverte.

## Nouvelle passe Claude Code — DONE local sur la déduplication

La comparaison normalise l’ordre des clés JSON et distingue les types JSON. Si la rétention a effacé les données, le collecteur vérifie toujours l’identité liée et le type de l’événement. Il conserve le marqueur d’expiration sans restaurer le contenu disparu ni compter un conflit de contenu indémontrable.

Dans une copie temporaire, la comparaison textuelle historique reproduit deux échecs sur cinq tests. Sur le worktree corrigé, les cinq tests passent. Claude a rendu **DONE local** sur les extraits et résultats fournis pour cette révision. La régression élargie exécutée par l’auteur a donné 205 PASS et 4 tests VM ignorés. La passe de Claude ne couvre que la déduplication et ne constitue pas un verdict CI-04 global du LOT-06.
