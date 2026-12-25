# LOT-05 — Résultats qualification VM · Run qualification 2026-12-16

| Champ | Valeur |
|-------|--------|
| Date | 2026-12-16 |
| SHA de référence | `5d3afb1` (branche `lot-05`) — dernier commit livré |
| Modifications locales | `infra/watchdog-host/watchdog_host.py` : G14-2 endpoint HTTP, binding `192.168.56.1:9090` (non commité) |
| | `infra/checks/check_isolation_lot05.sh` : G14-2 curl endpoint au lieu de pgrep (non commité) |
| VM | `192.168.56.101` (waf-playground, UUID `3606df60-57d5-4ff2-a3cb-92dc5c925bc8`) |
| Adaptateur déployé | `no-waf-tls` (nginx pass-through + TLS rechiffrement WAF→target) |
| Script | `check_isolation_lot05.sh --checkpoint-id 4f5afbaa-3a62-4b8f-a483-59fab14afbb5` |
| Timestamp | `20261216T125300Z` |
| Verdict | **INDÉTERMINÉ** (exit 2) |

---

## Scores LOT-05 (G11-G18 + non-régression)

| Résultat | Nombre |
|----------|--------|
| PASS | 41 |
| FAIL | 0 |
| INDET | 2 |
| **Total** | **43** |

---

## Détail des INDETs LOT-05

| Check | Cause | Nature |
|-------|-------|--------|
| Non-régression LOT-04 | exit 2 — 1 INDET dans LOT-04 (voir section dédiée ci-dessous) | Structural — LOT-03 non déployé + T-03-E |
| V-05-G14-4 | env_status=healthy au moment du test | Structural — essai séparé PASS, voir §G14-4 |

---

## G14-2 — Endpoint HTTP N1 (correction de ce run)

G14-2 passe PASS dans ce run grâce à l'endpoint `GET /status` ajouté dans N1.

| Point | Valeur |
|-------|--------|
| Endpoint | `http://192.168.56.1:9090/status` |
| Binding | `192.168.56.1` (interface host-only uniquement — `0.0.0.0` exclu) |
| Test positif | VM → 192.168.56.1:9090 → `{"status": "running"}` ✓ |
| Test négatif | N1 arrêté → `curl --max-time 2` → injoignable ✓ |
| Test négatif binding | 127.0.0.1:9090 → injoignable ✓ |

**Note** : l'endpoint retourne `running` dès que N1 est démarré. Il n'atteste pas de la réception
de heartbeats. G14-1 (state.json N2 HEALTHY) et G15-3 (simulation trame FAILED) couvrent la
réception effective des heartbeats.

---

## G14-4 — needs-verification

INDET structural dans le script : `env_status=healthy` quand G14-4 s'exécute (runner actif
revalide en continu). Ce comportement est attendu.

Essai séparé réalisé à C-04 sur `bd5cafa` : `GET /api/jobs` → HTTP 503 quand
`env_status=needs-verification`. Voir `lot-05-g14-4-20261215.md`.

---

## Watchdog conjoint T-05-F — C4/C6/C8 encore INDET

Le rapport `lot-05-watchdog-conjoint-20261216.md` classe C4/C6/C8 INDET. G14-2 PASS couvre
uniquement la disponibilité de l'endpoint N1, pas ces scénarios.

| Scénario | Condition manquante | Quand tester |
|----------|--------------------|-----------
| C4 | Run RUNNING dans le backend au déclenchement | Test dédié — destructif, hors script complet |
| C6 | Conteneur résistant SIGTERM (escalade docker stop) | À construire : conteneur test `trap '' SIGTERM` |
| C8 | Run RUNNING au moment de l'incident sécurité | Idem C4 |

Ces 3 scénarios nécessitent des sessions de test dédiées. Ils ne sont pas bloquants si C-05
les accepte comme "test planifié" — décision humaine requise.

---

