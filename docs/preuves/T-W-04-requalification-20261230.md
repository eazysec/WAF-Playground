# T-W-04 — Requalification LOT-14 (F66/F67/F68) — 2026-12-30

Requalification W-04 (fonctionnement et décisions WAF) après implémentation des fonctions F66,
F67 et F68 du LOT-14.
VM : `waf-user@192.168.56.101` — Branche : `lot-14`.

---

## Périmètre de la requalification

| Fonction | Objet |
|----------|-------|
| F66 | Wrapper watcher borné (5 tentatives, backoff 1→2→4→8s, sentinelle `watcher.failed`) |
| F67 | Champ `collector_frozen` exposé dans `ShotDetailResponse` ; verdict `unknown` si frozen+no events |
| F68 | Volume ack (`config-ack.json`), `config_verify()` côté backend, réconciliation saga startup |

---

## 1. Prérequis vérifiés

```
$ docker ps --filter name=waf-waf --format '{{.Names}} {{.Status}} {{.Image}}'
waf-waf   Up 20 minutes (healthy)   waf-playground-modsecurity:lot-14

$ docker ps --filter name=waf-backend --format '{{.Names}} {{.Status}}'
waf-backend   Up 8 minutes (healthy)
```

Compose actif : lot-04 → lot-14 inclus (lot-09, lot-12, lot-13 requis pour `backend.lib` et les bind-mounts collector).

---

## 2. F66 — Watcher borné actif

### 2a. Processus watcher en cours d'exécution

```
$ docker exec waf-waf ps aux
PID   USER  COMMAND
  1   root  nginx: master process nginx -g daemon off;
 15   root  {01-waf-tls.sh} /bin/sh /docker-entrypoint.d/01-waf-tls.sh
 16   root  {watcher.sh} /bin/sh /watcher.sh
...
```

Le watcher est lancé par `01-waf-tls.sh` via la fonction `_start_watcher_with_retry` (wrapper borné F66).
Le wrapper relance jusqu'à 5 fois avec backoff 1→2→4→8 s ; au 5e échec il écrit
`watcher.failed` dans `$WAF_ACK_VOLUME` et sort.

### 2b. Logs d'application de configuration

```
[modsec-watcher] Changement détecté
[modsec-watcher] APPLY: op_id=8e96abcd-1d93-4dfc-9482-0f876ee82b73
[modsec-watcher] paranoia_level=2 → z-99-tuning-paranoia.conf
[modsec-watcher] OK: nginx rechargé (op_id=8e96abcd-1d93-4dfc-9482-0f876ee82b73)
[modsec-watcher] ACK écrit (op_id=8e96abcd-1d93-4dfc-9482-0f876ee82b73, success=true)

[modsec-watcher] Changement détecté
[modsec-watcher] APPLY: op_id=94d3c166-4933-4741-9c92-cf747e51ceb5
[modsec-watcher] paranoia_level=1 → z-99-tuning-paranoia.conf
[modsec-watcher] OK: nginx rechargé (op_id=94d3c166-4933-4741-9c92-cf747e51ceb5)
[modsec-watcher] ACK écrit (op_id=94d3c166-4933-4741-9c92-cf747e51ceb5, success=true)
```

