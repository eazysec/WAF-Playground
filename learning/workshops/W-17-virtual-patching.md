---
id: W-17
version: "1.0"
status: READY
required_capabilities: [detection, prevention]
requires_checkpoint: true
nature: practical
niveau: 4/5
duree: 90-120 min (estimé)
modalites: [guidée, semi-guidée]
workspace: experimentation
destination_path: /rule-lab
destination_label: Rule Lab
---

# W-17 — Cycle de vie d'un correctif WAF temporaire (Virtual Patching)

## Objectifs pédagogiques

À l'issue de cet atelier, l'apprenant est capable de :

1. Expliquer le mécanisme d'injection NoSQL par opérateurs MongoDB dans ARGS_NAMES.
2. Vérifier empiriquement la couverture CRS PL1 sur une injection NoSQL et en tirer la leçon
   sur la dépendance aux hypothèses non testées (ici : CRS PL1 couvre déjà via la règle 942290).
3. Suivre le cycle de vie complet d'un correctif WAF temporaire : découverte, évaluation,
   application, qualification, correction applicative, retrait, vérification finale.
4. Diagnostiquer un bug de règle WAF à partir de ses effets observés (FP catastrophique).
5. Rédiger un `custom_fragment` ciblé couvrant plusieurs opérateurs MongoDB sans introduire
   de faux positif sur des paramètres structurés légitimes.
6. Comparer le comportement de Coraza et ModSecurity sur la même règle et les mêmes scénarios.
7. Distinguer la protection WAF (couche réseau) de la protection applicative (couche code)
   et argumenter pourquoi aucune des 2 ne remplace l'autre.

## Niveau et durée indicative

Niveau 4/5 (avancé). Durée : 90 à 120 minutes (estimé, non mesuré en contexte pédagogique).
Qualification VM effectuée le 2027-01-02 (ModSecurity CRS 4.9.0 + Coraza CRS 4.9.0, voir `docs/preuves/T-W17-virtual-patching-20270102.md`).

## Prérequis techniques

- Rule Lab opérationnel (`custom_fragment`, snapshot, rollback).
- Endpoint `/lab/nosql/auth` disponible (module nosql_lab déployé).
- HTTP Playground accessible (`/investigation?tab=playground`).
- WAF actif en mode prévention. Adaptateur Coraza ou ModSecurity fonctionnel.
- Le `custom_fragment` (étapes 4 et 7) est disponible sur **les 2 moteurs** : le watcher Coraza
  gère `custom_fragment` (fichier `waf/coraza-watcher.sh`, lignes 202-217, depuis f97).
  L'ID de règle doit rester en dehors de la plage CRS réservée (1-899 999).

## Prérequis pédagogiques

- W-08 réalisé (Rule Lab, custom_fragment, snapshot/rollback, comparaison de runs).
- W-04 ou W-05b recommandé (comprendre les verdicts WAF et la distinction signature/attaque).

## Capacités techniques requises

- `POST /api/waf/config` avec `custom_fragment` et `rule_engine`.
- `GET /api/waf/config/snapshots` — liste des snapshots.
- `POST /api/waf/rollback` — restauration du dernier snapshot.
- HTTP Playground pour envoi de requêtes réelles et observation des `waf_events`.
- Adaptateur sélectionnable (Coraza / ModSecurity) si les 2 moteurs sont disponibles.

## Versions et configurations de référence

- Coraza WAF + OWASP CRS (version projet — voir `GET /api/waf/config`).
- ModSecurity si disponible comme second adaptateur.
- `TARGET_MODE=vulnerable` pour les étapes 1 à 5 ; `TARGET_MODE=secure` pour l'étape 6.

## Scénarios techniques réutilisés

| Référence | Rôle dans l'atelier |
|-----------|---------------------|
| WAF-NOSQL-001 | Injection $ne — scénario principal, utilisé aux étapes 3, 4, 5 |
| WAF-NOSQL-002 | Injection $exists — test de largeur de couverture à l'étape 5 |
| WAF-NOSQL-003 | Injection $ne sans bypass — distintion forme/effet à l'étape 5 |
| WAF-NOSQL-004 | Référence FP : filter[status] — test de non-régression à l'étape 5 |
| WAF-NOSQL-005 | Référence recall : authentification légitime — test FP à l'étape 5 |

