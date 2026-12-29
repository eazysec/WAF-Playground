---
id: W-02
version: "0.1"
status: READY
# lot_minimum: LOT-04 (remplacé par required_capabilities)
required_capabilities: []
requires_checkpoint: false
niveau: 2/5
duree: 45-60 min (estimé)
modalites: [guidée, semi-guidée]
---

# W-02 — Comprendre le parcours HTTP

> **Étapes 1, 2 et 3 réalisables.** L'étape 4 (visualisation dashboard) reste bloquée sur LOT-07 non encore démarré.

## Objectifs pédagogiques

À l'issue de cet atelier, l'apprenant est capable de :
- Décrire la structure d'une requête HTTP (méthode, chemin, en-têtes, corps).
- Identifier les acteurs du parcours : runner, WAF, cible, backend d'observation.
- Envoyer une requête HTTP manuellement et en observer le résultat.
- Expliquer ce que chaque acteur voit et peut modifier.
- Lire une réponse HTTP et identifier ses composants.

## Niveau et durée indicative

Niveau 2/5 (notions de base en réseau requises). Durée : 45 à 60 minutes (estimé, non mesuré).

## Prérequis techniques

- W-01 complété ou équivalent (lab démarré, isolation vérifiée).
- Profil Compose LOT-03 démarré (backend + cible).
- `curl` disponible dans la VM ou depuis l'hôte (via backend sur 192.168.56.101:8000).

## Prérequis pédagogiques

- Notions de base en réseau : TCP/IP, port, DNS.

## Configuration initiale

> Les commandes ci-dessous supposent l'adresse host-only par défaut `192.168.56.101`. Adapter selon l'installation (`ip addr` dans la VM pour confirmer).

Depuis la VM :

```bash
cd ~/WAF-Playground

# Démarrer le profil LOT-03
docker compose -f docker-compose.lot-03.yml up -d

# Vérifier que les 2 services sont sains
docker compose -f docker-compose.lot-03.yml ps
# Attendu : backend et target en état "healthy"

# Vérifier le backend depuis l'hôte
curl http://192.168.56.101:8000/health
# Attendu : 200 OK
```

## Scénarios techniques réutilisés

Aucun. Interactions manuelles via `curl` directement.

## Déroulement pratique

> Les étapes 1, 2 et 3 sont réalisables maintenant. L'étape 4 reste planifiée (LOT-07 non encore démarré).

### Étape 1 — Anatomie d'une requête HTTP (15 min)

Depuis la VM ou depuis l'hôte via le backend, envoyer des requêtes vers le module HTTP de la cible :

```bash
# Requête GET — affichage détaillé de la requête et de la réponse
curl -v http://192.168.56.101:8000/lab/http/inspect

# Requête POST avec corps JSON
curl -v -X POST http://192.168.56.101:8000/lab/http/inspect \
  -H "Content-Type: application/json" \
  -d '{"test": "hello"}'
```

Observer et noter pour chaque requête :
- La méthode HTTP (GET, POST).
- Le chemin de la requête.
- Les en-têtes envoyés automatiquement par curl.
- Le code de statut de la réponse.
- Le corps de la réponse.

### Étape 2 — Ce que la cible observe (15 min)

Consulter les observations enregistrées par la cible via l'API backend :

```bash
# Lister les 5 dernières observations
curl http://192.168.56.101:8000/api/observations?limit=5
```

