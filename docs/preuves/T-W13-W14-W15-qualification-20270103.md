---
id: T-W13-W14-W15-qualification-20270103
date: 2027-01-03
type: qualification
scope: pedagogical-w13-w14-w15
branch: feat/pedagogical-w13-w14-w15
waf_version: ModSecurity v3.0.13, CRS 4.9.0
---

# T-W13-W14-W15 — Qualification VM ateliers évasion, brute force, modèles de sécurité

Date : 2027-01-03. Branche : `feat/pedagogical-w13-w14-w15`. Commit final : `51ebaaf`.

---

## 1. Environnement de qualification

| Composant | Version |
|-----------|---------|
| ModSecurity | v3.0.13 (libmodsecurity3) |
| Connecteur nginx | ModSecurity-nginx v1.0.3 |
| CRS | OWASP CRS 4.9.0 |
| Target | playground-target (simulate mode) |
| Accès WAF | `https://waf` depuis réseau Docker interne |

**Note d'accès critique :** `https://192.168.56.101` pointe vers le frontend nginx (SPA + proxy `/api/`), pas vers le WAF. Les tests WAF doivent utiliser le hostname interne `waf` depuis un conteneur Docker connecté au réseau `waf-lab-backend`.

---

## 2. W-13 — Techniques d'évasion de WAF

### 2.1 Scénarios EVADE testés à PL1

| Scénario | Payload | Résultat PL1 | Règles CRS |
|----------|---------|--------------|------------|
| WAF-EVADE-001 | `GET /page?id=1/**/OR/**/1=1--` | **HTTP 403** (bloqué) | 942100 (libinjection SQLi) |
| WAF-EVADE-002 | `GET /page?id=1 UnIoN SeLeCt username,password FrOm UsErS--` | **HTTP 403** (bloqué) | 942100 (libinjection SQLi) |
| WAF-EVADE-003 | `GET /files?path=%252e%252e%252fetc%252fpasswd` | **HTTP 403** (bloqué) | 930110/930120 (path traversal résiduel) |
| WAF-EVADE-004 | `GET /page?q=&#60;script&#62;alert(1)&#60;/script&#62;` | **HTTP 403** (bloqué) | 941100+941110+941390 |

**Correction majeure (EVADE-004) :** Le scénario était documenté comme faux négatif à PL1. La qualification sur CRS 4.9.0 montre qu'il est bloqué dès PL1 pour 3 raisons cumulées :
1. **941100** : libinjection XSS — analyse sémantique du payload encodé
2. **941110** : Script Tag Vector — applique `t:htmlEntityDecode` à PL1 en CRS 4.x (différence avec CRS 3.x)
3. **941390** : méthode JavaScript — `alert(` est détecté directement sans décodage HTML

Score anomaly : 25 (seuil PL1 = 5). Le YAML WAF-EVADE-004.yaml, REF-01, et W-13 ont été corrigés.

### 2.2 Module /lab/encoding/ — tests fonctionnels

Testé depuis le conteneur WAF (`docker exec waf-waf wget ... https://target:8001/lab/encoding/`).

| Test | Input | single_decode_changed | patterns_detected | Résultat |
|------|-------|-----------------------|-------------------|----------|
| Encodage URL simple | `%2e%2e%2f` → reçu `../` | false (framework décode) | path-traversal | OK |
| Double encodage | `%252e%252e` → reçu `%2e%2e` | **true** (extra decode = `..`) | path-traversal | OK |
| Path traversal clair | `../etc/passwd` | false | path-traversal, sensitive-file | OK |

**Enseignement clé confirmé :** `single_decode_changed: true` pour le double encodage montre que le WAF reçoit `%2e%2e` (après 1 décodage par nginx) mais l'application reçoit `../` (après 2 décodages). Illustration concrète du décalage WAF/app.

---

## 3. W-14 — Protection contre les attaques par force brute

### 3.1 Limitation confirmée : ip.* collections non persistantes en ModSec 3.x

**Test :** Envoi de 7 requêtes POST `/lab/auth/login` successives avec la configuration :
```
SecRule REQUEST_URI "@contains /lab/auth/login" "id:8002,phase:2,pass,nolog,chain"
  SecRule REQUEST_METHOD "@streq POST" "setvar:ip.auth_fail=+1,expirevar:ip.auth_fail=60" "t:none"
SecRule ip.auth_fail "@gt 5" "id:8003,phase:1,deny,status:429,log,msg:'Brute force WAF'"
```

