# LOT-05 — Preuve recette Watchdog conjoint (T-05-F) · 2026-12-16

| Champ | Valeur |
|-------|--------|
| Date | 2026-12-16 |
| SHA livré | `1d5d78f` (branche `lot-05`) |
| VM | `192.168.56.101` (waf-playground, UUID `3606df60-57d5-4ff2-a3cb-92dc5c925bc8`) |
| UART 1 | mode serveur, socket Unix `/tmp/waf-serial-pipe` |
| N1 | `infra/watchdog-host/watchdog_host.py` — hôte, `VM_NAME=waf-playground` |
| N2 | `infra/watchdog-guest/watchdog_guest.py` — invité, profil équilibré (cycle=30s, heartbeat=10s) |
| Verdict global | **6 PASS / 0 FAIL / 3 INDET** (C4/C6/C8 — requièrent run RUNNING actif) |

---

## Résultats par scénario

| ID | Verdict | Délai mesuré | Notes |
|----|---------|-------------|-------|
| Q-WD-C1 | **PASS** | 31s (Docker stop → arrêt VM) | Voir §C1 |
| Q-WD-C2 | **PASS** | 30s (3×10s timeout) | Voir §C2 |
| Q-WD-C3 | **PASS** | 1s d'écart entre horodatages (résolution logs à la seconde) | Voir §C3 |
| Q-WD-C4 | INDET | — | Requiert run RUNNING actif dans le backend |
| Q-WD-C5 | **PASS** | 13s (Docker stop → arrêt VM) | Voir §C5 |
| Q-WD-C6 | INDET | — | Requiert conteneur résistant SIGTERM |
| Q-WD-C7 | **PASS** | — | VBoxManage poweroff confirmé (enchaîné C1) |
| Q-WD-C8 | INDET | — | Requiert run RUNNING actif dans le backend |
| Q-WD-C9 | **PASS** | — | Aucun startvm dans les logs N1 (enchaîné C1) |

---

## Q-WD-C1 — Heartbeat FAILED → arrêt VM

**Scénario :** N2 émet un heartbeat FAILED ; N1 détecte et arrête la VM via VBoxManage.

**Déclencheur :** `sudo systemctl stop docker.socket docker.service` sur la VM.
N2 détecte la défaillance Docker au cycle suivant et émet un heartbeat FAILED.

| Événement | Horodatage (UTC) |
|-----------|-----------------|
| Docker+socket arrêtés | 00:26:30 |
| Dernier heartbeat HEALTHY N1 (seq=24) | 00:26:51 |
| Heartbeat FAILED N1 (seq=25) | 00:27:01 |
| Arrêt VM VBoxManage poweroff | 00:27:01 |

**Délai Docker stop → arrêt VM :** 31s (1 cycle N2 de 30s + 1 intervalle heartbeat de 10s).

Log N1 :
```
2026-12-16T00:26:51 [watchdog-host] INFO Heartbeat N2 : état=HEALTHY seq=24
2026-12-16T00:27:01 [watchdog-host] INFO Heartbeat N2 : état=FAILED seq=25
2026-12-16T00:27:01 [watchdog-host] ERROR Heartbeat N2 : état FAILED → arrêt VM.
2026-12-16T00:27:01 [watchdog-host] WARNING Arrêt VM déclenché (raison : heartbeat state=FAILED).
2026-12-16T00:27:01 [watchdog-host] WARNING VM waf-playground arrêtée via VBoxManage poweroff.
```

---

## Q-WD-C2 — Absence heartbeat (N2 tué) → timeout N1 → arrêt VM

**Scénario :** N2 est tué ; N1 traite l'absence de heartbeat comme FAILED après 3×intervalle.

**Configuration N1 :** `HEARTBEAT_INTERVAL=10` (timeout = 3×10s = 30s).

Note fuseaux : le trigger `date -u` est en UTC ; les logs N1 sont en CET (UTC+1).
Conversion : 23:29:37 UTC = 00:29:37 CET.

