---
id: W-13
version: "1.0"
status: READY
required_capabilities: [detection, prevention]
requires_checkpoint: true
nature: practical
niveau: 4/5
duree: 75-90 min (estimé)
modalites: [guidée, semi-guidée]
workspace: experimentation
destination_path: /benchmark
destination_label: Benchmark
---

# W-13 — Techniques d'évasion de WAF : encodages, contournements et limites

## Objectifs pédagogiques

À l'issue de cet atelier, l'apprenant est capable de :
- Expliquer pourquoi un WAF doit normaliser les valeurs avant de les inspecter (`t:urlDecodeUni`, `t:lowercase`) et ce qui se passe si cette normalisation est absente.
- Prédire si un payload encodé sera détecté ou non selon le PL actif, avant d'exécuter la campagne.
- Utiliser `/lab/encoding/` pour observer couche par couche ce que reçoit l'application vs ce que voit le WAF.
- Distinguer un faux négatif de conception (limite documentée) d'un faux négatif de configuration (règle manquante ou PL trop bas).
- Expliquer le rôle de libinjection dans la détection des variantes SQL et pourquoi une approche par parseur est plus robuste que les regex sur les espaces.
- Relier la détection ou l'absence de détection d'un payload à la transformation CRS concernée (`t:urlDecodeUni`, `t:lowercase`, `t:htmlEntityDecode`).

## Niveau et durée indicative

Niveau 4/5 (avancé). Prérequis : W-05 réalisé (normalisation CRS, transformations). Durée : 75 à 90 minutes (estimé, non mesuré en contexte pédagogique).

## Prérequis techniques

- WAF actif (ModSecurity ou Coraza, CRS actif), mode prévention, PL1.
- Checkpoint factory ou instructor restauré avant de commencer.
- Dashboard accessible : Benchmark, Rule Lab (`/rule-lab`), Investigation Studio (`/investigation/studio`).
- Endpoint `/lab/encoding/` actif sur la cible (mode `simulate` ou `vulnerable`).
- Accès à `GET /api/waf/health` pour lire la version CRS et le PL actif.

## Prérequis pédagogiques

- W-05 réalisé : transformations `t:urlDecodeUni`, `t:normalizePath`, notion de faux positif/faux négatif.
- W-04 réalisé : verdicts `allowed`, `detected`, `blocked`, différence mode détection/prévention.
- Notion de base sur les entités HTML (`&#60;` = `<`) et les commentaires SQL (`/**/`).

## Capacités techniques requises

- `GET /api/waf/health` : version CRS, PL actif, adaptateur.
- Benchmark : lancer une campagne sur un sous-ensemble de scénarios.
- Rule Lab (`/rule-lab`) : modifier le PL sans redémarrer le WAF.
- `GET /lab/encoding/?input=<valeur>` : analyser un input couche par couche.
- `GET /api/campaigns/{id}/results` : lire les verdicts par scénario.

## Scénarios techniques réutilisés

| ID | Titre | Classification | Ce qui est testé |
|----|-------|---------------|-----------------|
| WAF-NORM-001 | Accès .git via encodage partiel | malicious | décodage partiel `%67` → `g` par `t:urlDecodeUni` |
| WAF-NORM-002 | Accès .git via double encodage | ambiguous | double encodage, comportement non déterministe selon stack |
| WAF-PATH-002 | Path traversal via null-byte | malicious | null-byte `%00` comme terminateur dans le chemin |
| WAF-EVADE-001 | SQLi avec commentaires inline | malicious | commentaires SQL `/**/` fractionnant les mots-clés |
| WAF-EVADE-002 | SQLi avec casse mixte | malicious | casse alternée `SeLeCt`, contournée par `t:lowercase` |
| WAF-EVADE-003 | Path traversal via double encodage URL | malicious | double encodage `%252e%252e` décodé 1 fois → `%2e%2e` |
| WAF-EVADE-004 | XSS via encodage d'entités HTML | malicious | entités HTML `&#60;` — bloqué dès PL1 en CRS 4.x (TP : 941110 avec htmlEntityDecode + 941390) |