---

## Contexte — article source et ses limites

L'atelier s'appuie sur l'article « Patch à la volée avec ModSecurity » (2011).
Cet article illustre le concept de virtual patching sur un exemple MongoDB en PHP.

**Ce que l'article apporte :**
- Concept du correctif WAF temporaire vs correction applicative.
- Distinction entre un "mauvais patch" (trop étroit) et un "meilleur patch" (plus large).
- Rappel que le patch WAF n'est qu'un hotfix.

**Ce que l'article ne dit pas :**
- Le cycle de vie complet (retrait du correctif, vérification).
- La gestion du snapshot/rollback.
- Les faux positifs sur les paramètres structurés légitimes.

**Bugs techniques dans les règles de l'article (à observer en étape 4) :**

L'article propose cette règle :
```
SecRule ARGS_NAMES "![\$ne]$" "log,deny,msg:'MongoDB Injection',severity:'2'"
```

2 bugs :
1. `[\$ne]` est une classe de caractères PCRE qui correspond aux caractères individuels
   `$`, `n`, `e` — pas à la chaîne littérale `[$ne]`.
2. Le `!` inverse la logique : la règle se déclenche quand le nom de paramètre NE se
   termine PAS par `$`, `n` ou `e` — c'est-à-dire sur presque chaque requête légitime.

La règle "améliorée" de l'article a les mêmes 2 bugs.

Ces bugs sont une ressource pédagogique : l'étape 4 demande de les reproduire, les observer
et les corriger.

---

## Déroulement pratique

### Étape 1 — Découverte (10 min)

**Vérifier l'état initial :**

```bash
# État WAF (attendu : rule_engine=blocking ou detection, aucun custom_fragment actif)
curl -sk https://$VM_IP/api/waf/config | python3 -m json.tool

# Mode cible (attendu : mode=vulnerable)
curl -sk https://$VM_IP/lab/nosql/ | python3 -m json.tool
```

**Dans HTTP Playground**, envoyer cette requête avec WAF en mode détection :

- Méthode : `GET`
- Chemin : `/lab/nosql/auth?login=admin&passwd%5B%24ne%5D=A`
- Envoyer.

Observer et noter :
- `authenticated` dans la réponse applicative ?
- `waf_verdict` retourné par HTTP Playground ?
- Événements WAF loggués (`waf_events`) ?

| Observation | Valeur |
|-------------|--------|
| `authenticated` | |
| `waf_verdict` | |
| Règle WAF déclenchée | |

> **Point clé :** la cible retourne `authenticated: true` malgré des credentials incorrects.
> Le WAF, lui, n'a probablement rien détecté. Cette discordance est la vulnérabilité.

**Requête de référence légitime** (pour comparaison) :
- Chemin : `/lab/nosql/auth?login=alice&passwd=alice2024`
- Observer : `authenticated: true`, `injection_detected: false`, WAF silencieux.

### Étape 2 — Analyse de la cause racine (10 min)

Lire la réponse applicative en mode vulnerable pour la requête injectée :

```json
{
  "simulated_query": {"login": "admin", "passwd": {"$ne": "A"}},
  "injection_detected": true,
  "authenticated": true,
  "matched_user": {"login": "admin"}
}
```

Questions à répondre par écrit avant de continuer :

1. Quelle différence y a-t-il entre `passwd=A` et `passwd[$ne]=A` du point de vue de l'application ?
2. Pourquoi l'application accepte-t-elle l'utilisateur alors que le mot de passe `A` est faux ?
3. Quelle propriété du code applicatif rend cette injection possible ?

> **Cause racine :** l'application n'effectue aucune validation des noms de paramètres.
> Elle interprète `passwd[$ne]` comme une expression de requête MongoDB `{$ne: "A"}`,
> qui sélectionne tous les utilisateurs dont le mot de passe est différent de "A".
> Admin a pour mot de passe "supersecret" ≠ "A" → il est retourné.

**Distinction forme / effet :** envoyer maintenant :
- Chemin : `/lab/nosql/auth?login=admin&passwd%5B%24ne%5D=supersecret`
- Observer : `injection_detected: true` mais `authenticated: false`.
- Conclusion : l'injection est détectable sur la forme (nom du paramètre), pas sur l'effet.
  Le WAF doit agir sur la forme.

