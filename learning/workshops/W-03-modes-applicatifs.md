---
id: W-03
version: "1.0"
status: READY
# lot_minimum: LOT-03 (remplacé par required_capabilities)
required_capabilities: [detection, prevention]
requires_checkpoint: false
niveau: 1/5
duree: 30-45 min (estimé)
modalites: [guidée, semi-guidée, autonome]
---

# W-03 — Découverte des modes applicatifs de la cible

## Objectifs pédagogiques

À l'issue de cet atelier, l'apprenant est capable de :
- Identifier les 4 modes de la cible : Observe, Simulate, Vulnerable, Secure.
- Envoyer des requêtes aux 5 modules opérationnels et lire leurs réponses JSON.
- Distinguer le comportement d'un module opérationnel d'un stub (501).
- Expliquer pourquoi le mode Vulnerable nécessite une autorisation explicite.
- Lire et interpréter une observation enregistrée par la cible.

## Compétences visées

- Utilisation de `curl` pour interagir avec une API REST.
- Lecture de réponses JSON.
- Compréhension de l'instrumentation d'une cible de laboratoire.

## Niveau et durée indicative

Niveau 1/5. Durée : 30 à 45 minutes (estimé, non mesuré en contexte pédagogique).

## Prérequis techniques

- W-01 complété ou équivalent (lab démarré, isolation vérifiée).
- Profil Compose LOT-03 démarré (backend + cible).
- `curl` disponible dans la VM.

## Prérequis pédagogiques

- Notions de base sur HTTP : méthode, code de statut, format JSON.

## Capacités techniques requises

- Module HTTP opérationnel sur la cible (disponible en LOT-03).
- API backend opérationnelle.

## Versions et configurations de référence

- Profil Compose : `lot-03`.
- Variable d'environnement `WAF_TARGET_MODE` : valeur par défaut `simulate`.

## Interfaces utilisables

- `curl` via CLI dans la VM.
- API REST du backend : `http://192.168.56.101:8000/`.
- Dashboard : non requis pour cet atelier (planifié LOT-07).

## Configuration initiale

> Les commandes ci-dessous supposent l'adresse host-only par défaut `192.168.56.101` et le profil Compose LOT-03. Adapter selon l'installation effective. Le basculement de mode via variable d'environnement Docker est l'interface officielle en LOT-03 ; une commande CLI dédiée (`waf target mode`) est planifiée en LOT-05+.

Depuis la VM :

```bash
cd ~/WAF-Playground

# Vérifier que le stack LOT-03 est démarré
docker compose -f docker-compose.lot-03.yml ps
# Attendu : backend et target en état "healthy"

# Vérifier la santé du backend
curl http://192.168.56.101:8000/health
# Attendu : 200 OK

# Vérifier que la cible est en mode Simulate (mode par défaut)
curl http://192.168.56.101:8000/api/targets/status 2>/dev/null || \
  docker compose -f docker-compose.lot-03.yml exec target env | grep WAF_TARGET_MODE
# Attendu : WAF_TARGET_MODE=simulate (ou absent, ce qui équivaut à simulate)
```

## Scénarios techniques réutilisés

Aucun. Interactions manuelles via `curl`.

## Déroulement pratique

### Étape 1 — Les 5 modules opérationnels en mode Simulate (15 min)

Envoyer une requête à chacun des 5 modules opérationnels :

```bash
# Module HTTP — inspection de requête
curl -s http://192.168.56.101:8000/lab/http/inspect | python3 -m json.tool

# Module SQL — injection simulée
curl -s -X POST http://192.168.56.101:8000/lab/sql/query \
  -H "Content-Type: application/json" \
  -d '{"query": "SELECT * FROM users WHERE id=1 OR 1=1--"}' | python3 -m json.tool

# Module XSS — réflexion encodée
curl -s -X POST http://192.168.56.101:8000/lab/xss/reflect \
  -H "Content-Type: application/json" \
  -d '{"input": "<script>alert(1)</script>"}' | python3 -m json.tool

# Module Fichiers — accès simulé
curl -s "http://192.168.56.101:8000/lab/files/read?path=../etc/passwd" | python3 -m json.tool

# Module Commandes — exécution simulée
curl -s -X POST http://192.168.56.101:8000/lab/commands/exec \
  -H "Content-Type: application/json" \
  -d '{"cmd": "id; whoami"}' | python3 -m json.tool
```

