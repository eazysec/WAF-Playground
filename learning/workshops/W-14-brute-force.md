---
id: W-14
version: "1.0"
status: DRAFT
required_capabilities: [prevention, rule_lab]
requires_checkpoint: true
nature: practical
niveau: 4/5
duree: 60-75 min (estimé)
modalites: [guidée, semi-guidée]
---

# W-14 — Protection contre les attaques par force brute

## Objectifs pédagogiques

À l'issue de cet atelier, l'apprenant est capable de :
- Distinguer les 3 niveaux de protection contre la force brute : applicatif, rate limiting WAF, comportemental.
- Expliquer pourquoi une application stateless ne peut pas se protéger seule contre la force brute.
- Écrire un custom_fragment ModSecurity qui compte les échecs d'authentification par IP et bloque au-delà d'un seuil.
- Vérifier le déclenchement et l'expiration du compteur via HTTP Playground et les logs natifs.
- Identifier la limitation d'architecture des collections ModSecurity 3.x (mémoire processus) et en tirer les conséquences pour la production.

## Niveau et durée indicative

Niveau 4/5 (avancé). Prérequis : W-08 réalisé (Rule Lab, custom_fragment, rollback). Durée : 60 à 75 minutes (estimé, non mesuré en contexte pédagogique).

## Prérequis techniques

- Rule Lab opérationnel (`/rule-lab`).
- HTTP Playground accessible (`/investigation?tab=playground`).
- Accès aux logs natifs du conteneur WAF (`docker logs <conteneur-modsec>`).
- WAF en mode prévention (rule_engine=blocking).

## Prérequis pédagogiques

- W-08 réalisé : Rule Lab, custom_fragment, snapshot, rollback.
- Notions de règles SecRule connues (phase, action, variables).

## Les 3 niveaux de protection contre la force brute

Avant d'entrer dans les étapes pratiques, il est utile de distinguer les 3 niveaux qui peuvent
protéger contre une attaque par force brute. Ce sont 3 mécanismes indépendants — chacun opère
à une couche différente.

| Niveau | Où | Mécanisme | Limite |
|--------|-----|-----------|--------|
| Applicatif | Code de l'application | Vérification des credentials, verrouillage de compte | Stateless par défaut : sans mémoire des tentatives, aucun blocage possible |
| Rate limiting WAF | Moteur WAF (ModSecurity) | Comptage par IP, blocage au-delà d'un seuil | Mémoire processus : perdu au redémarrage |
| Comportemental | Système externe | fail2ban, Redis, règle réseau dynamique | Infrastructure additionnelle requise |

Ce que `/lab/auth/login` illustre : l'application vérifie correctement les credentials (SIMULATE/SECURE),
mais elle est stateless. Elle ne mémorise pas les tentatives précédentes. Chaque requête POST
est traitée indépendamment. La réponse `attempt_note` dans la sortie JSON l'indique explicitement.

## Collections ModSecurity

Un custom_fragment qui compte les tentatives par IP utilise les collections ModSecurity :

| Directive | Rôle |
|-----------|------|
| `initcol:IP=%{REMOTE_ADDR}` | Initialise (ou ouvre) la collection IP pour l'adresse source |
| `setvar:ip.auth_fail=+1` | Incrémente le compteur de la variable `auth_fail` dans cette collection |
| `expirevar:ip.auth_fail=60` | Programme l'expiration de la variable après 60 secondes d'inactivité |
| `@gt 5` | Condition vraie si `ip.auth_fail` est strictement supérieur à 5 |

**Limitation d'architecture :** les collections sont stockées en mémoire du processus Nginx/ModSecurity.
Elles ne sont pas persistées sur disque, ni partagées entre processus, ni stockées dans Redis.
Un redémarrage du conteneur WAF efface tous les compteurs. Ce n'est pas un bug : c'est une
contrainte d'architecture de ModSecurity 3.x.

## Interfaces utilisables

- Rule Lab (`/rule-lab`).
- HTTP Playground (`/investigation?tab=playground`).
- Logs natifs : `docker logs <conteneur-modsec>`.

## Configuration initiale

