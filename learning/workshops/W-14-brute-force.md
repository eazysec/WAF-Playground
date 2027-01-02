---
id: W-14
version: "1.0"
status: READY
required_capabilities: [prevention]
requires_checkpoint: true
nature: practical
niveau: 4/5
duree: 60-75 min (estimé)
modalites: [guidée, semi-guidée]
workspace: experimentation
destination_path: /rule-lab
destination_label: Rule Lab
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

## Collections ModSecurity — syntaxe et limitation ModSec 3.x

Un custom_fragment qui compte les tentatives par IP utilise les collections ModSecurity :

| Directive | Rôle |
|-----------|------|
| `setvar:ip.auth_fail=+1` | Incrémente le compteur `auth_fail` dans la collection IP de l'adresse source |
| `expirevar:ip.auth_fail=60` | Programme l'expiration de la variable après 60 secondes d'inactivité |
| `@gt 5` | Condition vraie si `ip.auth_fail` est strictement supérieur à 5 |

**⚠ Limitation confirmée expérimentalement (ce lab) :** la collection `ip.*` dans ModSecurity 3.x
(libmodsecurity3) avec le connecteur nginx **ne persiste pas entre requêtes**. Chaque transaction
repart d'un compteur à 0. Le stockage persistant des collections (APR-based, hérité de ModSec 2.x)
n'est pas supporté dans libmodsecurity3.

Conséquence directe sur cet atelier : le custom_fragment ci-dessous est syntaxiquement valide
(nginx -t passe), mais **le blocage ne se déclenche jamais**. Les 6 requêtes retournent toutes
HTTP 200.

**Cela reste un enseignement pédagogique essentiel.** Voir les étapes 2 et 3.

**Alternative opérationnelle — nginx `limit_req_zone` :** le rate limiting qui fonctionne réellement
avec nginx est implémenté via les directives natives nginx (non modifiable via Rule Lab dans
ce lab) :

```nginx
# Dans le bloc http{} nginx :
limit_req_zone $binary_remote_addr zone=auth:10m rate=5r/m;

# Dans le bloc location {} ou server {} :
location /lab/auth/login {
    limit_req zone=auth burst=2 nodelay;
    limit_req_status 429;
    # ... proxy_pass ...
}
```

Cette approche stocke les compteurs en mémoire nginx partagée (pas ModSec), persistante entre
les workers et configurable par zone nommée. C'est le mécanisme standard pour le rate limiting
sur nginx.

**Limitation d'architecture (commune aux 2 approches) :** les compteurs sont en mémoire du
processus. Un redémarrage efface tout. Pour un cluster multi-instances, il faut un stockage
externe partagé (Redis, memcached).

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
SecRule REQUEST_URI "@contains /lab/auth/login" "id:8002,phase:2,pass,nolog,chain"
  SecRule REQUEST_METHOD "@streq POST" "setvar:ip.auth_fail=+1,expirevar:ip.auth_fail=60"
