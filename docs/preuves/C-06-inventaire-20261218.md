# C-06 — Inventaire des preuves au 18 décembre 2026

Revue F22 du worktree `lot-05`, sur la base `650185b`, avec les changements locaux présents lors de la reprise. Environnement Linux x86_64, Python 3.13.5, SQLite 3.46.1. Les avis CI-04 existants portent sur leurs extraits. La présente preuve porte sur la suite locale et les vérifications documentaires décrites ci-dessous.

C-05 est accordé depuis le 18 décembre. L’arbitrage de reprise confirme le journal opérationnel et lève l’écart avec le relais antérieur. La recette de référence, sur `d7d1b08`, compte 40 PASS, 0 FAIL et 3 INDÉTERMINÉS acceptés. C-06 demeure ouvert. Le tableau ci-dessous décrit l’inventaire initial. [Journal opérationnel](../../PROGRESS.md#étape-54--lot-05--accord-c-05-18122026) · [Preuve VM LOT-05](../../WAF-Playground-Specifications/docs/preuves/lot-05-g14-5-c4c8-20261216.md) · [Reprise après arbitrage](T-06-arbitrage-20261218.md)

## Régression locale

Le premier appel avec la boucle `asyncio` par défaut s’est bloqué à l’entrée dans le `TestClient` Starlette. Une sonde du portail AnyIO a confirmé son fonctionnement avec `uvloop`, déjà installé. Le rejeu utilise ce changement uniquement dans le processus de test.

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src src/.venv/bin/python -c \
  'import sys, pytest, uvloop; uvloop.install(); raise SystemExit(pytest.main(sys.argv[1:]))' \
  -q -rs -p no:cacheprovider --disable-warnings -o faulthandler_timeout=18 \
  tests/lot06 tests/integration tests/architecture tests/target/test_collector_transmission.py \
  tests/lot04/test_tdd_lot04.py tests/lot04/test_watchdog_guest.py \
  tests/lot05/test_watchdog_conjoint.py -k 'not TestRunner' --tb=short
git diff --check
```

Pytest a renvoyé 0 avec **252 PASS, 4 ignorés (`requires_vm`) et 15 écartés par le filtre du runner**. La suite sélectionnée comporte 256 tests. Cette session a utilisé des fixtures locales. Aucune campagne, opération sur la VM ou nouvelle revue par SHA n’a été lancée. `git diff --check` a renvoyé 0.

Une inspection supplémentaire a appliqué `alembic upgrade head` sur une base SQLite temporaire. `sqlalchemy.inspect(engine).get_check_constraints()` a retourné `[]` pour `normalized_events` et `metric_value IS NOT NULL OR na_reason IS NOT NULL` pour `metric_results`. Des appels directs à `events(None)` ont confirmé `UnsupportedOperationError` avec les motifs `no_waf` et `unknown_adapter`.

Des vérifications directes hors du décompte pytest ont complété trois critères. `evaluate_run()` a reçu quatre entrées synthétiques pour vérifier trois motifs d’exclusion distincts et le décompte de couverture `incomplete`. `verdict()` a donné `prevention_eligibility=unknown` pour une décision observée avec mode inconnu. Sur une base SQLite temporaire, un déclencheur refusant l’insertion dans `audit_logs` a provoqué une `IntegrityError` à l’application de la purge et le contenu initial de l’événement a été conservé.

## Les 51 critères du README

Les numéros reprennent l’ordre du tableau normatif. **PASS local** désigne un résultat limité aux données synthétiques, bases temporaires ou inspections indiquées. **Partiel** désigne une preuve disponible pour une partie du critère. **Écart** désigne une divergence constatée entre le code ou les textes. [Critères C-06](../../WAF-Playground-Specifications/docs/development/lots/LOT-06/README.md#critère-c-06)

| Nº | Critère | Constat et preuve |
|---|---|---|
| 1 | T-06-A, `normalized_events` | **Écart.** Les dix colonnes sont présentes. La migration ne crée aucun `CHECK` sur cette table alors que C-06 l’exige. Le détail de T-06-A liste les valeurs admises sans préciser les contraintes SQL attendues. |
| 2 | T-06-A, `metric_results` | **PASS local.** La migration ajoute les quatre colonnes. `test_lot06_migration_preserves_existing_metrics` vérifie le rejet d’une valeur nulle sans motif et l’acceptation avec motif. |
| 3 | T-06-A, conservation LOT-05 | **PASS local.** La migration préserve une métrique LOT-05 et le scénario de migration d’une observation héritée vérifie aussi l’intégrité des références. |
| 4 | T-06-A, curseur atomique et finalisation | **PASS local.** `test_failed_event_rolls_back_cursor_and_events_together`, `test_target_observation_rolls_back_when_cursor_cannot_advance` et `test_collector_finalizes_only_when_terminal_source_seal_matches`. |
| 5 | T-06-A, handler d’observations | **PASS local** pour la persistance activée par `WAF_PERSIST_TARGET_OBSERVATIONS=1`. `test_observation_retries_export_and_conflicts`. Le handler testé persiste des observations cible. L’émission et la classification des observations du runner restent à démontrer. |
| 6 | T-06-B, lecture depuis le curseur | **PASS local** sur enveloppes synthétiques ModSecurity et Coraza. `test_passive_worker_resumes_and_finalizes_from_a_producer_seal` et `test_collector_resumes_after_size_limit_and_stores_only_minimized_data`. |
| 7 | T-06-B, masquage et valeurs distinctes | **Partiel.** Les champs sensibles du témoin sont retirés avant persistance. Couverture à compléter sur les quatre cas `absent`, `invalid`, `unknown` et `not_applicable` et sur le parcours des données de production. |
| 8 | T-06-B, No-WAF | **Partiel.** L’exception `no_waf` est vérifiée directement et le moteur sait exclure une entrée synthétique `unsupported`. La transformation automatique de l’exception en résultat exposé reste à démontrer. |
| 9 | T-06-B, Generic | **Écart documentaire.** Le SDK lève `UnsupportedOperationError(reason="unknown_adapter")`, conformément au contrat T-06-B et à UC-OBS-002. Le tableau C-06 demande un itérateur vide. L’état `unknown` exposé reste à vérifier sur ce parcours. |
| 10 | T-06-C, lot et curseur atomiques | **PASS local.** Les tests de rollback du dépôt et des observations vérifient l’absence d’avancement partiel. |
| 11 | T-06-C, reprise sans doublon | **Partiel.** Reprise sur curseur SQLite persisté entre sessions et rejeu idempotent exercés localement. Un redémarrage du processus backend avec le flux réel reste à vérifier. |
| 12 | T-06-C, persistance des pertes | **Partiel.** `test_collector_resumes_after_size_limit_and_stores_only_minimized_data` relit le décompte depuis une nouvelle session. Reste le contrôle avec redémarrage du processus. |
| 13 | T-06-C, pertes signalées `partial` | **PASS local.** `test_run_restitution_keeps_inferred_blocks_and_incomplete_data_explicit` vérifie le décompte et la couverture dans l’API. |
| 14 | T-06-C, finalisation impossible | **Partiel.** Le gel à échéance donne `incomplete` sans observation et `partial` si une observation a été conservée, suivant l’arbitrage consigné dans `PROGRESS.md`. Le libellé C-06 ne mentionne que `incomplete`. |
| 15 | T-06-C, capacité non supportée | **Partiel.** `poll_collector` ne traduit pas `UnsupportedOperationError` et le worker sélectionne les adaptateurs ModSecurity et Coraza. La chaîne explicite vers la complétude `unknown` reste à vérifier. |
| 16 | T-06-C, rotation | **Partiel.** Reprise défensive et couverture `partial` démontrées localement. La rotation seule peut porter `rotation` avec un décompte minimal nul. Le cas mixte porte `mixed`. G26 reste à exécuter sur le flux réel. |
| 17 | T-06-C, réconciliation des terminaux au démarrage | **Partiel.** Le worker exerce le traitement borné et la suite vérifie le démarrage du worker après récupération. Le parcours complet avec redémarrage du backend reste à vérifier. |
| 18 | T-06-C, bail expiré | **PASS local.** `test_startup_interrupts_only_expired_leases_and_freezes_output` établit la transition persistée et le gel effectif de la collecte. |
| 19 | T-06-C, bail valide | **PASS local.** Le même test couvre les baux valides, à la borne et indéterminés. |
| 20 | T-06-C, rétrogradation depuis `complete` | **NON_EXÉCUTÉ.** La restitution ne produit actuellement aucun état `complete`. Le parcours de rétrogradation explicite reste à démontrer. |
| 21 | T-06-C, annulation | **Écart documentaire.** Le tableau C-06 demande une finalisation sans réconciliation. Le détail T-06-C exige une réconciliation bornée. Le worker traite `CANCELLED` comme terminal avec cette réconciliation. Le parcours d’annulation dédié reste à vérifier après harmonisation. |
| 22 | T-06-C, garantie de complétude | **Partiel.** Un sceau de position simple laisse la couverture `unknown`. La preuve positive de complétude de tous les producteurs reste à établir. |
| 23 | T-06-D, détection seule | **PASS local** sur matrice synthétique. Le mode attesté sur run réel est couvert par G21. |
| 24 | T-06-D, prévention, détection et passage | **PASS local.** `test_verdicts` établit TP en détection et FN en prévention sur l’entrée synthétique. |
| 25 | T-06-D, dénominateur nul | **PASS local.** Les tests des rapports, des matrices et de migration couvrent le ratio nul, son motif et ses effectifs. |
| 26 | T-06-D, HTTP 403 seul | **PASS local.** Le test de restitution préserve l’indétermination d’un blocage inféré. `test_indirect_correlation_uses_unique_request_and_ignores_technical_signals` couvre aussi les limites d’attribution. |
| 27 | T-06-D, distributions de latences | **PASS local.** `test_latency_buckets_and_simulation` vérifie le calcul par catégorie. |
| 28 | T-06-D, snapshots incohérents | **PASS local.** `test_comparison_requires_matching_snapshot_and_outcome` et les tests de comparaison API. |
| 29 | T-06-D, décomptes des exclusions | **PASS local.** `test_coverage_preserves_incomplete_rows_and_exclusions` et vérification directe des quatre statuts. |
| 30 | T-06-D, simulations séparées | **PASS local.** `test_latency_buckets_and_simulation` et `test_simulated_provenance_does_not_inflate_measured_latency`. |
| 31 | T-06-D, détection inconnue et blocage attesté | **PASS local.** `test_verdicts` vérifie l’exclusion de la matrice de détection et le TP en prévention. |
| 32 | T-06-D, mode WAF inconnu | **PASS local.** L’appel direct à `verdict()` avec `waf_mode=unknown` donne `prevention_eligibility=unknown`. |
| 33 | T-06-D, bénin détecté et autorisé | **PASS local.** `test_verdicts` établit FP en détection et TN en prévention. |
| 34 | T-06-E, absence de `raw_data` | **Partiel.** La suite vérifie la restitution de résultats et d’observations minimisés. La vérification transversale de toutes les surfaces après collecte réelle reste ouverte dans UC-OBS-006. |
| 35 | T-06-E, endpoints | **PASS local.** `test_observability_api.py` exerce les cinq endpoints du tableau sur fixtures. Le raccordement au flux réel reste couvert par G19–G22. |
| 36 | T-06-F, échec de persistance d’un run | **Partiel.** L’injection SQLite déclenche le verrou mémoire et les 503. Le test ne constate pas le statut `INTERRUPTED` du run après cet échec. La récupération distincte au redémarrage utilise une écriture lorsqu’elle interrompt les baux expirés. |
| 37 | T-06-F, disque et audit saturés | **NON_EXÉCUTÉ** de bout en bout. Le test local de santé et la sonde N2 simulée établissent des maillons séparés. G23 et G25 doivent démontrer l’état final et la mise en sécurité. |
| 38 | T-06-F, quota | **PASS local.** `test_quota_reports_pressure_and_blocks_campaign_creation` vérifie l’exposition de la pression et le refus. Le réglage des seuils reste lié au budget mesuré. |
| 39 | T-06-F, rétention protégée | **Partiel.** Le test préserve les runs exclus de l’inventaire opérateur. La purge ne consulte pas de marqueur de protection d’expérience. Le test réel G24 reste ouvert. |
| 40 | T-06-F, espace récupéré | **Partiel.** Sur base WAL temporaire, la taille SQLite diminue et le WAL est tronqué, avec audit. La hausse de l’espace disponible n’est pas vérifiée par l’assertion du test et reste à mesurer sur le volume de la pile. |
| 41 | T-06-F, audit obligatoire | **PASS local** pour la purge et le `VACUUM`. Un refus d’écriture de l’audit annule les mutations de purge dans la vérification directe et empêche le démarrage du `VACUUM` dans `test_offline_vacuum_refuses_an_unrecordable_attempt`. |
| 42 | T-06-F, espace insuffisant | **PASS local.** `test_offline_vacuum_refuses_active_runs_and_insufficient_space` confirme le refus avant l’audit de tentative. |
| 43 | T-06-G, HTML | **PASS local.** Les tests du rapport vérifient l’échappement, la restitution des simulations et les avertissements. Le document autonome est rendu avec du CSS en ligne. |
| 44 | T-06-G, JSON | **PASS local.** Les tests du rapport et la revue du format vérifient la version, la complétude et les champs selon la catégorie de métrique. |
| 45 | T-06-H, G19–G26 et G1–G18 | **NON_EXÉCUTÉ** sur la pile LOT-06. Les preuves individuelles figurent ci-dessous. |
| 46 | T-06-H, délais G25 | **NON_EXÉCUTÉ** sous charge et défaillance en VM pour les deux profils. |
| 47 | Frontière target-ASGI et collecteur | **Partiel.** Le mTLS cible–collecteur est vérifié entre images à partir d’un témoin, et D-45 isole les permissions du volume en VM. La chaîne du middleware de la cible déployée jusqu’à SQLite reste à démontrer. |
| 48 | T-06-F, D-33 | **NON_EXÉCUTÉ.** L’outil est testé localement. Il manque les relevés de N1 sur l’hôte et N2 dans l’invité pour Minimal et Recommandé. |
| 49 | Budgets tirés de mesures | **NON_EXÉCUTÉ.** D-33, consommation du backend et du collecteur, contention SQLite, WAL et coût de la maintenance restent sans mesures LOT-06 sur les profils requis. |
| 50 | Non-régression C-05 | **NON_EXÉCUTÉ** sur la pile LOT-06. Les preuves réelles du LOT-05 constituent la référence historique. |
| 51 | Accord humain C-06 | **En attente.** Aucun accord C-06 identifié. |

## Recette VM et qualification fonctionnelle

| Contrôle | Preuve restant à établir en VM |
|---|---|
| G19 | Attribuer une observation de production à l’exécution réelle et au résultat du run par corrélation directe. |
| G20 | Vérifier le recall de détection de la pile au moyen de verdicts vérifiables individuellement. |
| G21 | Attester le mode de détection seule côté producteur et vérifier l’éligibilité de prévention. |
| G22 | Vérifier le dénominateur nul et son motif via l’API de la pile. |
| G23 | Attester l’interruption sous saturation, la réception par N2 et les protections effectivement maintenues. |
| G24 | Vérifier les exclusions de rétention, l’audit et l’espace réellement récupéré hors activité. |
| G25 | Mesurer détection, réaction, mise en sécurité et état final pour chacune des sept défaillances prescrites et les deux profils. |
| G26 | Vérifier la réaction à une rotation réelle et l’avertissement de couverture dans les métriques et rapports. |

Les résultats D-45 qualifient les permissions du volume dans un essai ciblé, et les premiers essais inter-images qualifient le chemin mTLS sur témoins. Le producteur natif WAF, le rattachement au runner, le mode attesté et les confirmations de fin des producteurs restent ouverts. [Essais inter-images et D-45](T-06-images-20261217.md) · [Preuves locales antérieures](T-06-local-20261217.md#reprise-de-la-recette-globale)

Au titre de F26, UC-OBS-002 et UC-OBS-006 restent non qualifiés sur le parcours déployé. La fiche de domaine classe aussi UC-OBS-001 critique, tandis que l’index le classe haute. Les preuves disponibles pour cet UC couvrent des enveloppes témoins et la vérification ciblée de D-45. Les UC de restitution et de rapports disposent de tests locaux. La qualification globale et le passage des ateliers W-06, W-07 et W-09 à un usage fondé sur la collecte réelle restent ouverts. [UC d’observabilité](../../WAF-Playground-Specifications/docs/use-cases/UC-OBS.md) · [Index UC](../../WAF-Playground-Specifications/docs/use-cases/INDEX.md) · [Protocole F26](../../WAF-Playground-Specifications/docs/testing/FUNCTIONAL-QUALIFICATION.md#fq-08--intégration-aux-gates-c-xx)