## Non-régression LOT-04 — chaîne complète

### Scores G1-G10 LOT-04 (ce run)

Tous les 51 contrôles G1-G10 passent PASS dans ce run (exit 0 du sous-script hors non-régression LOT-03).
Seul INDET : la non-régression LOT-03 imbriquée (exit 2 du script lot04 → exit 2 du script lot05).

### Chaîne INDET

```
LOT-05 check → LOT-04 non-régression exit 2
  └── LOT-04 check → LOT-03 non-régression exit 2
        └── 7 INDET dans check_isolation_lot03.sh
```

### Détail des 7 INDET LOT-03

| Check | Résultat | Cause | Périmètre |
|-------|----------|-------|-----------|
| V-LOT03-1 | INDET | Backend non joignable (rc=7) | Structural — LOT-03 Compose non déployé |
| V-LOT03-3 | INDET | Conteneur appartient à LOT-04 | Structural — LOT-03 Compose non déployé |
| V-LOT03-6 | INDET | Réponse backend inattendue | Structural — LOT-03 Compose non déployé |
| V-LOT03-7 | INDET | Reset non vérifiable (IP Docker inaccessible) | Structural — LOT-03 Compose non déployé |
| V-LOT03-11 | INDET | Réseau `waf-lab-internal` introuvable | Structural — LOT-03 Compose non déployé |
| check_isolation_host.sh | INDET (exit 2) | vboxmanage absent dans la VM | **T-03-E** — couvert par D-39 |
| check_isolation_vm.sh | INDET (exit 2) | Appelé sans `--lan-ip`/`--host-ip` | **T-03-E** — couvert par D-39 |

**Périmètre D-39** : D-39 (commit `d3751ec`) différencie **uniquement T-03-E** — les 2 checks
comportementaux VM (`check_isolation_host.sh` et `check_isolation_vm.sh`) dont l'exécution
nécessite l'accès VM, différée à LOT-09. Les 5 INDETs structurels (V-LOT03-1/3/6/7/11) ne sont
pas couverts par D-39 : ils sont acceptables sans dérogation car ils résultent de l'absence du
déploiement LOT-03, non d'une régression fonctionnelle.

### Preuves hôte et VM qui ont levé les contrôles T-03-E

Les 2 checks T-03-E ont été exécutés en standalone le 2026-12-15, résultats consignés dans
`lot-05-run-16-20261215.md` §109-139 :

**check_isolation_host.sh** (exécuté sur l'hôte Debian) :

| Check | Résultat |
|-------|----------|
| H-1 (NIC 1 HostOnly, NIC 2-8 disabled) | PASS |
| H-2 (aucun NAT ni Bridged) | PASS |
| H-3 (table inet waf_host_isolation) | PASS |
| H-4 (état VM documenté) | PASS |
| **Exit** | **0 (PASS)** |

**check_isolation_vm.sh** (exécuté dans la VM avec `--lan-ip 192.168.1.254 --host-ip 192.168.1.67`) :

| Résultat | Nombre |
|----------|--------|
| PASS | 11 |
| FAIL | 0 |
| INDET | 0 |
| **Exit** | **0 (PASS)** |

Ces 2 runs couvrent T-03-E et sont valables pour C-05 (aucune modification au périmètre
d'isolation hôte/VM depuis ces runs).

---

## Bloquants C-05 restants

| Bloquant | État |
|----------|------|
| Run qualification VERDICT PASS ou INDET accepté | 41/0/2 — 2 INDET structurels, décision humaine requise |
| T-05-F C4/C8 (run RUNNING + trigger watchdog) | Test dédié à planifier |
| T-05-F C6 (conteneur résistant SIGTERM) | Test dédié à construire |
| Mesures D-33 (profils Minimal + Recommandé) | Non réalisées |
| Validation D-32 (catalogue 15 scénarios) | Non réalisée |
| Accord humain C-05 | En attente |