Observer :
- Le `correlationId` liant la requête à l'observation.
- La distinction entre `observed` (ce que la cible a reçu) et `simulated` (l'effet fictif).
- Le champ `mode` indiquant le mode actuel de la cible.

### Étape 3 — Le rôle du WAF dans le parcours

Le WAF s'intercale entre le runner et la cible selon 3 chemins distincts :
- **Chemin A** — WAF actif : runner → WAF (inspecte, peut bloquer) → cible.
- **Chemin B** — WAF transparent : runner → WAF (proxy pur, règles désactivées) → cible. Isole l'effet du proxy de l'effet des règles.
- **Chemin C** — Baseline directe : runner → cible sans proxy. Référence pure.

La comparaison A↔C mesure l'effet net du WAF. La comparaison B↔C isole l'effet du proxy seul.

**Vérifier que la stack V1 (LOT-04) est démarrée** depuis la VM :

```bash
docker compose -p waf ps --format "table {{.Name}}\t{{.Status}}"
# Attendu : waf-waf, waf-backend, waf-target, waf-frontend-nginx tous "healthy"
```

**Remarque architecture** : le WAF n'est pas directement accessible depuis l'hôte (aucun port exposé à l'extérieur). Les requêtes test passent par `docker exec waf-waf curl` depuis la VM, ce qui envoie la requête à l'nginx du conteneur WAF (127.0.0.1) et déclenche bien l'inspection ModSecurity.

**Chemin A — requête via le WAF** (WAF interne → ModSecurity → target interne) :

```bash
# Requête légitime — doit passer (exécuter depuis la VM)
docker exec waf-waf curl -sk -H "Host: target" "https://127.0.0.1/lab/http/inspect" \
  -o /dev/null -w "HTTP:%{http_code}\n"
# Attendu : HTTP:200
```

**Chemin A — payload SQLi — doit être bloqué en mode blocage :**

```bash
docker exec waf-waf curl -sk -H "Host: target" \
  "https://127.0.0.1/lab/http/inspect?q=1'%20OR%20'1'='1" \
  -o /dev/null -w "HTTP:%{http_code}\n"
# Attendu : HTTP:403 (WAF bloque avant d'atteindre la cible)
```

Observer dans les observations backend la différence entre une requête bloquée (pas d'observation cible) et une requête légit (observation présente) :

```bash
curl -sk https://192.168.56.101/api/observations?limit=5 | python3 -m json.tool | \
  grep -E '"correlationId"|"waf_decision_observed"'
# waf_decision_observed: "blocked" vs "allowed"
```

**Ce que montre le chemin C (baseline) :** la cible reçoit le payload brut tel qu'envoyé, sans interception. Visible via le champ `baseline_comparison` dans les résultats d'expérience (LOT-05+).

### Étape 4 — Visualisation dans le dashboard *(planifié — LOT-07 requis)*

> *Non qualifiable actuellement. LOT-07 requis (composant RequestJourney actif).*

Cette étape utilisera le RequestJourney du Cyber Investigation Studio (D5) pour visualiser le parcours animé de la requête de bout en bout.

## Observations attendues (étapes 1, 2 et 3)

- `curl -v` affiche les en-têtes de requête envoyés et les en-têtes de réponse reçus.
- La cible retourne un corps JSON avec les données interprétées en mode simulate.
- L'API `/api/observations` liste l'observation correspondante avec un `correlationId`.
- Le champ `observed` contient la requête telle que reçue par la cible.
- Le champ `simulated` contient l'effet fictif déterministe (ex. injection SQL simulée).
- En chemin A (via `docker exec waf-waf curl`), un payload SQLi retourne HTTP 403 — la cible ne reçoit rien.
- Le champ `waf_decision_observed` distingue `blocked`, `allowed`, `detected` selon le mode WAF.
- Le WAF n'est pas directement accessible depuis l'hôte : ses ports ne sont pas publiés. Les tests de chemin A passent par `docker exec`.

## Questions de réflexion

1. Quelle est la différence entre ce que le runner envoie et ce que la cible reçoit en chemin direct (sans WAF) ?
2. Pourquoi le WAF inspecte-t-il la requête *avant* que la cible la normalise ?
3. Que se passe-t-il si le WAF modifie un en-tête avant de transmettre la requête ?
4. Pourquoi la baseline (chemin C) est-elle indispensable pour mesurer l'effet net du WAF ?

## Indices progressifs

1. "Un en-tête `X-Correlation-ID` permet de relier la requête côté runner à l'observation côté cible. Cherche cet en-tête dans la réponse de l'API observations."
2. "Le chemin d'une requête peut être transformé par le serveur avant d'atteindre l'application (normalisation URL). Le WAF inspecte la requête *avant* cette transformation : c'est la base de la classe de bypasses WAF-NORM."
3. "`curl -v` affiche les en-têtes envoyés ET reçus séparément. Les lignes `>` sont des en-têtes envoyés ; les lignes `<` sont des en-têtes reçus."

## Erreurs fréquentes

- Tenter d'accéder à la cible directement depuis l'hôte (port non exposé sur host-only).
- Confondre le port du backend (8000, exposé) avec le port interne de la cible (non exposé).
- Interpréter l'effet simulé du module comme une exécution réelle.

## Critères de réussite (étapes 1 et 2)

- [ ] Requête GET et POST envoyées, code de statut et corps notés pour chacune.
- [ ] En-têtes de requête et de réponse identifiés (au moins 3 chacun).
- [ ] Observation retrouvée dans l'API avec son `correlationId`.
- [ ] Champs `observed` et `simulated` distingués.
- [ ] Réponses aux questions 1 et 2.

## Correction pédagogique

**Réponses partielles (étapes 1 et 2) :**

1. En chemin direct (sans WAF), runner et cible voient la même requête. En chemin A (avec WAF actif), le WAF peut modifier des en-têtes, ajouter des en-têtes de log, ou bloquer la requête avant qu'elle atteigne la cible.
2. La normalisation (décodage URL, résolution `..`) est faite par le serveur *après* réception de la requête réseau. Si le WAF inspecte le chemin brut, il voit quelque chose de différent de ce que l'application traite — c'est la base de la classe de bypasses illustrée par WAF-NORM-001 à 003.
3. Si le WAF modifie un en-tête (ex. `User-Agent`, `X-Forwarded-For`), la cible voit l'en-tête modifié, pas l'original. Cela peut affecter la logique applicative et les observations enregistrées.
4. Sans baseline, on ne peut pas distinguer l'effet du WAF de l'effet du réseau ou du comportement normal de la cible. La baseline (chemin C, même requête sans WAF) fournit la référence.

## Conservation des preuves

- Sorties `curl -v` des requêtes GET et POST (étape 1).
- Réponse JSON de `/api/observations` (étape 2).
- Réponses aux questions.

## Retour à l'état initial

Aucune modification de l'état du laboratoire dans les étapes 1 et 2. Aucune action de remise à zéro nécessaire.

## Critères de réussite (étapes 1, 2 et 3)

- [ ] Requêtes GET et POST via chemin direct envoyées, code de statut et corps notés.
- [ ] En-têtes de requête et de réponse identifiés (au moins 3 chacun).
- [ ] Observation retrouvée dans l'API avec son `correlationId`, champs `observed` et `simulated` distingués.
- [ ] Payload SQLi envoyé via WAF (chemin A, `docker exec waf-waf curl`) : HTTP 403 observé, pas d'observation cible créée.
- [ ] Requête légitime via WAF (chemin A, `docker exec waf-waf curl`) : HTTP 200 observé.
- [ ] Réponses aux questions 1, 2, 3 et 4.

## Critères et preuves de qualification de l'atelier

**Statut READY :** étapes 1, 2 et 3 réalisables. Étape 4 (dashboard) bloquée sur LOT-07.

**Conditions de passage à QUALIFIED :**
- LOT-07 qualifié (dashboard RequestJourney) ou alternative CLI/API validée pour l'étape 4.
- Atelier exécuté en contexte pédagogique avec preuves datées.

**Requalification nécessaire si :** changement du modèle d'observation (champs `observed`/`simulated`), évolution du schéma `/api/observations`, introduction d'un nouveau type de chemin (D/E).