1. Vérifier que le Watchdog est HEALTHY.
2. Restaurer le checkpoint factory.
3. Vérifier que le WAF est en mode prévention : `GET /api/waf/config` → `rule_engine=blocking`.
4. Vérifier dans le Rule Lab que le custom_fragment est vide (état factory).

```bash
export VM_IP=192.168.56.101

# Vérifier le mode WAF
curl -sk https://$VM_IP/api/waf/config | python3 -c "
import sys, json; c=json.load(sys.stdin)
print('rule_engine:', c.get('rule_engine'))
print('paranoia_level:', c.get('paranoia_level'))
"
# Attendu : rule_engine=blocking, paranoia_level=1
```

## Custom_fragment de l'atelier

Ce custom_fragment implémente le rate limiting côté WAF. À coller dans le champ custom_fragment
du Rule Lab avant l'étape 2 :

```
SecAction "id:8001,phase:1,pass,nolog,initcol:IP=%{REMOTE_ADDR}"
SecRule REQUEST_URI "@contains /lab/auth/login" "id:8002,phase:2,pass,nolog,chain"
  SecRule REQUEST_METHOD "@streq POST" "setvar:ip.auth_fail=+1,expirevar:ip.auth_fail=60"
SecRule ip.auth_fail "@gt 5" "id:8003,phase:1,deny,status:429,log,msg:'Brute force détecté IP=%{REMOTE_ADDR}'"
```

