# Guide du Playground HTTP

Le Playground permet d'envoyer une requête HTTP arbitraire à travers le WAF et d'observer son
comportement en temps réel : verdict, règles déclenchées, comparaison avec une baseline sans WAF.

---

## 1. Architecture d'un shot

Un "shot" est l'unité d'exécution du Playground. En envoyer 1 déclenche exactement 2 requêtes HTTP,
toujours simultanées :

| Chemin | Destination | Usage |
|--------|------------|-------|
| A      | `WAF_URL` (par défaut `https://waf:443`) | Requête filtrée par le WAF |
| C      | `BASELINE_URL` (target sans WAF) | Référence : comportement sans protection |

Le chemin C permet de confirmer que la cible répond normalement à la requête, ce qui rend le
verdict du chemin A interprétable. Si le chemin C renvoie lui-même une erreur, le blocage observé
côté WAF n'est pas significatif.

**Exemple : valider que le WAF bloque une injection SQL de base**

```
Méthode : GET
Path    : /search?q=' OR '1'='1
Headers : (aucun)
Body    : (vide)
```

Résultat attendu : chemin A retourne 403 (WAF bloque), chemin C retourne 200 (la cible accepte la
requête sans WAF). La comparaison des 2 codes confirme que le blocage est imputable au WAF et non
à l'application elle-même.

**Exemple : vérifier qu'une requête légitime n'est pas bloquée par erreur (faux positif)**

```
Méthode : GET
Path    : /search?q=SELECT+TOP+10+products
Headers : (aucun)
Body    : (vide)
```

Le mot-clé SQL `SELECT` dans un contexte de recherche produit peut déclencher une règle CRS.
Si chemin A retourne 403 et chemin C retourne 200, c'est un faux positif à investiguer.

---

## 2. Flux complet : du clic au résultat

```
Navigateur
  |
  | POST /api/playground/shots  { method, path, headers, body }
  v
Backend (FastAPI)
  |
  | crée un ScenarioVersion + un Run (status=PENDING)
  | retourne { run_id }
  v
Runner (runner_lot05.py)
  |
  |-- chemin A --> WAF_URL + path  (avec X-Correlation-ID)
  |-- chemin C --> BASELINE_URL + path
  |
  | poste le résultat partiel au backend
  v
Frontend (polling /api/playground/shots/{run_id})
  |
  | affiche le verdict dès que le résultat est disponible
```

Le frontend ne parle jamais directement au WAF. Il délègue au backend, qui lui-même délègue au
runner. Le `path` saisi dans l'interface est transmis tel quel au WAF, sans préfixe ajouté.

**Exemple : tester un path traversal via le path lui-même**

```
Méthode : GET
Path    : /files/../../../../etc/passwd
```

Le path est transmis tel quel, sans encodage ni normalisation côté Playground. Le WAF reçoit
exactement cette valeur et peut décider de bloquer ou laisser passer selon ses règles CRS.

**Exemple : tester un header d'attaque (injection via User-Agent)**

```
Méthode : GET
Path    : /api/users
Headers : User-Agent: () { :; }; /bin/bash -i
```

La requête part avec ce header tel quel vers le WAF (chemin A) et vers la baseline (chemin C).
Cela permet de tester si le WAF détecte la signature Shellshock dans les headers.

---

## 3. Comment lire le verdict WAF

Le verdict affiché dans la colonne "chemin A" a 2 sources possibles, par ordre de priorité :

### Source 1 : audit log natif (`waf_verdict`)

Quand le WAF est configuré pour émettre un audit log et que le collecteur a corrélé l'événement
via le `X-Correlation-ID`, le verdict vient directement de ce que le WAF a déclaré avoir fait.
L'interface l'indique par la mention "audit log WAF" sous le badge.

C'est la source la plus fiable : le WAF a réellement décidé de bloquer ou laisser passer.

**Exemple : audit log disponible sur une attaque XSS**

```
Path : /comment?text=<script>alert(1)</script>
```

Le badge affiche "Bloqué" avec la mention "audit log WAF". Le tableau des règles en dessous
liste la règle CRS déclenchée, par exemple la règle 941100 (XSS via balises script).
C'est le seul cas où on sait avec certitude quelle règle a causé le blocage.

