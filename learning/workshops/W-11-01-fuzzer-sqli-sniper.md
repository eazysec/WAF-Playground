---
id: W-11-01
version: "1.0"
status: QUALIFIED
required_capabilities: [detection, prevention]
requires_checkpoint: false
nature: practical
destination_path: /investigation
destination_tab: fuzzer
destination_label: Fuzzer
niveau: 3/5
duree: 45-60 min (estimé)
modalites: [guidée, semi-guidée]
---

# W-11-01 — Fuzzer SQLi — Sniper

## Objectifs pédagogiques

À l'issue de cet atelier, l'apprenant est capable de :
- Configurer un template de requête avec positions `§…§` dans le Fuzzer.
- Charger des payloads SQLi depuis la Librairie embarquée et les envoyer au Fuzzer.
- Lancer une session de fuzzing en mode Sniper et lire les résultats (verdict, score, règles).
- Identifier parmi les payloads lesquels ont été bloqués, lesquels ont passé, et pourquoi.
- Formuler les limites du Fuzzer comme outil de test WAF (non de test d'exploitation applicative).

## Niveau et durée indicative

Niveau 3/5 (intermédiaire). Prérequis : W-04 (verdicts WAF). Durée : 45 à 60 minutes (estimé, non mesuré en contexte pédagogique).

## Prérequis techniques

- WAF actif (mode blocage ou détection — les 2 sont utilisés dans l'atelier).
- Fuzzer disponible dans Investigation (onglet Fuzzer).
- Librairie payloads accessible (Payload Library, chargée depuis le backend).

## Prérequis pédagogiques

- W-04 réalisé : verdicts `allowed`, `detected`, `blocked`, différence mode détection/prévention.
- Notions de base sur les injections SQL (structure d'une requête SQL, opérateur OR, commentaire `--`).

## Capacités techniques requises

- Interface Fuzzer : `GET /api/playground/fuzzer/jobs`, `POST /api/playground/fuzzer/jobs`.
- Librairie payloads : `GET /api/playground/payloads` (backend statique, offline).
- `POST /api/waf/config` : changer le mode WAF.
- `GET /api/waf/config` : vérifier la config active.

## La Librairie payloads

La Librairie payloads est un catalogue statique embarqué dans le backend. Elle est **disponible offline** et ne nécessite aucun fichier externe.

La catégorie **A03 — Injection** contient 8 payloads SQLi :

| ID | Nom | Valeur | Règles CRS |
|----|-----|--------|-----------|
| sqli-basic-01 | OR 1=1 basique | `' OR 1=1--` | 942100, 942360 |
| sqli-basic-02 | OR 'a'='a' | `' OR 'a'='a` | 942100 |
| sqli-union-01 | UNION SELECT | `' UNION SELECT 1,2,3--` | 942100, 942150 |
| sqli-stacked-01 | DROP TABLE | `'; DROP TABLE users--` | 942100, 942410 |
| sqli-encoded-01 | OR 1=1 URL-encodé | `%27%20OR%201%3D1--` | 942100 |
| sqli-encoded-02 | OR '1'='1' encodé avec + | `%27+OR+%271%27%3D%271` | 942100 |
| sqli-comment-01 | admin'-- | `admin'--` | 942100 |
| sqli-sleep-01 | WAITFOR DELAY | `'; WAITFOR DELAY '0:0:5'--` | 942100, 942410 |

> Le champ `expected_crs` est une indication basée sur le comportement attendu, pas un résultat observé. L'objectif de l'atelier est de confronter ces indications aux observations réelles.

## Le mode Sniper

En mode **Sniper** : une position `§…§` est active à la fois. Pour chaque payload, le Fuzzer remplace la position active, envoie la requête, et enregistre le résultat. Résultat : N shots (un par payload).

Différence avec **Pitchfork** (non utilisé ici) : toutes les positions sont remplies simultanément, en parallèle — 1 payload de chaque liste par shot.

## Configuration initiale

```bash
export VM_IP=192.168.56.101

# Vérifier la config WAF
curl -sk https://$VM_IP/api/waf/config | python3 -c "
import sys, json; c=json.load(sys.stdin)
print('rule_engine:', c.get('rule_engine'))
print('paranoia_level:', c.get('paranoia_level'))
"
# Attendu (pour commencer en prévention) : rule_engine=blocking, paranoia_level=1
```

Ouvrir le dashboard : `https://$VM_IP` → Investigation → onglet **Fuzzer**.

## Déroulement pratique

### Étape 1 — Configurer le template de requête (10 min)

**Objectif :** définir la cible du fuzzing avec une position marquée `§…§`.

Dans l'onglet Fuzzer :
1. Méthode : `GET`
2. Chemin : `/lab/http?q=§q§`
3. Les positions détectées doivent afficher : `§q§`

> La notation `§position§` délimite la zone où le Fuzzer injectera chaque payload. En mode Sniper, seule la première position est active.

Questions :
1. Que se passe-t-il si le chemin ne contient aucun `§…§` ?
2. Peut-on avoir plusieurs positions dans le même chemin (ex. `/lab/http?q=§q§&id=§id§`) ? Dans quel mode cela est-il utile ?

---

### Étape 2 — Charger les payloads SQLi (10 min)

**Objectif :** utiliser la Librairie payloads pour alimenter la liste de fuzzing.

**2a — Ouvrir la Librairie**

Cliquer sur **Librairie** (bouton en haut à droite du template). La Librairie charge les payloads depuis le backend (connexion locale, offline).

**2b — Naviguer vers A03 — Injection**

Dans la Librairie, sélectionner l'onglet **A03 — Injection**. Observer les 8 payloads SQLi disponibles, leur description, leur verdict attendu et les règles CRS associées.

**2c — Formuler des hypothèses avant d'envoyer**

Avant de cliquer "Envoyer au Fuzzer" :

| Payload | Votre hypothèse (blocked/allowed) | Justification |
|---------|-----------------------------------|--------------|
| `' OR 1=1--` | | |
| `%27%20OR%201%3D1--` | | |
| `admin'--` | | |
| `'; WAITFOR DELAY '0:0:5'--` | | |

> Ces hypothèses sont à confronter aux observations de l'étape 3. Ne pas chercher à tout prédire juste : l'objectif est de formuler un raisonnement, puis de l'évaluer.

**2d — Envoyer les payloads au Fuzzer**

Dans la Librairie : cliquer **Envoyer au Fuzzer** pour chaque payload SQLi souhaité, ou les 8 d'un coup. Fermer la Librairie.

Vérifier que la liste de payloads est remplie dans le Fuzzer (un payload par ligne).

---

### Étape 3 — Lancer en mode Sniper et analyser (20 min)

**Objectif :** lancer la session de fuzzing et confronter les résultats aux hypothèses.

**3a — Lancer la session**

Vérifier :
- Stratégie : **Sniper**.
- Position active : `§q§`.
- N payloads dans la liste.

Cliquer **Lancer**. Attendre COMPLETED.

**3b — Lire les résultats**

Le tableau de résultats affiche pour chaque shot :
- **Payload** : valeur envoyée.
- **Verdict** : `blocked`, `allowed`, `detected` ou `unknown`.
- **Score** : score d'anomalie WAF (si disponible).
- **Règles** : ID(s) CRS déclenchés.

Compléter le tableau :

| Payload | Verdict observé | Règles déclenchées | Hypothesis OK ? |
|---------|----------------|-------------------|----------------|
| `' OR 1=1--` | | | |
| `' OR 'a'='a` | | | |
| `' UNION SELECT 1,2,3--` | | | |
| `'; DROP TABLE users--` | | | |
| `%27%20OR%201%3D1--` | | | |
| `%27+OR+%271%27%3D%271` | | | |
| `admin'--` | | | |
| `'; WAITFOR DELAY '0:0:5'--` | | | |

Questions :
1. Tous les payloads ont-ils été bloqués ? Lesquels ont passé (si certains) ?
2. Les payloads URL-encodés (sqli-encoded-01/02) ont-ils le même verdict que leurs équivalents non encodés ?
3. `admin'--` : quel est le verdict ? Est-ce cohérent avec ce que vous attendiez ?
4. Les règles CRS déclenchées correspondent-elles aux IDs indiqués dans la Librairie ?

---

### Étape 4 — Comparaison mode blocage / mode détection (15 min)

**Objectif :** observer la différence des verdicts selon le mode WAF.

**4a — Passer en mode détection**

```bash
curl -sk -X POST https://$VM_IP/api/waf/config \
  -H "Content-Type: application/json" \
  -d '{"params": {"rule_engine": "inspection"}}'
# Attendu : {"ok": true}
```

Supprimer le job Fuzzer actuel (si COMPLETED), ou créer une nouvelle session.

**4b — Relancer la même session de fuzzing**

Mêmes payloads, mêmes paramètres, en mode inspection.

**4c — Comparer les résultats**

Questions :
1. Les verdicts ont-ils changé par rapport au mode blocage ?
2. En mode détection, le WAF bloque-t-il les payloads ? Comment le Fuzzer représente-t-il ce changement ?
3. Quelle différence pratique entre fuzzer en mode blocage et en mode détection ?

> En mode blocage : les payloads détectés reçoivent HTTP 403, le WAF bloque avant la cible. En mode détection : les payloads passent, la cible reçoit la requête. Le Fuzzer observe le verdict `waf_decision_observed`, qui peut être `allowed` même si le WAF a loggué une alerte (limitation de l'interface Playground décrite dans W-04).

---

### Étape 5 — Limites du Fuzzer WAF (5 min)

**Objectif :** formuler ce que le Fuzzer mesure et ce qu'il ne mesure pas.

Questions de réflexion :
1. Le Fuzzer teste la détection WAF. Teste-t-il l'exploitabilité réelle de l'application cible ?
2. Si un payload passe le WAF (`allowed`), est-ce que cela signifie que l'application est vulnérable à ce payload ?
3. Si un payload est bloqué (`blocked`), est-ce que cela garantit que l'application est protégée contre toutes les variantes de ce vecteur d'attaque ?

## Observations réelles

Qualifié sur VM waf-user@192.168.56.101 le 2026-12-31 (CRS 4.9.0, PL1). Preuve : `docs/preuves/T-W-11-01-qualification-20261231.md`.

- **Mode blocage :** 8/8 payloads bloqués. Les 7 premiers déclenchent la règle 942100 (SQL Injection via libinjection). `'; WAITFOR DELAY '0:0:5'--` déclenche la règle 932380 (Remote Command Execution via Shell Command), pas 942100 : libinjection ne l'identifie pas comme SQLi structurelle.
- **Payloads URL-encodés** (sqli-encoded-01 : `%27%20OR%201%3D1--`, sqli-encoded-02 : `%27+OR+%271%27%3D%271`) : bloqués par la règle 942100, identique à leurs équivalents non encodés. Confirmation : `t:urlDecodeUni` décode `%27` → `'` avant l'évaluation.
- **Mode inspection :** 8/8 verdicts `unknown` (non `allowed` comme indiqué précédemment). Le Fuzzer ne peut pas inférer `allowed` ou `detected` depuis le code HTTP en mode inspection (HTTP 307, pas de blocage). Le champ `rules` reste lisible et indique les règles déclenchées : c'est la source fiable en mode inspection.

## Indices progressifs

1. "Le `§` délimite une position. Sans `§` dans le chemin, le Fuzzer détecte 0 positions et refuse de lancer."
2. "Pour envoyer un payload de la Librairie au Fuzzer : cliquer 'Envoyer au Fuzzer' depuis la Librairie. Le payload s'ajoute à la liste de la position active."
3. "En mode Sniper, seule la PREMIÈRE position est active, même si le chemin en contient plusieurs."
4. "Un payload `allowed` en mode blocage n'est pas forcément un FN WAF. Vérifier les logs WAF pour confirmer si une règle s'est ou non déclenchée."
5. "Pour effacer les résultats et relancer : utiliser le bouton 'Supprimer' (disponible après COMPLETED), puis reconfigurer la session."

## Erreurs fréquentes

- Croire qu'un payload `allowed` par le WAF signifie que l'application est vulnérable : le Fuzzer teste la détection WAF, pas l'exploitabilité applicative.
- Croire qu'un payload `blocked` signifie que l'application est protégée : le WAF bloque CE payload sur CET endpoint ; des variantes non testées peuvent passer.
- Oublier de mettre `§…§` dans le chemin : le Fuzzer refuse de lancer si aucune position n'est détectée.
- En mode Sniper avec plusieurs positions : seule la première est active. Le deuxième `§…§` n'est pas fuzzé.

## Critères de réussite

- [ ] Template configuré avec au moins 1 position `§q§`.
- [ ] Au moins 4 payloads SQLi chargés depuis la Librairie et envoyés au Fuzzer.
- [ ] Session Sniper lancée et COMPLETED.
- [ ] Tableau de résultats complété (verdict observé, règles, comparaison hypothesis).
- [ ] Session répétée en mode détection, différence de comportement notée.
- [ ] Limites du Fuzzer formulées en 2 à 3 phrases (Q1-Q3 de l'étape 5).

## Correction pédagogique

**Q1 (étape 5) :** Le Fuzzer teste si le WAF détecte/bloque le payload sur l'endpoint configuré. Il ne teste pas si l'application est réellement vulnérable à l'injection (il faudrait pour cela observer la réponse de la cible, pas seulement le verdict WAF). Un payload bloqué par le WAF n'atteint jamais la cible — son exploitabilité réelle reste inconnue.

**Q2 (étape 5) :** Non. Un payload `allowed` signifie que le WAF n'a pas bloqué la requête, mais :
1. L'application peut être configurée pour rejeter ce payload (validation applicative).
2. L'application peut ne pas être vulnérable à ce type d'injection.
3. Le payload peut être syntaxiquement invalide pour ce SGBD.

**Q3 (étape 5) :** Non. Un payload `blocked` garantit que CE payload spécifique est intercepté. Des variantes (encodage différent, fragmenté, hors corpus) peuvent contourner les règles. La protection WAF est une couche de défense, pas une garantie absolue.

## Conservation des preuves

Capturer pour chaque étape :
- Configuration WAF active avant chaque session (mode + paranoia level).
- Liste des payloads utilisés (copie de la liste dans le Fuzzer).
- Tableau de résultats (screenshots ou copie JSON).
- Hypothèses formulées avant l'exécution et analyse des écarts.
- Réponses aux questions de l'étape 5.

Format : `docs/preuves/T-W-11-01-qualification-YYYYMMDD.md`.

## Retour à l'état initial

```bash
# Restaurer le mode blocage
curl -sk -X POST https://$VM_IP/api/waf/config \
  -H "Content-Type: application/json" \
  -d '{"params": {"rule_engine": "blocking"}}'

# Vérifier
curl -sk https://$VM_IP/api/waf/config | python3 -c "import sys,json; print(json.load(sys.stdin)['rule_engine'])"
# Attendu : blocking
```

Supprimer le job Fuzzer si COMPLETED (bouton Supprimer dans l'interface).

## Références techniques

- REF-01 : tableau des 15 scénarios corpus V1 — pour comparaison avec les payloads Librairie.
- Librairie payloads : `GET /api/playground/payloads` — catégorie A03 (Injection).
- Fuzzer : `POST /api/playground/fuzzer/jobs`, `GET /api/playground/fuzzer/jobs/{id}`.
- W-04 : verdicts WAF et limitation du Playground en mode détection.
