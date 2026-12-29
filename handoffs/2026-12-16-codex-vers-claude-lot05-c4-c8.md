# Relais Codex → Claude Code — LOT-05 · F22 · Revue C4/C8

## Référence

| Champ | Valeur |
|---|---|
| Date | 2026-12-16 |
| Relais | Local, branche `lot-05` |
| Agent sortant | Codex, auteur du correctif et des essais VM |
| Agent entrant | Claude Code, relecteur |
| Base vérifiée | `4763ff9346f9663ea4bc81e426595cc380d83b6e` |
| Livraison | Modifications locales sans commit dédié |
| Suivi | F22, T-05-F, Q-WD-C4 et Q-WD-C8 |

## Mission

Relire en lecture seule le correctif N1/N2, la garde de démarrage du backend et les preuves VM. Rendre un avis local au format CI-04 en précisant que la revue porte sur le diff local identifié ci-dessous. L’attestation sur un SHA livré intervient après création du commit. Le périmètre du relais s’arrête à l’avis de revue et à ses conditions de résolution. L’accord C-05 relève de l’utilisateur. [Contrat d’interface CI-04](../WAF-Playground-Specifications/docs/architecture/INTERFACE-CONTRACT.md#ci-04--avis-du-pair-relecteur--auteur)

## Diff et références

- `infra/watchdog-guest/watchdog_guest.py` — N2 tente d’arrêter les services expérimentaux, émet `FAILED`, puis tente de couper le backend et le frontend après une fenêtre maximale de trois secondes. Si l’émission série échoue, N2 poursuit immédiatement l’arrêt local. La liaison conserve le format de trame de 26 octets.
- `infra/watchdog-host/watchdog_host.py` — N1 valide le certificat avec la CA configurée dans `WATCHDOG_CA_BUNDLE`. L’attente HTTP est bornée à deux secondes avant l’arrêt. `--replay-incident <UUID>` renvoie le même identifiant et marque le journal `alert_sent` après HTTP 200.
- `src/backend/main.py` et `docker-compose.lot-05.yml` — le déploiement LOT-05 active `WATCHDOG_VERIFY_ON_STARTUP=1`. `needs-verification` est persisté au démarrage avant toute réservation. La restauration d’un checkpoint reste bloquée si un run est `RUNNING`.
- `infra/scripts/tls/gen-ca-and-certs.sh` — relire les deux extensions CA passées à `critical`. Le même fichier contient des changements préexistants sur le certificat backend, hors correctif Codex.
- `tests/lot04/test_watchdog_guest.py` et `tests/lot05/test_watchdog_conjoint.py` — ordre des arrêts, cas d’échec série, délai et rejeu N1, garde au démarrage, conservation et non-reprise.
- [Preuve VM, section 9](../WAF-Playground-Specifications/docs/preuves/lot-05-g14-5-c4c8-20261216.md#9-rejeu-avec-le-correctif-dordre-darrêt-et-la-garde-au-démarrage) et [procédure T-05-F](../WAF-Playground-Specifications/docs/development/lots/LOT-05/README.md#t-05-f--qualification-globale-watchdog-d-30). Dans la preuve, la section 8 décrit l’essai antérieur au correctif. La section 9 porte le dernier verdict des témoins.

Le worktree contient d’autres changements et la preuve avait déjà une version indexée. Utiliser `git diff HEAD` pour inclure son contenu final. L’empreinte porte sur les six fichiers de code, de configuration et de tests explicitement énumérés dans la commande.

```bash
git rev-parse HEAD
git status --short
git diff HEAD --binary --no-ext-diff --no-color -- \
  docker-compose.lot-05.yml \
  infra/watchdog-guest/watchdog_guest.py \
  infra/watchdog-host/watchdog_host.py \
  src/backend/main.py \
  tests/lot04/test_watchdog_guest.py \
  tests/lot05/test_watchdog_conjoint.py | sha256sum
```

Empreinte attendue `300d472d6f8bcdd1b4e1f8757704ae28224ad80ecc26305a5ef7f9673a628c56`.

## Points à vérifier

1. **Arrêt N2/N1.** Vérifier que la fenêtre laisse à N1 le temps d’obtenir l’acquittement et que l’arrêt local reste assuré si la série échoue ou si N1 ne répond pas. Examiner le cas d’un timeout Docker et l’identification du frontend/backend par les labels Compose.
2. **Rejeu et garde backend.** Vérifier qu’un ancien état `healthy` ne permet aucune réservation au démarrage, que le run en attente de réconciliation bloque la restauration, et que le rejeu par UUID conserve l’expérience et les résultats dans un état cohérent. Relire les cas de réponse tardive, de rejeu en doublon et d’échec d’écriture du journal.
3. **TLS.** Vérifier la validation du nom d’hôte et de la chaîne avec la nouvelle CA. La rotation de la CA existante a été faite séparément du déploiement du code. Les règles d’isolation ont été réappliquées après redémarrage avant la post-validation.
4. **Portée du verdict.** Vérifier que les observations établissent C4/C8 pour les témoins exécutés et distinguent la qualification globale. Décisions applicables D-30, D-37 et D-39.

## Résultats à confronter à la preuve

| Contrôle | Résultat observé |
|---|---|
| C4, backend joignable | N1 a reçu HTTP 200 **81,5 ms** après réception de `FAILED`, puis a arrêté la VM. L’incident est présent en base. Le run et son expérience sont `INTERRUPTED`. La mesure utilise l’horloge monotone de N1 et borne le délai jusqu’à la persistance. |
| C8, après requalification du déploiement | Le runner a obtenu HTTP 200 sur `/api/jobs` et réservé le nouveau run. L’ancien est resté `INTERRUPTED` avec son résultat partiel intact dans la base du déploiement. |
| C4, backend indisponible | HTTP 502, journal `alert_failed` et arrêt VM. Au démarrage, poll HTTP 503 et restauration HTTP 409 sur le run encore `RUNNING`. Le rejeu a reçu HTTP 200 et interrompu le run et son expérience avec conservation du résultat. Une seconde invocation a retrouvé l’acquittement. |
| Qualification LOT-05 globale | **40 PASS / 0 FAIL / 3 INDET**. Le rejeu ciblé a utilisé un `GET /health` bénin via le WAF et les fonctions de transport du runner. Le pilote a formé le JSON attendu par l’API. La sonde HTTPS de la baseline a renvoyé `WRONG_VERSION_NUMBER`. |

Les trois INDET du run global restent au dossier.

- **G14-1.** Le script attend `/var/run/waf-watchdog-guest/state.json`. Le N2 d’essai a écrit dans un chemin temporaire. `HEALTHY` et les heartbeats ont été observés. Le chemin standard reste à vérifier.
- **G14-2.** N1 a démarré après le passage du script. Le `GET /status` depuis la VM a ensuite renvoyé `{"status":"running"}`. Conserver cette preuve séparée.
- **Non-régression LOT-04.** Le journal conserve l’`exit 2` agrégé. G1 à G5 sont tous PASS et PV-11 est validé. Le run antérieur attribuait l’INDET à la chaîne LOT-03. Confirmer le détail de ce rejeu avant d’invoquer D-39, dont la portée se limite à T-03-E.

## Vérification locale

Codex a obtenu 238 PASS et 4 tests VM désélectionnés. `git diff --check` était propre. Les essais VM sont consignés séparément dans la preuve. La VM répond et demeure en `needs-verification` avec zéro run actif après le dernier incident.

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src src/.venv/bin/python -m pytest \
  -q -p no:cacheprovider --disable-warnings \
  tests/lot05 tests/lot04/test_watchdog_guest.py -m 'not requires_vm'
git diff --check
```

## Retour de revue du 17 décembre 2026

Claude Code a rendu un avis **DONE** sur le diff local des six fichiers. L’attestation CI-04 est rapportée sur `d7d1b085183b37722286171a844fd1fef3284f65`. L’empreinte du diff commité pour ces six fichiers correspond exactement à celle du relais. Le commit contient aussi la preuve, ce brief et le générateur TLS.

- Les deux affectations de `mock_time.time.side_effect` appartiennent à deux tests distincts. Chacune simule le dépassement du délai de 30 secondes dans son propre mock. [Tests Watchdog](../tests/lot05/test_watchdog_conjoint.py#L577)
- Le refus de restauration HTTP 409 avec un run `RUNNING` est couvert par un test d’intégration existant et par l’essai VM avec le backend indisponible. [Test de restauration](../tests/lot05/test_checkpoints.py#L259)
- Le rejeu VM a observé un timeout client Docker de cinq secondes sur l’arrêt groupé et la poursuite vers l’arrêt VM. Il ne mesure pas un refus d’arrêt de dix secondes isolé. [Chronologie VM](../WAF-Playground-Specifications/docs/preuves/lot-05-g14-5-c4c8-20261216.md#c4-avec-backend-joignable)

Le message de commit indique que le journal est écrit si son répertoire est indisponible. Le code maintient dans ce cas la tentative d’alerte et journalise l’erreur localement dans les logs N1. L’écriture du fichier JSON dépend de la disponibilité du répertoire.

La qualification globale reste à **40 PASS / 0 FAIL / 3 INDET**. Le détail du dernier `exit 2` imbriqué LOT-04 reste à établir. Le suivi F22 indique encore les mesures D-33 sur les profils Minimal et Recommandé, la validation humaine du corpus D-32 et l’accord C-05.