SecRule ip.auth_fail "@gt 5" "id:8003,phase:1,deny,status:429,log,msg:'Brute force WAF'"
```

Ce fragment définit 2 règles :
- **8002** : incrémente `ip.auth_fail` si la requête est un POST vers `/lab/auth/login`. Chaînée : les 2 conditions doivent être vraies. La collection `ip` est initialisée automatiquement par ModSec 3.x (aucune `initcol` nécessaire).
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
- La règle 8002 s'exécute-t-elle même sur des requêtes ne ciblant pas `/lab/auth/login` ?
- Pourquoi la règle 8002 est-elle chaînée (chain) et non une règle unique ?
- Quel est le statut retourné si la 1re requête retourne HTTP 200 ? Qu'est-ce que cela indique sur l'état du compteur ?

### Étape 3 — Observer la limitation de ModSec 3.x (15 min)

**Observation attendue :** toutes les requêtes retournent HTTP 200, y compris la 6e et la 7e.
Le custom_fragment est actif (nginx -t passe, z-93-custom.conf est écrit), mais le compteur
`ip.auth_fail` se réinitialise à 0 à chaque nouvelle requête.

1. Dans HTTP Playground, envoyer 7 requêtes POST `/lab/auth/login` avec credentials incorrects,
   une par une.
2. Observer : toutes retournent HTTP 200, `authenticated: false`.
3. Vérifier dans les logs natifs que les règles sont chargées (mais pas déclenchées pour blocage) :
   ```bash
   docker logs <conteneur-modsec> 2>&1 | grep -E "8002|8003|auth_fail|Brute"
   ```
   Résultat attendu : aucune ligne avec "Brute force" (la règle 8003 ne déclenche jamais).

**Analyse :** la collection `ip.*` dans libmodsecurity3 (ModSec 3.x) ne persiste pas entre transactions.
`setvar:ip.auth_fail=+1` écrit la valeur pour la transaction courante, puis la mémoire est libérée.
La règle 8003 (`@gt 5`) lit donc toujours 1 (ou 0 si la phase 1 s'exécute avant la phase 2),
jamais 6.

Questions :
- Pourquoi le fichier z-93-custom.conf est-il bien écrit et accepté par nginx, mais les règles
  n'ont-elles aucun effet sur le comportement observé ?
- Quelle est la différence entre "la règle s'applique" (nginx -t passe) et "la règle se déclenche
  avec effet" ?
- Dans quel contexte la syntaxe `setvar:ip.*` fonctionnerait-elle ? (réponse : ModSec 2.x avec
  Apache, ou ModSec 3.x compilé avec le support APR pour les collections persistantes)

### Étape 4 — Comprendre l'alternative nginx (10 min)

Le rate limiting fonctionnel dans cette stack s'implémente via les directives natives nginx
`limit_req_zone` et `limit_req`. Ces directives ne sont pas configurables via le Rule Lab
(elles appartiennent au bloc `http{}` nginx, pas aux règles ModSecurity).

Analyser la config nginx `limit_req_zone` montrée dans la section "Collections ModSecurity" :

Questions (sans exécution) :
1. `zone=auth:10m rate=5r/m` — que signifie `10m` (mémoire allouée) et `5r/m` (taux max) ?
2. `burst=2` — combien de requêtes une IP peut-elle envoyer en rafale avant d'être limitée ?
3. `limit_req_status 429` — quel avantage HTTP 429 apporte-t-il par rapport à 403 pour un client API ?
4. Si l'application est déployée derrière 2 instances nginx sans config partagée, la protection
   est-elle aussi efficace que sur 1 instance ? Pourquoi ?

### Étape 5 — Rollback et synthèse (5 min)

1. Rollback le custom_fragment dans le Rule Lab (bouton "Rollback").
2. Vérifier `in_sync=true` et que `custom_fragment` est vide.
3. Vérifier comportementalement : POST `/lab/auth/login` retourne HTTP 200 (aucune règle 8002/8003).

**Discussion (synthèse) :**
- Cet atelier démontre 3 couches de non-protection : applicatif stateless (prouvé), ModSec 3.x
  ip.* sans persistance (prouvé), nginx `limit_req_zone` non activé (par construction).
- En production, la protection effective nécessite au minimum nginx `limit_req_zone` ou fail2ban.
- Le WAF (ModSec) est utile pour la détection de patterns (signatures SQLi, XSS), pas pour le
  rate limiting dans ce contexte.

## Scénarios techniques

`/lab/auth/login` est utilisé comme cible interne, en exploration interactive via HTTP Playground.
Il n'existe pas de scénario YAML dédié pour cet atelier : l'objectif est d'observer le comportement
du WAF sur des requêtes envoyées manuellement, pas de mesurer des métriques sur un corpus.

Mode cible recommandé : SIMULATE (vérification réelle des credentials, réponse stateless).

## Observations attendues

- Étape 1 : 10 × HTTP 200, `authenticated: false`, `attempt_note` présent. Aucun blocage applicatif.
- Étape 3 : 7 × HTTP 200 (aucun blocage). Logs WAF : z-93-custom.conf chargé, mais règle 8003 non déclenchée (compteur jamais > 1 entre requêtes).
- Étape 5 : rollback effectué, `custom_fragment` vide, HTTP 200 confirmé.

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

- **Indice 1** : Pour vérifier que z-93-custom.conf est écrit : `docker exec waf-waf cat /opt/owasp-crs/rules/z-93-custom.conf`. Le fichier doit contenir les règles 8002 et 8003.
- **Indice 2** : Pour vérifier que nginx a bien rechargé les règles après Apply : `docker logs <conteneur-modsec> 2>&1 | grep "nginx rechargé"`. Le watcher confirme le rechargement.
- **Indice 3** : `expirevar:ip.auth_fail=60` — la sémantique est "supprimer la variable si elle n'est pas modifiée pendant 60 s". Dans ModSec 2.x avec Apache, cela fonctionne. Dans ModSec 3.x avec nginx, la variable ne persiste pas entre requêtes, donc l'expiration n'a aucun effet observé.
- **Indice 4** : Pour confirmer la limitation ip.* : `docker logs <conteneur-modsec> 2>&1 | grep "8003"`. En ModSec 3.x, aucune ligne ne doit apparaître (la règle 8003 ne se déclenche jamais).
- **Indice 5** : `limit_req_zone $binary_remote_addr zone=auth:10m rate=5r/m` — `$binary_remote_addr` encode l'IP en 4 ou 16 octets (IPv4/IPv6). `10m` = 10 Mo de mémoire partagée nginx, capable de stocker ~160 000 IPs distinctes.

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
- [ ] Custom_fragment appliqué, `in_sync=true` confirmé, z-93-custom.conf vérifié sur la VM.
- [ ] Étape 3 : 7 × HTTP 200 observés (limitation ip.* ModSec 3.x confirmée expérimentalement).
- [ ] Analyse formulée : distinction "règle chargée" vs "règle déclenchée avec effet".
- [ ] Config nginx `limit_req_zone` analysée : zone, rate, burst, status compris.
- [ ] Rollback du custom_fragment effectué, `in_sync=true` confirmé.
- [ ] Réponses aux 5 questions de réflexion formulées.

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
- Capture HTTP Playground : code HTTP et corps pour les tentatives 1, 5 et 7 (étape 3) — attendu : 200 × 7, aucun blocage.
- Extrait logs natifs confirmant que z-93-custom.conf est chargé mais que la règle 8003 ne déclenche jamais (étape 3) : `docker exec waf-waf cat /opt/owasp-crs/rules/z-93-custom.conf` + absence de ligne "Brute force" dans les logs.
- Analyse formulée des 3 couches (applicatif stateless, ip.* ModSec 3.x sans persistance, nginx limit_req_zone non activé).
- Confirmation du rollback dans le Rule Lab : `in_sync=true` et POST `/lab/auth/login` retournant 200 (étape 5).
- Réponses aux questions de réflexion (texte).

Format : `docs/preuves/T-W-14-qualification-YYYYMMDD.md`.

## Retour à l'état initial

1. Vider le custom_fragment dans le Rule Lab (champ vide) et cliquer "Appliquer".
2. Vérifier `in_sync=true` dans le Rule Lab.
3. Vérifier comportementalement : POST `/lab/auth/login` × 6 → toutes HTTP 200 (plus de blocage).
4. Restaurer le checkpoint factory via la page Checkpoints (`/checkpoints`) ou en relançant l'atelier depuis le Learning Center.
5. Vérifier `GET /api/waf/health` → `status: healthy`.

## Références techniques

- ModSecurity Reference Manual : Collections (IP, SESSION, USER), `initcol`, `setvar`, `expirevar`.
- ModSecurity Reference Manual : phases d'évaluation (1 à 5), ordre d'évaluation des règles.
- HTTP Playground : `/investigation?tab=playground`.
- Logs natifs WAF : `docker logs <conteneur-modsec>`.
- Rule Lab : `/rule-lab`, custom_fragment, snapshot, rollback.
- RFC 6585 : statut HTTP 429 Too Many Requests.
