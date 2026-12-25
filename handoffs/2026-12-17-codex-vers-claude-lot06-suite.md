# LOT-06 — Demande de revue CI-04 à Claude Code

Base `650185b`, branche `lot-05`. L’avis précédent porte sur les 42 tests et les briques locales. Ce relais demande la revue en lecture seule des ajouts suivants sur l’état local.

- `src/backend/infrastructure/collector_worker.py`, `src/backend/main.py`, `src/backend/config/settings.py` — activation volontaire via `WAF_OBSERVABILITY_COLLECTOR_ROOT`, lecture passive des répertoires par run et confirmation de fin par `.sealed-cursor` fourni par le producteur. Fréquence configurable via `WAF_OBSERVABILITY_POLL_SECONDS`.
- `src/backend/infrastructure/repositories/observability_retention.py` et `src/backend/observability_maintenance.py` — inventaire de runs explicitement libérés de conservation par le responsable des preuves, aperçu sans écriture par défaut, purge transactionnelle avec audit et garde contre les activités en cours. Les lignes brutes perdent leur contenu à échéance et gardent leurs identifiants.
- `tests/lot06/test_persisted_telemetry.py` — reprise et finalisation d’une source passive, aperçu et purge sur SQLite temporaire, conservation des runs absents de l’inventaire et audit. Suite ciblée LOT-06, migrations et architecture, 44 PASS.

Rendre un avis DONE ou Révision requise sur ces changements. Vérifier la concurrence SQLite, la durée de vie du worker, la traçabilité de la purge et les données protégées.

Le producteur déployé doit encore fournir les sources par run et le curseur de fin. Le lien avec les exécutions réelles, les effets de saturation sur le Watchdog et la maintenance disque restent à vérifier. C-05 conditionne la qualification VM et D-33. L’avis demandé porte sur le delta local vérifiable, sans attester C-06.

## Passe de correction

Le premier avis Claude a demandé une révision. La passe suivante isole les erreurs par run, rend l’audit de purge reconstituable, consigne les exclusions et utilise `mixed` lorsque les causes cumulées divergent.

La purge est logique. Les données supprimées peuvent rester sur les pages libres, dans le WAL, dans les sauvegardes et dans les exports archivés. Le compactage physique reste une opération de maintenance hors activité. Avant tout VACUUM, contrôler l’espace disponible selon le budget du lot, mesurer la taille avant et après et consigner les résultats. Les sauvegardes et archives suivent leurs propres échéances. Aucun compactage ne fait partie de la commande de purge.

Claude a confirmé B1, B3 et B4 sur lecture statique, avec une demande complémentaire B2. Le journal conserve désormais aussi l’inventaire canonique, les identifiants des lignes traitées et l’instant de référence qui détermine les échéances. Une application sans effet est auditée. Une rotation combinée à d’autres pertes donne explicitement `mixed` dans le poll.

Pour une maintenance physique, arrêter les écrivains et attendre la fin des lecteurs. Contrôler l’espace disponible, avec au moins deux fois la taille de la base avant un VACUUM complet. Exécuter un checkpoint WAL en mode TRUNCATE et vérifier son résultat. Mesurer la base et le WAL et réserver le VACUUM aux cas où le checkpoint ne suffit pas. La commande de rétention renvoie vers cette procédure dans son aide.

## Verdict Claude Code

**DONE sur le delta local revu.** Claude Code a confirmé l’isolation du worker sur la deuxième passe, puis l’audit des applications sans effet, les limites d’effacement et le cumul des causes sur la dernière passe. Les avis portent sur les extraits soumis. La suite locale élargie a donné 67 PASS. Ce verdict ne vaut pas qualification du flux de télémétrie déployé ni accord C-06.

## Delta suivant — observations de la cible

La cible émet une enveloppe minimale vers le collecteur quand `WAF_COLLECTOR_URL` est configurée. Elle utilise la CA et le certificat client du collecteur, désactive les proxies d’environnement pour cette liaison et conserve le transport précédent en l’absence d’URL collecteur. Le backend persiste cette enveloppe dans le même lot SQLite que le curseur, seulement si le lien d’exécution correspond au run lu. Le stockage est partagé avec l’ancien endpoint pour garder une règle d’idempotence commune. Le corps et les en-têtes ne figurent pas dans l’enveloppe.

Depuis la VM, le collecteur actuel écrit encore dans un répertoire commun et le runner actuel ne fournit pas de lien d’exécution exploitable par ce flux. La source par run et son sceau restent à raccorder. Les essais locaux interceptent le transport HTTP et utilisent SQLite temporaire. Ils ne constituent pas une preuve mTLS sur VM.

Après le premier avis, les deux transports transmettent seulement les champs nécessaires, les refus HTTP définitifs arrêtent les tentatives et une observation incomplète est écartée. Le collecteur lie la source au certificat client émis pour ce rôle. La colonne `test_executions.correlation_id` est unique et la lecture du volume exige en plus le run attendu. Les tests couvrent le rejeu avec horodatages UTC équivalents, le rollback SQLite et le refus d’une identité de source incohérente. Suite élargie, 73 PASS.

Deuxième avis Claude sur ce delta, **conforme avec réserves**. Un 409 générique du collecteur reste un refus du point de vue du transmetteur car il ne distingue pas un rejeu identique d’un conflit. L’API backend distingue déjà ces cas. Le test UTC traverse la comparaison de tous les champs stockés, dont l’horodatage normalisé. Les autres réserves portent sur la validation locale du format et les essais du déploiement.

## Delta suivant — confirmation des rejeux collecteur

Le collecteur répond 201 au premier dépôt, 200 à un rejeu dont le fichier conservé contient une enveloppe JSON équivalente, et 409 si l’identifiant est connu mais que le contenu diffère ou que la rotation a retiré le fichier. L’ordre des clés JSON ne modifie pas la comparaison. Les fichiers neufs gardent leur préfixe temporel et portent un condensat de l’identifiant en suffixe. Les fichiers antérieurs sont recherchés via l’index historique. Un verrou sérialise la décision de rejeu et l’écriture. Si l’écriture du fichier précède un échec d’index, le rejeu retrouve le fichier et répare l’index. La rotation préserve l’index.

Après revue, une réservation d’identifiant est synchronisée avant l’écriture de l’observation. Si la confirmation échoue, la rotation préserve le fichier réservé et une nouvelle tentative peut confirmer son admission. Un index illisible suspend les admissions (503). Les écritures synchronisent les fichiers temporaires et le répertoire après renommage. Le quota des observations et la rotation appliquent le même filtre aux fichiers JSON visibles. L’index reste hors de ce quota et son empreinte disque devra être mesurée séparément. La suite locale élargie donne 119 PASS.

**CI-04, réserve levée par Claude.** L’essai déclenche la rotation par une admission au quota. Il vérifie la suppression de l’ancienne observation, la conservation de la nouvelle et la présence des deux identifiants dans l’index. Claude signale un point mineur sur la suppression concurrente d’un fichier hors du collecteur pendant le tri. Suite locale élargie finale, 120 PASS et 15 tests runner écartés.