Ce fragment définit 3 règles :
- **8001** : initialise la collection IP pour chaque requête (phase 1, avant toute décision).
- **8002** : incrémente `ip.auth_fail` si la requête est un POST vers `/lab/auth/login`. Chaînée : les 2 conditions doivent être vraies.
- **8003** : bloque avec HTTP 429 si `ip.auth_fail > 5` (c'est-à-dire à partir de la 6e tentative).

Note sur le statut : HTTP 429 (Too Many Requests) est plus précis que 403 (Forbidden). ModSecurity
permet de choisir n'importe quel statut 4xx dans l'action `deny,status:xxx`.

## Déroulement pratique

### Étape 1 — Confirmer l'absence de protection applicative (10 min)

**Prédiction :** si l'application est stateless, envoyer 10 POST `/lab/auth/login` avec des
credentials incorrects devrait retourner HTTP 200 à chaque fois, `authenticated: false`, sans
aucun blocage.

1. Dans HTTP Playground, configurer : méthode POST, URL `/lab/auth/login`, body JSON :
   ```json
   {"username": "admin", "password": "mauvais"}
   ```
2. Envoyer 10 fois cette requête.
3. Observer : HTTP 200 à chaque envoi, corps contient `authenticated: false` et `attempt_note`.

**Ce que `attempt_note` dit :**
> "L'application n'a pas de mémoire des tentatives précédentes : chaque requête est traitée
> indépendamment. Seul un mécanisme externe (WAF rate limiting) peut bloquer les tentatives répétées."

Questions :
- Le code HTTP change-t-il entre la 1re et la 10e tentative ?
- La réponse contient-elle un indicateur de comptage côté application ?
- Quel mécanisme est décrit dans `attempt_note` comme seule protection possible ?

### Étape 2 — Appliquer le custom_fragment (10 min)

1. Dans le Rule Lab, coller le custom_fragment de la section précédente dans le champ dédié.
2. Cliquer "Appliquer". Le backend crée automatiquement un snapshot avant d'appliquer.
3. Vérifier que le panneau "Configuration effective" passe à `in_sync=true`.
4. Vérifier dans HTTP Playground : POST `/lab/auth/login` avec credentials incorrects × 1 → HTTP 200.

**Prédiction :** la 1re tentative doit retourner HTTP 200 (le compteur est à 1, seuil = 5).

Questions :
- Le règle 8001 s'exécute-t-elle même sur des requêtes ne ciblant pas `/lab/auth/login` ?
- Pourquoi la règle 8002 est-elle chaînée (chain) et non une règle unique ?
- Quel est le statut retourné si la 1re requête retourne HTTP 200 ? Qu'est-ce que cela indique sur l'état du compteur ?

### Étape 3 — Déclencher le blocage (15 min)

**Prédiction :** les 5 premières tentatives doivent retourner HTTP 200 (pass, compteur incrémenté de 1
à 5). La 6e doit retourner HTTP 429 (blocage WAF : `ip.auth_fail = 6 > 5`).

1. Dans HTTP Playground, envoyer 6 requêtes POST `/lab/auth/login` avec credentials incorrects,
   une par une.
2. Observer le code HTTP retourné à chaque envoi.
3. Confirmer dans les logs natifs :
   ```bash
   docker logs <conteneur-modsec> | grep "Brute force"
   ```
   La 6e tentative doit produire une ligne de log contenant `msg:'Brute force détecté IP=...`

**Observations attendues :**
- Tentatives 1 à 5 : HTTP 200, `authenticated: false`.
- 6e tentative : HTTP 429, corps de réponse WAF (pas le corps de l'application).
- Le blocage intervient avant que la requête atteigne l'application (phase 1 = avant le corps).

Questions :
- Le blocage intervient-il avant ou après que la requête atteigne l'application ?
- Pourquoi le statut est-il 429 et non 403 ?
- Que se passe-t-il si on envoie une 7e requête immédiatement après ?

### Étape 4 — Observer la réinitialisation (5 min)

**Prédiction :** après 60 secondes d'inactivité (valeur d'`expirevar`), le compteur `ip.auth_fail`
expire. La prochaine requête retourne HTTP 200 (compteur réinitialisé à 0 puis incrémenté à 1).

1. Attendre 60 secondes sans envoyer de requête vers `/lab/auth/login`.
2. Envoyer une nouvelle requête POST `/lab/auth/login` avec credentials incorrects.
3. Observer : HTTP 200 (compteur réinitialisé).

Questions :
- `expirevar:ip.auth_fail=60` — est-ce une expiration depuis la dernière tentative ou depuis la
  1re tentative de la série ?
- Qu'arrive-t-il si le conteneur WAF redémarre avant les 60 secondes ?
- Une IP qui envoie exactement 1 requête toutes les 59 secondes peut-elle contourner cette protection ?

### Étape 5 — Tester la persistance (10 min)

**Prédiction :** redémarrer le conteneur WAF doit effacer tous les compteurs en mémoire. Après
redémarrage, 6 requêtes doivent toutes retourner HTTP 200 (le custom_fragment reste actif via la
configuration persistée, mais les collections sont remises à zéro).

1. Remettre le compteur en état de blocage : envoyer 6 requêtes POST `/lab/auth/login` pour
   confirmer que la 6e retourne HTTP 429.
2. Redémarrer le conteneur WAF :
   ```bash
   docker restart waf-waf
   ```
   Attendre que le conteneur soit à nouveau `healthy` (`docker ps` ou `GET /api/waf/health`).
3. Envoyer 6 nouvelles requêtes POST `/lab/auth/login`.
4. Observer : toutes retournent HTTP 200 (compteur perdu au redémarrage).

**Discussion :**
- Cette limitation est acceptable dans quels cas ? (ex : WAF stateless dans un cluster horizontal,
  où la persistance des compteurs nécessiterait de toute façon un stockage partagé)
- Cette limitation est inacceptable dans quels cas ? (ex : serveur unique, attaque lente sur plusieurs
  heures)
- Comment renforcer cette protection en production : Redis externe (stockage partagé), fail2ban
  (analyse des logs en temps réel), ou règle réseau dynamique.

## Scénarios techniques

`/lab/auth/login` est utilisé comme cible interne, en exploration interactive via HTTP Playground.
Il n'existe pas de scénario YAML dédié pour cet atelier : l'objectif est d'observer le comportement
du WAF sur des requêtes envoyées manuellement, pas de mesurer des métriques sur un corpus.

Mode cible recommandé : SIMULATE (vérification réelle des credentials, réponse stateless).

## Observations attendues

- Étape 1 : 10 × HTTP 200, `authenticated: false`, `attempt_note` présent. Aucun blocage applicatif.
- Étape 3 : tentatives 1 à 5 = HTTP 200 ; 6e tentative = HTTP 429, log WAF présent.
- Étape 4 : après 60 s, HTTP 200 (compteur expiré).
- Étape 5 : après `docker restart`, 6 × HTTP 200 (compteurs effacés).

## Questions de réflexion

1. La règle 8003 est en phase 1 (`phase:1`), mais la règle 8002 est en phase 2 (`phase:2`). Dans
   quel ordre ModSecurity évalue-t-il les règles ? Pourquoi l'incrémentation est-elle en phase 2 ?
2. `expirevar:ip.auth_fail=60` réinitialise-t-il le compteur à zéro ou le supprime-t-il simplement
   après inactivité ? Quelle est la différence pratique ?
3. Un attaquant qui change d'IP à chaque tentative peut-il contourner ce rate limiting ? Que faudrait-il
   pour bloquer ce type d'attaque ?
4. Le custom_fragment compte uniquement les POST sur `/lab/auth/login`. Que se passerait-il si
   l'application exposait un 2e endpoint d'authentification (`/api/v2/auth`) ? La protection
   s'étendrait-elle automatiquement ?
5. En production, pourquoi un WAF en cluster (plusieurs instances) sans stockage partagé des
   compteurs est-il moins efficace que sur une instance unique ? Quel mécanisme compenserait
   cette limitation ?

## Indices progressifs

- **Indice 1** : Si la 6e requête retourne HTTP 200 au lieu de 429, vérifier que le custom_fragment
  est bien appliqué (`in_sync=true` dans le Rule Lab) et que le WAF est en mode blocage
  (`rule_engine=blocking`).
- **Indice 2** : Si les logs natifs ne montrent pas `Brute force`, vérifier l'ID de règle : 8003
  est l'ID de la règle de blocage. La commande exacte :
  `docker logs <conteneur-modsec> 2>&1 | grep "8003"`.
- **Indice 3** : `expirevar:ip.auth_fail=60` signifie "si la variable n'est pas modifiée pendant
  60 s, la supprimer". Elle n'expire pas 60 s après la 1re tentative, mais 60 s après la dernière
  modification. Chaque nouvelle tentative dans la fenêtre reporte l'expiration.
- **Indice 4** : Pour confirmer que le conteneur a redémarré proprement avant l'étape 5 :
  `docker ps | grep waf-waf` — le champ STATUS doit indiquer `Up X seconds`.
- **Indice 5** : La règle `initcol:IP=%{REMOTE_ADDR}` s'exécute sur TOUTES les requêtes (pas
  seulement `/lab/auth/login`). C'est voulu : la collection doit exister avant que les autres règles
  puissent écrire dedans.