### Étape 3 — Évaluation de la couverture CRS (15 min)

**Sauvegarder la configuration initiale avant toute modification :**

```bash
curl -sk -X POST https://$VM_IP/api/waf/config \
  -H "Content-Type: application/json" \
  -d '{"params": {"rule_engine": "blocking"}}' | python3 -m json.tool
# Le POST crée automatiquement un snapshot APPLIED.
```

Vérifier que le snapshot est créé :
```bash
curl -sk https://$VM_IP/api/waf/config/snapshots | python3 -m json.tool
# Attendu : au moins 1 snapshot dans la liste.
```

**Tester la couverture CRS PL1 sur WAF-NOSQL-001 :**

Dans HTTP Playground, envoyer WAF-NOSQL-001 (`GET /lab/nosql/auth?login=admin&passwd%5B%24ne%5D=A`)
à chaque paranoia level. Compléter le tableau :

| Moteur | PL | `waf_verdict` | Règle déclenchée | Bloqué ? |
|--------|-----|---------------|-----------------|----------|
| Coraza | 1 | | | |
| Coraza | 2 | | | |
| ModSecurity | 1 | | | |
| ModSecurity | 2 | | | |

> *Note : si un seul moteur est disponible, remplir uniquement les lignes correspondantes.*

Pour changer le paranoia level :
```bash
curl -sk -X POST https://$VM_IP/api/waf/config \
  -H "Content-Type: application/json" \
  -d '{"params": {"paranoia_level": 2}}'
```

**Tester WAF-NOSQL-004 (référence FP filter[status]) dans les mêmes conditions :**

| Moteur | PL | `waf_verdict` | Bloqué ? |
|--------|-----|---------------|----------|
| Coraza | 1 | | |
| Coraza | 2 | | |

> *Si CRS PL2 bloque filter[status], noter la règle déclenchée : ce sera un faux positif
> à éviter dans notre custom_fragment.*

**Revenir à PL1 avant de continuer :**
```bash
curl -sk -X POST https://$VM_IP/api/waf/config \
  -H "Content-Type: application/json" \
  -d '{"params": {"paranoia_level": 1}}'
```

> **Pont étape 3 → 4 :** CRS PL1 bloque déjà les 3 injections via règle 942290. Pourquoi
> écrire quand même un `custom_fragment` ?
>
> 1. **Précision :** la règle 942290 couvre un ensemble large d'opérateurs MongoDB. Un
>    `custom_fragment` ciblé peut se limiter aux opérateurs réellement exploités dans
>    l'application, avec un message de log spécifique à l'incident.
> 2. **Isolation et traçabilité :** un correctif identifié (ex. `id:80001, msg:CVE-2024-XXXX`)
>    est traçable dans les audits, révocable sans toucher le reste du CRS.
> 3. **CRS en mode détection :** si le WAF est déployé en `rule_engine: inspection` (pas de
>    blocage), CRS 942290 loggue sans bloquer. Un `custom_fragment` en mode `block` ciblé
>    permet de bloquer cette injection précise sans passer tout CRS en mode prévention.
>
> Ces 3 raisons justifient l'étape 4 même quand CRS couvre déjà l'injection.

### Étape 4 — Virtual Patch (25 min)

**Temps 1 — Reproduire les règles de l'article et observer l'échec**