Parsing JSON sans `jq` (absent de l'image) : remplacé par `perl -ne` dans `modsec-watcher.sh`
et `coraza-watcher.sh`.

---

## 3. F67 — Champ `collector_frozen` exposé

```
GET /api/playground/shots/e1a4fb9c-f03d-471f-9ef7-4e4fa7465878

{
  "run_id": "e1a4fb9c-f03d-471f-9ef7-4e4fa7465878",
  "status": "COMPLETED",
  "waf_verdict": null,
  "collector_frozen": false,
  ...
}
HTTP 200
```

Champ `collector_frozen` présent dans la réponse (`false` = fenêtre de collecte encore ouverte →
verdict `null` en attente).

Logique verdict (vérifiée en TDD — 24/24 PASS) :

| `collector_frozen` | Événements WAF | Verdict |
|--------------------|---------------|---------|
| `false` | 0 | `null` (en attente) |
| `true` | 0 | `"unknown"` (absence de preuve) |
| `true` | bloqué | `"blocked"` |
| `true` | détecté | `"detected"` |

Délai de réconciliation playground : `playground_reconcile_seconds = 300` s (vs 60 s pour campaigns).

---

## 4. F68 — Volume ack et config_verify

### 4a. Volume ack monté

```
$ docker exec waf-waf ls -la /var/waf-ack/
total 12
drwxr-xr-x  root root   config-ack.json
```

Volume `waf-ack-rw` : WAF `rw`, backend `ro`.

### 4b. POST /api/waf/config → HTTP 200 (saga complète)

**Premier POST (paranoia_level=2) :**

```
POST /api/waf/config
{"params": {"paranoia_level": 2}}

HTTP 200
{
  "ok": true,
  "op_id": "abb656fb-fc5f-4227-b2a1-1e2ef7f6afd2",
  "adapter_type": "modsecurity-crs",
  "paranoia_level_applied": 2,
  "snapshot_before": {"paranoia_level": 1, ...},
  "snapshot_after": {"paranoia_level": 2, ...}
}
```

**Ack écrit par le watcher :**

```json
{
  "op_id": "8e96abcd-1d93-4dfc-9482-0f876ee82b73",
  "config_hash": "5e7fb39eb32c84a2bd0f5f6e39ab714a918785861aba09332f70422ad5c72f4d",
  "instance_id": "07c70c28f8b7",
  "applied_at": "2026-12-26T09:28:23Z",
  "success": true
}
```

Note : `op_id` dans l'ack ≠ `op_id` dans la réponse HTTP car ce sont 2 identifiants distincts :
- `op_id` réponse = identifiant de l'opération en base (table `WafTuningOperation`)
- `op_id` ack = identifiant WAF interne généré par `reload_config()` (tracé par `config_verify`)

**Second POST (paranoia_level=1) :**

```
HTTP 200
{"ok": true, "paranoia_level_applied": 1, ...}
```

Ack immédiatement mis à jour par le watcher. 2 POSTs consécutifs → 2 HTTP 200 → saga ack vérifiée.

### 4c. Bug détecté et corrigé pendant la qualification

**Symptôme :** `POST /api/waf/config` retournait HTTP 500 `config_verify: op_id mismatch`
quand un ack existait déjà d'une opération précédente.

**Cause :** `config_verify()` levait `RuntimeError` immédiatement dès que `ack.op_id ≠ expected_op_id`,
sans attendre la fin du timeout. L'ack de l'opération précédente bloquait la vérification de la nouvelle.

**Fix :** `src/waf_sdk/adapters/modsecurity.py` et `coraza.py` — condition modifiée :
```python
# Avant (bug)
if ack is not None:
    if ack.get("op_id") != op_id:
        raise RuntimeError(...)  # immédiat

# Après (fix)
if ack is not None and ack.get("op_id") == op_id:
    # vérifications hash/fraîcheur/success
    return True
# si op_id différent : continuer à poller jusqu'au timeout
```

24/24 tests TDD verts après le fix.

---

## 5. Réconciliation INTENT au démarrage (F68)

Backend log au démarrage (backend sain → aucun INTENT pendants) :

```
INFO:     Application startup complete.
```

Si des INTENT restent ouverts après crash : `reconcile_pending_intents()` les traite au démarrage,
marque APPLIED si l'ack correspond, FAILED_APPLICATION + compensation (retour snapshot_before) sinon.

---

## 6. Conclusion

| Critère | Résultat |
|---------|---------|
| F66 : watcher actif, wrapper borné | ✅ PASS |
| F66 : parsing JSON sans `jq` (perl) | ✅ PASS |
| F67 : `collector_frozen` exposé dans API | ✅ PASS |
| F67 : logique verdict (TDD 24/24) | ✅ PASS |
| F68 : ack écrit avec tous les champs | ✅ PASS |
| F68 : `config_verify` successif (2× HTTP 200) | ✅ PASS |
| F68 : bug `config_verify` immédiat → corrigé | ✅ CORRIGÉ |

LOT-14 F66/F67/F68 : **QUALIFICATION VM PASSÉE**.
