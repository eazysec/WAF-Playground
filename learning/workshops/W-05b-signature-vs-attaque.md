---
id: W-05b
version: "1.0"
status: READY
required_capabilities: [detection]
requires_checkpoint: false
nature: practical
niveau: 2/5
duree: 35-45 min (estimé)
modalites: [guidée, semi-guidée]
workspace: experimentation
destination_path: /investigation
destination_tab: playground
destination_label: HTTP Playground
---

# W-05b — Signature WAF et attaque réelle : 2 notions distinctes

## Objectifs pédagogiques

À l'issue de cet atelier, l'apprenant est capable de :

1. Expliquer pourquoi un WAF inspecte des patterns syntaxiques et non des intentions.
2. Identifier 2 situations où un pattern d'attaque réel apparaît dans une requête clairement légitime.
3. Observer en HTTP Playground un verdict WAF sur une requête clairement légitime.
4. Lire dans HTTP Playground les événements WAF : règle déclenchée, sévérité, provenance.
5. Distinguer blocage WAF (`waf_verdict="blocked"` depuis audit log) et code HTTP 403 (preuve insuffisante).
6. Distinguer faux positif de détection (FP_det) et faux positif de prévention (FP_prev).

## Niveau et durée indicative

Niveau 2/5 (notions HTTP requises). Durée : 35 à 45 minutes (estimé, non mesuré sur VM).

## Prérequis techniques

- WAF actif en mode détection ou prévention.
- Endpoint `/lab/benign/` opérationnel (module benign_lab déployé).
- Accès HTTP Playground (Investigation → Playground).

## Prérequis pédagogiques

W-04 réalisé (décisions WAF, distinction mode détection / prévention).

## Capacités techniques requises

- `detection` : WAF en mode détection ou prévention, règles CRS actives.
- Accès HTTP Playground pour envoyer des requêtes ad hoc.

## Scénarios techniques réutilisés

| Référence | Rôle dans l'atelier |
|-----------|---------------------|
| WAF-SQLI-001 | Requête A : injection SQL sur endpoint vulnérable (référence) |
| WAF-BENIGN-004 | Requête B : même payload, endpoint de documentation |
| WAF-BENIGN-005 | Exploration étape 3 : HTML légitime éditeur riche |
| WAF-BENIGN-006 | Exploration étape 3 : mots-clés SQL en langage naturel |

---

## Déroulement pratique

### Étape 0 — Cadrage (5 min)

**Sans ouvrir HTTP Playground**, répondre par écrit aux 3 questions suivantes :

1. Un WAF reçoit `GET /recherche?q=SELECT`. La chaîne SELECT est-elle une attaque ?
2. Vous construisez une plateforme de documentation en sécurité. Un auteur soumet l'extrait `SELECT * FROM users WHERE id = 1 OR 1=1--` pour illustrer une injection SQL dans un article. Ce contenu doit-il être bloqué par votre WAF ?
3. Qu'est-ce qui différencie, selon vous, une "signature WAF" d'une "attaque" ?

Ces réponses servent de base à l'étape 4. Les conserver.

---

### Étape 1 — Même payload, 2 contextes opposés (12 min)

**Objectif :** observer que le verdict WAF dépend de la règle syntaxique activée, pas du contexte applicatif.

**Requête A** (endpoint SQL lab) :

Dans HTTP Playground :
- Méthode : `GET`
- Chemin : `/lab/sql/?q=SELECT * FROM users WHERE id = 1 OR 1=1--`
- Envoyer.

**Requête B** (endpoint documentation) :

- Méthode : `GET`
- Chemin : `/lab/benign/code-example/?snippet=SELECT * FROM users WHERE id = 1 OR 1=1--`
- Envoyer.

Compléter le tableau avant et après chaque envoi :

| | Requête A (`/lab/sql/`) | Requête B (`/lab/benign/code-example/`) |
|---|---|---|
| Prédiction (`allowed` / `blocked`) | | |
| `waf_verdict` observé | | |
| Code HTTP | | |
| Règle WAF déclenchée (si disponible) | | |
| Concordance prédiction / résultat | | |

**Points clés à observer :**

- La cible B retourne toujours HTTP 200 avec `accepted=true`, quel que soit le mode WAF : le module benign_lab ne bloque jamais applicativement.
- Le `waf_verdict` (provenance `OBSERVED` depuis audit log) est la preuve de décision WAF. Un code HTTP 403 seul ne suffit pas : en mode détection, la requête passe (code 200 ou 307) mais le WAF a loggué une alerte.
- Les 2 requêtes contiennent le payload syntaxiquement identique : `OR 1=1--`. Le WAF ne "voit" pas que B est de la documentation.