### Source 2 : inférence HTTP (`waf_decision_observed`)

Quand l'audit log est absent (collecteur non connecté, corrélation ratée, WAF silencieux),
le verdict est inféré depuis le code HTTP retourné par le chemin A :

| Code HTTP | Verdict inféré |
|-----------|---------------|
| 403       | `blocked`     |
| 406       | `blocked`     |
| 200       | `allowed`     |
| autre     | `unknown`     |

L'interface indique "inféré HTTP" sous le badge.

Cette inférence est imparfaite : un 403 peut venir de l'application cible (pas du WAF), et certains
WAF bloquent avec d'autres codes (400, 503). Vérifier le chemin C dans ce cas.

**Exemple : distinguer un 403 WAF d'un 403 applicatif**

```
Path : /admin
```

Si chemin A retourne 403 et chemin C retourne aussi 403, le badge affiche "Bloqué (inféré HTTP)"
mais c'est l'application qui protège `/admin`, pas le WAF. L'inférence est fausse ici.
Pour le confirmer : chemin C à 403 = l'application bloque, le WAF n'est pas en cause.

**Exemple : WAF qui bloque avec un 503 au lieu d'un 403**

Certaines configurations ModSecurity retournent 503 en cas de déni. Dans ce cas le badge affiche
"Inconnu (inféré HTTP)" alors que la requête est effectivement bloquée. Si le chemin C retourne
200 et le chemin A retourne 503, investiguer la configuration du WAF.

### Cas limite : les 2 sources absentes

Si ni `waf_verdict` ni `waf_decision_observed` ne sont disponibles, le badge affiche "Inconnu".
Cela se produit quand le runner n'a pas encore posté de résultat ou que la requête a échoué
avant d'atteindre le WAF (timeout réseau, WAF inaccessible).

**Exemple : WAF inaccessible**

```
Path : /test
```

Badge "Inconnu", chemin C à 200, chemin A sans réponse. Le WAF est probablement arrêté ou
le réseau entre le runner et le WAF est coupé. Vérifier `WAF_URL` et l'état du conteneur WAF.

---

## 4. Lire les règles déclenchées

Sous les 2 colonnes de verdict, un tableau liste les règles WAF activées par la requête. Ces
données viennent exclusivement de l'audit log natif. Si la section est absente, l'audit log n'a
pas été corrélé, quelle que soit la valeur du verdict.

Chaque ligne indique : ID de règle, description, score de criticité si disponible.

**Exemple : identifier quelle règle CRS bloque un payload**

```
Méthode : POST
Path    : /login
Body    : username=admin&password=' OR 1=1--
```

Le tableau affiche par exemple la règle 942100 (SQL Injection détectée via libinjection) avec
un score de criticité CRITICAL. Si plusieurs règles apparaissent, la requête a déclenché plusieurs
détections indépendantes, ce qui augmente le score global et peut modifier le comportement selon
le niveau de paranoia configuré.

**Exemple : payload détecté mais non bloqué (mode détection)**

```
Path : /page?id=1 UNION SELECT null,null--
```

Le badge affiche "Autorisé" mais le tableau liste quand même des règles déclenchées. Le WAF est
en mode détection (pas en mode blocage) : il logue l'attaque sans l'interrompre. Ce cas ne
peut être observé qu'avec l'audit log natif, pas avec l'inférence HTTP seule.

---

## 5. Lire la colonne Baseline (chemin C)

La colonne baseline n'a pas de verdict : elle affiche le code HTTP, la latence, et un hash SHA-256
tronqué du corps de réponse. Ces 3 éléments servent à 2 choses :

- **Code HTTP** : confirme que la cible répond normalement. Un 200 baseline + 403 WAF = blocage WAF
  probable. Un 403 baseline + 403 WAF = l'application bloque elle-même, le WAF n'est pas en cause.
- **Hash du corps** : détecte si le WAF a modifié la réponse sans changer le code HTTP (injection
  de headers, altération de contenu). Un hash différent entre 2 shots similaires mérite investigation.

**Exemple : détecter une altération de réponse par le WAF**