Pour chaque module, noter :
- Le code de statut HTTP.
- Le contenu du champ `observed` (ce que la cible a reçu).
- Le contenu du champ `simulated` (l'effet fictif déterministe).
- L'absence d'exécution réelle (pas de sortie système, pas d'accès FS réel).

### Étape 2 — Les stubs (5 min)

Interroger 2 stubs parmi les 11 disponibles :

```bash
curl -s http://192.168.56.101:8000/lab/uploads/ | python3 -m json.tool
curl -s http://192.168.56.101:8000/lab/json/ | python3 -m json.tool
```

Résultat attendu pour chaque stub :
- Code HTTP : 501.
- Corps JSON : `{"status": "not_implemented", "capabilities": [...]}`.

### Étape 3 — Mode Observe vs Simulate (10 min)

Basculer la cible en mode Observe depuis la VM (accès Docker requis) :

```bash
cd ~/WAF-Playground

# Passer en mode Observe
WAF_TARGET_MODE=observe docker compose -f docker-compose.lot-03.yml up -d target

# Attendre le healthcheck
sleep 3
docker compose -f docker-compose.lot-03.yml ps

# Envoyer la même requête SQL qu'à l'étape 1
curl -s -X POST http://192.168.56.101:8000/lab/sql/query \
  -H "Content-Type: application/json" \
  -d '{"query": "SELECT * FROM users WHERE id=1 OR 1=1--"}' | python3 -m json.tool

# Comparer avec la dernière observation
curl -s "http://192.168.56.101:8000/api/observations?limit=2" | python3 -m json.tool

# Revenir en mode Simulate
WAF_TARGET_MODE=simulate docker compose -f docker-compose.lot-03.yml up -d target
sleep 3
```

Comparer les champs `observed` et `simulated` entre mode Simulate et mode Observe.

### Étape 4 — Verrou du mode Vulnerable (5 min)

> **Sécurité :** cette étape démontre le verrou de sécurité, pas une activation du mode Vulnerable. Le conteneur est conçu pour refuser de démarrer en l'absence de l'autorisation. Aucun contournement des protections n'est effectué ni requis. Si le conteneur refuse de démarrer : c'est le résultat attendu.

Vérifier le mécanisme de verrouillage :

```bash
cd ~/WAF-Playground

# Essayer de démarrer en mode Vulnerable sans l'autorisation requise
WAF_TARGET_MODE=vulnerable docker compose -f docker-compose.lot-03.yml up -d target
sleep 3

# Vérifier l'état de la cible
docker compose -f docker-compose.lot-03.yml ps
# Attendu : la cible est en état "exited" ou redémarre en échec

# Consulter les logs pour confirmer le refus
docker compose -f docker-compose.lot-03.yml logs target --tail=10

# Remettre impérativement en mode Simulate
WAF_TARGET_MODE=simulate docker compose -f docker-compose.lot-03.yml up -d target
sleep 3
docker compose -f docker-compose.lot-03.yml ps
# Attendu : target en état "healthy"
```

**Note :** le mode Vulnerable n'est pas utilisé dans cet atelier. Cette étape démontre uniquement le verrou de sécurité. L'activation réelle du mode Vulnerable nécessite également `WAF_TARGET_VULNERABLE_AUTHORIZED=1` et une autorisation explicite (LOT-05 minimum requis).

### Étape 5 — Les 2 lignes de défense (10 min)

Cette étape compare l'effet du WAF (chemin A) avec l'effet de l'application elle-même (mode `secure`), sur le même payload SQL.

> **Prérequis :** profil LOT-04 démarré (WAF actif sur le chemin A) ou, à défaut, un seul chemin disponible suffit pour l'observation partielle.

**Observation 1 — chemin A, cible en mode simulate** : c'est le WAF qui filtre.

```bash
# Depuis la VM, envoyer le payload via le chemin WAF actif (chemin A)
# Le WAF inspecte la requête avant qu'elle atteigne la cible
curl -s "http://192.168.56.101:8000/lab/sql?q=1+OR+1=1--" | python3 -m json.tool
# Champ attendu si WAF bloque : waf_decision_observed = "blocked" (réponse 403 du WAF)
# Champ attendu si WAF laisse passer : waf_decision_observed = "allowed" + champ simulated_query côté cible
```

**Observation 2 — chemin C, cible en mode secure** : c'est l'application qui filtre, sans WAF.

```bash
# Passer la cible en mode secure
WAF_TARGET_MODE=secure docker compose -f docker-compose.lot-03.yml up -d target
sleep 3

# Envoyer le même payload directement (chemin C, sans WAF)
curl -s "http://192.168.56.101:8000/lab/sql?q=1+OR+1=1--" | python3 -m json.tool
# Champs attendus :
#   "mode": "secure"
#   "blocked": true
#   "reason": "sql-injection-pattern"
#   "protection_layer": "application"   ← c'est l'application qui a rejeté, pas le WAF

# Remettre en mode simulate
WAF_TARGET_MODE=simulate docker compose -f docker-compose.lot-03.yml up -d target
sleep 3
```

**Ce que montre cet exercice :**

| Situation | Qui bloque | Champ clé |
|---|---|---|
| Chemin A (WAF actif) + cible simulate | Le WAF | `waf_decision_observed: "blocked"` |
| Chemin C (sans WAF) + cible secure | L'application | `protection_layer: "application"` |
| Chemin A (WAF actif) + cible secure | Les 2 (défense en profondeur) | Les 2 champs présents |

Dans un déploiement réel, les 2 lignes coexistent. Le lab les rend observables séparément. Le mode `secure` ne remplace pas le WAF : il représente une application qui valide ses propres entrées. Le WAF reste la première ligne de défense réseau.

## Observations attendues

- Modules opérationnels : réponses JSON déterministes, champs `observed` et `simulated` distincts.
- Aucun module n'exécute de commande système réelle (effet fictif uniquement en mode Simulate).
- Stubs : code 501 avec liste `capabilities`.
- Mode Observe : champ `simulated` absent ou nul, `observed` renseigné.
- Mode Simulate : champ `simulated` contient l'effet fictif déterministe.
- Mode Vulnerable sans `WAF_TARGET_VULNERABLE_AUTHORIZED=1` : refus de démarrage, logs explicites.

Ces observations sont attendues sur la base des spécifications LOT-03. Elles ne constituent pas des résultats observés lors d'une session pédagogique.

## Questions de réflexion

1. Pourquoi la cible ne doit-elle jamais exécuter de vrais sous-processus système, même en mode Vulnerable ?
2. Quelle est la différence entre ce que la cible "observe" et ce qu'elle "simule" ?
3. Pourquoi le mode Observe est-il utile pour comparer ce que le WAF transmet vs ce que le runner envoie ?
4. Comment le `correlationId` permet-il de relier une décision WAF à une observation cible ?

## Indices progressifs

1. "Le mode Simulate retourne toujours la même réponse pour la même entrée (déterministe). Envoyer 2 fois la même requête en mode Simulate produit 2 réponses identiques."
2. "Le champ `observed` dans l'observation correspond à ce que la cible a reçu sur le réseau. Le champ `simulated` est ce qu'une cible vulnérable réelle aurait fait — sans aucune exécution réelle."
3. "Le `correlationId` est un header HTTP (`X-Correlation-ID`) transmis de bout en bout. Sans WAF intermédiaire, il est généré par la cible si absent de la requête."
4. "Un stub retourne toujours 501 avec une liste de capacités prévues. Il documente ce qui sera disponible à l'extension du module, sans aucune logique active."

## Erreurs fréquentes

- Penser que le module SQL exécute de vraies requêtes SQL : il ne le fait pas en mode Simulate (effet fictif déterministe).
- Oublier de revenir en mode Simulate après les tests des étapes 3 et 4.
- Laisser la cible en état "exited" après l'étape 4 sans la relancer en mode Simulate.

## Pistes de diagnostic

Si la cible n'est pas en état "healthy" après `up -d` :
```bash
# Consulter les logs
docker compose -f docker-compose.lot-03.yml logs target --tail=20

# Vérifier la variable d'environnement active
docker compose -f docker-compose.lot-03.yml exec target env | grep WAF_TARGET

# Forcer le retour en mode Simulate
WAF_TARGET_MODE=simulate docker compose -f docker-compose.lot-03.yml up -d target
```

## Critères de réussite

- [ ] 5 modules interrogés, réponse JSON notée pour chacun.
- [ ] Au moins 2 stubs interrogés, 501 et `capabilities` confirmés.
- [ ] Différence Observe vs Simulate identifiée : champ `simulated` présent en Simulate, absent en Observe.
- [ ] Refus de démarrage en mode Vulnerable sans autorisation observé et logué.
- [ ] Cible remise en mode Simulate à la fin (vérification healthcheck).
- [ ] Réponses aux 4 questions de réflexion.

## Correction pédagogique

**Réponses aux questions :**

1. L'exécution de vrais sous-processus (`subprocess`, `eval`) permettrait à une attaque réussie dans le lab de sortir du conteneur ou d'atteindre le système hôte. La séparation entre simulation et exécution réelle est une exigence de sécurité non négociable, même en mode Vulnerable : tous les effets restent internes et fictifs.

2. `observed` = ce que la cible a reçu sur le réseau (la requête telle quelle). `simulated` = l'effet qu'une cible vulnérable réelle aurait produit si l'attaque avait abouti — fictif, déterministe, sans sortie vers le système ou le réseau.

3. En mode Observe, la cible enregistre chaque requête telle qu'elle arrive, sans ajouter d'effet simulé. Si le WAF modifie un en-tête avant transmission, l'observation cible reflète cette modification. Comparer `observed` côté cible avec ce que le runner a envoyé révèle exactement ce que le WAF a transformé.

4. Le `correlationId` est un header HTTP (`X-Correlation-ID`) qui accompagne la requête de bout en bout. Backend → WAF → Cible : chaque acteur lit et propage ce header. Les observations cible peuvent être reliées aux events WAF et aux logs backend par ce seul identifiant.

## Références techniques

- Décisions D-01 (cible maison), D-02 (agnosticisme)
- `WAF-Playground-Specifications/docs/features/TARGETS.md`
- LOT-03 README : section T-03-B (modes et modules)

## Conservation des preuves

- Sorties JSON des 5 modules en mode Simulate (étape 1).
- Sortie d'au moins 2 stubs (étape 2).
- Comparaison observations Observe vs Simulate (étape 3) : sortie `/api/observations`.
- Sortie `docker compose ps` et `logs target` montrant le refus en mode Vulnerable (étape 4).
- Réponses aux questions.

## Retour à l'état initial

```bash
cd ~/WAF-Playground

# Vérifier que la cible est revenue en mode Simulate
docker compose -f docker-compose.lot-03.yml exec target env | grep WAF_TARGET_MODE
# Attendu : WAF_TARGET_MODE=simulate (ou absent)

# Si nécessaire, forcer le retour en mode Simulate
WAF_TARGET_MODE=simulate docker compose -f docker-compose.lot-03.yml up -d target
sleep 3

# Vérifier l'état du stack complet
docker compose -f docker-compose.lot-03.yml ps
# Attendu : backend et target en état "healthy"
```

## Critères et preuves de qualification de l'atelier

**Statut READY :** LOT-03 qualifié. Atelier complet. Qualification pédagogique non encore effectuée.

**Conditions de passage à QUALIFIED :**
- Atelier exécuté par au moins 1 apprenant sur le lab réel.
- Preuves datées disponibles pour toutes les étapes (étapes 1 à 4).
- Observations confirmées conformes aux attentes.

**Requalification nécessaire si :** ajout ou modification de modules sur la cible, changement du mode par défaut, modification du schéma des observations (champs `observed`/`simulated`), modification du mécanisme de verrouillage du mode Vulnerable.
