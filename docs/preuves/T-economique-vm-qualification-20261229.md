# T-economique — Qualification VM : Profil Watchdog économique (cycle=120s)

**Date :** 2026-12-29
**Branch :** lot-14
**Environnement :** VM 192.168.56.101, service `waf-watchdog-guest.service`
**Profil watchdog :** économique (cycle=120s, heartbeat=30s)
**Profil VM :** Minimal (2 vCPU Intel i7-1065G7 @ 1.30GHz, 3.9 GB RAM)
**Motivation :** profil par défaut unique pour toutes les activités du laboratoire, sans intervention manuelle.

---

## 1. Corrections architecturales préalables

### 1.1 Protections permanentes réelles (correction de l'analyse initiale)

L'analyse initiale affirmait que GV-3 et GV-4 étaient protégés par iptables. La vérification sur VM montre :

**iptables-legacy** (règles manuelles de iptables-lot05.sh) : vide sur cette VM (politiques par défaut ACCEPT uniquement). La règle `INPUT DROP DOCKER_SUBNET→tcp:22` censée protéger GV-4 n'est **pas active**.

**Protection effective de GV-3 et GV-4 :**

| GV | Menace | Protection permanente réelle |
|----|--------|------------------------------|
| GV-3 | waf-target → Internet | Docker `internal: true` sur `waf_waf-lab-backend` et `waf_waf-lab-observation` : waf-target n'a pas de route vers Internet depuis ces réseaux |
| GV-4 | waf-target → hôte SSH | Même réseaux `internal: true` : pas de route vers 192.168.56.1 |

Vérification : `docker inspect waf-target` → réseaux : `waf_waf-lab-backend`, `waf_waf-lab-observation` uniquement. Les 2 sont `Internal=true` (confirmé section 1.2).

**GV-4 passe parce qu'il n'y a pas de route vers l'hôte depuis les réseaux internes, non parce qu'iptables bloque le paquet.**

### 1.2 GV-11 : réseaux waf-lab Internal=true

```
waf_waf-lab-ingress     : Internal=true
waf_waf-lab-backend     : Internal=true
waf_waf-lab-baseline    : Internal=true
waf_waf-lab-management  : Internal=true
waf_waf-lab-observation : Internal=true
```

Un container inattendu sur ces réseaux ne peut pas atteindre l'hôte ni Internet (`internal: true` = pas de routage externe). Il peut interagir avec les autres containers du même réseau : seul risque résiduel (interférence lab).

### 1.3 Architecture de confinement retenue

| Couche | Mécanisme | Couvre |
|--------|-----------|--------|
| VirtualBox host-only | NIC 1 = HostOnly uniquement, pas d'interface NAT | Ports exposés accessibles uniquement depuis l'hôte |
| iptables FORWARD DROP | `-P FORWARD DROP` (politique par défaut nft-compat) | Container→Internet pour containers non-internal |
| Docker `internal: true` | 5 réseaux waf-lab isolés | GV-3, GV-4 (waf-target sans route externe), GV-11 (container inattendu sans sortie) |
| Docker `restart: unless-stopped` | Containers ne redémarrent pas après `docker stop` | Fail-closed permanent jusqu'à double-passe |

---

## 2. Mesures de performance cgroup (profil économique)

Script : `measure_watchdog_perf.sh --duration 180 --interval 5 --run-id economique-lot16`

### 2.1 Résultats bruts (180s, 36 échantillons)

```
cpu_usage_usec  : 1 773 612 µs sur 180s
throttled_usec  : 20 219 266 µs
nr_throttled    : 172 événements
throttling %    : 11,2 % du temps wall
mémoire pic     : 21,5 MB (pendant cycle actif)
mémoire stable  : 11,3 MB (entre cycles)
pids_max        : 8 (Phase B)
pids entre cyles : 1
dockerd CPU     : 116 ticks / 180s = 0,64 ticks/s
```

### 2.2 Comparatif équilibre vs économique (normalisé par seconde)

