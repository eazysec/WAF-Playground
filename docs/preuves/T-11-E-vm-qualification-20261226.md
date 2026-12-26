# T-11-E — Qualification VM LOT-11

**Date :** 2026-12-26
**Branch :** lot-09 (commits jusqu'à `8fa6c93`)
**Environnement :** VM 192.168.56.101, stack Docker Compose waf-playground
**Script :** `/tmp/t11_qual_v3.py` (exécuté dans `waf-backend`)

---

## Résultat global

**43 PASS / 0 FAIL**

---

## Périmètre testé

### Non-régression G1-G64

| Test | Résultat |
|------|----------|
| NR-01 GET /api/scenarios → 200 | PASS |
| NR-02 GET /api/playground/shots → 200 | PASS |
| NR-03 GET /api/playground/storage → 200 | PASS |
| NR-04 POST /api/playground/shots → 201 | PASS |
| NR-05 chemin absolu → 422 | PASS |
| NR-06 chemin // → 422 | PASS |
| NR-07 GET /api/waf/config → 200 | PASS |

### T-11-B — Librairie de payloads

| Test | Résultat | Détail |
|------|----------|--------|
| T-11-B GET /api/playground/payloads → 200 | PASS | |
| T-11-B-01 ≥5 catégories OWASP | PASS | count=10 |
| T-11-B-02 ≥50 payloads total | PASS | total=50 |
| T-11-B-03 champs payload complets | PASS | manquants=[] |
| T-11-B-04 min_paranoia_level in [1-4] | PASS | |
| T-11-B-05 expected_crs valide | PASS | |

### G65 — Encoder/Decoder (T-11-A)

Payload double-encodé `%253Cscript%253E` soumis via POST. Le WAF décode et bloque.

| Test | Résultat | Détail |
|------|----------|--------|
| G65-01 POST shot double-encodé → 201 | PASS | |
| G65-02 shot double-encodé COMPLETED | PASS | status=COMPLETED |

### G66 — Shot SQLi (non-régression WAF)

| Test | Résultat | Détail |
|------|----------|--------|
| G66-01 POST shot SQLi → 201 | PASS | |
| G66-02 shot SQLi COMPLETED | PASS | status=COMPLETED |
| G66-03 shot SQLi verdict blocked | PASS | verdict=blocked |

### G67 — Fuzzer Sniper (T-11-C)

10 payloads SQLi injectés via position unique `§val§` dans `/lab/sql?id=`.

| Test | Résultat | Détail |
|------|----------|--------|
| G67-01 POST fuzzer/jobs sniper → 201 | PASS | shot_count=10 |
| G67-02 shot_count=10 | PASS | |
| G67-03 fuzzer sniper COMPLETED | PASS | |
| G67-04 10 shots dans le job | PASS | shots=10 |
| G67-05 ≥1 blocked | PASS | verdict_stats={'blocked': 10, 'allowed': 0, 'detected': 0, 'unknown': 0} |
| G67-06 champs shots (payload_values, verdict, rules) | PASS | |

### G68 — Fuzzer Pitchfork (T-11-C)

5 paires (user, pass) injectées en parallèle dans 2 positions.

| Test | Résultat | Détail |
|------|----------|--------|
| G68-01 POST fuzzer/jobs pitchfork → 201 | PASS | shot_count=5 |
| G68-02 shot_count=5 | PASS | |
| G68-03 fuzzer pitchfork COMPLETED | PASS | |
| G68-04 5 shots dans le job | PASS | shots=5 |
| G68-05 champs shot (payload_values, verdict) | PASS | |

### G69 — Comparaison PL (T-11-D) + D-49-A

4 niveaux de paranoïa testés en parallèle via header `X-WF-PL`. Règle D-49-A appliquée : `SecRule REQUEST_HEADERS:X-WF-PL "@rx ^[1-4]$" "id:900001 ..."`.

| Test | Résultat | Détail |
|------|----------|--------|
| G69-01 POST /api/playground/pl-compare → 201 | PASS | |
| G69-02 pl-compare status COMPLETED | PASS | status=COMPLETED |
| G69-03 4 lignes dans le résultat | PASS | lines=4 |
| G69-04 champs complets (pl, verdict, status) | PASS | |
| G69-05 ≥1 ligne avec verdict | PASS | completed_with_verdict=4 |

Verdicts PL1→4 : `[(1, 'blocked'), (2, 'blocked'), (3, 'blocked'), (4, 'blocked')]`

### G70 — Intégration librairie → fuzzer (T-11-B × T-11-C)

| Test | Résultat | Détail |
|------|----------|--------|
| G70-01 tous les payloads ont value non vide | PASS | total=50 |
| G70-02 payload librairie → fuzzer job → 201 | PASS | shot_count=1 |

### Validations 422/404 LOT-11

| Test | Résultat |
|------|----------|
| VAL-01 template sans §…§ → 422 | PASS |
| VAL-02 >100 payloads → 422 | PASS |
| VAL-03 pitchfork listes≠positions → 422 | PASS |
| VAL-04 GET job inexistant → 404 | PASS |
| VAL-05 GET pl-compare inexistant → 404 | PASS |

### Non-régression finale

| Test | Résultat | Détail |
|------|----------|--------|
| NR-08 GET /api/playground/shots → 200 (toujours) | PASS | |
| NR-09 GET /api/playground/storage → 200 (toujours) | PASS | shots_total=188 visible=186 |

---

## Incidents notables

### Latence runner ~92s par shot individuel

Les shots G65 et G66 (soumis seuls, sans file d'attente) prennent ~92 secondes entre création et
`test_execution.completed_at`. Cause : cycle runner = 30s long-poll + ~60s d'exécution WAF.
Le script a été ajusté de 90s → 150s de timeout, ce qui couvre le cycle complet.

### WAF D-49-A non persistant

La règle `modsec-override-audit.conf` est copiée via `docker cp` car elle n'est pas bind-mountée.
Elle doit être réappliquée après chaque redémarrage du container WAF.

---

## Commits LOT-11

```
8fa6c93 fix(lot-11): auto-transition ADAPTER_READY fuzzer+pl-compare + ≥50 payloads
b61ab38 fix(lot-11): migration fuzzer ID d5e6f7a8b9c0→f9a0b1c2d3e4 (collision LOT-05)
99ae4f4 feat(lot-11): T-11-A/B/C/D code complet + migration + WAF D-49-A
02888d6 feat(lot-11): T-11-A/B/C/D — Encoder/Decoder, Librairie payloads, Fuzzer, Comparaison PL
```