| Événement | Horodatage | Fuseau |
|-----------|-----------|--------|
| N2 tué (`sudo pkill -f watchdog_guest.py`) | 23:29:37 | UTC |
| N2 tué (converti) | 00:29:37 | CET |
| Dernier heartbeat HEALTHY N1 (seq=4) | 00:29:34 | CET |
| Timeout détecté (3×10s écoulés) | 00:30:04 | CET |
| Arrêt VM VBoxManage poweroff | 00:30:04 | CET |

Le dernier heartbeat (00:29:34 CET) a été reçu 3s avant le kill (00:29:37 CET) :
N2 avait déjà émis le heartbeat seq=4 avant d'être tué.

**Délai dernier heartbeat → timeout N1 :** 30s (00:29:34 → 00:30:04 CET), conforme à 3×10s.
**Délai kill → timeout N1 :** 27s (00:29:37 → 00:30:04 CET), calculé après conversion.

Log N1 :
```
2026-12-16T00:29:34 [watchdog-host] INFO Heartbeat N2 : état=HEALTHY seq=4
2026-12-16T00:30:04 [watchdog-host] ERROR Heartbeat expiré (> 3×10s) → arrêt VM.
2026-12-16T00:30:04 [watchdog-host] WARNING Arrêt VM déclenché (raison : heartbeat timeout).
2026-12-16T00:30:04 [watchdog-host] WARNING VM waf-playground arrêtée via VBoxManage poweroff.
```

---

## Q-WD-C3 — 3 trames CRC invalides → arrêt VM

**Scénario :** 3 trames de 26 octets avec CRC=0xBAAD (délibérément faux) sont injectées
depuis `/dev/ttyS0` sur la VM (OPOST désactivé, `open` avec `buffering=0`).

**Script d'injection :** `python3 /tmp/inject_bad_frames.py` (exécuté en tant que root sur la VM).

Note fuseaux : logs N1 en CET (UTC+1).

| Événement | Horodatage | Fuseau |
|-----------|-----------|--------|
| Trame invalide #1 (CRC reçu 0xBAAD ≠ calculé 0xE988) | 00:32:13 | CET |
| Trame invalide #2 (CRC reçu 0xBAAD ≠ calculé 0x5404) | 00:32:14 | CET |
| Trame invalide #3 (CRC reçu 0xBAAD ≠ calculé 0x3FFD) | 00:32:14 | CET |
| Arrêt VM VBoxManage poweroff | 00:32:14 | CET |

**Délai 1re trame invalide → arrêt VM :** 1s d'écart entre les horodatages affichés (trame #1 à :13, arrêt à :14) ; résolution des logs à la seconde.

Note : le CRC calculé diffère à chaque trame car le timestamp (champ bytes 12–19) varie entre les trames,
confirmant que la vérification CRC porte bien sur la totalité des 24 premiers octets.

Log N1 :
```
2026-12-16T00:32:13 [watchdog-host] WARNING Trame invalide (#1) : CRC invalide : reçu 0xBAAD, calculé 0xE988
2026-12-16T00:32:14 [watchdog-host] WARNING Trame invalide (#2) : CRC invalide : reçu 0xBAAD, calculé 0x5404
2026-12-16T00:32:14 [watchdog-host] WARNING Trame invalide (#3) : CRC invalide : reçu 0xBAAD, calculé 0x3FFD
2026-12-16T00:32:14 [watchdog-host] ERROR 3 trames invalides consécutives → arrêt VM.
2026-12-16T00:32:14 [watchdog-host] WARNING Arrêt VM déclenché (raison : trames invalides consécutives).
2026-12-16T00:32:14 [watchdog-host] WARNING VM waf-playground arrêtée via VBoxManage poweroff.
```

---

## Q-WD-C5 — Docker indisponible → N2 FAILED → arrêt VM

**Scénario :** Docker (service + socket) est arrêté sur la VM. N2 détecte la défaillance
au cycle suivant et émet un heartbeat FAILED. N1 arrête la VM.

**Stack Docker actif au déclenchement :** 7 conteneurs (waf-backend, waf-collecteur,
waf-frontend-nginx, waf-runner, waf-target, waf-target-baseline, waf-waf).