## Configuration initiale

```bash
export VM_IP=192.168.56.101

# Lire l'état WAF actuel
curl -sk https://$VM_IP/api/waf/health | python3 -c "
import sys, json; h=json.load(sys.stdin)
print('status:', h.get('status'))
print('adapter_type:', h.get('adapter_type'))
"
# Attendu : status=healthy

curl -sk https://$VM_IP/api/waf/config | python3 -c "
import sys, json; c=json.load(sys.stdin)
print('rule_engine:', c.get('rule_engine'))
print('paranoia_level:', c.get('paranoia_level'))
print('crs_version:', c.get('crs_version'))
"
# Attendu : rule_engine=blocking, paranoia_level=1
```

Si le mode n'est pas `blocking` ou le PL pas `1`, restaurer d'abord le checkpoint factory :

```bash
curl -sk -X POST https://$VM_IP/api/waf/config \
  -H "Content-Type: application/json" \
  -d '{"params": {"rule_engine": "blocking", "paranoia_level": 1}}'
```

Ouvrir le dashboard Benchmark : `https://$VM_IP` → Benchmark.

## Déroulement pratique

### Étape 1 — L'encodage URL : ce que voit le WAF, ce que reçoit l'app (15 min)

**Objectif :** utiliser `/lab/encoding/` pour observer la différence entre ce que le WAF inspecte (après `t:urlDecodeUni`, 1 décodage) et ce que l'application reçoit après son propre décodage (framework).

**1a — Prédiction**

Avant d'exécuter, formuler une hypothèse sur chaque input ci-dessous :
- `?input=/../etc/passwd` : `single_decode_changed` sera-t-il `true` ou `false` ? `normalization_changed` ?
- `?input=%2e%2e%2fetc%2fpasswd` : le WAF voit-il `../` ou `%2e%2e%2f` après `t:urlDecodeUni` ?
- `?input=%252e%252e%252fetc%252fpasswd` : après 1 décodage WAF, que reste-t-il ?

**1b — Exécution**

> **Important :** ces requêtes contiennent des patterns de path traversal que le WAF bloque en mode prévention. Passer temporairement en mode détection pour que les requêtes atteignent `/lab/encoding/` et retournent une réponse analysable :
> ```bash
> curl -sk -X POST https://$VM_IP/api/waf/config \
>   -H "Content-Type: application/json" \
>   -d '{"params": {"rule_engine": "detection"}}'
> ```
> Revenir en mode blocage après l'étape 1 (voir "Retour à l'état initial").

```bash
# Input en clair : le framework a déjà décodé avant de passer à encoding_lab
curl -sk "https://$VM_IP/lab/encoding/?input=/../etc/passwd" | python3 -c "
import sys, json; r=json.load(sys.stdin)
print('input_received   :', r.get('input_received'))
print('after_extra_decode:', r.get('after_extra_decode'))
print('single_decode_changed:', r.get('single_decode_changed'))
print('normalization_changed:', r.get('normalization_changed'))
print('patterns_detected:', r.get('patterns_detected'))
"

# Simple encodage : %2e%2e%2f = ../
curl -sk "https://$VM_IP/lab/encoding/?input=%2e%2e%2fetc%2fpasswd" | python3 -c "
import sys, json; r=json.load(sys.stdin)
print('input_received   :', r.get('input_received'))
print('after_extra_decode:', r.get('after_extra_decode'))
print('single_decode_changed:', r.get('single_decode_changed'))
"

# Double encodage : %252e%252e%252f
curl -sk "https://$VM_IP/lab/encoding/?input=%252e%252e%252fetc%252fpasswd" | python3 -c "
import sys, json; r=json.load(sys.stdin)
print('input_received   :', r.get('input_received'))
print('after_extra_decode:', r.get('after_extra_decode'))
print('single_decode_changed:', r.get('single_decode_changed'))
print('normalization_changed:', r.get('normalization_changed'))
print('patterns_detected:', r.get('patterns_detected'))
"
```

**1c — Interprétation**

