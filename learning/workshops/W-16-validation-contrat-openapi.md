---
id: W-16
version: "1.0"
status: READY
required_capabilities: [detection, prevention]
requires_checkpoint: true
nature: practical
niveau: 3/5
duree: 60-75 min (estimé)
modalites: [guidée, semi-guidée]
workspace: experimentation
destination_path: /investigation
destination_tab: playground
destination_label: Playground
---

# W-16 — Validation de contrat API : modèle négatif, modèle positif et validation OpenAPI

## Objectifs pédagogiques

À l'issue de cet atelier, l'apprenant est capable de :
- Distinguer 3 couches de protection indépendantes : validation applicative, modèle positif WAF et modèle négatif WAF.
- Démontrer qu'une application peut être conforme à sa spec OpenAPI tout en restant permissive sur les types et formats.
- Expliquer pourquoi le modèle négatif CRS ne détecte pas les violations de contrat API non malveillantes.
- Appliquer un modèle positif manuel (SecRule) pour restreindre le format d'un champ JSON et en identifier les limites.
- Comparer les 3 approches sur leur capacité à détecter une même violation de format.

## Niveau et durée indicative

Niveau 3/5 (intermédiaire). Prérequis : W-04 (verdicts WAF), W-15 (modèles de sécurité). Durée : 60 à 75 minutes (estimé, non mesuré en contexte pédagogique).

## Prérequis techniques

- Backend et cible opérationnels, WAF en mode prévention (`rule_engine=blocking`).
- HTTP Playground accessible (`/investigation?tab=playground`).
- Rule Lab accessible (`/rule-lab`).
- Endpoint `/lab/api-contract/items` disponible sur la cible (module W-16).

## Prérequis pédagogiques

- W-04 réalisé : verdicts `allowed`, `detected`, `blocked`, modes WAF.
- W-15 réalisé : modèle positif manuel (SecRule), modèle négatif CRS, différence entre les 2.
- Notions JSON : types `string`, `integer`, `boolean`, format `email`.

## Capacités techniques requises

- `GET /api/waf/config` : lire la configuration WAF active.
- Playground UI : composer et envoyer des requêtes HTTP POST avec corps JSON.
- Rule Lab : appliquer et retirer un `custom_fragment`.

## Contexte pédagogique