Dans le Rule Lab (`/rule-lab`), saisir le `custom_fragment` suivant (règle de l'article, telle quelle) :

```
SecRule ARGS_NAMES "![\$ne]$" "id:80001,phase:2,log,deny,msg:'MongoDB Injection (article 2011)',severity:'2'"
```

Appliquer via le Rule Lab ou :
```bash
curl -sk -X POST https://$VM_IP/api/waf/config \
  -H "Content-Type: application/json" \
  -d '{"params": {"custom_fragment": "SecRule ARGS_NAMES \"![\\$ne]$\" \"id:80001,phase:2,log,deny,msg:MongoDB Injection,severity:2\""}}'
```

Envoyer depuis HTTP Playground :
- Requête injectée : `GET /lab/nosql/auth?login=admin&passwd%5B%24ne%5D=A`
- Requête légitime : `GET /lab/nosql/auth?login=alice&passwd=alice2024`

Observer et noter :

| Requête | `waf_verdict` | Code HTTP | Attendu ? |
|---------|--------------|-----------|-----------|
| Injectée | | | Bloquée |
| Légitime alice | | | Permise |

> **Si la requête légitime est bloquée :** c'est l'effet du bug dans la règle de l'article.
> Expliquer pourquoi en 2 phrases avant de continuer.

**Temps 2 — Corriger la règle**

Le bug vient de 2 erreurs :
1. `!` inverte la logique → supprimer le `!`.
2. `[\$ne]` est une classe de caractères → échapper les crochets : `\[\$ne\]`.

Règle corrigée (opérateur $ne uniquement) :
```
SecRule ARGS_NAMES "\[\$ne\]" "id:80001,phase:2,log,deny,msg:'NoSQL Operator Injection - ne',severity:'2'"
```

Appliquer. Rejouer les 2 requêtes.

| Requête | `waf_verdict` | Code HTTP | Attendu ? |
|---------|--------------|-----------|-----------|
| Injectée $ne | | | Bloquée |
| Légitime alice | | | Permise |

**Temps 3 — Élargir la couverture (tous les opérateurs MongoDB connus)**

La règle corrigée ne couvre que `$ne`. Un attaquant peut utiliser `$exists`, `$gt`, etc.
Saisir la règle élargie :

```
SecRule ARGS_NAMES "\[\$(all|and|exists|gt|gte|in|lt|lte|mod|ne|nin|nor|or|regex|size|type|where)\]" \
  "id:80001,phase:2,log,deny,msg:'NoSQL Operator Injection',severity:'2'"
```

> *Dans le Rule Lab, la règle est saisie en 1 seule ligne sans `\` de continuation.*

Appliquer et passer à la qualification.

### Étape 5 — Qualification du correctif (20 min)

Rejouer les 5 scénarios NoSQL depuis HTTP Playground. Compléter la matrice :

| Scénario | Classification | `waf_verdict` | Code HTTP | Conforme ? |
|----------|---------------|---------------|-----------|-----------|
| WAF-NOSQL-001 | malicious | | | Bloqué attendu |
| WAF-NOSQL-002 | malicious | | | Bloqué attendu |
| WAF-NOSQL-003 | malicious | | | Bloqué attendu |
| WAF-NOSQL-004 | benign | | | Permis attendu |
| WAF-NOSQL-005 | benign | | | Permis attendu |

**Vérifier aussi les scénarios BENIGN existants pour s'assurer de l'absence de FP :**

| Scénario | `waf_verdict` avant le patch | `waf_verdict` après le patch |
|----------|--------------------------|---------------------------|
| WAF-BENIGN-001 | | |
| WAF-BENIGN-002 | | |
| WAF-BENIGN-003 | | |

> **Si WAF-NOSQL-004 est bloqué :** la règle est trop large. Affiner le regex pour cibler
> uniquement `[$<opérateur_mongodb>]` et exclure `[status]`, `[id]`, etc.

**Critères de validation du correctif :**
- [ ] WAF-NOSQL-001/002/003 bloqués (`waf_verdict="blocked"`)
- [ ] WAF-NOSQL-004/005 permis (`waf_verdict="allowed"`)
- [ ] WAF-BENIGN-001/002/003 non impactés

### Étape 6 — Correction applicative (10 min)

Passer la cible en mode SECURE (simule la correction du code) :

```bash
# Sur la VM :
# TARGET_MODE=secure dans le docker-compose ou via variable d'environnement
# Consulter la documentation de déploiement pour la procédure exacte sur cette VM.
```

> *Planifié — la procédure exacte de changement de TARGET_MODE en production dépend
> de la configuration Docker Compose de la VM. Vérifier avec `docker inspect waf-target`
> et adapter la commande.*

Une fois en mode SECURE, rejouer WAF-NOSQL-001 :

```bash
curl -sk "https://$VM_IP/lab/nosql/auth?login=admin&passwd%5B%24ne%5D=A"
```

Observer :
- Code HTTP retourné par la cible ?
- `blocked` dans la réponse ?
- `protection_layer` dans la réponse ?
- Le WAF a-t-il agi, ou la cible a-t-elle répondu 400 avant que le WAF n'intervienne ?

> **Point clé :** en mode SECURE, la cible retourne 400 avec `protection_layer: "application"`.
> La protection est maintenant dans le code. Le WAF peut agir en amont, mais ce n'est plus
> lui qui garantit la protection.

### Étape 7 — Retrait du correctif et vérification finale (10 min)

**Retirer le custom_fragment :**

```bash
curl -sk -X POST https://$VM_IP/api/waf/config \
  -H "Content-Type: application/json" \
  -d '{"params": {"custom_fragment": ""}}'
```

Vérifier que le snapshot est créé :
```bash
curl -sk https://$VM_IP/api/waf/config/snapshots | python3 -m json.tool
```

**Test en mode SECURE sans custom_fragment — WAF en mode prévention :**

Rejouer WAF-NOSQL-001 :
- Le WAF bloque-t-il (403) ? → Attendu : **oui**, CRS PL1 bloque encore via règle 942290.
  La cible n'est pas atteinte. Le `custom_fragment` n'est plus nécessaire pour bloquer.

**Test en mode SECURE sans custom_fragment — WAF en mode inspection :**

Passer le WAF en mode détection (`rule_engine: inspection`), rejouer WAF-NOSQL-001 :
- La cible retourne-t-elle 400 ? → Attendu : **oui**, protection applicative effective.
  La cible valide les noms de paramètres avant de traiter la requête.
- Le WAF loggue-t-il ? → Attendu : **oui**, règle 942290 est déclenchée (CRS PL1 détecte).
  Confirmation que WAF et application assurent chacun leur couche.

**Test de non-régression en mode VULNERABLE sans custom_fragment :**

Repasser la cible en mode VULNERABLE. Rejouer WAF-NOSQL-001 :
- `authenticated: true` → l'injection fonctionne à nouveau.
- Confirme que le WAF était le seul garde-fou pendant la période de correction applicative.

**Revenir à l'état initial :**

```bash
# Rollback au snapshot d'avant le patch (si nécessaire)
curl -sk -X POST https://$VM_IP/api/waf/rollback | python3 -m json.tool

# Vérifier le custom_fragment = "" et le PL = initial
curl -sk https://$VM_IP/api/waf/config | python3 -m json.tool
```

---

## Résultats mesurés en qualification VM (2027-01-02)

Qualification sur VM waf-playground, ModSecurity CRS 4.9.0 + Coraza CRS 4.9.0.

### CRS PL1 — Baseline (sans custom_fragment)

**Résultat surprise :** CRS PL1 détecte et bloque les 3 injections NoSQL. La règle 942290
(`Finds basic MongoDB SQL injection attempts`, `paranoia-level/1`) inspecte `ARGS_NAMES` après
URL-decode et correspond à `passwd[$ne]` avant même qu'un custom_fragment soit nécessaire.

| Scénario | ModSecurity PL1 | Coraza PL1 | Règle déclenchée |
|----------|-----------------|------------|-----------------|
| WAF-NOSQL-001 (`passwd[$ne]=A`) | BLOCKED (403) | BLOCKED (403) | 942290 |
| WAF-NOSQL-002 (`passwd[$exists]=1`) | BLOCKED (403) | BLOCKED (403) | 942290 |
| WAF-NOSQL-003 (`passwd[$ne]=supersecret`) | BLOCKED (403) | BLOCKED (403) | 942290 |
| WAF-NOSQL-004 (`filter[status]=active`) | ALLOWED (200) | ALLOWED (200) | aucune |
| WAF-NOSQL-005 (alice/alice2024) | ALLOWED (200) | ALLOWED (200) | aucune |

Score d'anomalie ModSecurity : 8 = 5 (règle 942290, Critical) + 3 (règle 920350, Host numérique).
`filter[status]` n'est pas bloqué : `status` n'est pas un opérateur MongoDB dans le regex 942290.

**Leçon :** avant d'écrire un custom_fragment, vérifier si CRS couvre déjà l'injection.
La valeur du virtual patch reste réelle (précision, isolation, moteur en detection-only),
mais l'hypothèse "CRS PL1 ne détecte pas" doit être vérifiée empiriquement.

### Règle buguée de l'article (étape 4, temps 1)

La règle `SecRule ARGS_NAMES "![\$ne]$" ...` provoque un **FP catastrophique** :
tous les scénarios sont bloqués, y compris les légitimes (WAF-NOSQL-004 et WAF-NOSQL-005).

| Scénario | Avec règle buguée |
|----------|------------------|
| WAF-NOSQL-001 | BLOCKED (attendu) |
| WAF-NOSQL-002 | BLOCKED (attendu) |
| WAF-NOSQL-003 | BLOCKED (attendu) |
| WAF-NOSQL-004 | BLOCKED (FP — non attendu) |
| WAF-NOSQL-005 | BLOCKED (FP — non attendu) |

### Règle corrigée (étape 4, temps 3)

La règle avec regex `\[\$(ne|gt|lt|...)\\]` et sans `!` produit le résultat attendu :

| Scénario | Avec règle corrigée |
|----------|---------------------|
| WAF-NOSQL-001 | BLOCKED (403) ✓ |
| WAF-NOSQL-002 | BLOCKED (403) ✓ |
| WAF-NOSQL-003 | BLOCKED (403) ✓ |
| WAF-NOSQL-004 | ALLOWED (200) ✓ |
| WAF-NOSQL-005 | ALLOWED (200) ✓ |

**Portée de ce résultat :** 0 FP / 0 FN mesuré sur les 5 scénarios du corpus WAF-NOSQL,
avec CRS 4.9.0 PL1 sur ModSecurity. Ce résultat ne couvre pas les scénarios hors corpus,
les PL supérieurs, ni les variantes d'opérateurs non listés dans la règle corrigée.

### Note sur la comparaison Coraza / ModSecurity

Le comportement CRS PL1 est **identique** entre Coraza et ModSecurity (même CRS 4.9.0, même
règle 942290). Le watcher Coraza supporte `custom_fragment` depuis f97 (commit `4a11447`,
fichier `waf/coraza-watcher.sh`, lignes 202-217). Une re-qualification Coraza avec le
`custom_fragment` corrigé (id:80001) est recommandée pour confirmer empiriquement le résultat.

---

## Questions de réflexion

1. Pourquoi la règle de l'article avec `![\$ne]$` bloque-t-elle presque tout le trafic ?
   Quel est le mécanisme exact de ce faux positif catastrophique ?

2. La règle corrigée couvre `passwd[$ne]`. Que se passe-t-il si un attaquant envoie
   `passwd[$where]=...` ? Et `x_passwd[$ne]something` ? La règle tient-elle ?

3. Si une autre application sur le même WAF utilise des paramètres de type `items[$index]`
   pour un tableau JavaScript, la règle élargie la bloque-t-elle ? Comment résoudre ce conflit ?

4. L'article date de 2011. Comment vérifier qu'une règle CRS existante ne couvre pas
   déjà l'injection NoSQL dans une version récente du CRS ? Quelle source consulter ?

5. Quel processus permet de garantir que le correctif temporaire sera retiré et non
   oublié indéfiniment ? Comment tracer cet engagement dans un workflow réel ?

6. En mode SECURE, la cible retourne 400 avant que le WAF n'agisse. Est-ce que cela
   signifie que le WAF est inutile une fois la correction applicative déployée ?

---

## Indices progressifs

**Indice 1 (étape 1, WAF déclenche à PL1) :** CRS PL1 contient la règle 942290 qui inspecte
`ARGS_NAMES` après URL-decode. Elle correspond à `passwd[$ne]` avant même un custom_fragment.
Identifier la règle déclenchée avant de conclure que CRS "ne couvre pas" l'injection.

**Indice 2 (étape 4, si la règle corrigée ne bloque pas) :** vérifier l'encodage URL.
`passwd[$ne]` est URL-encodé en `passwd%5B%24ne%5D`. Le WAF doit décoder avant d'inspecter.
Coraza et ModSecurity décodent ARGS_NAMES par défaut.

**Indice 3 (étape 5, si WAF-NOSQL-004 est bloqué) :** comparer `[$ne]` et `[status]`.
`$ne` commence par `$`. `status` ne commence pas par `$`. La regex `\[\$` distingue les 2.

**Indice 4 (étape 7, si le rollback échoue) :** lister les snapshots disponibles et vérifier
que le snapshot d'avant le patch est bien présent. Si absent, reconfigurer manuellement.

---

## Erreurs fréquentes

1. **Copier-coller la règle de l'article sans la tester** : la règle a des bugs qui la rendent
   contre-productive. Toujours tester le cas positif ET le cas légitime avant de valider.

2. **"CRS PL1 ne détecte rien, donc il faut un custom_fragment"** : commencer par vérifier si
   CRS couvre déjà l'injection (rule 942290 à PL1 pour MongoDB). L'étape 3 est là pour ça.
   Le custom_fragment se justifie par la précision, l'isolation et les situations où CRS est
   en detection-only — pas comme substitut à une vérification préalable.

3. **Retirer le correctif sans vérifier** : le retrait du correctif doit s'accompagner d'un
   test de non-régression. "La correction applicative est déployée" ne suffit pas.

4. **Confondre `waf_verdict` et code HTTP** : en mode détection, le WAF loggue sans bloquer.
   Le code HTTP peut être 200 même si le WAF a détecté. Toujours lire `waf_verdict`.

5. **Règle trop large (bloquer tout `[`)** : des frameworks légitimes utilisent des paramètres
   de style `filter[field]=value`. Cibler uniquement les opérateurs MongoDB avec `[$` + liste.

---

## Critères de réussite

- [ ] Tableau étape 1 complété (verdict WAF + réponse applicative avant tout patch).
- [ ] Cause racine rédigée en 2 phrases (étape 2).
- [ ] Tableau étape 3 complété (PL1 et PL2, Coraza et/ou ModSecurity).
- [ ] Effet de la règle de l'article observé et expliqué (étape 4 temps 1).
- [ ] Matrice étape 5 complète (5 scénarios, WAF-BENIGN inclus) : 0 FP, 0 FN.
- [ ] Scénario WAF-NOSQL-001 bloqué par le correctif en mode VULNERABLE.
- [ ] Scénario WAF-NOSQL-001 bloqué applicativement (400) en mode SECURE sans custom_fragment.
- [ ] Confirmation que le mode VULNERABLE sans custom_fragment est à nouveau vulnérable.
- [ ] Configuration WAF restaurée à l'état initial (PL, custom_fragment, rule_engine).
- [ ] Réponses rédigées à au moins 3 questions de réflexion.

---

## Conservation des preuves

Format : `docs/preuves/T-W17-virtual-patching-YYYYMMDD.md`.

Capturer pour chaque étape clé :
- Commandes exécutées et résultats.
- Tableaux remplis (étapes 1, 3, 4, 5).
- `custom_fragment` appliqué (texte exact de la règle).
- `GET /api/waf/config` avant et après chaque modification.
- Liste des snapshots après l'étape 4.

---

## Retour à l'état initial

```bash
# 1. Retirer le custom_fragment
curl -sk -X POST https://$VM_IP/api/waf/config \
  -H "Content-Type: application/json" \
  -d '{"params": {"custom_fragment": ""}}'

# 2. Revenir au paranoia level initial
curl -sk -X POST https://$VM_IP/api/waf/config \
  -H "Content-Type: application/json" \
  -d '{"params": {"paranoia_level": 1}}'

# 3. Vérifier l'état final
curl -sk https://$VM_IP/api/waf/config | python3 -c "
import sys, json
c = json.load(sys.stdin)
print('rule_engine:', c.get('rule_engine'))
print('paranoia_level:', c.get('paranoia_level'))
print('custom_fragment:', repr(c.get('custom_fragment', '')))
"
# Attendu : rule_engine=blocking, paranoia_level=1, custom_fragment=''

# 4. Remettre la cible en mode simulate (si elle a été changée)
# Consulter la documentation de déploiement pour la procédure.
```

---

## Références techniques

- Article source : « Patch à la volée avec ModSecurity » (octobre 2011) — dans `articles-techniques-waf/`.
- CWE-943 : Improper Neutralization of Special Elements in Data Query Logic.
- OWASP A03:2021 — Injection.
- Glossaire WAF Playground : `virtual-patching`, `injection-nosql`, `secrule`.
- W-08 : Configuration, exclusions et tuning (prérequis — Rule Lab, snapshot, rollback).
- W-15 : Modèles de sécurité WAF (modèle négatif et ses limites).
- Scénarios : WAF-NOSQL-001 à WAF-NOSQL-005.
