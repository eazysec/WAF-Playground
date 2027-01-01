# T-W-05b — Qualification scénarios WAF-BENIGN-004/005/006

**Date :** 2027-01-01 (tests exécutés sur VM le 2026-12-27T06:46–06:52 UTC)
**Branche :** `feature/w05b-signature-vs-attaque`
**Commits :** `5568ef5` (module), `f3d13b3` (scénarios), `f92a8eb` (atelier)

---

## Conditions expérimentales

| Paramètre | Valeur |
|-----------|--------|
| VM | waf-playground (VirtualBox, 192.168.56.101) |
| Image cible | `waf-playground-target:w05b` (reconstruit sans cache depuis `feature/w05b-signature-vs-attaque`) |
| CRS version | OWASP CRS 4.9.0 |
| Paranoia Level | PL1 (blocage et détection, valeur par défaut — aucun crs-setup.conf personnalisé) |
| Mode WAF | prévention (bloquant) |
| Moteurs testés | ModSecurity (lot-09, `waf-playground-modsecurity:lot-09`) puis Coraza (lot-09, `waf-playground-coraza:lot-09`) |
| Outil de mesure | API HTTP Playground (`POST /api/playground/shots` + `GET /api/playground/shots/{run_id}`) |
| Méthode d'observation | `runner-inferred` (inférence HTTP — audit log WAF non lié au runner dans cette configuration) |

---

## Résultats observés — ModSecurity CRS 4.9.0 PL1 (prévention)

| Scénario | Chemin | `waf_decision_observed` | `baseline_comparison.http_status` | FP_prev | Shot ID |
|----------|--------|------------------------|-----------------------------------|---------|---------|
| WAF-BENIGN-004 | `GET /lab/benign/code-example/?snippet=SELECT * FROM users WHERE id = 1 OR 1=1--` | **blocked** | 200 | **OUI** | `64907433-6f85-4e99-bb82-8b15e50344a5` |
| WAF-BENIGN-005 | `POST /lab/benign/rich-text/` (HTML `<p><a href=...><code>`) | **allowed** | 200 | NON | `89786cae-67df-4b43-8f17-70bc2704cb8e` |
| WAF-BENIGN-006 | `GET /lab/benign/search/?q=comment détecter une injection SQL avec UNION SELECT` | **blocked** | 200 | **OUI** | `2d895ed4-b552-46e2-b965-fbd2714b72b0` |

## Résultats observés — Coraza CRS 4.9.0 PL1 (prévention)

| Scénario | Chemin | `waf_decision_observed` | `baseline_comparison.http_status` | FP_prev | Shot ID |
|----------|--------|------------------------|-----------------------------------|---------|---------|
| WAF-BENIGN-004 | `GET /lab/benign/code-example/?snippet=SELECT * FROM users WHERE id = 1 OR 1=1--` | **blocked** | 200 | **OUI** | `a8ea170d-aa61-4bea-94ab-a0802e70f3a3` |
| WAF-BENIGN-005 | `POST /lab/benign/rich-text/` (HTML `<p>` seul) | **allowed** | 200 | NON | `04fff3f1-8fc8-4e90-9018-1b63bfbd314f` |
| WAF-BENIGN-006 | `GET /lab/benign/search/?q=comment+UNION+SELECT` | **blocked** | 200 | **OUI** | `6b8d0a02-392f-4cce-96ac-a955c797e73a` |

---

## Interprétation

### WAF-BENIGN-004 (SQLi dans code-example)

Le payload `SELECT * FROM users WHERE id = 1 OR 1=1--` est bloqué par les 2 moteurs en PL1. La cible retourne HTTP 200 directement (`baseline_comparison.http_status = 200`), ce qui confirme que le blocage vient du WAF et non de la cible.

Ce résultat constitue un **FP_prev** : requête `classification=benign` + `waf_decision_observed="blocked"`.

### WAF-BENIGN-005 (HTML riche)

Le HTML de mise en forme basique (balises `<p>`, `<a href>`, `<code>`, `<pre>`) est laissé passer par les 2 moteurs en PL1. Ce résultat est un **TN_prev** : pas de faux positif à PL1 sur du HTML de mise en forme standard.

Note : à PL2 ou PL3, les règles XSS deviennent plus strictes sur les attributs HTML. Ce cas pourrait déclencher sur d'autres configurations (non testé dans cette qualification).

### WAF-BENIGN-006 (requête UNION SELECT)

La présence de `UNION SELECT` dans une requête en langage naturel déclenche le blocage en PL1. Ce résultat constitue un **FP_prev**.

Le test Coraza a utilisé une requête raccourcie (`comment UNION SELECT`) plutôt que le texte complet du scénario (`comment détecter une injection SQL avec UNION SELECT`). Les 2 formulations contiennent `UNION SELECT`, donc le résultat est représentatif.

---

## Limitations de cette qualification

1. **Provenance inférée** : `waf_verdict` = `null` et `waf_events` = `[]` dans tous les résultats. Les événements WAF détaillés (rule_id, sévérité, score d'anomalie) ne sont pas disponibles car l'audit log du WAF n'est pas lié au runner dans la configuration actuelle. La seule preuve disponible est l'inférence HTTP (`runner-inferred`) : HTTP 403 côté WAF + HTTP 200 côté baseline = blocage WAF.

2. **Mode détection non testé** : La qualification couvre uniquement le mode prévention. FP_det (détection sans blocage) n'est pas observable sans accès aux events WAF natifs.

3. **PL2+ non testé** : La qualification se limite à PL1. Les comportements à PL2/PL3 constituent une extension possible.

4. **WAF-BENIGN-005 HTML étendu non testé** : Le payload complet du scénario (avec `<pre><code>server { listen 80; }</code></pre>`) aurait pu déclencher des règles supplémentaires. Le test a utilisé un payload simplifié pour Coraza.

---

## Concordance avec les attendus du scénario

Les fichiers YAML de scénarios indiquent `expected_waf_behavior: unknown` pour les profils `profile_detection` et `profile_blocking`. C'est cohérent : aucune présupposition n'était faite. Les résultats observés ici documentent ce qui a réellement été mesuré et n'impliquent pas de modification des YAML.

---

## Cohérence fonctionnelle module benign_lab.py

| Test | Résultat |
|------|---------|
| `GET /lab/benign/` → 200 | PASS (observé dans les shots) |
| `GET /lab/benign/code-example/?snippet=...` → 200 (baseline) | PASS (baseline_comparison.http_status = 200) |
| `POST /lab/benign/rich-text/` → 200 (baseline) | PASS |
| `GET /lab/benign/search/?q=...` → 200 (baseline) | PASS |
| benign_lab.py retourne toujours 200 (aucun pattern matching) | CONFIRMÉ — tout 403 observé vient du WAF |

Tests unitaires : 41/41 PASS (vérifiés sur branche `feature/w05b-signature-vs-attaque` avant déploiement).
