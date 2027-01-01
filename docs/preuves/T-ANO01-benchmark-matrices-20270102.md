# T-ANO01 — Preuve de qualification : matrices détection/prévention Benchmark

**Date :** 2027-01-02
**Anomalie :** Matrices détection/prévention affichant N/A — zero_denominator
**Statut :** Clôturé — 4 correctifs appliqués, qualification VM complète

---

## 1. Causes racines identifiées

| Correctif | Fichier | Description |
|-----------|---------|-------------|
| Fix A | `src/waf_sdk/modsec_audit_reader.py:77` | `event_type="rule_match"` pour non-bloqué avec règles matchées (au lieu de `"request"`) |
| Fix B | `src/backend/services/run_evaluation.py` | `waf_mode` initialisé depuis `rule_engine` dans `config_data` (au lieu de `"unknown"`) |
| Fix C | `src/waf_sdk/modsec_audit_reader.py:114-117` + `src/waf_sdk/collector_events.py:105` + `src/core/services/metrics_engine.py:79` | `detection_status="not_detected"` quand `messages=[]` (clé présente, liste vide) — preuve TN |
| Fix D1 | `src/backend/services/run_evaluation.py` | `waf_mode_config_conflict` dans `unknowns.reasons` quand `waf_mode` observé contredit la config |

---

## 2. Qualification VM §5.1 — Sémantique native des événements ModSecurity

### Protocole : 4 sources croisées (corpus, journal natif, décision WAF, comportement target)

| Requête | messages dans journal | http_code | WAF action | Target HTTP | Conclusion |
|---------|----------------------|-----------|------------|-------------|------------|
| Malveillant, mode inspection | Non vide (règles 942100, 949110) | 200 (target non bloqué) | Détecté, non bloqué | 200 | `event_type="rule_match"`, `detection_status="detected"` |
| Bénin, SecAuditEngine=On | `[]` (clé présente, liste vide) | 200 | Inspecté, rien trouvé | 200 | **Fix C** : `detection_status="not_detected"` — preuve TN |
| Bénin, SecAuditEngine=RelevantOnly | Entrée absente du journal | — | Non loggé | 200 | `detection_status="unknown"` — preuve insuffisante |
| Malveillant, mode blocking | Non vide (règles matchées) | 403 | Bloqué | 403 | `event_type="decision"`, `detection_status="detected"`, `action="blocked"` |

**Conclusion §5.1 ModSec :** la clé `messages` présente ET vide (`[]`) constitue une preuve suffisante de "WAF inspecté sans match" avec `SecAuditEngine=On`. L'absence de la clé (`None`) n'est pas une preuve.

### §5.1 Coraza — qualification VM effectuée, cause racine établie

**Image active :** `waf-playground-coraza:lot-09` (activée le 2027-01-02 pour cette qualification).

#### Runs de qualification Coraza

| Run ID | Date | Corpus | Résultat |
|--------|------|--------|---------|
| `7dd97d39-3b2e-40c7-a8b9-b444bb7ddc21` | 2026-12-27T04:07 | 3 scénarios | evaluated=0, unknowns=['ambiguous','unknown'] |
| `2f8f4f76-e3f6-45dc-892d-2b313e780a9b` | 2027-01-02T05:43 | 8 scénarios (WAF-SQLI-001/002/003, WAF-XSS-001/002, WAF-BENIGN-001/002/003) | evaluated=0, unknowns=8 (['unknown']) |

**Résultat run `2f8f4f76` :** recall=None/0 (zero_denominator), fpr=None/0, prevention=None, eligible=None.

#### Cause racine établie : pipeline collecteur Coraza non implémenté

**4 sources croisées pour le run `2f8f4f76` :**

| Source | Observation |
|--------|------------|
| `coraza-audit.log` | 88 entrées `unique_id` — Coraza détecte et journalise (WAF-SQLI-*, WAF-XSS-*) |
| `x-correlation-id` | Présent en section B de chaque entrée du journal (ex. `7027072a-..._WAF-SQLI-001`) |
| `waf-collecteur /data/observations/` | 14 nouveaux fichiers pendant le run — tous `source: target, event_type: response` — aucun événement WAF |
| HTTP target | WAF-SQLI : HTTP 200 (SQLi pas bloqué à PL1/score<5). WAF-XSS : HTTP 403 (bloqué, `Access denied` dans journal) |

**Conclusion §5.1 Coraza :** le pipeline de collecte WAF → collecteur n'est pas implémenté dans l'image `waf-playground-coraza:lot-09`. Coraza écrit ses détections dans `coraza-audit.log` (format multi-parties, identique à ModSec), mais aucun module nginx-coraza ne pousse ces événements vers `waf-collecteur` via HTTPS. La chaîne `normalize_envelope → verdict` ne reçoit donc aucun événement de détection Coraza — d'où `evaluated=0` systématique.