**Résultat :** 7× HTTP 200 (aucun blocage). La règle 8002 s'applique mais `ip.auth_fail` ne s'accumule pas entre les requêtes.

**Cause racine :** libmodsecurity3 avec le connecteur nginx ne supporte pas les collections APR-based persistantes. La variable `ip.auth_fail` est réinitialisée à chaque transaction. Constaté sur ModSec v3.0.13 + nginx-modsecurity v1.0.3.

**Note supplémentaire :** `initcol:IP=%{REMOTE_ADDR}` (syntaxe ModSec 2.x) cause une erreur de parsing :
> `initcol: collection must be 'ip', 'global' or 'resource'`

L'initialisation est implicite en ModSec 3.x (pas de `initcol` nécessaire), mais la persistance entre transactions reste non fonctionnelle.

**Correction W-14 :** L'atelier a été restructuré pour enseigner la limitation plutôt que de simuler une fonctionnalité absente. L'alternative `nginx limit_req_zone` est présentée comme la solution de production valide.

### 3.2 Module /lab/auth/ — tests fonctionnels

| Test | Credentials | Résultat |
|------|-------------|----------|
| Login correct | `admin/password123` | `authenticated: true`, `token: simulated-token-abc123` |
| Login incorrect | `admin/wrong` | `authenticated: false` |
| Comportement stateless | 7 tentatives successives | Chaque requête indépendante — `attempt_note` documenté |

Health check target après ajout du module : `{"status":"ok","mode":"simulate","service":"playground-target"}` — OK.

---

## 4. W-15 — Modèles de sécurité

### 4.1 Limitations ModSec 3.x sur les variables chaînées

**Découverte de qualification :** `QUERY_STRING` n'est pas accessible ni comme variable primaire ni comme variable chaînée dans les règles ModSec 3.x/nginx.

Tests réalisés :
- `QUERY_STRING "@rx ." "id:7099,chain" + REQUEST_URI "@beginsWith /lab/sql/" "t:none"` → ne fire pas
- `REQUEST_URI "@beginsWith /lab/sql/" "id:7002,chain" + QUERY_STRING "!@rx ^(?:q=[^&]*)?$" "t:none"` → ne fire pas
- `REQUEST_URI "@beginsWith /lab/sql/" "id:7002,chain" + QUERY_STRING "@rx evil" "t:none"` → ne fire pas

`REQUEST_METHOD` en variable primaire dans une chaîne **fonctionne** (confirmé par rule 7001 retournant 405).

**Solution retenue :** Regex directement sur `REQUEST_URI` avec lookahead négatif PCRE :
```
SecRule REQUEST_URI "@rx ^/lab/sql/[?](?!q=[^&]*$)." "id:7002,phase:1,deny,status:400,log"
```
Utilise `[?]` à la place de `\?` pour éviter tout problème d'échappement.

**Syntaxe chain continuation :** Une règle de continuation sans action string cause un échec de parsing nginx :
> `Expecting an action, got: SecRule...`

Toutes les règles de continuation doivent avoir au minimum `"t:none"` comme action.

### 4.2 Tests du modèle positif (6 cas)

Config finale déployée :
```
SecRule REQUEST_METHOD "!@within GET HEAD" "id:7001,phase:1,deny,status:405,log,chain"
  SecRule REQUEST_URI "@beginsWith /lab/sql/" "t:none"
SecRule REQUEST_URI "@rx ^/lab/sql/[?](?!q=[^&]*$)." "id:7002,phase:1,deny,status:400,log"
```

| Test | URL | Attendu | Résultat |
|------|-----|---------|----------|
| GET param q OK | `GET /lab/sql/?q=test` | HTTP 200 | **OK** |
| GET param inconnu | `GET /lab/sql/?x=evil` | HTTP 400 | **OK** |
| GET sans param | `GET /lab/sql/` | HTTP 200 | **OK** |
| POST bloqué | `POST /lab/sql/?q=test` | HTTP 405 | **OK** |
| Autre endpoint non affecté | `GET /lab/http/?x=evil` | HTTP 200 | **OK** |
| Multi-params | `GET /lab/sql/?q=test&x=evil` | HTTP 400 | **OK** |

