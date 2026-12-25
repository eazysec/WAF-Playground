# LOT-06 — CI-04 du rattachement passif de télémétrie

Base locale après `650185b`, branche `lot-05`. Revue en lecture seule du delta d’association et d’import. Le delta ne change pas le runner, les campagnes ni le déploiement.

- La migration permet de rattacher une exécution directement à un run, en conservant les parents et les observations historiques. Elle prévoit un lien facultatif et unique vers un résultat de scénario. Le downgrade refuse les enregistrements que l’ancien schéma ne peut représenter.
- `PYTHONPATH=src python -m backend.observability_import <run_id> <inventaire.json> [--volume <volume>]` importe un inventaire de métadonnées passives issues d’une source de confiance. Chaque ligne contient `correlation_id`, `sequence_number`, `started_at` avec fuseau et, si vérifiable, `scenario_result_id`. Un conflit annule l’import des liens. Sur un volume partagé, l’inventaire est figé après le début de la lecture, le run doit être terminal et chaque appel lit un lot borné.
- Les métriques, les verdicts et les rapports réutilisent le moteur de corrélation sur des liens explicites de la base. Les événements observés, masqués et associés à un résultat précis peuvent établir une détection. Le mode de blocage reste inconnu faute de mesure vérifiée. La source partagée ne peut être scellée par ce lecteur.
- Vérification locale sur fixtures et SQLite temporaire, 123 PASS et 15 tests du runner écartés. Tests de migration aller-retour, conservation des observations historiques, rejet des requalifications, filtrage des runs et métriques/rapports sur résultat lié.

Rendre un avis CI-04 sur la migration, l’isolation des liens et la prudence de l’agrégation. La connexion automatique du runner au flux et un sceau émis par les producteurs restent ouverts. La qualification VM, les essais Watchdog, D-33 et C-06 sont hors de cet avis.

## Préparation D-33

`infra/checks/measure_watchdog_lot06.py` produit un relevé JSON Linux CPU, RSS et I/O pour un PID. Le lancer pour N1 sur l’hôte et N2 dans l’invité avec le même `--run-id`, le même `--profile`, la même durée et le même intervalle. Conserver les deux résultats, l’identité de la révision, le profil VM vérifié et les conditions du run. Refaire le protocole à l’identique sur Minimal puis Recommandé une fois C-05 accordé. La commande ne sélectionne aucun scénario et n’agit pas sur les processus. Le CPU est exprimé en secondes et en pourcentage d’un cœur. Le pic RSS est celui des échantillons. Les compteurs I/O sont ceux du processus, hors descendants. Des compteurs inaccessibles donnent `io_status=unavailable`. L’essai local de l’outil porte sur un processus Python, sans mesure D-33 qualifiante.

## Revues et preuves locales

Claude Code a rendu DONE sans réserve sur la lecture des sceaux, le filtrage des événements et leur contribution aux verdicts. Il a rendu DONE sur les migrations après confirmation qu’il s’agissait de deux fichiers distincts. L’import traduit désormais les conflits d’unicité en erreur métier et compare les horodatages comme des instants. Un test prouve l’annulation du lot en cas de conflit, puis le rejeu sous deux fuseaux équivalents.

Claude Code a rendu DONE sur le relevé D-33. Le relevé n’a été exécuté localement que sur un processus Python. Suite locale élargie finale, 127 PASS et 15 tests du runner écartés. Le contrôle `PRAGMA foreign_key_check` est vide sur la base de migration temporaire peuplée, avec observation héritée conservée.

Dernière passe CI-04, Claude a rendu DONE sur l’annulation du lot en cas de conflit et sur la comparaison d’horodatages normalisés. Il a retiré sa remarque sur les imports après lecture de l’en-tête du module de test. L’avis local sur les éléments soumis est clos. Le lot complet reste ouvert pour le flux de production et la qualification C-06.
