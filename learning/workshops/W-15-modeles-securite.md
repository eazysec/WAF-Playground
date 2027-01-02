---
id: W-15
version: "1.0"
status: READY
required_capabilities: [detection, prevention]
requires_checkpoint: true
nature: practical
niveau: 3/5
duree: 60-75 min (estimé)
modalites: [guidée, semi-guidée]
workspace: experimentation
destination_path: /rule-lab
destination_label: Rule Lab
---

# W-15 — Modèles de sécurité WAF

## Objectifs pédagogiques

À l'issue de cet atelier, l'apprenant est capable de :
- Nommer et décrire les 5 modèles de sécurité WAF classiques : négatif, positif, hybride, scoring, transformation.
- Identifier quel modèle est actif dans CRS par défaut et expliquer ses avantages et limites.
- Appliquer un custom_fragment implémentant un modèle positif ciblé sur un endpoint et observer ses effets.
- Expliquer pourquoi un modèle positif peut bloquer du trafic légitime si la cartographie de l'application est incomplète.
- Construire un modèle hybride (CRS + règle positive sur 1 endpoint) et en valider le comportement via HTTP Playground.

## Niveau et durée indicative

Niveau 3/5 (intermédiaire). Prérequis : W-04 réalisé (verdicts WAF). W-08 recommandé (Rule Lab, custom_fragment). Durée : 60 à 75 minutes (estimé, non mesuré en contexte pédagogique).

## Prérequis techniques

- Rule Lab opérationnel (`/rule-lab`).
- HTTP Playground accessible (`/investigation?tab=playground`).
- Benchmark accessible (`/benchmark`).
- WAF en mode prévention (rule_engine=blocking).

## Prérequis pédagogiques

- W-04 réalisé : verdicts `allowed`, `detected`, `blocked`, différence mode détection/prévention.
- W-08 recommandé : custom_fragment, snapshot, rollback.
- Notions de règles SecRule connues ou expliquées par le formateur en introduction.

## Les 5 modèles de sécurité WAF

| Modèle | Principe | Dans CRS / WAF Playground | Avantage | Limite |
|--------|----------|--------------------------|----------|--------|
| Négatif | Tout est autorisé sauf ce qui est interdit | CRS par défaut : liste de patterns interdits (SQL, XSS, traversal) | Facile à déployer, peu de configuration initiale | Contournable par bypass syntaxique (encodage, casse mixte, commentaires) |
| Positif | Tout est interdit sauf ce qui est explicitement autorisé | Custom_fragment : n'autoriser que GET sur `/lab/sql/` avec le seul paramètre `q` | Aucune vulnérabilité inconnue ne passe | Nécessite une cartographie exhaustive de l'application ; un changement d'API casse les règles |
| Hybride | Modèle négatif (CRS) complété par des règles positives ciblées | CRS comme filet générique + règles positives sur les endpoints sensibles | Précis sans exiger une cartographie complète | Complexité croissante avec le nombre d'endpoints protégés |
| Scoring | Score d'anomalie cumulé par règle ; blocage si le total dépasse un seuil | CRS natif : critical=5, error=4, warning=3, notice=2 — seuil par défaut = 5 | Tolère des patterns légèrement suspects sans bloquer ; réduit les FP | Un payload qui déclenche plusieurs règles à faible score peut passer sous le seuil |
| Transformation | Modification des données entrantes pour inspecter un contenu normalisé ou masquer l'infrastructure | `t:urlDecodeUni`, `t:lowercase`, `t:normalizePath` dans CRS ; suppression des headers `Server:` | Détecte les bypasses par encodage ; masque les informations d'infrastructure | Ne modifie pas la requête transmise à la cible (inspection sur copie uniquement) |

## Interfaces utilisables

- Rule Lab (`/rule-lab`).
- HTTP Playground (`/investigation?tab=playground`).
- Benchmark (`/benchmark`), onglet "Comparaison libre" via RunSelector.

## Configuration initiale

1. Vérifier que le Watchdog est HEALTHY.
2. Restaurer le checkpoint factory.
3. Vérifier que le WAF est en mode prévention : `GET /api/waf/config` → `rule_engine=blocking`.
4. Vérifier que le custom_fragment est vide (état factory).