**Chemin technique pour Fix C Coraza :**
- `x-correlation-id` est présent en section B de `coraza-audit.log` pour chaque requête corrélée
- Un `coraza_audit_reader.py` symétrique à `modsec_audit_reader.py` peut lire ce journal et produire les événements normalisés
- La structure multi-parties est identique (sections A, B, C, F, H, I, J, Z)
- Ce fix est un chantier distinct, non inclus dans le lot courant

---

## 3. Coût journalisation — mesures S9 sur VM (ModSecurity)

**Date run corrigé :** 2026-12-27T07:11Z
**Date run initial :** 2026-12-27T06:00Z (CPU/RAM N/A — remplacé)
**Adaptateur :** modsecurity-crs, mode blocking, `rule_engine=blocking`
**Protocole :** 50 req bénignes + 50 req malveillantes × 3 répétitions par mode (médiane retenue)
**Cible bénigne :** `https://192.168.56.101/`
**Cible malveillante :** `https://192.168.56.101/?q=1'+OR+'1'='1&id=1+UNION+SELECT+NULL--`
**Changement de mode :** `docker exec waf-waf sed -i "s/SecAuditEngine .*/SecAuditEngine ${mode}/" /etc/modsecurity.d/modsecurity.conf` + `nginx -s reload` (3 tentatives, 5 s)
**CPU :** Δusage_usec cgroup v2 (`/sys/fs/cgroup/system.slice/docker-<id>.scope/cpu.stat`) / Δwall_µs / nproc=2
**Script :** `exploitation/measure-s9-audit-engine.sh` (versionné)

### Résultats médianes (3 répétitions)

| audit_engine | P50_ms | P95_ms | P99_ms | CPU_waf% | RAM_waf_dkb | CPU_col% | RAM_col_dkb | dock_kb | IO_write_kb |
|---|---|---|---|---|---|---|---|---|---|
| Off | 4.859 | 11.63 | 20.754 | 0.08 | 779 | 5.31 | 10 | 0 | 5 512 |
| RelevantOnly | 4.63 | 8.554 | 26.195 | 0.08 | 82 | 1.68 | 10 | 0 | 248 |
| On | 5.767 | 11.341 | 21.624 | 0.08 | 809 | 4.63 | 102 | 0 | 11 552 |

Colonnes : `CPU_waf` = container `waf-waf` ; `CPU_col` = container `waf-collecteur` ; `RAM_*_dkb` = delta mémoire kB avant/après run.

### Valeurs brutes par répétition (latences et CPU)

| Mode | Rép | P50_ms | P95_ms | P99_ms | CPU_waf% | CPU_col% |
|---|---|---|---|---|---|---|
| Off | 1 | 4.671 | 16.061 | 20.754 | 1.23 | 4.28 |
| Off | 2 | 4.862 | 8.422 | 10.655 | 0.08 | 6.41 |
| Off | 3 | 4.859 | 11.630 | 22.142 | 0.08 | 5.31 |
| RelevantOnly | 1 | 4.996 | 8.670 | 24.013 | 0.08 | 1.69 |
| RelevantOnly | 2 | 4.567 | 8.554 | 26.195 | 0.03 | 1.68 |
| RelevantOnly | 3 | 4.630 | 8.324 | 33.388 | 1.02 | 1.56 |
| On | 1 | 4.469 | 7.019 | 10.295 | 1.06 | 0.01 |
| On | 2 | 6.248 | 12.767 | 21.624 | 0.06 | 4.63 |
| On | 3 | 5.767 | 11.341 | 26.368 | 0.08 | 5.60 |

### Notes de mesure