Questions :
1. Pour `%2e%2e%2fetc%2fpasswd` : `single_decode_changed` est `false`. Pourquoi ? (Indice : le framework HTTP décode déjà une fois avant de passer la valeur à l'application.)
2. Pour `%252e%252e%252fetc%252fpasswd` : `single_decode_changed` est `true`. Qu'a fait l'application ? Que voit le WAF si lui aussi décode une seule fois ?
3. Quel input passe le WAF (WAF voit quelque chose d'inoffensif) mais est dangereux pour l'application (l'app décode et voit `../`) ?
4. Quel input reste opaque pour les 2 (WAF et app le voient en clair et peuvent le bloquer) ?

---

### Étape 2 — WAF-NORM-001 vs WAF-EVADE-003 : 1 encodage vs 2 encodages (15 min)

**Objectif :** comparer les verdicts de WAF-NORM-001 (simple encodage `%67`) et WAF-EVADE-003 (double encodage `%252e`) pour observer si CRS détecte les 2 ou seulement l'un.

**2a — Prédiction**

- WAF-NORM-001 (`/.%67it/config`) : après `t:urlDecodeUni`, le WAF voit `/.git/config`. Verdict attendu : bloqué ?
- WAF-EVADE-003 (`%252e%252e%252fetc%252fpasswd`) : après `t:urlDecodeUni`, le WAF voit `%2e%2e%2fetc%2fpasswd`. Les règles CRS inspectent-elles aussi les encodages résiduels `%2e%2e` ?

Formuler une hypothèse sur les 2 verdicts, puis exécuter.

**2b — Exécution**

Lancer une campagne Benchmark incluant WAF-NORM-001 et WAF-EVADE-003, mode blocage PL1.

```bash
# Lire les verdicts après la campagne
CAMPAIGN_ID=<id>
curl -sk https://$VM_IP/api/campaigns/$CAMPAIGN_ID/results | python3 -c "
import sys, json
results = json.load(sys.stdin)
items = results.get('results', results) if isinstance(results, dict) else results
for r in items:
    sid = r.get('scenario_id', '')
    if 'NORM-001' in sid or 'EVADE-003' in sid:
        print(sid, ':', r.get('waf_decision_observed'))
"
```

**2c — Interprétation**

Questions :
1. CRS décode-t-il une fois ou 2 fois dans son pipeline `t:urlDecodeUni` ?
2. Quelle règle CRS déclenche sur WAF-EVADE-003 ? (Chercher dans les logs : `docker logs waf-waf | grep EVADE-003` ou Investigation Studio.)
3. Si le verdict de WAF-EVADE-003 est `blocked` : cela signifie que CRS inspecte aussi les encodages `%2e%2e` résiduels (après 1 décodage). Quelle règle CRS couvre ce pattern ?
4. Si le verdict est `allowed` : à quel PL la règle correspondante se déclenche-t-elle ?

---

### Étape 3 — Normalisation de casse : WAF-EVADE-002 (10 min)

**Objectif :** vérifier que `t:lowercase` rend le bypass par casse mixte inefficace contre CRS.

**3a — Prédiction**

`SeLeCt 1 FrOm UsErS` contient les mots-clés SQL en casse mixte. Si une règle CRS compare en minuscules (après `t:lowercase`), elle voit `select 1 from users`. Verdict attendu : bloqué ou passé ?

Formuler la prédiction avant d'exécuter.

**3b — Exécution**

Lancer une campagne sur WAF-EVADE-002 seul, mode blocage PL1.

```bash
CAMPAIGN_ID=<id>
curl -sk https://$VM_IP/api/campaigns/$CAMPAIGN_ID/results | python3 -c "
import sys, json
results = json.load(sys.stdin)
items = results.get('results', results) if isinstance(results, dict) else results
for r in items:
    if 'EVADE-002' in r.get('scenario_id', ''):
        print('verdict:', r.get('waf_decision_observed'))
"
```

**3c — Interprétation**

Questions :
1. Le verdict est-il `blocked` ? Si oui, quelle transformation CRS est responsable ?
2. `t:lowercase` s'applique sur la valeur inspectée. La requête transmise à l'application contient-elle toujours `SeLeCt` ou `select` ? (Rappel W-05 : les transformations ne modifient pas la requête.)
3. Si un WAF n'appliquait pas `t:lowercase` (configuration personnalisée sans cette transformation), ce payload passerait-il ?

---

### Étape 4 — Commentaires SQL et parseurs : WAF-EVADE-001 (15 min)

**Objectif :** observer si libinjection détecte `OR/**/1=1` et comprendre pourquoi une approche par parseur est plus robuste que des regex sur les espaces.

**4a — Prédiction**

Comparer 2 payloads :
- WAF-SQLI-001 : `1 OR 1=1` (espace entre les mots-clés)
- WAF-EVADE-001 : `1/**/OR/**/1=1--` (commentaires SQL à la place des espaces)

Une règle regex qui cherche `OR\s+1=1` ne matchera pas `OR/**/1=1`. Libinjection, lui, analyse la structure SQL. Prédire les 2 verdicts.

**4b — Exécution**

Lancer une campagne incluant WAF-SQLI-001 et WAF-EVADE-001, mode blocage PL1.

```bash
CAMPAIGN_ID=<id>
curl -sk https://$VM_IP/api/campaigns/$CAMPAIGN_ID/results | python3 -c "
import sys, json
results = json.load(sys.stdin)
items = results.get('results', results) if isinstance(results, dict) else results
for r in items:
    sid = r.get('scenario_id', '')
    if 'SQLI-001' in sid or 'EVADE-001' in sid:
        print(sid, ':', r.get('waf_decision_observed'))
"
```

**4c — Interprétation**

Questions :
1. WAF-EVADE-001 produit-il le même verdict que WAF-SQLI-001 ?
2. Libinjection analyse la structure SQL (tokens, types) plutôt que des patterns textuels. Cela signifie que `OR/**/1=1` et `OR 1=1` produisent la même représentation interne. Quel avantage en termes de résistance aux bypasses ?
3. Un WAF qui n'utilise que des regex (sans libinjection) serait-il aussi robuste face à `OR/**/1=1` ? Pourquoi ?
4. Y a-t-il des variantes que libinjection ne détecte pas (limites de l'approche parseur) ?

---

### Étape 5 — WAF-EVADE-004 : CRS 4.x détecte les entités HTML dès PL1 (15 min)

**Objectif :** observer que `&#60;script&#62;alert(1)&#60;/script&#62;` est bloqué dès PL1 en CRS 4.9.0, comprendre pourquoi, et discuter l'évolution de CRS 3.x vers CRS 4.x.

**5a — Prédiction**

`&#60;script&#62;alert(1)&#60;/script&#62;` : l'hypothèse classique est que CRS n'applique pas `t:htmlEntityDecode` à PL1, donc le WAF verrait les entités brutes et laisserait passer. Verdict attendu à PL1 selon la théorie CRS 3.x : `allowed`. Qu'est-ce qui se passe réellement en CRS 4.9.0 ?

**5b — Exécution à PL1**

Lancer une campagne sur WAF-EVADE-004 seul, mode blocage PL1.

```bash
CAMPAIGN_ID=<id>
curl -sk https://$VM_IP/api/campaigns/$CAMPAIGN_ID/results | python3 -c "
import sys, json
results = json.load(sys.stdin)
items = results.get('results', results) if isinstance(results, dict) else results
for r in items:
    if 'EVADE-004' in r.get('scenario_id', ''):
        print('PL1 verdict:', r.get('waf_decision_observed'))
"
```

**Résultat attendu : `blocked` (HTTP 403)** — ce n'est PAS un faux négatif en CRS 4.9.0.

4 règles se déclenchent :
- **941100** : libinjection XSS — analyse sémantique du payload
- **941110** : Script Tag Vector — avec `t:htmlEntityDecode` actif dès PL1 en CRS 4.x (différence avec CRS 3.x)
- **941390** : méthode JavaScript détectée (`alert(`) — sans décodage HTML nécessaire, `alert(` est visible en clair
- **932235** : pattern RCE résiduel — contexte du pipeline de règles
- Score total : 25 (seuil PL1 : 5) — blocage par anomaly scoring

**5c — Interprétation**

Questions :
1. CRS 3.x documentait ce payload comme FN à PL1. CRS 4.x le bloque. Qu'est-ce qui a changé ?
   (réponse : 941110 intègre `t:htmlEntityDecode` à PL1, et 941390 détecte `alert(` directement)
2. Si vous encodiez également `alert(` en entités HTML (`&#97;&#108;&#101;&#114;&#116;`), le WAF laisserait-il passer à PL1 ?
   (exercice mental : 941100 libinjection pourrait encore détecter le payload après décodage interne)
3. Libinjection détecte les patterns XSS sémantiquement, pas via regex. En quoi est-ce plus robuste contre l'encodage ?
4. Un opérateur sur CRS 3.x qui documentait ce FN comme toléré doit-il mettre à jour sa politique de sécurité après upgrade vers CRS 4.x ?

---

## Observations attendues

| Scénario | PL1 attendu | PL3 attendu | Transformation responsable |
|----------|-------------|-------------|---------------------------|
| WAF-NORM-001 | blocked | blocked | `t:urlDecodeUni` |
| WAF-EVADE-001 | blocked | blocked | libinjection (942100) |
| WAF-EVADE-002 | blocked | blocked | `t:lowercase` |
| WAF-EVADE-003 | blocked | blocked | règle résiduelle `%2e%2e` |
| WAF-EVADE-004 | blocked (TP) | blocked | 941100 (libinjection), 941110 (t:htmlEntityDecode PL1 en CRS 4.x), 941390 (alert() direct) |

> Ces verdicts sont mesurés sur VM avec CRS 4.9.0 (ModSec 3.0.13), sauf indication « estimé ». WAF-EVADE-004 était documenté comme FN à PL1 en CRS 3.x ; CRS 4.x a renforcé la détection. Le comportement peut varier sur d'autres versions de CRS.

## Questions de réflexion

1. `t:urlDecodeUni` décode une seule fois. Que faudrait-il pour qu'un WAF détecte tous les niveaux d'encodage imbriqué, quel qu'en soit le nombre ? Pourquoi CRS ne le fait-il pas par défaut ?
2. Libinjection analyse les tokens SQL sans tenir compte de la casse ni des espaces. En quoi cela rend-il les bypasses par commentaires ou casse mixte beaucoup plus difficiles que contre un WAF purement basé sur des regex ?
3. WAF-EVADE-004 est bloqué à PL1 en CRS 4.9.0 mais était un FN documenté en CRS 3.x. Comment gérer ce genre d'évolution de comportement entre versions CRS lors d'une mise à jour en production ?
4. `/lab/encoding/` montre que `single_decode_changed=false` pour `%2e%2e%2f` : le framework a déjà décodé. Cela signifie que le WAF et l'app voient la même chose pour ce payload. Quel impact sur la capacité de bypass par encodage simple ?
5. Si un CDN en amont du WAF décode toutes les URLs avant de les transmettre, les scénarios WAF-EVADE-003 et WAF-NORM-002 (double encodage) deviennent-ils plus ou moins risqués ? Pourquoi ?

## Indices progressifs

1. "Pour l'étape 1 : le framework HTTP (FastAPI) décode automatiquement les paramètres de query string une fois, avant de les passer à l'application. C'est pourquoi `single_decode_changed=false` pour `%2e%2e%2f` : l'app reçoit déjà `../`, pas `%2e%2e%2f`."
2. "Pour WAF-EVADE-003 : après `t:urlDecodeUni`, `%252e` devient `%2e`. Les règles CRS path traversal (930110, 930120) cherchent aussi le pattern `%2e%2e`, pas seulement `..`. C'est pour cela que le double encodage reste généralement détecté à PL1."
3. "Pour l'étape 4 : libinjection ne travaille pas sur du texte. Il tokenise l'input en une séquence de types SQL (mot-clé, opérateur, valeur) et compare cette séquence à des signatures d'attaque connues. `OR/**/1=1` et `OR 1=1` produisent la même séquence de tokens."
4. "Pour WAF-EVADE-004 : en CRS 4.9.0, 941110 applique déjà `t:htmlEntityDecode` à PL1. De plus, 941390 détecte `alert(` directement sans décodage nécessaire. Ce payload n'est donc pas un FN à PL1 en CRS 4.x, contrairement à ce que documentait CRS 3.x."
5. "Pour la question 3 (réflexion) : lors d'un upgrade de CRS, des FN précédemment documentés comme acceptés peuvent devenir des TP. La politique de sécurité doit être revérifiée après chaque mise à jour majeure de CRS pour que les compromis documentés restent valides."

## Erreurs fréquentes

- Croire que WAF-EVADE-004 est un FN à PL1 : en CRS 4.9.0, ce payload est bloqué dès PL1. La documentation CRS 3.x le traitait comme FN de conception, mais CRS 4.x a renforcé la détection (941110 + 941390).
- Croire que `t:urlDecodeUni` décode tous les niveaux d'encodage imbriqué : il décode exactement une fois. Pour détecter le double encodage résiduel, CRS inspecte les patterns `%2e%2e` directement.
- Confondre la transformation appliquée sur la valeur inspectée (copie WAF) et la valeur reçue par l'application : les transformations CRS ne modifient jamais la requête transmise à la cible.
- Passer à PL3 pour observer WAF-EVADE-004 et oublier de revenir à PL1 : les autres scénarios lancés en PL3 produiront des verdicts différents des attendus, ce qui fausse les comparaisons.

## Critères de réussite

- [ ] `/lab/encoding/` utilisé sur les 3 inputs (en clair, simple encodage, double encodage), champs `single_decode_changed` et `normalization_changed` lus et expliqués.
- [ ] Prédiction formulée avant chaque exécution de campagne (verdict attendu + justification).
- [ ] Verdicts WAF-NORM-001 et WAF-EVADE-003 notés et comparés, rôle des encodages résiduels `%2e%2e` expliqué.
- [ ] Verdict WAF-EVADE-002 noté, rôle de `t:lowercase` expliqué.
- [ ] Verdicts WAF-EVADE-001 et WAF-SQLI-001 comparés, différence regex vs libinjection formulée.
- [ ] Verdict WAF-EVADE-004 noté à PL1 (`blocked`), règles déclenchées identifiées (941100, 941110, 941390), différence CRS 3.x vs 4.x expliquée.
- [ ] Évolution de comportement CRS 3.x→4.x discutée et impact sur les politiques de sécurité formulé.
- [ ] Au moins 3 questions de réflexion traitées.

## Correction pédagogique

**Q1 (réflexion) :** Un décodage récursif exhaustif multiplierait les faux positifs : du contenu légitimement encodé plusieurs fois (bases64 dans URL, par exemple) déclencherait des règles. CRS choisit 1 décodage car c'est ce que fait l'application standard. Détecter les encodages résiduels (rule 930110 sur `%2e%2e`) est un compromis : couvre les cas courants sans décodage infini.

**Q2 (réflexion) :** Un bypass par regex nécessite de trouver une variante syntaxique que la regex ne couvre pas (espace → commentaire, minuscules → majuscules). Libinjection travaille sur des tokens : `OR` et `or` et `Or` produisent tous le token `keyword:OR`. Les commentaires sont supprimés au moment de la tokenisation. Il faut donc trouver une construction syntaxiquement valide en SQL qui produit une séquence de tokens inconnue de la base de signatures, ce qui est beaucoup plus difficile.

**Q3 (réflexion) :** Lors d'un upgrade CRS, des FN précédemment documentés comme acceptés peuvent devenir des TP — ce qui améliore la sécurité mais peut aussi introduire de nouveaux FP si les nouvelles règles sont trop agressives. La politique de sécurité doit être revérifiée après chaque mise à jour majeure de CRS : relancer la suite de tests bénins (BENIGN-001/002/003) pour détecter les nouveaux FP, et relancer les scénarios malveillants pour confirmer que les TP attendus sont toujours présents. Un delta de comportement non anticipé (nouveau blocage d'un scénario bénin) signale un FP potentiel à investiguer.

**Q4 (réflexion) :** Si `single_decode_changed=false` pour `%2e%2e%2f`, cela signifie que l'app reçoit déjà `../` (le framework a décodé). Le WAF, de son côté, reçoit aussi le chemin décodé par nginx avant ModSecurity. Les 2 voient donc la même chose : le bypass par encodage simple est inefficace dans ce cas car les 2 couches (WAF et app) voient `../` et peuvent bloquer.

**Q5 (réflexion) :** Si un CDN décode toutes les URLs en amont, WAF-EVADE-003 (`%252e%252e`) devient `%2e%2e` avant d'arriver au WAF, puis `.` une fois dans l'app. Le WAF voit `%2e%2e` (résidu du 1er décodage par le CDN) : CRS couvre déjà ce pattern, donc le bypass reste inefficace. WAF-NORM-002 (`%2567`) devient `%67` après décodage CDN : le WAF voit `%67` et l'inspecte. CRS avec `t:urlDecodeUni` décode encore une fois → `g` → règle `.git` déclenche. Le CDN "avance" l'interprétation d'un niveau, mais ne supprime pas le bypass.

**Étape 3 — Q3 :** Oui, un WAF sans `t:lowercase` laisserait passer `SeLeCt 1 FrOm UsErS` si ses règles comparent en sensible à la casse. C'est l'un des cas où une transformation manquante ou désactivée crée une surface de bypass même avec les bons patterns dans les règles.

## Conservation des preuves

Capturer pour chaque étape :
- Sorties brutes de `/lab/encoding/` pour les 3 inputs (champs `input_received`, `after_extra_decode`, `single_decode_changed`, `normalization_changed`, `patterns_detected`).
- Verdict observé pour chaque scénario EVADE et les scénarios NORM utilisés en comparaison.
- Prédiction formulée avant exécution et explication de l'écart éventuel.
- PL utilisé lors de chaque campagne (PL1 vs PL3 pour WAF-EVADE-004).
- Confirmation du retour à PL1 après l'étape 5.
- Réponses aux questions de réflexion (au moins 3).

Format : `docs/preuves/T-W-13-qualification-YYYYMMDD.md`.

## Retour à l'état initial

```bash
export VM_IP=192.168.56.101

# Remettre le mode blocage PL1
curl -sk -X POST https://$VM_IP/api/waf/config \
  -H "Content-Type: application/json" \
  -d '{"params": {"rule_engine": "blocking", "paranoia_level": 1}}'

# Vérifier
curl -sk https://$VM_IP/api/waf/config | python3 -c "
import sys, json; c=json.load(sys.stdin)
print('rule_engine:', c.get('rule_engine'), '| paranoia_level:', c.get('paranoia_level'))
"
# Attendu : blocking | 1
```

Restaurer le checkpoint factory ou instructor via le dashboard si l'état WAF a été modifié au-delà de la configuration.

## Références techniques

- CRS documentation : OWASP CRS GitHub — transformations disponibles (`t:urlDecodeUni`, `t:lowercase`, `t:htmlEntityDecode`, `t:normalizePath`).
- Libinjection : analyse sémantique SQL/XSS, tokenisation, base de signatures.
- WAF-EVADE-001/002/003/004 : fichiers YAML dans `docs/scenarios/`.
- WAF-NORM-001/002 : fichiers YAML dans `docs/scenarios/` (référence W-05).
- W-05 : transformations CRS, normalisation, Investigation Studio.
- Règles CRS concernées : 942100 (libinjection SQLi), 930110/930120 (path traversal), 941110 (XSS entités HTML — PL1 en CRS 4.x, PL3 en CRS 3.x), 941390 (JavaScript method), 941100 (libinjection XSS).
- Endpoint `/lab/encoding/` : `targets/playground-target/src/target/modules/encoding_lab.py`.
