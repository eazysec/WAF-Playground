# LOT-05 — Essai conjoint Watchdog C4, C6 et C8 du 16 décembre 2026

| Référence | Valeur |
|---|---|
| Branche et HEAD | `lot-05`, `5d3afb1` |
| VM | `waf-playground`, UART 1 en mode serveur Unix |
| Source N1 sur l’hôte | Diff local, empreinte SHA-256 `5f4b043a62a8b2090830583e1d6cabad127e3e163b899b076af6f6045d27b8a4` |
| Source N2 utilisée dans l’invité | SHA-256 `2589529938204991edfcf788894554d1e74942b3d5a885889c44a352943d6813` |
| Journal invité | `/home/waf-user/f22-watchdog-review/events.jsonl` |
| Journal N1 sur l’hôte | `/tmp/watchdog-host.log` |

## Périmètre et résultats

Le contrôle `GV-1=FAIL` a été injecté à l’entrée du moteur N2. La machine à états, l’appel Docker, le transport série et l’arrêt de la VM ont réellement fonctionné. Les règles réseau ont été conservées. Le conteneur témoin utilisait une image Alpine déjà disponible, sans réseau ni volumes. Le run `242721bf-f0a0-4811-8f71-af24bf0653ea` était un enregistrement témoin `RUNNING` en base avec un résultat synthétique et aucun scénario exécuté. Le runner était arrêté pendant l’essai.

| Contrôle | Verdict | Constat |
|---|---|---|
| Q-WD-C4 | **FAIL sur l’essai avec injection** | N2 reçoit `GV-1=FAIL`. Le run et son expérience restent `RUNNING` après l’arrêt et le redémarrage de la VM. `completed_at` reste vide. |
| Q-WD-C6 | **PASS sur le dépassement du délai d’arrêt côté N2** | L’appel `docker stop` réel dépasse le budget de 5 s. Le témoin est encore actif quand N2 engage l’émission `FAILED`. N1 reçoit la trame et arrête la VM. |
| Q-WD-C8 | **Non exercé (`INDET` dans la recette)** | Le runner était arrêté et le témoin était inerte. La persistance du résultat synthétique après redémarrage est une observation distincte. |

## Montage du témoin C6

Le processus témoin ignorait explicitement `SIGTERM`. Voici la commande utilisée sur la VM, avec une image présente localement et sans réseau ni volumes.

```bash
docker run --pull never -d --name f22-c6-witness --network none \
  --label f22.watchdog.fixture=c6 alpine:latest \
  sh -c "trap '' TERM; while :; do sleep 60; done"
```

N2 était limité au label `f22.watchdog.fixture=c6`. Son appel `docker stop -t 10` a dépassé le délai de 5 s du client N2. Le témoin était toujours actif au moment de la vérification précédant le heartbeat `FAILED`. L’essai couvre l’escalade sur expiration de ce délai côté N2. Le retour final du démon Docker n’a pas été mesuré.

## Chronologie

| Événement | Heure UTC |
|---|---|
| Témoin en base `RUNNING`, un résultat partiel | `13:16:45.860348` |
| Injection `GV-1=FAIL` | `13:16:45.905246` |
| N2 journalise `Échec arrêt conteneur 6d65adaeb50d : Timeout (5.0s)` | `13:16:50.998557` |
| Cycle N2 terminé en `FAILED`, témoin Docker encore actif, run encore `RUNNING` | `13:16:51.172880` |
| N2 commence l’émission du heartbeat `FAILED`, séquence 1 | `13:16:51.190571` |
| N1 reçoit `FAILED` et déclenche l’arrêt | `13:16:52` |
| N1 confirme `poweroff` et VirtualBox rapporte la VM arrêtée | `13:16:53` |
| Après redémarrage, base relue avant intervention de nettoyage | `13:18:01.105762` |

Le cycle N2 a duré **5,136 s** jusqu’à la lecture de l’état. Le passage de l’injection à l’arrêt de la VM a pris **environ 7 s**, avec résolution à la seconde côté hôte.

Après la lecture de preuve, le run synthétique a été marqué `CANCELLED` pour la remise en service. Ce changement est manuel et postérieur à l’observation. Le conteneur témoin a été retiré et le runner relancé.

## Écart à traiter pour C4/C8

Le cycle N2 arrête les conteneurs et transmet l’état `FAILED`. Sur ce trajet, aucun appel à l’interruption du run n’a été observé. La route backend `POST /api/runs/{id}/interrupt` existe, mais sa présence ne permet pas de faire passer le run à `INTERRUPTED` lors d’un arrêt Watchdog. La prochaine preuve doit établir cette transition réelle, la conservation des résultats partiels et l’absence de reprise automatique.

Proposition soumise à arbitrage. Au déclenchement de la mise en sécurité, N1 signale l’incident au backend avant l’arrêt de la VM, avec un délai strictement borné. Le backend identifie les runs `RUNNING` de l’environnement et persiste leur interruption, l’état `needs-verification` et la trace d’audit dans une même transaction. L’arrêt de la VM reste obligatoire si l’alerte échoue. Comme le backend est dans la VM et peut déjà être indisponible, une trace durable de l’incident sur l’hôte doit permettre au backend, à la remise en service, de solder les runs interrompus avant toute nouvelle réservation. L’architecture reste à valider avant implémentation.

## Remise en service

Lors de la première remise en service, N2 a démarré avant la connexion de N1. N1 a lu trois blocs consécutifs décalés d’un octet et a arrêté la VM à `13:19:28` UTC. La première signature reçue était `\x00WA` au lieu de `WAF`. Cette observation relève de la remise en service et ne fait pas partie du verdict C6.

La VM a ensuite été redémarrée à `13:19:36` UTC. Après disponibilité de SSH et du socket VirtualBox, N1 s’est connecté à `13:20:36` UTC, avant le démarrage de N2. N1 a ensuite reçu trois heartbeats `HEALTHY` consécutifs, aux séquences 2, 3 et 4, à `13:20:46`, `13:20:56` et `13:21:09` UTC. VirtualBox indiquait la VM en marche à la fin de la vérification.

**Anomalie de démarrage à suivre séparément.** Le premier ordre de démarrage a conduit à un arrêt involontaire. La seconde tentative confirme que l’ordre N1 puis N2 fonctionne dans cet essai. L’origine de l’octet initial et le comportement de la connexion série dans les deux ordres restent à vérifier, en préservant la détection des trames invalides et le délai fail-closed.