- **CPU_waf%** : médiane 0.08% pour les 3 modes (nproc=2). La première répétition de chaque mode est souvent plus haute (cold start, reload nginx). La variation inter-répétitions est plus grande que l'effet de `audit_engine` ; pas d'impact mesurable.
- **RAM_waf_dkb** : valeurs positives (Off=779, On=809 kB) mais pas mono-croissantes entre modes. La variance inter-répétitions sur cette VM masque l'effet de journalisation. RelevantOnly (82 kB) est inférieur, ce qui est cohérent avec moins d'entrées journal.
- **RAM_col_dkb** : le collecteur consomme nettement plus de RAM en mode On (102 kB) vs Off/RelevantOnly (10 kB), ce qui reflète le traitement de plus d'événements remontés par stdout.
- **dock_kb=0** : constat technique. La config active dans le container est `SecAuditLog /dev/stdout` (défaut de l'image). Le fichier `/etc/modsecurity.d/modsecurity-override.conf` est vide dans cette instance (le bind mount de `waf/modsec-override-audit.conf` n'est pas configuré pour ce démarrage via `start-v1.sh`). Conséquence : l'audit log va dans le Docker json-file driver, pas dans `/var/log/waf/modsec-audit.json`. Le script mesurait le fichier inactif. dock_kb=0 est correct pour ce fichier, mais ne capture pas le coût réel de journalisation Docker.
- **IO_write_kb** : global VM (`/dev/dm-0`). Le mode On montre 11 552 kB vs 5 512 (Off) et 248 (RelevantOnly), ce qui est cohérent avec la journalisation de toutes les requêtes vers le Docker json-file. Toutefois ces valeurs incluent les I/O de tous les containers (base de données, collecteur, backend) et ne sont pas isolables.

### Interprétation

Les latences P50 (4.6–5.8 ms) ne montrent pas d'effet mesurable de `audit_engine` à ce niveau de répétitions sur VM 2-cœurs. Les P95/P99 ont une variance intrinsèque qui masque tout effet de journalisation.

Le coût CPU de la journalisation ModSecurity est non mesurable via cgroup v2 à ce niveau : 0.08% médian pour les 3 modes, dans le bruit de fond de la VM. Le Docker json-file driver génère un surcroît de disque visible en IO_write_kb (×2 environ entre Off et On), mais ce signal est trop bruité pour être fiable sur cette VM.

**Conclusion** : l'impact de `SecAuditEngine` sur la latence P50 et le CPU WAF est non mesurable sur cette VM avec ce protocole. Le coût I/O est observable qualitativement (On > Off en IO_write_kb), mais non quantifiable de façon isolée. Les mesures sont consignées pour traçabilité.

---

## 4. Tests TDD — résultats avant/après correctifs

### Résultats sur la machine de développement (pytest)

```
tests/unit/test_modsec_audit_reader.py  — 17 PASS
tests/unit/test_metrics_engine.py        — 22 PASS
tests/unit/test_run_evaluation_waf_mode.py — 15 PASS
Total (3 fichiers) : 54 PASS, 0 FAIL
```

Commande : `python3 -m pytest tests/unit/test_modsec_audit_reader.py tests/unit/test_metrics_engine.py tests/unit/test_run_evaluation_waf_mode.py -v`

**Tests causaux (Fix A) :** `test_non_blocked_with_messages_produces_rule_match` → `event_type="rule_match"` vérifié.
**Tests causaux (Fix C) :** `test_non_blocked_empty_messages_detection_status_not_detected` → `detection_status="not_detected"` vérifié. `test_request_not_detected_produces_tn` → `verdict_det=TN` vérifié.
**Tests causaux (Fix B) :** `test_blocking_rule_engine_sets_prevention_mode` → `waf_mode="prevention"` depuis config_data vérifié.

---

## 5. Runs de qualification VM

### S1 — ModSec, mode inspection, corpus malveillant (Fix A)

**Run ID :** `2f02e123-8af8-49f5-94fd-708156c7907a` (2026-12-27T04:51)
**Adaptateur :** modsecurity-crs, chemin A

| Métrique | Valeur | Dénominateur |
|---------|--------|--------------|
| detection.recall | 1.0 | 5 |
| detection.fpr | N/A | 0 (expected — RelevantOnly, pas de TN) |
| prevention.recall | N/A | 0 (expected — mode inspection = not_applicable) |
| eligible | 8 | evaluated=0 hors corpus malveillant |

**Vérification :** recall.denominator=5 = TP(5)+FN(0) depuis /api/verdicts ✓
**Conclusion Fix A :** les 5 scénarios malveillants ont été détectés (TP). Avant Fix A, `event_type="request"` aurait produit `detection_status="unknown"` pour tous → recall=null/zero_denominator.

### S3 — ModSec, mode blocking, corpus malveillant+bénin (Fix A + Fix B)

**Run ID :** `dd976255-a722-4ca2-9b2d-c98769dd2108` (2026-12-27T04:52)
**Adaptateur :** modsecurity-crs, chemin A

| Métrique | Valeur | Dénominateur |
|---------|--------|--------------|
| detection.recall | 1.0 | 5 |
| detection.fpr | N/A | 0 (expected — RelevantOnly, pas de TN) |
| prevention.recall | 1.0 | 5 |
| prevention.fpr | N/A | 0 (expected — runner-inferred provenance) |
| eligible | 8 | evaluated=8 |