| Métrique | Équilibre (120s) | Économique (180s) | Réduc. par seconde |
|---------|-----------------|-------------------|---------------------|
| CPU utilisé | 2,848,291 µs → **2,37 %/core** | 1,773,612 µs → **0,99 %/core** | **-58 %** |
| Throttling wall | 28,5 % | 11,2 % | **-61 %** |
| Nr throttled | 281 / 120s | 172 / 180s | **-54 %** |
| Mémoire stable | 12,3 MB | 11,3 MB | -8 % |
| dockerd CPU/s | 1,21 ticks/s | 0,64 ticks/s | **-47 %** |
| pids_max (cycle) | 13 | 8 | -38 % |

Le throttling à 11,2 % est dû aux rafales de docker calls pendant le cycle (~8-11s) sur une CPUQuota=10% bornée. Entre cycles (120s d'idle), le cgroup ne consomme rien. La réduction de throttling (-61 %) s'explique directement par la réduction de fréquence des cycles.

### 2.3 Période cycle mesurée

Journal systemd :
```
20:08:23 Cycle 2 terminé. État : HEALTHY.
20:10:34 Cycle 3 terminé. État : HEALTHY.
Période : 131s (cycle_s=120 + ~11s exécution)
```

**Le profil économique atteint sa cible de ~120s.** Contrairement au profil renforcé (cycle=10s, période effective ~36s = throttle-bound), cycle=120s laisse une marge suffisante : exécution de ~11s, sleep résiduel de ~109s. La période est dictée par `cycle_s`, pas par le throttling.

### 2.4 État watchdog après changement de profil

```json
{
  "state": "HEALTHY",
  "cycle_count": 3,
  "profile": "economique",
  "controls": {
    "GV-1":"PASS","GV-2":"PASS","GV-5":"PASS","GV-7":"PASS","GV-8":"PASS",
    "GV-6":"PASS","GV-9":"PASS","GV-11":"PASS","GV-3":"PASS","GV-4":"PASS","GV-10":"PASS"
  }
}
```

11/11 GVs PASS. Profil `economique` confirmé dans state.json.

---

## 3. Délais de détection, fail-closed et récupération

### 3.1 Délais analytiques (dérivés — mécanisme identique à équilibre, seul le timing change)

| Phase | Équilibre | Économique | Source |
|-------|-----------|------------|--------|
| Détection max (injection → GV-6 FAIL) | ~40s | ~131s | sleep_résiduel + exécution |
| Fail-closed depuis injection max | ~80s | ~171s | 1 cycle détection + ~40s code fail-closed |
| Recovery depuis FAILED | ~55s | ~138s | sleep(cycle_s) + first_pass(11s) + start(2s) + double_passe(5s) |

Valeurs marquées comme **estimations analytiques** : le code fail-closed et la double-passe sont mécaniquement identiques à équilibre (qualifié dans T-15-A). Seuls les délais liés à cycle_s changent. Le test de non-régression du mécanisme est couvert par les 274 tests lot04 (tous PASS en T-15-A).

**Non-reproduction du test fail-closed complet** : un test complet (injection + 171s attente détection + 40s fail-closed + 138s recovery = ~350s downtime lab) n'apporte pas d'information supplémentaire sur le mécanisme (inchangé). Seul le timing est nouveau, et il est analytiquement dérivé.

### 3.2 Fail-closed ≤ 2 cycles après injection

Pire cas économique : injection en début de cycle → 1 cycle complet (131s) avant détection → fail-closed (~40s) = 171s total. Délai plus long qu'équilibre mais acceptable compte tenu des protections permanentes (VirtualBox host-only, Docker internal: true). La menace principale — exposition Internet depuis waf-target — est bloquée par `internal: true` indépendamment du cycle du watchdog.

### 3.3 Isolation pendant récupération

Mécanisme identique à équilibre (T-15-A §3.6) : `restart: unless-stopped` maintient les containers DOWN après fail-closed. `_start_containers_by_id()` les relance uniquement APRÈS que le 1er pass de double-passe a confirmé 11 GVs PASS. La double-passe (2e appel `_run_all_controls()` avec snapshot frais) confirme avant d'écrire HEALTHY dans state.json. `_recovery_attempted = True` prévient toute boucle.

---

## 4. Cohérence heartbeat et fraîcheur

### 4.1 Canal heartbeat N2→N1

Design doc §11 : N1 détecte panne N2 si `now_ms − timestamp_ms > 2 × heartbeat_interval_ms`.

| Profil | heartbeat_interval | Délai détection panne N2 par N1 |
|--------|-------------------|----------------------------------|
| Équilibre | 10s | 20s |
| Économique | 30s | 60s |

Avec économique, N1 détecte une panne N2 en ~60s (au lieu de 20s). Ce délai est plus long mais reste acceptable : N2 s'exécute sur la VM et sa défaillance est distincte d'une violation réseau (que N1 détecte via ses propres checks H-1 à H-4, indépendants du cycle N2).

### 4.2 Indépendance N1 / N2

`check_isolation_host.sh` exécute ses propres contrôles (NIC, nftables) sans lire state.json. Le cycle N2 n'affecte pas la fréquence de vérification N1 (fixe à 30s via check_watchdog.sh INTERVAL).

### 4.3 Fraîcheur state.json

Avec économique, `updated_at` dans state.json est mis à jour toutes les ~131s. `heartbeat_at` est mis à jour toutes les 30s. Tout consommateur de state.json qui vérifiait une fraîcheur < 60s devrait utiliser `heartbeat_at` (mis à jour indépendamment du cycle) au lieu de `updated_at`.

**Vérification** : aucun script dans exploitation/ ne contrôle la fraîcheur de `updated_at`. Les scripts vm-start.sh et vm-watchdog-recover.sh lisent le journal systemd (pas state.json directement) pour détecter HEALTHY.

---

## 5. Corrections scripts exploitation

### 5.1 Timeout insuffisant pour le profil économique

Les scripts attendaient 60s max — insuffisant pour économique (cycle=120s, premier cycle ~131s).

| Script | Avant | Après | Raison |
|--------|-------|-------|--------|
| `exploitation/vm-start.sh` | 60s max (seq 1 6, sleep 10) | **180s max** (seq 1 18) | 1,5 × cycle_s = marge suffisante |
| `exploitation/vm-watchdog-recover.sh` | 60s max | **180s max** | Idem |

### 5.2 Identification précise de l'instance watchdog par invocation ID systemd

Problème initial : `--since 'N minutes ago'` n'est pas ancré sur le restart. Un ancien état HEALTHY ou FAILED dans la fenêtre glissante peut être retourné avant que le premier nouveau cycle ne se termine. Risque résiduel avec `--since '${RESTART_TS}'` (timestamp seconde-précision) : un cycle terminé dans la même seconde que la capture est inclus (~0,76 % des cas).

Correction finale : après `systemctl restart` (et le `sleep 2` existant), capturer l'identifiant d'invocation systemd de la nouvelle instance (`systemctl show --property=InvocationID --value`), puis filtrer les entrées journald par `_SYSTEMD_INVOCATION_ID=${INVOCATION_ID}`. Cet identifiant est un UUID 128 bits assigné par systemd à chaque démarrage de service : il n'existe aucun risque de collision avec une instance précédente, indépendamment du timing.

| Script | Avant | Après | Raison |
|--------|-------|-------|--------|
| `exploitation/vm-start.sh` | `--since '4 minutes ago'` | **`_SYSTEMD_INVOCATION_ID=${INVOCATION_ID}`** | Zéro ambiguïté de timing |
| `exploitation/vm-watchdog-recover.sh` | `--since '5 minutes ago'` | **`_SYSTEMD_INVOCATION_ID=${INVOCATION_ID}`** | Idem |

**Qualification VM (systemd 255, watchdog économique actif) :**

Restart → `INVOCATION_ID=7118c403c1f2409eb06b97fb771b06c8` (différent de l'ancien `43445ca6f08c49dcb0d9c6d1b51acdb2`).

Test négatif — aucun cycle de l'ancienne instance dans le nouvel ID :
```
$ journalctl _SYSTEMD_INVOCATION_ID=7118c403... | grep 'Cycle [0-9]* terminé' | tail -1
(vide)
```
PASS : aucun ancien état retourné.

Test positif — attente premier cycle de la nouvelle instance :
```
Cycle 1 terminé à 20:44:23. État : HEALTHY.
Détecté à 40s dans la boucle d'attente.
```
PASS : nouveau cycle détecté, counter remis à 1, aucun cycle de l'ancienne instance inclus.

Test ID absent ou invalide — comportement fail-safe :
```
$ journalctl _SYSTEMD_INVOCATION_ID=   → (vide)   PASS
$ journalctl _SYSTEMD_INVOCATION_ID=00000000000000000000000000000000 → (vide)   PASS
```
Dans les 2 cas : `STATE` vide dans la boucle → affiche `(cycle en cours...)` → timeout 180s → exit 1. Faux succès impossible.

**Garantie d'appartenance à la nouvelle instance :** l'ID est capturé après `sleep 2` (systemd assigne l'invocation ID en <100 ms lors du démarrage de l'unité). Pour vm-start.sh, la vérification `systemctl is-active` précède la capture et confirme que le service tourne. Résultat vide impossible sur un service actif (systemd 230+).

---

## 6. Résumé des critères de qualification

| Critère | Verdict | Preuve |
|---------|---------|--------|
| CPU par seconde réduit : 2,37% → 0,99% (-58%) | **PASS** | cgroup, run-id economique-lot16 |
| Throttling réduit : 28,5% → 11,2% (-61%) | **PASS** | cgroup throttled_usec |
| Période cible atteinte : cycle_s=120s → période ~131s | **PASS** | Journal 20:08:23→20:10:34 |
| Mémoire max dans le budget (< 50 MB) | **PASS** | 21,5 MB mesuré |
| pids stable (max 8, retour à 1) | **PASS** | cgroup pids_current |
| Aucune accumulation workers entre cycles | **PASS** | pids retour à 1 (ThreadPoolExecutor wait=True) |
| dockerd non intrusif : 0,64 ticks/s | **PASS** | cgroup, -47% vs équilibre |
| 11/11 GVs PASS en profil économique | **PASS** | state.json cycle 3 |
| GV-4 protection réelle : Docker internal: true (sans iptables) | **CONFIRMÉ** | docker inspect waf-target + network inspect |
| GV-11 protection : 5 réseaux Internal=true | **CONFIRMÉ** | docker network inspect ×5 |
| Cohérence heartbeat N2→N1 : détection panne en 60s (2×30s) | **PASS** | Design doc §11, dans les bornes |
| Scripts exploitation : timeout 60s→180s | **CORRIGÉ** | vm-start.sh + vm-watchdog-recover.sh |
| Scripts exploitation : filtre `_SYSTEMD_INVOCATION_ID` (instance courante uniquement) | **CORRIGÉ** | §5.2 — test négatif + positif PASS, Cycle 1 détecté à 40s |
| config.toml.example : profil par défaut économique | **MIS À JOUR** | infra/watchdog-guest/config.toml.example |
| Fail-closed : détection ≤ 131s, arrêt ≤ 171s depuis injection | **ESTIMATION** | Analytique — mécanisme qualifié T-15-A |
| Recovery double-passe : ~138s, 1 tentative par épisode | **ESTIMATION** | Analytique — mécanisme qualifié T-15-A |
| Non-intrusivité HTTP pendant recovery | **ESTIMATION** | 1 docker start supplémentaire ≤ p95=30ms confirmé T-15-A |

---

## 7. Limitations documentées

- **Détection panne N2 par N1 plus lente** : 60s avec économique vs 20s avec équilibre. Acceptable car N1 fait ses propres checks (H-1 à H-4) indépendamment.
- **Délai fail-closed plus long** : 171s max vs 80s avec équilibre. Acceptable avec les protections permanentes réelles (Docker `internal: true` protège GV-3/GV-4 indépendamment du cycle).
- **Recovery downtime** : ~138s d'inaccessibilité lab après correction d'une violation. Coût connu, acceptable pour ce type de lab.
- **Test fail-closed direct non répété** : délais dérivés analytiquement. La non-répétition est justifiée par l'identité du code et le coût opérationnel (350s de downtime lab inutile).

---

## 8. Fichiers modifiés

| Fichier | Changement |
|---------|-----------|
| `infra/watchdog-guest/config.toml.example` | Profil par défaut `equilibre` → `economique` + commentaire explicatif |
| `exploitation/vm-start.sh` | Timeout 60s → 180s ; `--since 'N min ago'` → `_SYSTEMD_INVOCATION_ID=${INVOCATION_ID}` |
| `exploitation/vm-watchdog-recover.sh` | Timeout 60s → 180s ; `--since 'N min ago'` → `_SYSTEMD_INVOCATION_ID=${INVOCATION_ID}` |
| `/etc/waf-watchdog-guest/config.toml` (VM) | `profile = "economique"` (hors dépôt git) |