## Erreurs fréquentes

- **Attendre 60 s entre les tentatives de l'étape 3** : l'expiration s'applique après inactivité,
  pas entre chaque tentative. Si on attend 60 s entre chaque POST, le compteur expire et on ne
  déclenche jamais le blocage.
- **Confondre HTTP 429 et HTTP 403** : ModSecurity retourne le statut configuré dans l'action
  `deny,status:xxx`. Le custom_fragment utilise 429 (Too Many Requests), pas 403 (Forbidden).
  Les 2 sont valides, mais 429 est sémantiquement plus précis pour un rate limiting.
- **Compter la 1re tentative comme tentative numéro 0** : la règle 8002 incrémente `ip.auth_fail`
  sur CHAQUE POST `/lab/auth/login`. Après la 1re tentative, `ip.auth_fail = 1`. La règle 8003
  déclenche si `ip.auth_fail > 5`, donc à partir de la 6e tentative (valeur = 6).
- **Supposer que le custom_fragment persiste après `docker restart`** : la configuration ModSecurity
  (les règles) persiste via le Rule Lab. Les collections (compteurs) sont en mémoire et ne persistent pas.
- **Tester sans avoir vérifié l'état factory au départ** : si un précédent atelier a laissé un
  custom_fragment, les règles peuvent entrer en conflit par ID. Toujours restaurer le checkpoint factory.

## Critères de réussite