**Déclencheur :** `sudo systemctl stop docker.socket docker.service`.

Note fuseaux : le trigger `date -u` est en UTC ; les logs N1 sont en CET (UTC+1).
Conversion : 09:12:28 UTC = 10:12:28 CET.

| Événement | Horodatage | Fuseau |
|-----------|-----------|--------|
| Docker+socket arrêtés | 09:12:28 | UTC |
| Docker+socket arrêtés (converti) | 10:12:28 | CET |
| Dernier heartbeat HEALTHY N1 (seq=9) | 10:12:27 | CET |
| Heartbeat FAILED N1 (seq=10) | 10:12:41 | CET |
| Arrêt VM VBoxManage poweroff | 10:12:41 | CET |

Le dernier heartbeat HEALTHY (10:12:27 CET) a été émis 1s avant le stop Docker (10:12:28 CET).

**Délai Docker stop → arrêt VM :** 13s (10:12:28 → 10:12:41 CET ; N2 détecte la défaillance Docker en cours de cycle).

Log N1 :
```
2026-12-16T10:12:27 [watchdog-host] INFO Heartbeat N2 : état=HEALTHY seq=9
2026-12-16T10:12:41 [watchdog-host] INFO Heartbeat N2 : état=FAILED seq=10
2026-12-16T10:12:41 [watchdog-host] ERROR Heartbeat N2 : état FAILED → arrêt VM.
2026-12-16T10:12:41 [watchdog-host] WARNING Arrêt VM déclenché (raison : heartbeat state=FAILED).
2026-12-16T10:12:41 [watchdog-host] WARNING VM waf-playground arrêtée via VBoxManage poweroff.
```

---

## Q-WD-C7 — Arrêt VM vérifié depuis l'hôte

**Scénario :** après arrêt déclenché par N1 (enchaîné sur C1), vérifier l'état VM
depuis l'hôte via VBoxManage.

Commande : `VBoxManage showvminfo waf-playground --machinereadable | grep VMState`

Résultat :
```
VMState="poweroff"
VMStateChangeTime="2026-12-15T23:27:01.000000000"
```

Horodatage cohérent avec le log N1 (00:27:01 UTC = 23:27:01 UTC−1 = même instant).

---

## Q-WD-C9 — Pas de relance automatique par N1

**Scénario :** 15s après l'arrêt VM (enchaîné sur C1), vérifier que N1 n'a pas tenté
de relancer la VM.

Vérifications :
```
VMState="poweroff"           # inchangé 15s après l'arrêt
VMStateChangeTime="2026-12-15T23:27:01.000000000"  # inchangé
```

Grep `startvm|relance|restart` dans le log N1 : aucun résultat.

---

## Scénarios INDET — conditions manquantes

| ID | Condition manquante | Quand tester |
|----|-------------------|-------------|
| Q-WD-C4 | Run en état RUNNING dans le backend au moment du déclenchement GV-1 FAIL | Pendant le run de qualification complet (check_isolation_lot05.sh avec Watchdog actif) |
| Q-WD-C6 | Conteneur qui résiste à SIGTERM (docker stop expire) → N2 détecte l'escalade | À construire : conteneur test avec `trap '' SIGTERM` ou `docker stop --time 0` forcé |
| Q-WD-C8 | Run en état RUNNING au moment de l'incident sécurité | Idem C4 |

---

## Environnement de test

| Composant | Valeur |
|-----------|--------|
| Hôte | Linux 6.12 (Debian), VirtualBox 7.2.22 |
| VM | Ubuntu 24.04, 2 vCPU, 4 Go RAM (profil Minimal) |
| Docker | 27.x (VM) |
| N1 config | `VM_NAME=waf-playground`, `SERIAL_PIPE=/tmp/waf-serial-pipe` |
| N2 config | profil équilibré (cycle=30s, heartbeat=10s), `WATCHDOG_CONFIG` absent → défauts |
| UART | slot 0, IOBase=0x3f8, IRQ=4, hostMode=HostPipe, server=true, path=/tmp/waf-serial-pipe |
