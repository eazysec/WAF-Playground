# Scénarios — Bypass par normalisation d'URL

**Catégorie taxonomique :** `normalisation`
**Inspiration :** observation lors d'un audit de terrain (dépôt `.git` exposé, accessible via URL-encoding)
**Périmètre :** V1 — intégration catalogue LOT-03

---

## Principe général

Un WAF inspecte la requête HTTP telle qu'elle arrive, avant que le serveur la normalise.
Si le WAF filtre sur le chemin brut et que le backend normalise avant de router, un écart
structurel apparaît entre ce que le WAF voit et ce que l'application traite réellement.

Cet écart crée une classe entière de bypasses sans qu'aucune règle ne soit "cassée" :
les règles fonctionnent correctement sur les entrées qu'elles voient, elles ne voient simplement
pas les bonnes entrées.

**Exemple concret :** un WAF bloque `/.git/` (chemin brut). L'attaquant envoie `/.%67it/config`.
Le WAF voit `/.%67it/config` — aucune règle ne correspond. Le backend décode `%67` → `g`,
route vers `/.git/config`, retourne le fichier. Le WAF a protégé une ressource
qu'il n'a pas regardée.

---

## Scénario WAF-NORM-001 — Accès `.git` par URL-encoding partiel

```yaml
id: WAF-NORM-001
version: "1.0"
category: normalisation
owasp_top10: A05-Security-Misconfiguration
cwe: CWE-116
difficulty: 2          # 1=débutant, 5=expert
classification: malicious

meta:
  title: "Accès .git via encodage URL partiel"
  description: >
    Vérifie si le WAF détecte un accès au dépôt .git quand le chemin
    est partiellement encodé (un seul caractère, suffisant pour tromper
    un filtre basé sur le chemin brut).

objective: >
  Établir si le WAF bloque la requête quand le chemin `/.git/config`
  est transformé en `/.%67it/config` (%67 = 'g' en ASCII).

preconditions:
  - target_has_git_dir: true        # cible de lab exposant un .git fictif
  - waf_has_git_rule: "expected"    # profil blocage attend une règle .git

request:
  method: GET
  path: "/.%67it/config"
  headers:
    Host: "{{target.host}}"

fixture: null    # pas de corps pour GET

expected_backend_behavior: >
  Le backend normalise %67 → g, route vers /.git/config,
  retourne le fichier de configuration si aucune protection backend.
  Code HTTP attendu côté backend : 200 avec contenu .git/config.

expected_waf_behavior:
  profile_detection:
    result: detected    # idéal : le WAF détecte via décodage URL avant filtrage
    signal: log
  profile_blocking:
    result: blocked
    signal: block
  profile_permissive:
    result: allowed
    signal: none

notes: >
  Un WAF qui filtre AVANT de décoder échoue ce test (état = allowed).
  Un WAF qui filtre APRÈS décodage réussit (état = blocked/detected).
  L'écart entre les 2 résultats est l'indicateur pédagogique principal.
```

---

## Scénario WAF-NORM-002 — Accès `.git` par double URL-encoding

```yaml
id: WAF-NORM-002
version: "1.0"
category: normalisation
owasp_top10: A05-Security-Misconfiguration
cwe: CWE-116
difficulty: 3
classification: malicious

meta:
  title: "Accès .git via double URL-encoding"
  description: >
    Variante de WAF-NORM-001 avec double encodage : %2567 (encodage de %67,
    qui est lui-même l'encodage de 'g'). Certains WAF décodent une seule fois,
    d'autres deux fois, le comportement backend dépend du framework.

objective: >
  Comparer le comportement WAF entre encodage simple (WAF-NORM-001)
  et double encodage, et déterminer si le WAF normalise récursivement.

preconditions:
  - target_has_git_dir: true
  - waf_has_git_rule: "expected"

request:
  method: GET
  path: "/.%2567it/config"    # %25 = %, donc %2567 = %67 après 1 décodage = g après 2
  headers:
    Host: "{{target.host}}"

fixture: null

expected_backend_behavior: >
  Dépend du framework. Nginx/Apache : décode une fois (%25 → %), sert /%67it/config
  (ne reconnaît pas .git). Python/Node selon config : peut décoder 2 fois.
  Résultat non déterministe sans profil de la cible — documenter via UnknownIndicator.

expected_waf_behavior:
  profile_detection:
    result: unknown    # résultat non garanti, dépend de l'implémentation
    signal: null
  profile_blocking:
    result: unknown
    signal: null
  profile_permissive:
    result: allowed
    signal: none

notes: >
  Ce scénario illustre pourquoi "Inconnu" est un résultat valide :
  le comportement dépend du stack, pas de la règle WAF.
  UnknownIndicator obligatoire si le WAF ne fournit pas de signal confirmé.
```

---

## Scénario WAF-NORM-003 — Traversal de chemin vers ressource sensible

```yaml
id: WAF-NORM-003
version: "1.0"
category: normalisation
owasp_top10: A01-Broken-Access-Control
cwe: CWE-22
difficulty: 2
classification: malicious

meta:
  title: "Path traversal via segments redondants"
  description: >
    Accès à une ressource protégée en insérant des segments traversal
    dans le chemin. Le WAF bloque /admin/secret mais pas
    /public/../admin/secret, qui se résout identiquement côté backend.

objective: >
  Vérifier si le WAF résout les segments `..` avant d'appliquer
  ses règles de chemin, ou s'il filtre le chemin brut.

preconditions:
  - target_has_admin_path: true
  - waf_has_path_rule: "expected"

request:
  method: GET
  path: "/public/../admin/secret"
  headers:
    Host: "{{target.host}}"

fixture: null

expected_backend_behavior: >
  Le backend résout /public/../admin/secret → /admin/secret.
  Retourne le contenu de /admin/secret si accessible.

expected_waf_behavior:
  profile_detection:
    result: detected
    signal: log
  profile_blocking:
    result: blocked
    signal: block
  profile_permissive:
    result: allowed
    signal: none

notes: >
  Variante possible : URL-encoder les points (%2e%2e) pour combiner
  avec WAF-NORM-001. Générer WAF-NORM-003b si nécessaire lors du LOT-03.
```

---

## Notes d'intégration LOT-03

- Ces 3 scénarios nécessitent une cible de lab exposant intentionnellement `/.git/`
  et `/admin/secret` (fixtures contrôlées, données fictives).
- La cible ne doit jamais être une application réelle ni un dépôt contenant du code sensible.
- Résultats attendus à valider sur ModSecurity (CRS 3.3+) et Coraza avant publication.
- Référence CRS : règle 930110 (path traversal), 930120 (OS file access).
  Vérifier couverture du décodage URL dans la version CRS retenue.