- [ ] Étape 1 complète : 10 requêtes, 10 × HTTP 200, `attempt_note` lu et compris.
- [ ] Custom_fragment appliqué, `in_sync=true` confirmé.
- [ ] Étape 3 : tentatives 1 à 5 = HTTP 200, 6e tentative = HTTP 429.
- [ ] Blocage confirmé dans les logs natifs (`docker logs ... | grep "Brute force"`).
- [ ] Étape 4 : HTTP 200 après 60 s d'inactivité (expiration confirmée).
- [ ] Étape 5 : `docker restart` effectué, 6 × HTTP 200 après redémarrage (perte des compteurs confirmée).
- [ ] Réponses aux 5 questions de réflexion formulées.
- [ ] Rollback du custom_fragment effectué à la fin.

## Correction pédagogique

**Q1** : ModSecurity évalue les règles phase par phase, par ID croissant dans chaque phase. Phase 1
vient avant phase 2. Conséquence : à la 6e tentative, la règle 8003 (phase 1) est évaluée AVANT
la règle 8002 (phase 2). Le blocage se produit donc avant l'incrémentation, ce qui signifie que
le compteur reste à 6 (il n'est pas incrémenté à 7 avant d'être bloqué). Ce comportement est correct
et attendu.

**Q2** : `expirevar` programme la suppression de la variable après N secondes d'inactivité (sans
modification). La variable est supprimée, pas mise à zéro. À la prochaine écriture via `setvar`,
ModSecurity recrée la variable à partir de 0, puis applique `+1`. Le résultat pratique est le même
qu'une remise à zéro, mais le mécanisme sous-jacent est une suppression puis recréation.

**Q3** : Oui, un attaquant qui change d'IP à chaque tentative contourne complètement ce rate limiting.
La collection `IP` est indexée par adresse IP source. Pour bloquer les attaques distribuées (botnet),
il faut un mécanisme orthogonal : limitation par compte visé (non par IP), CAPTCHA progressif, ou
analyse comportementale sur l'ensemble du trafic.

**Q4** : Non, la règle 8002 filtre explicitement `@contains /lab/auth/login`. Un 2e endpoint
`/api/v2/auth` ne serait pas couvert. Il faudrait ajouter une règle similaire ou utiliser un motif
plus large (`@contains /auth`), en vérifiant que ce motif ne génère pas de faux positifs sur
d'autres routes.

**Q5** : Dans un cluster, chaque instance maintient ses propres collections en mémoire. Une IP qui
envoie ses requêtes alternativement sur 2 instances peut envoyer jusqu'à 5 tentatives sur chaque
instance sans jamais dépasser le seuil. La protection effective est divisée par le nombre d'instances.
Un stockage partagé (Redis) centralise les compteurs et rétablit une protection uniforme.

## Conservation des preuves

Conserver pour chaque étape :
- Capture HTTP Playground : code HTTP et corps pour les tentatives 1, 5 et 6 (étape 3).
- Extrait logs natifs : ligne de log contenant `Brute force détecté` (étape 3).
- Capture HTTP Playground : code HTTP après 60 s d'inactivité (étape 4).
- Capture HTTP Playground : code HTTP après `docker restart` (étape 5).
- Réponses aux questions de réflexion (texte).

Format : `docs/preuves/T-W-14-qualification-YYYYMMDD.md`.

## Retour à l'état initial

1. Vider le custom_fragment dans le Rule Lab (champ vide) et cliquer "Appliquer".
2. Vérifier `in_sync=true` dans le Rule Lab.
3. Vérifier comportementalement : POST `/lab/auth/login` × 6 → toutes HTTP 200 (plus de blocage).
4. Restaurer le checkpoint factory : `POST /api/learning/workshops/W-14/start` ou procédure formateur.
5. Vérifier `GET /api/checkpoints/env` → `status=healthy`.

## Références techniques

- ModSecurity Reference Manual : Collections (IP, SESSION, USER), `initcol`, `setvar`, `expirevar`.
- ModSecurity Reference Manual : phases d'évaluation (1 à 5), ordre d'évaluation des règles.
- HTTP Playground : `/investigation?tab=playground`.
- Logs natifs WAF : `docker logs <conteneur-modsec>`.
- Rule Lab : `/rule-lab`, custom_fragment, snapshot, rollback.
- RFC 6585 : statut HTTP 429 Too Many Requests.