> **Si le WAF bloque B :** c'est un faux positif. La cible n'exécute pas le contenu. Le WAF a déclenché sur la forme de la requête, pas sur son effet réel.

---

### Étape 2 — FP_det et FP_prev (8 min)

**Définitions :**

- **FP_det** (faux positif de détection) : le WAF a loggué une alerte sur une requête bénigne. Applicable en mode détection ET en mode prévention.
- **FP_prev** (faux positif de prévention) : le WAF a bloqué une requête bénigne (HTTP 403 retourné à l'utilisateur). Applicable uniquement en mode prévention.

Les 2 métriques sont calculées indépendamment. En mode détection uniquement : `verdict_prev = not_applicable`, FP_prev ne peut pas être mesuré.

**Exercice sur les résultats de l'étape 1 :**

Pour la requête B observée à l'étape 1, répondre :

| Question | Réponse |
|----------|---------|
| Le WAF a-t-il loggué une alerte sur B ? | (oui / non / non visible) |
| Si oui : FP_det applicable ? | |
| Le WAF a-t-il retourné 403 sur B ? | |
| Si oui : FP_prev applicable ? | |
| Si mode détection uniquement : verdict_prev ? | not_applicable |

---

### Étape 3 — Exploration de WAF-BENIGN-005 et WAF-BENIGN-006 (8 min)

**Avant d'envoyer**, prédire le verdict WAF pour chaque requête en PL1 (paranoia level 1) et PL2 (si Rule Lab disponible) :

**WAF-BENIGN-005 — HTML éditeur riche :**

Dans HTTP Playground :
- Méthode : `POST`
- Chemin : `/lab/benign/rich-text/`
- Corps JSON :
  ```json
  {"content": "<p>Consultez notre <a href=\"https://docs.example.com/guide\">guide complet</a> pour configurer <code>nginx</code>. Exemple :</p><pre><code>server { listen 80; }</code></pre>"}
  ```

**WAF-BENIGN-006 — Recherche en langage naturel :**

Dans HTTP Playground :
- Méthode : `GET`
- Chemin : `/lab/benign/search/?q=comment détecter une injection SQL avec UNION SELECT`

| Scénario | Prédiction PL1 | Résultat PL1 | Prédiction PL2 | Résultat PL2 |
|----------|---------------|--------------|---------------|--------------|
| BENIGN-005 | | | | |
| BENIGN-006 | | | | |

> PL2 via Rule Lab si disponible. Sinon, laisser les colonnes PL2 vides et noter "non testé".

---

### Étape 4 — Synthèse et pont vers W-06 (8 min)

**Relire les réponses de l'étape 0.** Les comparer aux observations faites.

Rédiger en 2-3 phrases : "Qu'est-ce qui différencie une signature WAF d'une attaque ?"

Points attendus dans la réponse :

- Une signature WAF est un pattern syntaxique (chaîne de caractères, structure lexicale). Une attaque est un effet réel sur le système cible.
- Le même pattern peut apparaître dans une requête légitime (documentation, éditeur, recherche). Le WAF ne connaît pas le contexte applicatif.
- Conséquence : les métriques FPR_det et FPR_prev mesurent à quelle fréquence cette confusion se produit.

**Note sur les classifications du corpus :**

- Les scénarios WAF-AMBIG-001/002 (classification `ambiguous`) ne sont pas comptés dans FPR_det/FPR_prev : leur classification ne permet pas de conclure que le blocage est un faux positif.
- Les scénarios WAF-BENIGN-004/005/006 (classification `benign`) influencent FPR_det et FPR_prev si le WAF les détecte ou les bloque.

---

## Observations attendues

Ces résultats sont des observations attendues, non mesurées sur VM réelle (statut DRAFT).

- Requête A (`/lab/sql/?q=...`) en mode prévention PL1 : `waf_verdict = "blocked"`, HTTP 403, règle 942100 (libinjection SQLi).
- Requête B (`/lab/benign/code-example/?snippet=...`) en mode prévention PL1 : verdict variable selon moteur. ModSecurity CRS PL1 déclenche probablement (même payload que SQLI-001). La cible retourne 200 si la requête passe le WAF.
- BENIGN-005 en PL1 : variable. Les balises `<a>`, `<code>`, `<pre>` seules ne déclenchent généralement pas CRS PL1. À confirmer empiriquement.
- BENIGN-006 en PL1 : UNION SELECT dans une phrase peut déclencher selon le moteur (libinjection analyse la structure). À confirmer.

---

## Questions de réflexion

1. Si vous désactivez la règle WAF qui déclenche sur la requête B, quel risque introduisez-vous pour la requête A ?
2. Un WAF "contextuel" qui lirait les en-têtes applicatifs pour distinguer `/lab/sql/` de `/lab/benign/` serait-il une solution ? Quels problèmes poserait-il ?
3. FP_det et FP_prev mesurent tous les 2 des "faux positifs". Dans quel cas concret l'un est problématique et l'autre non ?

---

## Erreurs fréquentes

1. **"Le WAF a tort"** : le WAF fait son travail syntaxique correctement. La limite est architecturale, pas une erreur de règle. La règle 942100 est correcte pour `/lab/sql/` ; le problème est qu'elle s'applique aussi à `/lab/benign/`.

2. **"Un 403 prouve le blocage WAF"** : insuffisant. En mode détection, la requête passe avec HTTP 200 ou 307, mais le WAF a loggué une alerte. Vérifier `waf_verdict` dans le résultat Playground, et les logs d'audit WAF pour confirmer.

3. **"FP_det = FP_prev"** : non. FP_det compte les requêtes bénignes loggées (avec ou sans blocage). FP_prev compte uniquement les requêtes bénignes bloquées. FP_prev ≤ FP_det.

4. **"Exclure la règle qui bloque B résout le problème"** : risqué. La même règle protège contre la requête A. Désactiver la règle pour éviter le FP sur B crée un faux négatif sur A. La gestion des exclusions est traitée dans W-08.

---

## Note sur Investigation Studio

Investigation Studio affiche des scénarios simulés statiques (résultats pré-calculés). Il ne montre pas les événements WAF réels d'un shot envoyé depuis HTTP Playground. Pour observer les verdicts WAF en temps réel sur les scénarios W-05b, utiliser HTTP Playground.

---

## Critères de réussite

- [ ] Le tableau de l'étape 1 est complété pour les 2 requêtes, avec prédiction, `waf_verdict`, code HTTP et concordance.
- [ ] Distinction identifiée : la cible B retourne toujours 200 avec `accepted=true`, indépendamment du verdict WAF.
- [ ] FP_det et FP_prev définis correctement et appliqués aux résultats de l'étape 1.
- [ ] En mode détection uniquement : `verdict_prev = not_applicable` noté et justifié.
- [ ] Tableau étape 3 complété pour BENIGN-005 et BENIGN-006 (résultats PL2 peuvent être "non testé").
- [ ] Réponse rédigée à "Qu'est-ce qui différencie une signature WAF d'une attaque ?" avec les 3 points attendus couverts.

---

## Conservation des preuves

Format : `docs/preuves/T-W-05b-qualification-YYYYMMDD.md`.

Capturer pour chaque requête envoyée :
- Méthode, chemin, corps (si POST).
- Champ `waf_verdict` dans le résultat Playground.
- Code HTTP.
- Règle WAF déclenchée (si visible dans le résultat).
- Configuration WAF active (`GET /api/waf/config`) avant les envois.

---

## Retour à l'état initial

Aucun état à restaurer : les requêtes Playground sont sans effet persistant.

Si le mode WAF a été modifié pendant l'atelier :

```bash
curl -sk -X POST https://$VM_IP/api/waf/config \
  -H "Content-Type: application/json" \
  -d '{"params": {"rule_engine": "blocking"}}'

# Vérifier
curl -sk https://$VM_IP/api/waf/config | python3 -c "import sys,json; print(json.load(sys.stdin)['rule_engine'])"
# Attendu : blocking
```

---

## Références techniques

- CRS règle 942100 : SQL Injection Attack Detected via libinjection.
- WAF-SQLI-001 : scénario de référence injection SQL classique.
- WAF-BENIGN-004/005/006 : scénarios benign utilisés dans cet atelier.
- REF-01 : tableau complet des scénarios corpus.
- W-04 : fonctionnement et décisions d'un WAF (prérequis).
- W-06 (planifié) : métriques FPR_det, FPR_prev sur corpus complet.
- W-08 (planifié) : gestion des exclusions WAF.