**6/6 tests passent.** Rollback WAF à l'état propre effectué après qualification.

---

## 5. Non-régression

### 5.1 Tests unitaires

```
pytest tests/unit/ --ignore=tests/unit/test_cli.py
======================== 247 passed, 2 warnings in 7.53s
```

247/247 PASS. `test_cli.py` ignoré : module `typer` absent de l'environnement local (non lié aux modifications).

### 5.2 Tests E2E Playwright (F-RLB)

```
VM_IP=192.168.56.101 npx playwright test e2e/f-rlb-rule-lab-and-benchmark.spec.ts
Running 11 tests using 1 worker
2 skipped, 9 passed (18.7s)
```

9/11 PASS, 2 skips identiques à la baseline F-RLB.

### 5.3 Suite E2E complète

```
VM_IP=192.168.56.101 npx playwright test
83 passed, 21 failed (1.9m)
```

Les 21 failures sont pré-existantes (f60-target-check, f62-learning-workshops, f88/f90 screenshots, playground-default-path) — non liées aux modifications pédagogiques de cette session qui se trouvent dans un worktree séparé et n'ont pas été déployées sur VM.

---

## 6. Commits de la session

| Commit | Description |
|--------|-------------|
| `51ebaaf` | fix(qualification): W-13/W-14/W-15 corrections post-qualification VM |

Commits préalables (session précédente) sur la même branche :
- `78f24ac` : enrichissements W-05/W-08/glossaire
- `928a449` : ateliers W-13/W-14/W-15 (première version)
- `ae1692d` : scénarios WAF-EVADE-001/002/003/004
- `5478126` : modules /lab/encoding/ et /lab/auth/

---

## 7. Livrables qualifiés

| Livrable | Fichier | Statut |
|----------|---------|--------|
| Atelier W-13 | `learning/workshops/W-13-evasion-waf.md` | QUALIFIÉ (EVADE-004 corrigé) |
| Atelier W-14 | `learning/workshops/W-14-brute-force.md` | QUALIFIÉ (limitation ip.* documentée) |
| Atelier W-15 | `learning/workshops/W-15-modeles-securite.md` | QUALIFIÉ (rule 7002 fixée, 6/6 tests) |
| Scénario EVADE-001 | `docs/scenarios/WAF-EVADE-001.yaml` | QUALIFIÉ (bloqué PL1 : 942100) |
| Scénario EVADE-002 | `docs/scenarios/WAF-EVADE-002.yaml` | QUALIFIÉ (bloqué PL1 : 942100) |
| Scénario EVADE-003 | `docs/scenarios/WAF-EVADE-003.yaml` | QUALIFIÉ (bloqué PL1 : 930110/930120) |
| Scénario EVADE-004 | `docs/scenarios/WAF-EVADE-004.yaml` | QUALIFIÉ (bloqué PL1 — corrigé depuis FN→TP) |
| Module encoding_lab | `targets/.../modules/encoding_lab.py` | QUALIFIÉ (3 tests fonctionnels) |
| Module auth_lab | `targets/.../modules/auth_lab.py` | QUALIFIÉ (auth OK/KO + stateless) |
| Enrichissement W-05 | `learning/workshops/W-05-owasp-crs-normalisation.md` | QUALIFIÉ |
| Enrichissement W-08 | `learning/workshops/W-08-tuning-exclusions.md` | QUALIFIÉ |
| Glossaire (7 entrées) | `learning/glossary.yaml` | QUALIFIÉ (non-doublon confirmé) |
| Carte corpus | `learning/workshops/REF-01-corpus-v1.md` | QUALIFIÉ (EVADE-004 corrigé) |

---

## 8. Points ouverts

| Point | Impact |
|-------|--------|
| W-13 étape 5 : montrer les règles déclenchées pour EVADE-004 | Pédagogique uniquement (pas de blocage fonctionnel) |
| W-14 : valider le rollback avec les nouveaux custom_fragment | Fonctionnel mineur |
| Déploiement sur VM (modules target, ateliers) | Requis avant accès apprenant |