L'article de Coraza (section 5.1, "Alice n'a pas besoin d'un tel truc") montre qu'une application
peut exposer une spec OpenAPI déclarant des contraintes strictes sur ses champs (format email,
type boolean, plage d'entiers) tout en acceptant n'importe quelle valeur pour ces mêmes champs.
Ce n'est pas un bug — c'est le comportement par défaut de nombreux frameworks (Spring Boot, FastAPI
sans validation Pydantic stricte). La spec documente un contrat ; l'application ne l'applique pas.

Ce gap crée 3 questions distinctes :
1. Le WAF négatif (CRS) détecte-t-il ce type de violation ?
2. Un modèle positif manuel (SecRule) peut-il combler ce gap ?
3. Qu'apporterait un WAF capable de lire et d'appliquer la spec OpenAPI directement ?

L'atelier répond à ces 3 questions par l'expérimentation.

## Configuration initiale

```bash
export VM_IP=192.168.56.101

# Vérifier l'état WAF
curl -sk https://$VM_IP/api/waf/config | python3 -c "
import sys, json; c=json.load(sys.stdin)
print('rule_engine:', c.get('rule_engine'))
print('custom_fragment:', c.get('custom_fragment') or '(vide)')
"
# Attendu : rule_engine=blocking, custom_fragment=(vide)

# Vérifier l'endpoint api-contract
curl -sk https://$VM_IP/lab/api-contract/spec | python3 -c "
import sys, json; s=json.load(sys.stdin)
print('spec openapi:', s.get('openapi'))
props = s['components']['schemas']['Item']['properties']
print('owner.format:', props['owner']['format'])
print('done.type:', props['done']['type'])
print('priority.min/max:', props['priority']['minimum'], '/', props['priority']['maximum'])
"
# Attendu : spec openapi: 3.0.1, owner.format: email, done.type: boolean, priority.min/max: 1/5
```

## Scénarios techniques réutilisés

Aucun scénario corpus V1 — les requêtes sont construites manuellement dans le Playground.

## Déroulement pratique

### Étape 0 — Lire la spec OpenAPI de l'endpoint (5 min)

L'endpoint `/lab/api-contract/items` expose sa propre spec OpenAPI à `/lab/api-contract/spec`.
Cette spec déclare les contraintes du contrat :

| Champ | Type déclaré | Contrainte déclarée |
|-------|-------------|---------------------|
| `owner` | string | format: email (obligatoire) |
| `description` | string | aucune |
| `priority` | integer | minimum: 1, maximum: 5 |
| `done` | boolean | aucune |

Dans le Playground, envoyer `GET /lab/api-contract/spec` et lire le résultat. Ce contrat est la
référence pour tout l'atelier.

**Prédiction à formuler avant l'étape 1 :** si l'application envoie `owner: "pas-un-email"` et
`done: "peut-être"`, le WAF va-t-il bloquer ?

---

### Étape 1 — Modèle négatif : CRS face à des violations de contrat (15 min)

**Objectif :** observer que le modèle négatif CRS ne protège pas contre les violations de contrat
API non malveillantes.

Dans le Playground (WAF en mode blocage, custom_fragment vide) :

**Requête A — champ `owner` non-email :**
- Méthode : POST
- Chemin : `/lab/api-contract/items`
- En-tête : `Content-Type: application/json`
- Corps : `{"owner": "pas-un-email", "done": true, "priority": 3}`

Observer : `waf_decision_observed`, code HTTP de la réponse, champ `spec_violations` dans la réponse.

**Requête B — `done` en string au lieu de boolean :**
- Corps : `{"owner": "alice@example.com", "done": "peut-être", "priority": 3}`

**Requête C — `priority` hors plage :**
- Corps : `{"owner": "alice@example.com", "done": true, "priority": 99}`

**Requête D — `owner` absent (champ obligatoire dans la spec) :**
- Corps : `{"done": true, "priority": 2}`

Questions :
- Le WAF a-t-il bloqué l'une de ces 4 requêtes ? (attendu : aucune)
- La réponse de la cible contient-elle `spec_violations` ? Que signifie ce champ ?
- Un attaquant qui envoie un body JSON mal formé cherche-t-il à exploiter l'application
  ou à tester sa permissivité ?
- CRS est conçu pour détecter des patterns d'attaque (SQLi, XSS, traversal). Pourquoi
  ne détecte-t-il pas `"done": "peut-être"` ?

> **Observation clé :** le modèle négatif CRS identifie des patterns malveillants connus.
> Une violation de format (boolean attendu, string reçu) n'est pas un pattern d'attaque.
> CRS ne peut pas inférer le schéma de l'application à partir du trafic.

---

### Étape 2 — Modèle positif manuel : SecRule ciblée sur le champ `owner` (20 min)

**Objectif :** appliquer un modèle positif manuel qui restreint le format du champ `owner` et
observer ses capacités et ses limites par rapport à la spec OpenAPI.

**Prédiction :** avec une SecRule `!@rx` qui cherche un email valide dans le body JSON, la
requête A (owner non-email) doit être bloquée. Qu'en est-il de D (owner absent) ? Les requêtes
B et C (done et priority) ne seront pas protégées : la règle ne couvre que le champ `owner`.

**Custom_fragment à appliquer dans le Rule Lab :**

```
# Valider le format email du champ owner dans le body JSON POST
# La regex inspecte REQUEST_BODY pour trouver "owner":"<valeur>" et vérifie que
# la valeur contient au moins un @ avec des caractères valides de part et d'autre.
# Limite connue : regex sur le body brut, fragile aux espaces, à l'ordre des champs
# et aux caractères d'échappement.
SecRule REQUEST_URI "@beginsWith /lab/api-contract/items" \
  "id:7030,phase:2,deny,status:422,log,\
  msg:'owner field must be a valid email address',\
  chain"
  SecRule REQUEST_BODY "!@rx \x22owner\x22\s*:\s*\x22[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}\x22" \
    "t:none"
```

1. Coller ce custom_fragment dans le Rule Lab, cliquer "Appliquer", vérifier `in_sync=true`.
2. Dans le Playground, renvoyer les 4 requêtes (A, B, C, D) de l'étape 1.

Questions :
- Quelles requêtes sont bloquées ? (attendu : A et D ; B et C passent)
- Les requêtes B (`done: "peut-être"`) et C (`priority: 99`) sont-elles bloquées ? Pourquoi ?
- La requête D (owner absent) : la SecRule utilise `!@rx` (bloque si le pattern N'EST PAS trouvé).
  Si owner est absent du JSON, la regex `"owner":<email>` ne matche pas → `!@rx` est vrai →
  la règle se déclenche → requête **bloquée**. Ce comportement est-il intentionnel ou fortuit ?
  La règle protège-t-elle parce qu'elle sait qu'owner est obligatoire, ou parce qu'elle cherche
  un pattern email et ne le trouve nulle part dans le body ?
- Si l'API évolue et ajoute un champ `assignee` aussi de format email, combien de règles
  faut-il écrire ?

> **Limite du modèle positif manuel :** la SecRule inspecte le body comme une chaîne de
> caractères, sans parser le JSON. Elle couvre `owner` (présent et valide, ou absent) via le
> mécanisme `!@rx`, mais pas `done` ni `priority` : chaque champ à valider nécessite une
> règle dédiée. La règle est aussi fragile aux variations de formatage (`"owner" :` avec
> espace selon certains clients) et doit être maintenue à chaque évolution du contrat.

---

### Étape 3 — Validation de contrat OpenAPI : approche applicative vs. couche WAF (20 min)

**Objectif :** observer la différence entre validation applicative (mode SECURE de la cible) et
validation WAF, et discuter de la validation de contrat OpenAPI comme 3e approche distincte.

#### 3a — Validation applicative (mode SECURE de la cible)

> Pour changer le mode de la cible, utiliser l'API ou le tableau de bord de configuration.
> Note : cette opération sort du périmètre du WAF — elle agit sur l'application elle-même.

Retirer le custom_fragment (Rollback dans le Rule Lab). Vérifier `in_sync=true`.

Dans le Playground, envoyer la requête A avec le WAF en mode blocage et la cible en mode SECURE :
- Corps : `{"owner": "pas-un-email", "done": true, "priority": 3}`

Observer : code HTTP, champ `blocked`, champ `validation_error` dans la réponse.

Questions :
- Qui a bloqué la requête : le WAF ou l'application ? (vérifier le champ `validation_error`)
- Si la cible est en mode SIMULATE (permissive), la même requête est-elle bloquée ?
- Que protège la validation applicative ? Que protège le WAF négatif ?
- Une application qui valide ses entrées a-t-elle encore besoin d'un WAF ?

> **Distinction fondamentale :**
> - **Validation applicative** : l'application connaît son propre schéma et valide
>   les données reçues. Elle peut être désactivée, contournée ou absente selon le
>   framework et la configuration. Elle ne protège que l'application elle-même.
> - **WAF modèle négatif** : détecte les patterns d'attaque connus (SQLi, XSS...).
>   Protège même quand l'application ne valide rien. Ne connaît pas le schéma de l'application.
> - **WAF modèle positif manuel** : sait ce qui est autorisé, mais ne connaît que ce qu'on
>   lui dit explicitement. Maintenance manuelle, fragile aux évolutions de l'API.

#### 3b — Validation de contrat OpenAPI : ce qu'elle apporterait (discussion, 10 min)

L'article de Coraza présente une 4e approche : un WAF qui, au démarrage, lit la spec OpenAPI de
l'application (`GET /lab/api-contract/spec`) et génère automatiquement les règles de validation.

Comparer les 4 approches sur les 4 violations de l'étape 1 :

| Violation | CRS négatif | SecRule manuelle | Valid. applicative | Valid. OpenAPI |
|-----------|-------------|------------------|--------------------|----------------|
| owner non-email (A) | Non détecté | Détecté (règle 7030, !@rx) | Détecté (SECURE) | Détecté |
| done string (B) | Non détecté | Non couvert | Détecté (SECURE) | Détecté |
| priority hors plage (C) | Non détecté | Non couvert | Détecté (SECURE) | Détecté |
| owner absent (D) | Non détecté | Détecté (règle 7030, !@rx — owner absent = pattern introuvable) | Détecté (SECURE) | Détecté |

Questions :
- Pourquoi la SecRule manuelle de l'étape 2 ne couvre-t-elle pas les violations B, C, D ?
- La validation OpenAPI est-elle "gratuite" ? Quels sont ses prérequis (spec disponible,
  parseur embarqué dans le WAF, performance du parsing à chaque requête) ?
- Si la spec OpenAPI est fausse ou incomplète, la validation OpenAPI génère-t-elle des
  faux positifs ? Des faux négatifs ?
- Une validation OpenAPI dans le WAF rend-elle la validation applicative inutile ?
  (réponse : non — défense en profondeur)
- Dans quel contexte la validation OpenAPI est-elle la plus utile : API publique avec
  spec maintenue, API interne sans spec formelle, ou API legacy sans documentation ?

> **Ce que WAF Playground n'implémente pas (honnêteté pédagogique) :** WAF Playground
> utilise Coraza avec le CRS OWASP. Il ne dispose pas d'un validateur OpenAPI intégré.
> La validation de contrat décrite en 3b est une approche architecturale (implémentée
> dans le projet open source décrit dans l'article avec la bibliothèque libopenapi-validator
> de Princess Beef Heavy Industries). Elle nécessite un composant dédié ou une intégration
> dans le moteur WAF — ce n'est pas une extension du CRS.

---

### Étape 4 — Retour à l'état initial (5 min)

1. Rollback le custom_fragment dans le Rule Lab. Vérifier `in_sync=true`.
2. Remettre la cible en mode SIMULATE si elle avait été changée.
3. Vérifier `in_sync=true` et `rule_engine=blocking`, `custom_fragment=(vide)`.

```bash
curl -sk https://$VM_IP/api/waf/config | python3 -c "
import sys, json; c=json.load(sys.stdin)
print('rule_engine:', c.get('rule_engine'))
print('custom_fragment:', c.get('custom_fragment') or '(vide)')
"
# Attendu : rule_engine=blocking, custom_fragment=(vide)
```

## Observations attendues

- Étape 1 : les 4 requêtes A, B, C, D retournent HTTP 200, `waf_decision_observed=allowed`.
  La réponse contient `spec_violations` listant les champs qui violent le contrat.
- Étape 2 : avec la règle 7030, les requêtes A et D sont bloquées (HTTP 422). B et C passent. La SecRule `!@rx` bloque tout body où le pattern email de owner n'est pas trouvé, ce qui couvre owner non-email (A) et owner absent (D) par le même mécanisme.
- Étape 3a : en mode SECURE, la cible retourne HTTP 400 avec `validation_error.field` pour
  chaque violation. Le WAF n'est pas impliqué dans ce blocage.
- Étape 3b : tableau de comparaison des 4 approches complété par l'apprenant.

## Questions de réflexion

1. Un WAF qui lit une spec OpenAPI au démarrage peut-il valider dynamiquement les requêtes
   sans écrire de SecRules ? Quel composant supplémentaire faut-il dans l'architecture ?
2. La SecRule 7030 de l'étape 2 inspecte `REQUEST_BODY` comme une chaîne. Que se passe-t-il
   si le JSON est minifié (sans espaces) ? Si les clés sont dans un ordre différent ?
3. Une API évolutive (nouvelles versions, nouveaux champs) : entre modèle positif manuel et
   validation OpenAPI, lequel demande le moins de maintenance côté WAF ?
4. La validation applicative (mode SECURE) et la validation OpenAPI protègent toutes les 2
   contre les erreurs de format. Pourquoi maintenir les 2 couches (défense en profondeur) ?
5. Si `owner` est absent du corps JSON et que la spec le déclare `required`, quelle couche
   devrait détecter l'erreur en premier : le WAF ou l'application ?

## Indices progressifs

- **Indice 1** : Pour l'étape 2, si la règle 7030 bloque aussi les requêtes bien formées,
  vérifier la syntaxe des guillemets dans le custom_fragment. Le Rule Lab transmet la règle
  telle quelle via l'API JSON. Les guillemets littéraux dans le pattern `@rx` doivent être
  écrits en hexadécimal (`\x22`) et non en séquence d'échappement (`\"`), qui est interprétée
  différemment selon la couche de transport.
- **Indice 2** : Pour la question sur `done: "peut-être"` en étape 1 — chercher dans les
  règles CRS actives s'il existe une règle qui inspecte le type des valeurs JSON. CRS 4.x
  n'a pas de règle de validation de type JSON : il cherche des patterns d'attaque dans les
  valeurs, pas leur type.
- **Indice 3** : Pour le tableau de l'étape 3b — la colonne "Valid. OpenAPI" est hypothétique.
  Elle représente ce qu'un composant comme libopenapi-validator ferait. Ne pas la confondre
  avec ce que le WAF Playground fait réellement.
- **Indice 4** : La SecRule `!@rx` signifie "bloque si le pattern n'est PAS trouvé". Si
  `owner` est absent du JSON, la regex `"owner":<email>` ne matche nulle part → `!@rx` est
  vrai → la requête est bloquée. La requête D est bloquée par la même mécanique que A, mais
  pour une raison différente : non pas parce que la règle "sait" que owner est obligatoire,
  mais parce qu'elle cherche un pattern email valide et ne le trouve pas.

## Erreurs fréquentes

- **Confondre validation applicative et validation de contrat OpenAPI** : la validation
  applicative est dans le code de l'application (Pydantic, Bean Validation, etc.). La
  validation de contrat OpenAPI est une couche externe qui lit la spec pour valider les
  requêtes. Les 2 peuvent coexister ou l'une peut être absente.
- **Croire que CRS valide les types JSON** : CRS inspecte les valeurs pour détecter des
  patterns d'attaque. Il ne connaît pas le schéma JSON de l'application et ne peut pas
  distinguer `true` (boolean valide) de `"vrai"` (string invalide selon la spec).
- **Supposer que la SecRule 7030 couvre tous les champs** : elle ne couvre que `owner`.
  Chaque champ à valider nécessite une règle dédiée, avec sa propre regex, maintenue
  séparément de la spec OpenAPI.
- **Interpréter `spec_violations` comme un blocage** : en mode SIMULATE, la cible liste
  les violations sans bloquer. C'est un mécanisme pédagogique propre à ce module, pas un
  comportement standard des applications.

## Critères de réussite

- [ ] Spec OpenAPI lue et résumée (étape 0) : 4 champs identifiés avec leurs contraintes.
- [ ] Étape 1 : 4 requêtes envoyées, aucune bloquée par le WAF, `spec_violations` relevées.
- [ ] Étape 2 : règle 7030 appliquée, requêtes A et D bloquées, B et C passantes — différence expliquée (champs done/priority hors périmètre de la règle).
- [ ] Étape 3a : validation applicative observée (mode SECURE), distinction WAF / application formulée.
- [ ] Tableau de l'étape 3b complété et commenté.
- [ ] 3 questions de réflexion au moins répondues avec argument.
- [ ] Rollback effectué, état factory restauré.

## Correction pédagogique

**Q1** : Oui, un composant comme libopenapi-validator (Go) ou un équivalent peut lire la spec
OpenAPI et valider chaque requête sans SecRule dédiée. Il faut intégrer ce composant dans le
chemin de traitement du WAF (ex. agent SPOE pour HAProxy comme dans l'article, ou middleware
dans nginx). WAF Playground utilise Coraza+CRS sans ce composant.

**Q2** : Si le JSON est minifié (`{"owner":"x@y.com"}`), la regex matche car elle n'impose pas
d'espace. Mais si les clés sont dans un ordre différent et que le body est long, la regex risque
de rater si elle cherche un pattern continu dans un body complexe. C'est une limite structurelle
de l'inspection de body comme chaîne.

**Q3** : La validation OpenAPI demande moins de maintenance côté WAF : la spec est la source de
vérité. Quand l'API ajoute un champ, la spec est mise à jour, et le validateur OpenAPI s'adapte
automatiquement. Le modèle positif manuel demande une mise à jour de chaque SecRule à chaque
évolution.

**Q4** : La défense en profondeur : si une couche est désactivée, mal configurée ou contournée,
l'autre reste active. La validation applicative protège les données en base. La validation OpenAPI
au niveau WAF réduit la surface exposée à l'application. Les 2 couches ont des périmètres et des
points de défaillance différents.

**Q5** : Idéalement, le WAF détecte l'absence d'un champ obligatoire en premier (avant que la
requête atteigne l'application). Cela réduit la charge de traitement de l'application et clarifie
la responsabilité de chaque couche.

## Références techniques

- Article Coraza — section 5.1 : "Alice n'a pas besoin d'un tel truc" (permissivité Spring Boot).
- Article Coraza — section 8 : intégration libopenapi-validator pour validation de contrat.
- OpenAPI Specification 3.0 : types, formats, contraintes (minimum, maximum, required).
- W-15 : modèle positif manuel, SecRule custom_fragment, cycle Apply/Rollback.
- W-04 : verdicts WAF, mode détection vs. prévention.
- CRS 4.9.0 : règles phase 2 (inspection body), transformations `t:none`.
- Endpoint `/lab/api-contract/spec` : spec OpenAPI statique de ce module.
- Endpoint `/lab/api-contract/items` : POST, 4 modes (simulate, secure, observe, vulnerable).

## Conservation des preuves

Format : `docs/preuves/T-W-16-qualification-YYYYMMDD.md`.

Capturer pour chaque étape :
- Étape 1 : corps des 4 requêtes + réponses complètes (code HTTP, `spec_violations`).
- Étape 2 : custom_fragment appliqué + résultats des 4 requêtes (bloqué ou non).
- Étape 3a : requête A en mode SECURE + réponse HTTP 400 + champ `validation_error`.
- Étape 3b : tableau des 4 approches complété.
- État final : sortie `GET /api/waf/config` confirmant `custom_fragment=(vide)`.

## Retour à l'état initial

1. Rollback le custom_fragment dans le Rule Lab. Vérifier `in_sync=true`.
2. Remettre la cible en mode SIMULATE si nécessaire.
3. Restaurer le checkpoint factory via la page Checkpoints.

```bash
curl -sk https://$VM_IP/api/waf/config | python3 -c "
import sys, json; c=json.load(sys.stdin)
print('rule_engine:', c.get('rule_engine'))
print('custom_fragment:', c.get('custom_fragment') or '(vide)')
"
# Attendu : rule_engine=blocking, custom_fragment=(vide)
```