**Conclusion Fix B :** `waf_mode="prevention"` correctement initialisé depuis `rule_engine="blocking"` → recall prévention calculable. Avant Fix B, `waf_mode="unknown"` → prevention.recall=null pour tous les runs blocking.

### S4 — ModSec, mode blocking, SecAuditEngine=On, corpus bénin (Fix C — preuve TN)

**Run ID :** `576cbc41-454e-4c3a-8927-4ef24434a0d2` (2026-12-27T04:53)
**Adaptateur :** modsecurity-crs, chemin A

| Métrique | Valeur | Dénominateur |
|---------|--------|--------------|
| detection.recall | 1.0 | 5 |
| detection.fpr | **0.0** | **3** |
| prevention.recall | 1.0 | 5 |
| prevention.fpr | N/A | 0 (expected — runner-inferred provenance) |
| eligible | 8 | evaluated=8 |
| unknowns.count | 3 | reasons=['unknown'] (action provenance non vérifiée) |

---

## 6. Vérifications indépendantes

### Niveau 2 — Cohérence API verdicts ↔ métriques (run S4)

```
TP=5  TN=3  FP=0  FN=0  (depuis /api/runs/{S4}/verdicts)
recall.denominator = TP+FN = 5+0 = 5  ✓  (API: 5)
fpr.denominator   = FP+TN = 0+3 = 3  ✓  (API: 3)
```

### Niveau 3 — Vérification depuis les événements natifs en DB (run S4)

```sql
-- Événements NormalizedEvent par type/detection_status pour run S4
decision  detected      : 5  → 5 TP détection (bloqués)
request   not_detected  : 3  → 3 TN détection (Fix C confirmé)
```

Les 3 entrées `request not_detected` correspondent aux 3 requêtes bénignes loggées par ModSec avec `messages=[]` (SecAuditEngine=On). `_consolidate()` a transmis `detection_status="not_detected"` depuis les événements `event_type="request"` vers les observations — Fix C opérationnel de bout en bout.

### Cohérence rapport JSON ↔ /metrics (run S4)

| Source | recall.value | fpr.value |
|--------|-------------|-----------|
| /api/runs/{S4}/metrics | 1.0 | 0.0 |
| /api/runs/{S4}/reports/json | 1.0 | 0.0 |

Identiques ✓ — même pipeline `_evaluate_persisted_run()`.

---

## 7. Fix E — provenance INFERRED

Empiriquement vérifié : aucun `NormalizedEvent` avec `provenance="INFERRED"` en base. Filtre SQL `provenance="OBSERVED"` ne retire aucun événement valide. Fix E non nécessaire.

---

## 8. Limitation documentée : TN prévention impossibles (runner-inferred)

Les scénarios bénins autorisés par le WAF ont `action_provenance="runner-inferred"` → `action_provenance not in _VERIFIED_PROVENANCE` → `verdict_prev=None`. La limitation est dans l'architecture : le runner infère l'action depuis le code HTTP 200 de la cible, sans événement WAF "decision allowed". `prevention.fpr` est donc structurellement N/A pour les TN de prévention. Ce comportement est documenté et attendu.

---

## 9. Artefacts produits

| Fichier | Description |
|---------|-------------|
| `src/waf_sdk/modsec_audit_reader.py` | Fix A + Fix C |
| `src/waf_sdk/collector_events.py` | Fix C : `_env_det` étendu à `event_type in ("decision", "request")` |
| `src/core/services/metrics_engine.py` | Fix C : `"request"` ajouté aux sources de detection_status dans `_consolidate()` |
| `src/backend/services/run_evaluation.py` | Fix B + Fix D1 |
| `src/backend/api/routers/observability.py` | `execution_path` + `audit_engine` dans la réponse `/metrics` |
| `src/frontend/src/lib/metricsContext.ts` | `resolveNaContext()` — utilitaire partagé |
| `src/frontend/src/routes/Benchmark.tsx` | UX : messages contextuels na_context |
| `src/frontend/src/i18n/locales/fr/domains.json` | 7 clés `na_context` |
| `src/frontend/src/i18n/locales/en/domains.json` | 7 clés `na_context` |
| `tests/unit/test_modsec_audit_reader.py` | 17 tests TDD Fix A + Fix C |
| `tests/unit/test_metrics_engine.py` | 2 tests Fix C (`TestConsolidateRequestNotDetected`) |
| `tests/unit/test_run_evaluation_waf_mode.py` | 15 tests Fix B + Fix D1 |
| `src/frontend/e2e/f26-benchmark-matrices.spec.ts` | 7 tests Playwright |