Envoyer 2 fois la même requête GET sur `/api/status`. Les 2 shots ont le même code HTTP 200 côté
WAF et côté baseline, mais le hash du corps diffère entre les 2 shots WAF. Cela peut indiquer que
le WAF injecte un token ou un header de sécurité dans la réponse, ou que le contenu est dynamique.
Envoyer un 3e shot et comparer : si le hash baseline est stable et le hash WAF change, le WAF modifie
activement les réponses.

**Exemple : mesurer le surcoût de latence introduit par le WAF**

```
Méthode : GET
Path    : /api/health
```

Chemin A : 45 ms. Chemin C : 3 ms. Le WAF ajoute environ 42 ms sur cette requête sans payload
d'attaque. Répéter avec un payload CRS pour mesurer le coût de l'inspection des règles.

---

## 6. Comparer 2 shots

L'interface permet de sélectionner 2 shots dans l'historique et de les comparer. La comparaison
porte sur `waf_decision_observed` : si les 2 valeurs sont identiques, un message le confirme;
sinon les 2 verdicts sont affichés côte à côte.

**Exemple : comparer 2 encodages du même payload**

Shot 1 :
```
Path : /search?q=<script>alert(1)</script>
```

Shot 2 :
```
Path : /search?q=%3Cscript%3Ealert%281%29%3C%2Fscript%3E
```

Shot 1 bloqué, shot 2 autorisé : le WAF ne normalise pas les URL avant d'appliquer ses règles.
C'est un contournement potentiel à remonter.

**Exemple : avant/après modification d'une règle CRS**

Envoyer un shot avec un payload connu, noter le verdict. Modifier le niveau de paranoia CRS ou
exclure une règle, envoyer le même shot. Comparer les 2 dans l'historique : si le verdict passe
de "Bloqué" à "Autorisé", la modification a eu l'effet attendu.

**Exemple : tester la sensibilité au niveau de paranoia**

Même requête envoyée 4 fois avec les niveaux de paranoia 1, 2, 3, 4 activés successivement.
Comparer les shots 2 à 2 pour identifier à partir de quel niveau la requête est bloquée.

---

## 7. Choisir la cible (multi-target)

Le Playground peut router les shots vers différentes applications cibles. Le sélecteur de cible
s'affiche dans l'interface quand au moins 2 targets sont disponibles.

| Target | Application | WAF vhost |
|--------|------------|-----------|
| `default` | Playground Target (application interne) | `target` |
| `juice-shop` | OWASP Juice Shop (app intentionnellement vulnérable) | `juice-shop` |

Juice Shop nécessite le profil `--targets juice-shop` au démarrage de la stack. Sans ce profil,
seul le target `default` est disponible.

**Exemple : tester une SQLi sur Juice Shop**

```
Méthode : POST
Path    : /rest/user/login
Headers : Content-Type: application/json
Body    : {"email":"' OR 1=1--","password":"x"}
```

Résultat attendu : chemin A retourne 403 (WAF bloque), chemin C retourne 401 ou 500 (Juice Shop
accepte la requête sans WAF et retourne une erreur applicative normale). Le hash baseline non nul
confirme que Juice Shop répond sans le WAF.

**Exemple : vérifier qu'une navigation légitime sur Juice Shop n'est pas bloquée**

```
Méthode : GET
Path    : /
Target  : juice-shop
```

Chemin A et chemin C doivent tous les 2 retourner 200. Si chemin A retourne 403, le WAF produit
un faux positif sur la page d'accueil.

Chaque target a sa propre paire WAF/baseline : les chemins A et C sont toujours envoyés vers la
même application, ce qui rend la comparaison interprétable. Un shot `juice-shop` n'interfère
jamais avec l'application `default`.

---

## 8. Limitations connues

- Le runner exécute les 2 chemins séquentiellement (A puis C), pas vraiment en parallèle. La
  latence comparée entre les 2 chemins n'est donc pas directement comparable à une mesure simultanée.
- L'inférence HTTP (`waf_decision_observed`) est calculée côté runner au moment de l'exécution, pas
  recalculée si la logique d'inférence change.
- En mode simulé (backend déconnecté), aucun shot ne peut être envoyé.
