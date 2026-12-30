# T-W-11-01 — Qualification atelier W-11-01

**Date :** 2026-12-31
**VM :** waf-user@192.168.56.101
**Stack :** WAF Playground V1 complète (`docker compose -p waf`)
**ModSecurity CRS 4.9.0, paranoia level 1**

---

## Configuration initiale vérifiée

```
GET /api/waf/config → rule_engine: "blocking", paranoia_level: 1
GET /api/playground/payloads → catégorie A03 — Injection : 8 payloads SQLi disponibles
```

---

## Vérification Librairie payloads (A03 — Injection)

```
GET /api/playground/payloads
→ Catégorie "A03 Injection" disponible, 8 payloads SQLi :
  sqli-basic-01   : ' OR 1=1--
  sqli-basic-02   : ' OR 'a'='a
  sqli-union-01   : ' UNION SELECT 1,2,3--
  sqli-stacked-01 : '; DROP TABLE users--
  sqli-encoded-01 : %27%20OR%201%3D1--
  sqli-encoded-02 : %27+OR+%271%27%3D%271
  sqli-comment-01 : admin'--
  sqli-sleep-01   : '; WAITFOR DELAY '0:0:5'--
```

---

## Session 1 — Mode blocage (rule_engine: blocking, PL1)

**Template :** `GET /lab/http?q=§q§`, stratégie Sniper, 8 payloads SQLi.

```
POST /api/playground/fuzzer/jobs
{
  "strategy": "sniper",
  "method": "GET",
  "path": "/lab/http?q=§q§",
  "positions": ["q"],
  "payload_lists": [[8 payloads SQLi]]
}
→ job_id: 45de9461-38ad-4dbc-ab8a-599c2de46cdf
  shot_count: 8
```

**Résultats (COMPLETED) :**

| Payload | Verdict | Règles déclenchées |
|---------|---------|-------------------|
| `' OR 1=1--` | blocked | 942100 |
| `' OR 'a'='a` | blocked | 942100 |
| `' UNION SELECT 1,2,3--` | blocked | 942100 |
| `'; DROP TABLE users--` | blocked | 942100 |
| `%27%20OR%201%3D1--` | blocked | 942100 |
| `%27+OR+%271%27%3D%271` | blocked | 942100 |
| `admin'--` | blocked | 942100 |
| `'; WAITFOR DELAY '0:0:5'--` | blocked | 932380 |

**Observation :** 8/8 payloads bloqués. Les 7 premiers déclenchent la règle 942100 (SQL Injection Attack Detected via libinjection). Le payload `'; WAITFOR DELAY '0:0:5'--` déclenche la règle 932380 (Remote Command Execution via Shell Command in Request) et non 942100 — le moteur libinjection ne l'identifie pas comme SQLi structurelle, mais les mots-clés WAITFOR DELAY déclenchent la règle RCE.

Les payloads URL-encodés (sqli-encoded-01 : `%27%20OR%201%3D1--`, sqli-encoded-02 : `%27+OR+%271%27%3D%271`) sont bloqués avec la même règle 942100 que leurs équivalents non encodés. Confirmation : `t:urlDecodeUni` appliqué par CRS décode `%27` → `'` avant l'évaluation des règles.

---

## Session 2 — Mode détection (rule_engine: inspection, PL1)

```
POST /api/waf/config {"params": {"rule_engine": "inspection"}}
→ ok: true, rule_engine after: inspection

POST /api/playground/fuzzer/jobs (mêmes payloads, même template)
→ job_id: 9f0f8d53-913a-4623-9d3b-877b7cd41dad
```

**Résultats (COMPLETED) :**

| Payload | Verdict | Règles déclenchées |
|---------|---------|-------------------|
| `' OR 1=1--` | unknown | 942100 |
| `' OR 'a'='a` | unknown | 942100 |
| `' UNION SELECT 1,2,3--` | unknown | 942100 |
| `'; DROP TABLE users--` | unknown | 942100 |
| `%27%20OR%201%3D1--` | unknown | 942100 |
| `%27+OR+%271%27%3D%271` | unknown | 942100 |
| `admin'--` | unknown | 942100 |
| `'; WAITFOR DELAY '0:0:5'--` | unknown | 932380 |

**Observation :** 8/8 verdicts `unknown` (non `allowed` comme indiqué dans la fiche atelier). Les règles sont toujours listées (détection active), mais le Fuzzer ne peut pas inférer `allowed` ou `detected` depuis le code HTTP en mode inspection. La requête passe (HTTP 307), le WAF logue la règle déclenchée, mais la corrélation collecteur n'est pas complète dans la fenêtre temporelle du Fuzzer → verdict `unknown`.

Différence pratique : en mode blocage, le Fuzzer distingue `blocked` (HTTP 403) depuis le code HTTP. En mode inspection, il ne peut pas distinguer `detected` de `allowed` → verdict `unknown`. Le champ `rules` indique toutefois que la règle s'est déclenchée.

---

## Retour à l'état initial

```
POST /api/waf/config {"params": {"rule_engine": "blocking"}}
→ ok: true, rule_engine after: blocking
```

---

## Anomalie identifiée

**A1 — Verdict `unknown` en mode inspection (au lieu de `allowed`)**

La fiche prédisait `allowed` en mode détection. Le verdict observé est `unknown`. La distinction est documentée dans W-04 : le Playground infère le verdict depuis le code HTTP. En mode inspection, le code HTTP est 307 (cible répond), pas 403. Le Fuzzer devrait retourner `allowed` (pas de blocage), mais il retourne `unknown` car le collecteur n'a pas terminé la corrélation dans la fenêtre temporelle. Les règles déclenchées sont visibles dans le champ `rules`.

**Impact :** la fiche atelier sera mise à jour : en mode inspection, le Fuzzer retourne `unknown` (et non `allowed`) pour les payloads détectés. Le champ `rules` reste la source fiable pour identifier les règles actives.

---

## Critères de réussite

- [x] Template configuré avec 1 position `§q§` (chemin `/lab/http?q=§q§`)
- [x] 8 payloads SQLi chargés depuis la Librairie et envoyés au Fuzzer
- [x] Session Sniper lancée en mode blocage → COMPLETED
- [x] 8/8 bloqués (7 par 942100, 1 par 932380)
- [x] Session répétée en mode inspection → verdicts `unknown` avec règles identifiées
- [x] Différence mode blocage/inspection notée
- [x] Retour à l'état initial (rule_engine: blocking)

---

## Observations réelles (remplacement des "hypothèses")

- 8 payloads SQLi de la Librairie : tous bloqués en mode prévention PL1. ✓
- Payloads URL-encodés (sqli-encoded-01/02) : mêmes règles que leurs équivalents non encodés (942100). ✓ — `t:urlDecodeUni` actif.
- `'; WAITFOR DELAY '0:0:5'--` : bloqué par règle 932380 (RCE), pas 942100 (SQLi).
- En mode inspection : verdicts `unknown` (non `allowed` comme prédit). Règles toujours visibles.

---

## Verdict

Atelier W-11-01 qualifié. Fiche à mettre à jour : verdict `unknown` (non `allowed`) en mode inspection, et règle 932380 pour `WAITFOR DELAY` au lieu de 942100.
