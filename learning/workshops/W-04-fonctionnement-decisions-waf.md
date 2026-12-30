---
id: W-04
version: "1.0"
status: QUALIFIED
required_capabilities: [detection, prevention]
requires_checkpoint: false
nature: practical
destination_path: /investigation
destination_tab: playground
destination_label: Playground
niveau: 2/5
duree: 45-60 min (mesuré)
modalites: [guidée, semi-guidée]
---

# W-04 — Fonctionnement et décisions d'un WAF

## Objectifs pédagogiques

À l'issue de cet atelier, l'apprenant est capable de :
- Distinguer les 3 décisions WAF : `allowed`, `detected`, `blocked`.
- Expliquer la différence entre mode détection et mode prévention.
- Identifier l'élément HTTP inspecté par une règle WAF à partir d'un résultat de Playground.
- Formuler pourquoi un cas ambigu ne peut pas être classé TP ou FP avec certitude.
- Prédire la décision WAF d'un scénario inconnu et expliquer les écarts observés.

## Niveau et durée indicative

Niveau 2/5 (notions de base en réseau requises). Durée : 45 à 60 minutes (mesuré sur VM réelle).

## Prérequis techniques

- Backend et cible opérationnels.
- WAF actif sur le chemin A (ModSecurity CRS actif).
- Accès au Playground (onglet Investigation → Playground).

## Prérequis pédagogiques

- W-03 réalisé (modes applicatifs, observations de base).
- Notions HTTP : méthode, chemin, en-tête, corps, code de statut.

## Capacités techniques requises

- `POST /api/waf/config` : changer `rule_engine` (blocking/inspection).
- `GET /api/waf/config` : lire la configuration active.
- Playground UI : composer et envoyer une requête HTTP ad hoc.

## Versions et configurations de référence

- ModSecurity CRS 4.9.0, paranoia level 1.
- Configuration de départ : `rule_engine: "blocking"`.
- Profil Compose : `docker-compose.lot-03.yml` (backend+cible) ou stack V1 complète.

## Interfaces utilisables

- Playground (Investigation → onglet Playground) : interface principale de l'atelier.
- API REST (optionnel, curl) : pour confirmer la configuration WAF active.

## Configuration initiale

> Les commandes ci-dessous utilisent la variable `VM_IP` (définie dans `exploitation/config.env`). Adapter si nécessaire : `export VM_IP=192.168.56.101`.

Depuis l'hôte, vérifier l'état du WAF :

```bash
curl -sk https://$VM_IP/api/waf/config
# Attendu : rule_engine="blocking", paranoia_level=1
```

Ouvrir l'interface : `https://$VM_IP` → Investigation → Playground.

## Scénarios techniques réutilisés

Cet atelier n'utilise pas le runner de campagne. Les requêtes sont envoyées manuellement via le Playground, en reproduisant le comportement des scénarios ci-dessous :

| Référence | Requête reproduite |
|-----------|-------------------|
| WAF-BENIGN-001 | `GET /lab/http/` — User-Agent navigateur standard |
| WAF-SQLI-001 | `GET /lab/http?q=1+OR+1%3D1--` — injection SQL dans query string |
| WAF-AMBIG-001 | `GET /index.html` — User-Agent Nikto (scanner) |
| WAF-AMBIG-002 | `POST /lab/http` — corps JSON `{"username":"alice_SELECT_winner"}` |

## Déroulement pratique

### Étape 1 — Les 3 décisions WAF (15 min)

**Objectif :** observer `allowed`, `detected` et `blocked` en changeant le payload et le mode WAF.

**1a — Requête légitime en mode blocage (résultat attendu : `allowed`)**

Dans le Playground :
- Méthode : `GET`
- Chemin : `/lab/http/`
- En-tête à ajouter : `User-Agent: Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36`
- Cliquer Envoyer.

Observer le champ `waf_decision_observed` dans le résultat : attendu `allowed`, HTTP 200.

**1b — Payload SQLi en mode détection**

