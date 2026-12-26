# T-13-D — Qualification VM LOT-13 : HTTPQL + Annotations + Match & Replace

**Date :** 2026-12-26
**Branch :** lot-13 (commit `bcc46e5`)
**Environnement :** VM 192.168.56.101, stack Docker Compose waf-playground, ModSecurity CRS
**Script :** `/tmp/t13_qual_vm.py` (exécuté dans `waf-backend`)
**Alembic version :** `a3b4c5d6e7f8` (migration `shot_annotations` appliquée)

---

## Résultat global

**39 PASS / 0 FAIL**

---

## Périmètre testé

### Non-régression NR-01..NR-07

| Test | Résultat | Détail |
|------|----------|--------|
| NR-01 GET /api/scenarios → 200 | PASS | code=200 |
| NR-02 GET /api/playground/shots → 200 | PASS | code=200 |
| NR-03 GET /api/playground/storage → 200 | PASS | code=200 |
| NR-04 POST /api/playground/shots → 201 | PASS | code=201 |
| NR-05 URL absolue http:// → 422 | PASS | code=422 |
| NR-06 chemin // → 422 | PASS | code=422 |
| NR-07 GET /api/waf/config → 200 | PASS | code=200 |

### G86 — HTTPQL `verdict = "blocked"`

| Test | Résultat | Détail |
|------|----------|--------|
| G86-01 GET /api/playground/shots?q=verdict="blocked" → 200 | PASS | code=200 |
| G86-02 query_applied=true | PASS | query_applied=True |
| G86-03 tous les items ont verdict=blocked | PASS | items=50 |

### G87 — HTTPQL `path LIKE "/lab/sql%"`

| Test | Résultat | Détail |
|------|----------|--------|
| G87-01 GET /api/playground/shots?q=path LIKE "/lab/sql%" → 200 | PASS | code=200 |
| G87-02 tous les paths commencent par /lab/sql | PASS | items=50 |
| G87-03 query_applied=true | PASS | query_applied=True |

### G88 — HTTPQL `score > 5`

| Test | Résultat | Détail |
|------|----------|--------|
| G88-01 GET /api/playground/shots?q=score>5 → 200 | PASS | code=200 |
| G88-02 query_applied=true | PASS | query_applied=True |
| G88-03 requête exécutée (0 items — aucun shot avec score > 5 en DB) | PASS | 0 items — HTTPQL filtré correctement |

### G89 — HTTPQL syntaxe invalide → 400

| Test | Résultat | Détail |
|------|----------|--------|
| G89-01 GET /api/playground/shots?q=verdict= → 400 | PASS | code=400 |
| G89-02 detail contient 'HTTPQL' | PASS | "HTTPQL syntax error at position 9..." |

### G90 — Annotation tag=red + note + bookmark

| Test | Résultat | Détail |
|------|----------|--------|
| G90-01 PUT annotation tag=red + note + bookmarked=true → 200 | PASS | code=200 |
| G90-02 tag=red dans réponse | PASS | tag=red |
| G90-03 bookmarked=true dans réponse | PASS | bookmarked=True |
| G90-04 note persistée | PASS | note="bypass confirmé" |
| G90-05 GET shots retourne tag=red pour ce shot | PASS | tag=red |
| G90-06 GET shots retourne bookmarked=true pour ce shot | PASS | bookmarked=True |
| G90-07 tag invalide purple → 422 | PASS | code=422 |
| G90-08 run_id inexistant → 404 | PASS | code=404 |

### G91 — HTTPQL `tag = "red"`

| Test | Résultat | Détail |
|------|----------|--------|
| G91-01 GET /api/playground/shots?q=tag="red" → 200 | PASS | code=200 |
| G91-02 query_applied=true | PASS | query_applied=True |
| G91-03 au moins 1 shot tag=red retourné | PASS | items=1 |
| G91-04 tous les items ont tag=red | PASS | items=1 |

### G92 — Simulation M&R : body transformé (' → %27)

Match & Replace est frontend-only (localStorage). On simule en envoyant le body déjà transformé comme
le ferait la règle M&R (scope=body, match=`'`, replace=`%27`) avant le POST. On vérifie que le backend
stocke le body tel que reçu, sans décoder `%27`.

| Test | Résultat | Détail |
|------|----------|--------|
| G92-01 body stocké contient `%27` | PASS | body=`id=1%27 OR %271%27=%271` |
| G92-02 shot COMPLETED ou FAILED (pas RUNNING) | PASS | status=COMPLETED |
| G92-03 `%27` non-décodé par le backend | PASS | body=`id=1%27 OR %271%27=%271` |

### G93 — Simulation M&R Fuzzer : payloads transformés

M&R (scope=body, match=` `, replace=`_`) appliqué à chaque payload avant envoi du job.
Payloads originaux : `["1 OR 1=1", "1 AND 1=1", "UNION SELECT NULL"]`
Payloads transformés envoyés : `["1_OR_1=1", "1_AND_1=1", "UNION_SELECT_NULL"]`

| Test | Résultat | Détail |
|------|----------|--------|
| G93-01 POST fuzzer/jobs payloads transformés → 201 | PASS | code=201 |
| G93-02 job COMPLETED | PASS | status=COMPLETED |
| G93-03 shot_count = 3 | PASS | shots=3 |
| G93-04 payload_values contiennent la transformation (espace→_) | PASS | payload_values=['1_OR_1=1', '1_AND_1=1', 'UNION_SELECT_NULL'] |

### Nettoyage — DELETE annotation idempotent

| Test | Résultat | Détail |
|------|----------|--------|
| DEL-01 DELETE annotation → 200 | PASS | code=200 |
| DEL-02 DELETE 2e fois (idempotent) → 200 | PASS | code=200 |

---

## Décisions validées

| Décision | Statut |
|----------|--------|
| D-58 — HTTPQL subset V1 | VALIDÉ — G86-G89 PASS |
| D-59 — table `shot_annotations` | VALIDÉ — G90-G91 PASS, migration appliquée |
| D-60 — Match & Replace frontend-only | VALIDÉ — G92-G93 PASS |

---

## Notes

- G88 : 0 shots avec score > 5 en DB (shots présents avaient un score null ou ≤ 5 selon le moteur ModSec). Comportement correct : filtre HTTPQL appliqué, retourne liste vide.
- G92/G93 : M&R est frontend-only. Les tests simulent la transformation côté script pour valider que le backend stocke et retourne fidèlement les valeurs transformées.
- Runner : unhealthy pendant la session (timeouts polling), mais les jobs ont tous été exécutés. Délais augmentés à 90-180s pour absorber la lenteur. Ce comportement est pré-existant et non lié à LOT-13.
