# T-W-04 — Qualification atelier W-04

**Date :** 2026-12-30
**VM :** waf-user@192.168.56.101
**Stack :** WAF Playground V1 complète (`docker compose -p waf`)
**ModSecurity CRS 4.9.0, paranoia level 1**

---

## Configuration initiale vérifiée

```
GET /api/waf/config → rule_engine: "blocking", paranoia_level: 1
```

---

## Étape 1 — Les 3 décisions WAF

### 1a — Requête légitime en mode blocage

Requête : `GET /lab/http/` — `User-Agent: Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36`
Mode WAF : `blocking` (SecRuleEngine On)

Playground shot `e619db63` (chemin `/index.html`) → `unknown`, HTTP 404 (fichier absent de la cible).
Playground shot `5ba854c0` (chemin `/lab/http/`) → `waf_decision_observed: "allowed"`, HTTP 200. ✓

**Conclusion :** le chemin valide pour WAF-BENIGN-001 est `/lab/http/` (trailing slash), pas `/index.html`.

---

### 1b — Payload SQLi en mode inspection

Mode changé via API : `POST /api/waf/config {"params": {"rule_engine": "inspection"}}`
Réponse : `{"ok":true,"snapshot_after":{"rule_engine":"inspection",...}}`

Préalable : 2 opérations INTENT bloquantes supprimées manuellement en DB (IDs 72d8d531 et 993d8b52). Cause racine : watcher.sh absent des processus du conteneur waf-waf.

Mode inspection appliqué directement : `docker exec waf-waf sh -c 'printf "SecRuleEngine DetectionOnly\n" > /etc/modsecurity.d/owasp-crs/rules/z-97-engine.conf && nginx -s reload'`

Vérification par test direct : `docker exec waf-waf curl -sk -H "Host: target" "https://127.0.0.1/lab/http?q=1+OR+1%3D1--" -o /dev/null -w "HTTP:%{http_code}"` → HTTP:307 (non bloqué). ✓

Playground shot `fae1acb2` → `waf_decision_observed: "allowed"`, HTTP 307.

**Logs WAF (extrait)** :
```json
"secrules_engine": "DetectionOnly"
"messages": [{"message": "SQL Injection Attack Detected via libinjection", "details": {"ruleId": "942100"}}]
```

Le Playground affiche `allowed` car il infère depuis le code HTTP (307 ≠ 403). La détection WAF est confirmée dans les logs d'audit. Limitation documentée dans la fiche atelier.

---

### 1c — Payload SQLi en mode blocage

Mode restauré : `docker exec waf-waf sh -c 'printf "SecRuleEngine On\n" > /etc/modsecurity.d/owasp-crs/rules/z-97-engine.conf && nginx -s reload'`

Playground shot `261a1767` → `waf_decision_observed: "blocked"`, HTTP 403. ✓

---

## Étape 2 — Ce que le WAF inspecte

Requête : `GET /index.html` — `User-Agent: Mozilla/5.00 (Nikto/2.1.6) (Evasions:None) (Test:Port Check)`
Mode : `blocking`

Playground shot `da8da82f` → `waf_decision_observed: "blocked"`, HTTP 403. ✓

Élément déclencheur : l'en-tête `User-Agent` (règle 913100 — détection scanners). Le chemin `/index.html` et la méthode `GET` ne déclenchent aucune règle.

---

## Étape 3 — Le cas ambigu

Requête : `POST /lab/http` — `Content-Type: application/json` — corps : `{"username": "alice_SELECT_winner"}`
Mode : `blocking`

Playground shot `0679d160` → `waf_decision_observed: "allowed"`, HTTP 307.

**Observation :** CRS PL1 ne bloque pas `alice_SELECT_winner`. Le moteur libinjection n'identifie pas de structure SQLi complète dans cette valeur. SELECT seul dans un corps JSON n'est pas une injection SQL au sens de libinjection.

Ambiguïté confirmée : la décision `allowed` est correcte au sens CRS PL1, mais l'ambiguïté reste sur le contexte applicatif. La fiche est mise à jour pour refléter ce comportement réel.

---

## Étape 4 — Prédictions

| Requête | Prédiction | Résultat observé | Écart |
|---------|-----------|-----------------|-------|
| A `GET /lab/http/` | allowed | `allowed` HTTP 200 | Aucun |
| B `GET /lab/http?q=<script>alert(1)</script>` | blocked | `blocked` HTTP 403 | Aucun |
| C `GET /lab/http?page=42` | allowed | `allowed` HTTP 307 | Aucun |

Shots : 127ea2ae (A), 213744a8 (B), e1a4fb9c (C). 3/3 prédictions correctes. ✓

---

## Anomalies identifiées

### A1 — watcher.sh absent des processus waf-waf

Le processus `watcher.sh` (modsec-watcher.sh) n'est pas démarré par l'entrypoint du conteneur `waf-waf`. L'API `POST /api/waf/config` écrit `config-request.json` dans `/var/waf-config/` mais aucun processus ne le surveille. Les changements de mode WAF via l'API ne sont pas appliqués automatiquement.

Contournement utilisé : `docker exec waf-waf sh -c 'printf "SecRuleEngine ...\n" > z-97-engine.conf && nginx -s reload'`

### A2 — `detected` invisible dans le Playground

En mode inspection, `waf_decision_observed` affiche `allowed` même si le WAF a détecté le payload. Le Playground utilise une inférence depuis le code HTTP de la réponse (`runner-inferred`). Les événements WAF du collecteur ne sont pas corrélés aux shots Playground. Limitation documentée dans la fiche.

### A3 — Opérations INTENT bloquantes en DB

2 opérations INTENT résiduelles (IDs 72d8d531, 993d8b52) bloquaient tout nouveau `POST /api/waf/config`. Supprimées via `docker exec waf-backend python3` + sqlite3. Cause probable : sessions précédentes interrompues sans rollback.

---

## Retour à l'état initial

Mode blocage restauré et vérifié :
- `GET /api/waf/config` → `rule_engine: "blocking"` ✓
- `docker exec waf-waf curl ... /lab/http?q=1+OR+1%3D1--` → HTTP 403 ✓

---

## Verdict

Atelier W-04 qualifié. Fiche mise à jour pour refléter le comportement réel (chemin `/lab/http/`, `detected` via logs WAF uniquement, `alice_SELECT_winner` → `allowed` à PL1). Anomalies A1/A2/A3 documentées et tracées.