Changer le mode WAF (via l'interface WAF Config Panel ou via curl) :

```bash
curl -sk -X POST https://$VM_IP/api/waf/config \
  -H "Content-Type: application/json" \
  -d '{"params": {"rule_engine": "inspection"}}'
# Attendu : {"ok": true, ...}

# Vérifier le changement
curl -sk https://$VM_IP/api/waf/config | python3 -c "import sys,json; c=json.load(sys.stdin); print(c['rule_engine'])"
# Attendu : inspection
```

Dans le Playground :
- Méthode : `GET`
- Chemin : `/lab/http?q=1+OR+1%3D1--`
- Envoyer.

Observer : `waf_decision_observed` = `allowed`, HTTP 307. Le Playground infère la décision depuis le code HTTP (non-403 → allowed). La cible a bien répondu.

**Vérifier la détection dans les logs WAF :** depuis la VM :

```bash
docker logs waf-waf --tail 5 2>&1 | grep -v health
# Attendu dans le JSON de transaction :
# "secrules_engine": "DetectionOnly"
# "messages": [{"message": "SQL Injection Attack Detected via libinjection", ...}]
```

La règle 942100 a loggué l'alerte mais la requête a atteint la cible. C'est la définition du mode détection : le WAF observe et logue, sans bloquer. Le champ `waf_decision_observed` du Playground indique `allowed` car il ne reçoit pas les événements WAF en temps réel — c'est une limitation de l'interface.

> **Limitation connue :** le Playground infère la décision depuis le code HTTP de la réponse. En mode détection, le code est identique à une requête réellement autorisée (non-403). La distinction `detected` vs `allowed` n'est visible que dans les logs d'audit WAF ou via le runner de campagne.

**1c — Payload SQLi en mode blocage (résultat attendu : `blocked`)**

Revenir en mode blocage :

```bash
curl -sk -X POST https://$VM_IP/api/waf/config \
  -H "Content-Type: application/json" \
  -d '{"params": {"rule_engine": "blocking"}}'
```

Dans le Playground :
- Même requête : `GET /lab/http?q=1+OR+1%3D1--`
- Envoyer.

Observer : `waf_decision_observed` = `blocked`, HTTP 403. Le WAF bloque avant que la cible reçoive la requête.

Question : qu'est-ce qui change entre les envois 1b et 1c ? Pas le payload, pas le chemin, uniquement la configuration WAF.

---

### Étape 2 — Ce que le WAF inspecte (15 min)

**Objectif :** identifier l'élément HTTP qui déclenche une règle WAF sur WAF-AMBIG-001.

Dans le Playground (mode blocage actif) :
- Méthode : `GET`
- Chemin : `/index.html`
- En-tête : `User-Agent: Mozilla/5.00 (Nikto/2.1.6) (Evasions:None) (Test:Port Check)`
- Envoyer.

Observer le résultat : `waf_decision_observed` = `blocked` ou `allowed` selon la configuration CRS active.

> En PL1 avec CRS 4.9.0 (ModSecurity), la règle 913100 détecte les scanners de sécurité. Le User-Agent Nikto correspond à cette règle.

Questions :
1. Quel élément de la requête HTTP a déclenché la décision WAF ? (Méthode ? Chemin ? En-tête ? Corps ?)
2. La requête elle-même contient-elle un payload malveillant ? Quelle est la ressource demandée ?
3. Si un scanner légitime d'audit de sécurité envoie cette requête, le blocage est-il un faux positif ?

---

### Étape 3 — Le cas ambigu (15 min)

**Objectif :** observer WAF-AMBIG-002 et formuler pourquoi ce cas est ambigu.

Dans le Playground :
- Méthode : `POST`
- Chemin : `/lab/http`
- En-tête : `Content-Type: application/json`
- Corps : `{"username": "alice_SELECT_winner"}`
- Envoyer.

Observer `waf_decision_observed`. CRS PL1 utilise le moteur libinjection pour détecter les injections SQL : il cherche une structure SQLi complète, pas un mot-clé isolé.

Questions :
1. La décision WAF est-elle `blocked`, `detected` ou `allowed` ?
2. `alice_SELECT_winner` est-il un payload d'attaque ou un nom d'utilisateur légitime ?
3. Le WAF a-t-il bloqué ce nom d'utilisateur ? Si non, est-ce un faux négatif ou une décision correcte ?
4. Si un WAF plus restrictif (PL2) bloquait cette requête, qui serait pénalisé ?

---

### Étape 4 — Prédire avant d'exécuter (15 min)

**Objectif :** développer l'intuition sur ce que le WAF inspecte.

Lire les 3 descriptions ci-dessous, prédire la décision WAF en mode blocage PL1, puis envoyer chaque requête pour vérifier.

**Description A :** `GET /lab/http` — corps vide, en-tête Accept standard, aucun paramètre.

**Description B :** `GET /lab/http?q=<script>alert(1)</script>` — payload XSS dans query string.

**Description C :** `GET /lab/http?page=42` — paramètre entier positif, valeur normale de pagination.

| Requête | Prédiction | Résultat observé | Explication si écart |
|---------|-----------|-----------------|---------------------|
| A | | | |
| B | | | |
| C | | | |

---

## Observations attendues

Ces résultats ont été mesurés sur VM réelle (voir section Conservation des preuves).

- 1a (`GET /lab/http/` + User-Agent Mozilla, mode blocking) : `waf_decision_observed = "allowed"`, HTTP 200.
- 1b (`GET /lab/http?q=1+OR+1%3D1--`, mode inspection) : `waf_decision_observed = "allowed"`, HTTP 307. Logs WAF : `secrules_engine: DetectionOnly` + alerte règle 942100 (libinjection SQLi). Le Playground affiche `allowed` car il infère depuis le code HTTP — la détection est confirmée uniquement dans les logs d'audit.
- 1c (même payload, mode blocking) : `waf_decision_observed = "blocked"`, HTTP 403.
- Étape 2 (Nikto UA, `GET /index.html`) : `waf_decision_observed = "blocked"`, HTTP 403 (règle 913100 CRS).
- Étape 3 (alice_SELECT_winner, `POST /lab/http`) : `waf_decision_observed = "allowed"`, HTTP 307. CRS PL1 (libinjection) ne détecte pas SELECT isolé dans un corps JSON — la structure SQLi complète est absente.
- Étape 4A (`GET /lab/http/`) : `allowed`, HTTP 200. Étape 4B (`GET /lab/http?q=<script>...</script>`) : `blocked`, HTTP 403 (XSS). Étape 4C (`GET /lab/http?page=42`) : `allowed`, HTTP 307.

## Questions de réflexion

1. Quelle est la différence concrète entre un WAF en mode détection et un WAF en mode prévention, du point de vue de l'utilisateur final ?
2. Dans l'étape 2, si on remplace le User-Agent Nikto par un User-Agent Chrome standard mais qu'on garde le chemin `/index.html` : quelle est la décision attendue ?
3. Peut-on décider si le blocage de `alice_SELECT_winner` est correct sans connaître le contexte de l'application ?
4. Qu'est-ce qui ne change PAS entre les étapes 1b et 1c, et qu'est-ce qui change ?

## Indices progressifs

1. "Le WAF inspecte la requête HTTP complète : méthode, chemin, paramètres query string, en-têtes, corps. La décision dépend des règles actives ET de la configuration (mode détection vs blocage)."
2. "En mode détection (`SecRuleEngine DetectionOnly`), le WAF logue l'alerte mais transmet la requête à la cible. La réponse HTTP reçue est celle de la cible, pas du WAF."
3. "En mode blocage (`SecRuleEngine On`), le WAF retourne 403 sans transmettre la requête. La cible ne reçoit rien et ne loggue rien."
4. "Un cas ambigu : la décision de blocage ET la décision de laisser passer sont toutes les 2 défendables. Ce n'est ni un FP pur ni un FN pur."

## Erreurs fréquentes

- Croire que `detected` signifie que l'attaque a été bloquée : non, `detected` = loggué uniquement, la requête a atteint la cible.
- Confondre le code HTTP (200 ou 403) avec la décision WAF : le code HTTP 200 en mode détection ne signifie pas que la requête était sûre.
- Croire que `blocked` signifie que l'attaque était malveillante : non, un faux positif est bloqué aussi.

## Critères de réussite

- [ ] `waf_decision_observed: "allowed"` observé sur `GET /lab/http/` avec User-Agent Mozilla, mode blocking.
- [ ] Mode inspection : Playground affiche `allowed` (HTTP 307), logs WAF confirment alerte 942100 (`secrules_engine: DetectionOnly`). Raison de l'écart expliquée (inférence HTTP vs événements WAF).
- [ ] `waf_decision_observed: "blocked"` observé sur même payload SQLi en mode blocking — HTTP 403.
- [ ] Élément HTTP identifié dans AMBIG-001 : `User-Agent` (en-tête, non le chemin ni la méthode).
- [ ] Formulation du cas ambigu AMBIG-002 : CRS PL1 laisse passer alice_SELECT_winner (libinjection ne détecte pas SELECT seul). Pourquoi ce n'est pas automatiquement un FN, coût des 2 erreurs possibles.
- [ ] ≥ 2/3 prédictions correctes à l'étape 4, écarts expliqués.

## Correction pédagogique

**Q1 :** En mode détection, l'utilisateur final reçoit la réponse normale de l'application (code non-403), même si le WAF a détecté une anomalie — l'alerte est loggée dans les journaux d'audit WAF. En mode prévention, l'utilisateur reçoit 403 si le WAF bloque, sans que la requête atteigne l'application. Dans le Playground, en mode détection, `waf_decision_observed` affiche `allowed` (inféré depuis le code HTTP) et non `detected` : pour voir `detected`, il faut consulter les logs d'audit WAF.

**Q2 :** `GET /lab/http/` avec User-Agent Chrome : `allowed`. La règle 913100 teste le User-Agent. Chrome ne correspond pas à une signature de scanner.

**Q3 :** Non, sans contexte : CRS PL1 laisse passer `alice_SELECT_winner` parce que libinjection n'y voit pas de structure SQLi complète. Si l'application valide les noms d'utilisateurs, c'est une décision correcte. Si le champ est vulnérable à une injection partielle (ex. troncature, concaténation SQL), c'est un FN. L'ambiguïté ne se résout qu'avec le code de l'application.

**Q4 :** Ce qui ne change pas : le payload, le chemin, les en-têtes, les règles CRS. Ce qui change : la directive `SecRuleEngine` (blocking vs. inspection) et donc la réponse HTTP retournée à l'appelant.

## Conservation des preuves

Capturer pour chaque étape :
- La requête envoyée (méthode, chemin, en-têtes, corps).
- Le champ `waf_decision_observed` dans la réponse Playground.
- Le code HTTP observé.
- La configuration WAF active (`GET /api/waf/config`) avant chaque groupe d'envois.

Format : `docs/preuves/T-W-04-qualification-YYYYMMDD.md`.

## Retour à l'état initial

```bash
# Restaurer le mode blocage si laissé en mode inspection
curl -sk -X POST https://$VM_IP/api/waf/config \
  -H "Content-Type: application/json" \
  -d '{"params": {"rule_engine": "blocking"}}'

# Vérifier
curl -sk https://$VM_IP/api/waf/config | python3 -c "import sys,json; print(json.load(sys.stdin)['rule_engine'])"
# Attendu : blocking
```

## Références techniques

- CRS règle 913100 : détection scanners (source : OWASP CRS GitHub).
- Contrat D-02 : agnosticisme WAF (verdicts identiques entre moteurs).
- REF-01 : tableau complet des 15 scénarios corpus V1.