```bash
export VM_IP=192.168.56.101

# Vérifier l'état WAF
curl -sk https://$VM_IP/api/waf/config | python3 -c "
import sys, json; c=json.load(sys.stdin)
print('rule_engine:', c.get('rule_engine'))
print('paranoia_level:', c.get('paranoia_level'))
print('custom_fragment:', c.get('custom_fragment') or '(vide)')
"
# Attendu : rule_engine=blocking, paranoia_level=1, custom_fragment=(vide)
```

## Scénarios utilisés

| ID | Classification | Rôle dans cet atelier |
|----|---------------|----------------------|
| WAF-BENIGN-001 | benign | Vérifier que CRS laisse passer les requêtes bénignes (TN) |
| WAF-SQLI-001 | malicious | Vérifier que CRS bloque une injection SQL classique (TP) |
| WAF-BENIGN-002 | benign | Vérifier qu'une requête bénigne alternative n'est pas bloquée |

## Déroulement pratique

### Étape 1 — Observer le modèle négatif : CRS par défaut (10 min)

**Prédiction :** avec CRS PL1, une requête GET statique bénigne doit passer (TN = allowed). Une
injection SQL classique doit être bloquée (TP = blocked). Tout ce qui n'est pas interdit est autorisé.

1. Dans Benchmark, lancer une campagne sur WAF-BENIGN-001 uniquement (GET statique).
2. Observer le verdict : attendu `allowed` (TN, aucune règle déclenchée).
3. Lancer une campagne sur WAF-SQLI-001 (`OR 1=1` dans un paramètre).
4. Observer le verdict : attendu `blocked` (TP, règle SQLi déclenchée).

Questions :
- Le verdict de WAF-BENIGN-001 est-il `allowed` ? Cela confirme-t-il qu'aucune règle CRS ne filtre
  ce trafic légitime ?
- Le verdict de WAF-SQLI-001 est-il `blocked` ? Quelle règle CRS est responsable ?
- Le modèle négatif protège-t-il contre un payload SQLi que CRS n'a jamais vu ?

### Étape 2 — Appliquer un modèle positif ciblé sur /lab/sql/ (20 min)

**Prédiction :** un modèle positif qui n'autorise que GET sur `/lab/sql/` avec le seul paramètre `q`
doit :
- Laisser passer GET `/lab/sql/?q=test` → HTTP 200.
- Bloquer POST `/lab/sql/` → HTTP 405 (méthode non autorisée).
- Bloquer GET `/lab/sql/?q=test&debug=1` → HTTP 400 (paramètre non autorisé).

**Custom_fragment à appliquer dans le Rule Lab :**

```
# N'autoriser que GET sur /lab/sql/
SecRule REQUEST_METHOD "!@within GET HEAD" "id:7001,phase:1,deny,status:405,log,chain"
  SecRule REQUEST_URI "@beginsWith /lab/sql/" "t:none"

# N'autoriser que le paramètre q sur /lab/sql/ (aucun autre paramètre admis)
SecRule REQUEST_URI "@rx ^/lab/sql/[?](?!q=[^&]*$)." "id:7002,phase:1,deny,status:400,log"
```

> **Note ModSec 3.x :** `QUERY_STRING` et `ARGS_NAMES` ne sont pas accessibles comme variable
> primaire **ou** variable chaînée dans le connecteur nginx ModSec 3.x (libmodsecurity3). La
> règle 7002 utilise donc `REQUEST_URI` avec une regex incluant le query string.
> `^/lab/sql/[?](?!q=[^&]*$).` signifie : URI commence par `/lab/sql/?`, suivi d'autre chose
> que `q=<valeur>` seul. Les cas autorisés : sans query string (`/lab/sql/`) ou `?q=test`.
> Les cas bloqués : `?x=evil`, `?q=test&debug=1`.
> La règle de chaîne (7001) utilise un `"t:none"` car une règle de continuation sans actions
> cause une erreur de parsing nginx — autre limitation confirmée en qualification.

1. Coller le custom_fragment dans le Rule Lab, cliquer "Appliquer".
2. Vérifier `in_sync=true`.
3. Dans HTTP Playground, tester :
   - GET `/lab/sql/?q=test` → attendu : HTTP 200 (autorisé).
   - POST `/lab/sql/` avec body `{"q": "test"}` → attendu : HTTP 405 (méthode bloquée par règle 7001).
   - GET `/lab/sql/?q=test&debug=1` → attendu : HTTP 400 (paramètre `debug` bloqué par règle 7002).

Questions :
- Ce modèle bloque-t-il les injections SQL dans le paramètre `q` ? (réponse : non, la règle 7002
  autorise `q` sans inspecter sa valeur — seul CRS, actif en parallèle, peut le bloquer)
- Combien de paramètres l'application accepte-t-elle réellement ? Si la cible change demain et
  ajoute un paramètre `page`, que se passe-t-il ?
- Un modèle positif peut-il exister sans une documentation exacte de l'API protégée ?

### Étape 3 — Observer le conflit du modèle positif (10 min)

**Prédiction :** si un client API légitime utilise POST sur `/lab/sql/` (ex : il envoie le paramètre
dans le corps plutôt que dans l'URL), le modèle positif va le bloquer même si la requête est
complètement légitime.

1. Simuler un client API qui utilise POST : dans HTTP Playground, envoyer POST `/lab/sql/` avec
   body JSON `{"q": "SELECT 1"}`.
2. Observer le verdict : HTTP 405 (bloqué par règle 7001, méthode non autorisée).
3. Vérifier que la cible n'a pas reçu la requête (HTTP 405 vient du WAF, pas de la cible).

Discussion (sans exécution) :
- Un changement d'API qui ajoute un endpoint ou une méthode casse silencieusement le modèle positif.
  Qui est responsable de maintenir les règles positives à jour quand l'API évolue ?
- Un modèle positif est une décision d'architecture : il déplace la charge de maintenance du
  WAF vers les équipes qui gèrent l'API. Dans quel contexte organisationnel est-ce viable ?

### Étape 4 — Construire le modèle hybride (10 min)

1. Rollback le custom_fragment actuel : cliquer "Rollback" dans le Rule Lab. Vérifier `in_sync=true`.
2. Vérifier comportementalement : POST `/lab/sql/` → HTTP 200 (modèle positif supprimé, CRS seul).
3. Appliquer un modèle hybride : CRS (déjà actif) + 1 règle positive sur l'endpoint d'authentification.
   Coller ce custom_fragment dans le Rule Lab :
   ```
   SecRule REQUEST_URI "@beginsWith /lab/auth/login" "id:7010,phase:1,deny,status:405,log,chain"
     SecRule REQUEST_METHOD "!@within POST" "t:none"
   ```
4. Cliquer "Appliquer", vérifier `in_sync=true`.
5. Dans HTTP Playground, tester :
   - GET `/lab/auth/login` → attendu : HTTP 405 (méthode non autorisée par règle 7010).
   - POST `/lab/auth/login` avec body `{"username": "admin", "password": "test"}` → attendu : HTTP 200
     (méthode autorisée, credentials vérifiés par l'application).
   - POST `/lab/auth/login` avec body `{"username": "' OR 1=1 --", "password": "x"}` → attendu :
     HTTP 403 ou 200 selon si CRS détecte l'injection dans le body.

Questions :
- Le modèle hybride exige-t-il une cartographie complète de l'application ?
- Quelle est la différence de surface de maintenance entre le modèle positif complet (étape 2) et
  ce modèle hybride ciblé (étape 4) ?
- CRS continue-t-il à s'appliquer sur `/lab/auth/login` dans ce modèle hybride ?

### Étape 5 — Modèle de scoring et modèle de transformation (10 min)

#### 5a — Modèle de scoring (observation, sans changement de configuration)

Le modèle de scoring est déjà actif dans CRS. Chaque règle déclenchée contribue un score :
critical=5, error=4, warning=3, notice=2. Le WAF bloque si le score total dépasse 5.

1. Dans Benchmark, lancer une campagne sur WAF-BENIGN-002.
2. Observer le verdict : si `allowed`, c'est qu'aucune règle n'a atteint le seuil de blocage.
3. (Facultatif) Consulter un run précédent dans le Benchmark où un scénario malveillant a déclenché
   plusieurs règles et observer le score cumulé.

Questions :
- Un payload qui déclenche 1 règle de gravité `warning` (score=3) : est-il bloqué ? Quel seuil
  doit-il atteindre ?
- Un payload qui déclenche 2 règles `notice` (score=2 chacune) : total=4. Est-il bloqué par
  défaut (seuil=5) ?
- Quel est l'avantage du modèle de scoring sur un modèle où chaque règle déclenchée bloque
  immédiatement ?

#### 5b — Modèle de transformation (observation)

Les transformations ModSecurity s'appliquent sur la copie inspectée, pas sur la requête transmise
à la cible. Les 3 transformations clés dans CRS : `t:urlDecodeUni` (décode `%XX`), `t:lowercase`
(uniformise la casse), `t:normalizePath` (résout `../`).

1. Observer les headers de réponse WAF sur une requête quelconque via HTTP Playground.
2. Vérifier si le header `Server:` est présent ou masqué (selon la configuration nginx + WAF).
3. (Discussion) Expliquer pourquoi `t:urlDecodeUni` est une transformation de modèle de sécurité :
   elle permet au WAF de détecter `.git` dans `/.%67it/config` sans modifier la requête transmise.

Questions :
- Pourquoi CRS applique-t-il `t:lowercase` avant d'appliquer ses règles SQL ? Quel bypass empêche-t-il ?
- Si le header `Server:` est masqué en réponse, s'agit-il d'une règle CRS ou d'une configuration nginx ?
- Une transformation appliquée dans le WAF modifie-t-elle la requête reçue par l'application ?

## Observations attendues

- Étape 1 : WAF-BENIGN-001 = `allowed` (TN), WAF-SQLI-001 = `blocked` (TP). Modèle négatif actif.
- Étape 2 : modèle positif actif. GET `/lab/sql/?q=test` = HTTP 200, POST `/lab/sql/` = HTTP 405,
  GET `/lab/sql/?q=test&debug=1` = HTTP 400.
- Étape 3 : POST légitime bloqué par modèle positif. Illustration du coût d'une cartographie
  incomplète.
- Étape 4 : modèle hybride. GET `/lab/auth/login` = HTTP 405, POST = HTTP 200.
- Étape 5a : scoring CRS natif, seuil=5. Étape 5b : transformations sur copie uniquement.

## Questions de réflexion

1. Un attaquant envoie `SeLeCt * FrOm users` (casse mixte) sur un WAF en modèle négatif sans
   `t:lowercase`. La règle CRS filtre `select`. Est-il bloqué ? Qu'apporte la transformation ?
2. Un modèle positif définit que `/api/v1/users` n'accepte que GET et POST. Une nouvelle version
   de l'API ajoute DELETE sur ce même chemin. Qui doit mettre à jour les règles WAF, et dans quel
   délai pour éviter un blocage en production ?
3. Le seuil de scoring CRS est 5 par défaut. Une règle `critical` (score=5) déclenche un blocage
   immédiat. Une règle `notice` (score=2) ne bloque pas seule. Quel type de payload bénéficie le
   plus du modèle de scoring : un payload massif avec 1 règle critique, ou un payload subtil avec
   3 règles à faible score ?
4. CRS applique `t:normalizePath` sur le chemin inspecté. La cible reçoit-elle le chemin normalisé
   ou le chemin brut ? Quelle conséquence pour une application qui utilise le chemin brut pour
   contrôler l'accès à des ressources ?
5. Dans l'étape 4, le modèle hybride protège `/lab/auth/login` contre les méthodes autres que POST.
   Un attaquant envoie un POST avec un payload SQLi dans le body `username`. CRS intervient-il
   aussi sur ce endpoint en mode hybride ?

## Indices progressifs

- **Indice 1** : Pour l'étape 2, si GET `/lab/sql/?q=test` retourne HTTP 405, vérifier l'ordre des
  conditions dans la règle 7001 : la méthode doit être différente de GET pour déclencher le blocage.
  GET est dans la liste `@within GET`, donc la condition `!@within GET` est fausse pour GET : la
  règle ne se déclenche pas.
- **Indice 2** : Pour l'étape 4, après rollback, vérifier comportementalement avant d'appliquer le
  nouveau custom_fragment. Si POST `/lab/sql/` retourne encore HTTP 405, le rollback n'est pas
  complet (`in_sync=true` ne suffit pas : vérifier le custom_fragment visible dans le Rule Lab).
- **Indice 3** : Le modèle de scoring CRS : `SET tx.inbound_anomaly_score_threshold=5` (valeur par
  défaut). Chaque règle `critical` ajoute 5. La 1re règle `critical` atteint exactement le seuil.
  Strictement supérieur ou supérieur ou égal ? Consulter la configuration CRS pour confirmer.
- **Indice 4** : Pour l'étape 5b, les headers de réponse WAF dépendent de la configuration nginx
  (directive `server_tokens off`) et non de CRS. La suppression du header `Server:` est une
  configuration nginx, pas une règle ModSecurity.
- **Indice 5** : Pour Q5 (réflexion) : les règles CRS s'appliquent à toutes les requêtes non
  bloquées par les règles custom. La règle 7010 bloque les méthodes non-POST sur `/lab/auth/login`.
  Un POST passe la règle 7010 puis est inspecté par CRS. Les 2 couches sont actives en séquence.

## Erreurs fréquentes

- **Supposer que le modèle positif inclut une inspection du contenu** : la règle 7002 autorise le
  paramètre `q` sans vérifier sa valeur. Un `q='; DROP TABLE users` passe la règle positive. C'est
  CRS (modèle négatif en parallèle) qui peut le détecter, pas la règle positive elle-même.
- **Confondre rollback et suppression du custom_fragment** : rollback restaure l'état du snapshot
  avant le dernier Apply. Si plusieurs Apply ont été faits, le rollback ne revient qu'au snapshot
  précédent, pas à l'état factory. Pour revenir à l'état factory, utiliser le checkpoint factory.
- **Croire que CRS est désactivé quand un custom_fragment est actif** : CRS et custom_fragment
  s'appliquent en séquence. Les 2 couches sont actives simultanément.
- **Interpréter HTTP 405 comme une réponse de l'application** : la règle 7001 déclenche en phase 1
  (avant que la requête atteigne la cible). HTTP 405 vient du WAF, pas du code applicatif.
- **Négliger la vérification comportementale après rollback** : toujours renvoyer une requête via
  HTTP Playground après rollback pour confirmer que le comportement a changé, pas seulement lire
  `in_sync=true`.

## Critères de réussite

- [ ] Étape 1 : verdicts WAF-BENIGN-001 et WAF-SQLI-001 notés, modèle négatif identifié.
- [ ] Étape 2 : custom_fragment positif appliqué, 3 tests dans HTTP Playground réalisés avec résultats
  conformes (HTTP 200, 405, 400).
- [ ] Étape 3 : conflit du modèle positif observé (POST légitime bloqué), discussion conduite.
- [ ] Étape 4 : rollback effectué et vérifié comportementalement, modèle hybride appliqué, 2 tests
  réalisés (GET = 405, POST = 200).
- [ ] Étape 5 : modèle de scoring expliqué avec les valeurs de score CRS, transformation `t:urlDecodeUni`
  expliquée comme inspection sur copie.
- [ ] Réponses aux 5 questions de réflexion formulées.
- [ ] Rollback final effectué, checkpoint factory restauré.

## Correction pédagogique

**Q1** : Sans `t:lowercase`, la règle CRS qui filtre `select` (en minuscules) ne détecte pas
`SeLeCt`. Avec `t:lowercase`, la valeur inspectée devient `select * from users` avant comparaison.
La règle se déclenche. La transformation empêche le bypass par casse mixte sans modifier la requête
transmise à la cible.

**Q2** : L'équipe qui gère les règles WAF doit mettre à jour la règle positive avant ou au moment
du déploiement de la nouvelle version de l'API. Sans ce synchronisme, le trafic DELETE vers
`/api/v1/users` est bloqué dès le déploiement. Dans les organisations qui pratiquent le déploiement
continu, ce couplage peut ralentir les livraisons si le WAF n'est pas intégré dans le pipeline CI/CD.

**Q3** : Le payload subtil avec 3 règles à faible score (total=6) bénéficie plus du modèle de scoring
que le payload avec 1 règle critique (total=5). Les 2 dépassent le seuil et sont bloqués. Mais le
modèle de scoring protège mieux contre les patterns qui déclenchent plusieurs règles à score modéré
sans déclencher aucune règle critique seule. Un modèle "bloquer à la première règle" raterait les
patterns subtils qui restent sous le score d'une règle critique.

**Q4** : La cible reçoit le chemin brut. Les transformations ModSecurity s'appliquent sur la copie
inspectée, pas sur la requête transmise. Si une application utilise le chemin brut pour un contrôle
d'accès (ex : vérifier que `/public/` est dans le chemin), elle reçoit `/public/../admin/secret`
(brut) et peut interpréter ce chemin différemment de ce que le WAF a inspecté. C'est une source
de divergence entre ce que le WAF voit et ce que l'application traite.

**Q5** : Oui. Un POST vers `/lab/auth/login` passe la règle 7010 (méthode POST autorisée). La
requête est ensuite inspectée par CRS, qui analyse le body. Si CRS détecte une injection SQL dans
le paramètre `username`, il peut déclencher une alerte ou un blocage selon le score cumulé. Les
2 couches (règle hybride 7010 + CRS) s'appliquent en séquence sur chaque requête.

## Conservation des preuves

Conserver pour chaque étape :
- Verdicts campagnes WAF-BENIGN-001 et WAF-SQLI-001 (étape 1).
- Captures HTTP Playground pour les 3 tests du modèle positif (étape 2) : HTTP 200, 405, 400.
- Capture POST légitime bloqué (étape 3).
- Captures modèle hybride : GET = HTTP 405, POST = HTTP 200 (étape 4).
- Notes sur le modèle de scoring et les transformations (étape 5).
- Réponses aux questions de réflexion (texte).

Format : `docs/preuves/T-W-15-qualification-YYYYMMDD.md`.

## Retour à l'état initial

1. Rollback le custom_fragment actuel dans le Rule Lab. Vérifier `in_sync=true`.
2. Vérifier comportementalement : GET `/lab/auth/login` → HTTP 200 (plus de blocage de méthode).
3. Restaurer le checkpoint factory via la page Checkpoints (`/checkpoints`) ou en relançant l'atelier depuis le Learning Center.
4. Vérifier `GET /api/waf/health` → `status: healthy`.

```bash
# Vérifier l'état final
curl -sk https://$VM_IP/api/waf/config | python3 -c "
import sys, json; c=json.load(sys.stdin)
print('rule_engine:', c.get('rule_engine'))
print('custom_fragment:', c.get('custom_fragment') or '(vide)')
"
# Attendu : rule_engine=blocking, custom_fragment=(vide)
```

## Étape 6 — Modèle positif manuel vs. modèle positif auto-généré depuis OpenAPI (10 min, discussion)

> Cette étape est théorique. Aucune manipulation requise. WAF Playground n'implémente pas
> de validateur OpenAPI : cette étape sert à cadrer le débat de conception.

L'étape 2 a montré un modèle positif **manuel** : une SecRule écrite à la main, qui connaît
le nom de l'endpoint et la syntaxe autorisée, mais pas la sémantique JSON de l'API.

Une approche alternative consiste à utiliser un WAF capable de **lire la spécification OpenAPI
de l'application au démarrage** et de valider automatiquement chaque requête contre ce contrat.

| Critère | Modèle positif manuel (SecRule) | Modèle positif auto (OpenAPI) |
|---------|--------------------------------|-------------------------------|
| **Source des règles** | Équipe sécurité, écrites à la main | Spec OpenAPI de l'application |
| **Connaissance du schéma JSON** | Non — inspection body comme chaîne | Oui — parseur OpenAPI complet |
| **Champs couverts** | Seulement ceux explicitement écrits | Tous les champs déclarés dans la spec |
| **Maintenance** | Manuelle à chaque évolution de l'API | Auto si la spec est à jour |
| **Prérequis** | Aucun outillage supplémentaire | Spec OpenAPI disponible + validateur intégré |
| **Fragilité** | Regex fragile aux variations de formatage | Dépend de la qualité de la spec |

Questions :
- Le modèle positif de l'étape 2 protège-t-il contre un champ `done: "peut-être"`
  (boolean attendu, string reçu) ? Pourquoi ?
- Un modèle positif auto-généré depuis OpenAPI protègerait-il contre cette violation ?
- Si l'API évolue et ajoute un nouveau champ obligatoire, quelle approche demande le moins
  de maintenance côté WAF ?
- Si la spec OpenAPI est fausse ou en retard sur l'implémentation, que se passe-t-il ?

> **Approfondissement :** W-16 explore ces 3 couches (modèle négatif CRS, modèle positif
> manuel, validation de contrat OpenAPI) de façon concrète sur un endpoint dédié.

## Références techniques

- OWASP WAF Evaluation Criteria 2010 : modèles négatif, positif, hybride, scoring, transformation.
- CRS documentation : anomaly scoring, seuil par défaut (`inbound_anomaly_score_threshold=5`).
- Corpus V1 : WAF-BENIGN-001, WAF-SQLI-001, WAF-BENIGN-002 dans `docs/scenarios/`.
- Rule Lab : `/rule-lab`, custom_fragment, snapshot, rollback.
- HTTP Playground : `/investigation?tab=playground`.
- Benchmark : `/benchmark`, RunSelector, onglet "Comparaison libre".
- W-05 : transformations `t:urlDecodeUni`, `t:normalizePath` (référence pour étape 5b).
- W-08 : cycle complet custom_fragment, snapshot, rollback.
- W-16 : expérimentation concrète des 3 couches (CRS, SecRule, contrat OpenAPI).
