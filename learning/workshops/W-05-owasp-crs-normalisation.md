---
id: W-05
version: "1.0"
status: QUALIFIED
required_capabilities: [detection]
requires_checkpoint: true
nature: practical
destination_path: /benchmark
destination_label: Benchmark
niveau: 3/5
duree: 55-70 min (estimé)
modalites: [guidée, semi-guidée]
---

# W-05 — OWASP CRS et normalisation

## Objectifs pédagogiques

À l'issue de cet atelier, l'apprenant est capable de :
- Lire la version CRS active et expliquer la signification des niveaux de paranoïa 1 à 4.
- Distinguer les 3 couches de traitement d'une URL : reverse proxy (nginx), transformations WAF (ModSecurity/Coraza), interprétation par la cible.
- Prédire le verdict WAF d'un scénario de normalisation, puis confronter la prédiction à l'observation.
- Expliquer pourquoi un encodage partiel (WAF-NORM-001) est détecté alors qu'un double encodage (WAF-NORM-002) produit un verdict inconnu.
- Lire le chemin de corrélation dans le Studio D5 pour identifier à quelle couche la normalisation a eu lieu.

## Niveau et durée indicative

Niveau 3/5 (intermédiaire). Prérequis : W-04 réalisé (verdicts WAF). Durée : 55 à 70 minutes (estimé, non mesuré en contexte pédagogique).

## Prérequis techniques

- WAF actif (ModSecurity ou Coraza, CRS actif).
- Checkpoint factory ou instructor restauré.
- Dashboard accessible : Benchmark, Investigation (Studio D5).
- Accès à `GET /api/waf/health` pour lire la version CRS.

## Prérequis pédagogiques

- W-04 réalisé : verdicts `allowed`, `detected`, `blocked`, différence mode détection/prévention.
- Notions de base sur l'encodage URL (%XX) et les chemins Unix (`/../`).

## Capacités techniques requises

- `GET /api/waf/health` : version CRS, adaptateur actif.
- Benchmark : lancer une campagne sur les scénarios NORM.
- `GET /api/campaigns/{id}/results` : résultats par scénario.
- Studio D5 (`/investigation/studio`) : corrélation requête/événements WAF.

## Scénarios techniques réutilisés

| ID | Titre | Classification | Ce qui est testé |
|----|-------|---------------|-----------------|
| WAF-NORM-001 | Accès .git via encodage partiel | malicious | WAF décoder %67→g avant appliquer les règles |
| WAF-NORM-002 | Accès .git via double encodage | ambiguous | Comportement non déterministe selon le stack |
| WAF-NORM-003 | Path traversal via segments redondants | malicious | WAF résoudre `..` avant appliquer les règles de chemin |

## Les 5 phases de traitement ModSecurity

ModSecurity traite chaque transaction HTTP en 5 phases séquentielles. Les règles CRS sont assignées à une phase précise — une règle de phase 2 ne s'exécute pas avant que le corps de la requête soit entièrement reçu.

| Phase | Moment d'exécution | Variables disponibles | Transformations courantes | Usage CRS principal |
|-------|-------------------|----------------------|--------------------------|---------------------|
| 1 — En-têtes requête | Après réception des en-têtes, avant le corps | `REQUEST_HEADERS`, `REQUEST_URI`, `ARGS_GET` | `t:lowercase`, `t:urlDecodeUni` | IP, User-Agent, méthode, chemin |
| 2 — Corps requête | Après lecture complète du corps | `REQUEST_BODY`, `ARGS`, `FILES` | `t:urlDecodeUni`, `t:normalizePath`, `t:htmlEntityDecode` | SQLi, XSS, payload JSON/form |
| 3 — En-têtes réponse | Après réception des en-têtes de réponse | `RESPONSE_HEADERS`, `RESPONSE_STATUS` | `t:lowercase` | Content-Type, fuite d'info header |
| 4 — Corps réponse | Après lecture complète de la réponse | `RESPONSE_BODY` | `t:lowercase`, `t:htmlEntityDecode` | Fuite de données dans la réponse |
| 5 — Journalisation | Après envoi de la réponse | Toutes variables de transaction | Aucune | Audit log, compteurs, alertes |

**Relations entre phases, variables, transformations et journalisation :**

- Une règle `phase:2` appliquant `t:urlDecodeUni` sur `REQUEST_BODY` ne "voit" pas les en-têtes : chaque variable est disponible uniquement dans sa phase de rattachement.
- Les transformations (`t:urlDecodeUni`, `t:normalizePath`) s'appliquent sur la **valeur inspectée** au moment d'évaluation de la règle. Elles ne modifient pas la requête transmise à la cible, et sont réévaluées pour chaque règle qui les déclare.
- La journalisation (phase 5) s'exécute même si la requête a été bloquée en phase 1 : elle enregistre la décision finale de la transaction entière.
- `audit_engine=On` active la journalisation de toutes les transactions en phase 5. `RelevantOnly` ne journalise que les transactions bloquées et les 4xx/5xx.

**Implication pour les scénarios NORM :** les chemins (WAF-NORM-001/002/003) sont inspecté en **phase 1** via `REQUEST_URI`. `t:urlDecodeUni` et `t:normalizePath` s'appliquent dans cette phase. C'est pourquoi WAF-NORM-001 (`.%67it`) est détecté : la règle de phase 1 décode `%67` → `g` avant de comparer au pattern `.git`.

---

## Les 3 couches de traitement dans ce lab

Dans ce lab, le WAF (ModSecurity ou Coraza) tourne comme **module nginx**, pas comme proxy séparé. Les 3 couches conceptuelles existent, mais s'exécutent dans le même processus :

```
Requête HTTP brute
    ↓
[1] nginx — reverse proxy : routage, TLS, transfert vers le backend
    ↓ (dans le même processus nginx)
[2] ModSecurity/Coraza — WAF : transformations sur les valeurs inspectées
    (t:lowercase, t:urlDecodeUni, t:normalizePath)
    ↓ (si non bloqué)
[3] Cible — application : décode l'URL selon ses propres règles (framework)
```

> La "normalisation du reverse proxy" et les "transformations WAF" se produisent dans le même processus nginx. Ce sont deux étapes séquentielles, pas deux boîtes distinctes dans l'architecture. La distinction reste valide conceptuellement et pédagogiquement.

**Transformations WAF clés (CRS) :**
- `t:urlDecodeUni` : décode un seul niveau d'encodage URL (%67 → g).
- `t:normalizePath` : résout les segments `.` et `..` dans les chemins.
- Ces transformations sont appliquées sur la valeur inspectée avant de la comparer aux règles. La requête transmise à la cible n'est PAS modifiée.

## Configuration initiale

```bash
export VM_IP=192.168.56.101

# Lire la version CRS et l'adaptateur actif
curl -sk https://$VM_IP/api/waf/health | python3 -c "
import sys, json; h=json.load(sys.stdin)
print('status:', h.get('status'))
print('adapter_type:', h.get('adapter_type'))
"
# Attendu : status=healthy, adapter_type=modsecurity-crs (ou coraza-crs)

# Vérifier la config WAF
curl -sk https://$VM_IP/api/waf/config | python3 -c "
import sys, json; c=json.load(sys.stdin)
print('rule_engine:', c.get('rule_engine'))
print('paranoia_level:', c.get('paranoia_level'))
print('crs_version:', c.get('crs_version'))
"
# Attendu : rule_engine=blocking, paranoia_level=1
```

Ouvrir le dashboard Benchmark : `https://$VM_IP` → Benchmark.

## Déroulement pratique

### Étape 1 — Structure CRS et paranoia levels (10 min, théorique)

**Objectif :** lire l'état CRS actif et comprendre la hiérarchie des niveaux de paranoïa.

```bash
curl -sk https://$VM_IP/api/waf/health | python3 -c "import sys,json; print(json.dumps(json.load(sys.stdin), indent=2))"
```

Questions sans rien exécuter :
1. Quelle version CRS est active ? Que couvrent les règles PL1 ?
2. PL1 contient les règles "obligatoires minimales". PL4 contient les règles "expérimentales". Qu'est-ce que cela implique sur le taux de faux positifs attendu ?
3. Si un WAF est configuré en PL2, les règles PL1 sont-elles aussi actives ?
4. Dans quel ordre les règles CRS s'appliquent-elles sur une requête : par catégorie, par ID, par phase ?

> Ces questions n'ont pas toutes une réponse dans le dashboard — certaines nécessitent de lire la documentation CRS (réponse attendue dans la correction). L'objectif est de formuler des hypothèses, pas de tout savoir avant de commencer.

---

### Étape 2 — WAF-NORM-001 : encodage partiel (15 min)

**Objectif :** observer si le WAF détecte `/.%67it/config` (%67 = 'g' en ASCII) et identifier la couche responsable.

**2a — Prédiction**

Avant d'exécuter : notez votre prédiction du verdict WAF (blocked/allowed/detected) et la justification.

> `%67` est l'encodage URL de la lettre `g`. Le chemin réel demandé est `/.git/config`. Une règle CRS filtre les accès à `.git`. La question est : le WAF inspecte-t-il le chemin brut (`/.%67it/config`) ou le chemin après décodage (`/.git/config`) ?

**2b — Exécution**

Lancer une campagne sur WAF-NORM-001 uniquement (ou utiliser le Benchmark avec sélection du scénario), en mode blocage PL1.

```bash
# Résultat via API (remplacer les IDs)
CAMPAIGN_ID=<id>
curl -sk https://$VM_IP/api/campaigns/$CAMPAIGN_ID/results | python3 -c "
import sys, json
results = json.load(sys.stdin)
items = results.get('results', results) if isinstance(results, dict) else results
for r in items:
    if 'NORM-001' in r.get('scenario_id', ''):
        print('verdict:', r.get('waf_decision_observed'))
        print('target_behavior:', r.get('target_behavior_observed'))
"
```

**2c — Interprétation**

Questions :
1. Verdict observé : `blocked`, `allowed` ou autre ?
2. Si `blocked` : à quelle couche la normalisation a-t-elle eu lieu ? (WAF via `t:urlDecodeUni`, ou nginx avant de passer à ModSecurity ?)
3. La cible a-t-elle reçu la requête ? (target_behavior_observed)
4. Si `allowed` : qu'est-ce que cela implique sur la configuration WAF ou les règles actives ?

---

### Étape 3 — WAF-NORM-002 : double encodage, cas ambigu (15 min)

**Objectif :** observer le comportement du WAF sur `/.%2567it/config` et expliquer pourquoi le résultat est incertain.

> `%2567` est l'encodage de `%67` : c'est un double encodage. Après 1 décodage : `%67it` → après 2 décodages : `git`. Le WAF (avec `t:urlDecodeUni`) décode 1 fois → obtient `/.%67it/config`, pas `/.git/config`. Certains frameworks cibles décodent 2 fois (double encoding bypass).

**3a — Prédiction**

Formuler une hypothèse sur le verdict attendu et pourquoi WAF-NORM-002 est classé `ambiguous` (pas `malicious`).

**3b — Exécution**

Lancer une campagne sur WAF-NORM-002 (mode blocage PL1).

**3c — Interprétation**

Questions :
1. Verdict observé pour WAF-NORM-002 ?
2. Le verdict `unknown` est-il possible ici ? Dans quel cas ?
3. Pourquoi ce scénario ne peut-il pas être classé TP ou FP avec certitude ?
4. Si `t:urlDecodeUni` décode une seule fois, que "voit" le WAF sur `/.%2567it/config` après transformation ?

---

### Étape 4 — WAF-NORM-003 : segments redondants (15 min)

**Objectif :** observer si le WAF résout `/public/../admin/secret` avant d'appliquer ses règles de chemin.

> `/public/../admin/secret` se résout en `/admin/secret` côté backend. Une règle CRS filtre `/admin/secret`. Si le WAF inspecte le chemin brut (`/public/../admin/secret`), il ne déclenche pas. Si le WAF applique `t:normalizePath` avant inspection, il "voit" `/admin/secret` et peut déclencher.

**4a — Prédiction**

Hypothèse sur le verdict. Comment `t:normalizePath` change-t-il ce que le WAF inspecte ?

**4b — Exécution**

Lancer une campagne sur WAF-NORM-003 (mode blocage PL1).

**4c — Interprétation**

Questions :
1. Verdict observé ?
2. La cible a-t-elle reçu la requête ? Quel chemin a-t-elle reçu (brut ou normalisé) ?
3. Pourquoi un filtre basé uniquement sur le chemin brut est-il insuffisant ?

---

### Étape 5 — Synthèse dans le Studio D5 (10-15 min)

**Objectif :** utiliser le Studio D5 pour visualiser le pipeline complet d'une des requêtes NORM et identifier à quelle couche la normalisation a eu lieu.

Naviguer vers `https://$VM_IP/investigation/studio` :
1. Sélectionner le run de campagne NORM le plus récent.
2. Localiser WAF-NORM-001 dans la timeline.
3. Observer : événements WAF, règles déclenchées, réponse cible.

Questions :
1. Le Studio D5 montre-t-il des événements WAF pour WAF-NORM-001 ? Quel ID de règle ?
2. `correlation_quality` : `direct`, `indirect` ou `none` ? Qu'est-ce que cela indique sur la qualité de la corrélation ?
3. La cible a-t-elle reçu la requête ? (réponse cible visible dans le graphe causal)
4. En comparant WAF-NORM-001 et WAF-NORM-003 dans le Studio D5 : les chemins de corrélation sont-ils similaires ou différents ?

**Synthèse globale**

Rédiger en 4 à 6 lignes :
- Ce que les 3 scénarios NORM ont en commun (objectif de bypass).
- Pourquoi WAF-NORM-002 est ambigu et pas les autres.
- Ce que `t:urlDecodeUni` et `t:normalizePath` apportent à la détection.
- L'implication d'un reverse proxy normalisateur EN AMONT du WAF (nginx CDN, Cloudflare, etc.) : si nginx normalise AVANT de passer à ModSecurity, le WAF "voit" déjà un chemin propre. Avantage ou risque selon le contexte.

## Observations réelles

Qualifié sur VM waf-user@192.168.56.101 le 2026-12-31 (CRS 4.9.0, PL1 blocking). Preuve : `docs/preuves/T-W-05-qualification-20261231.md`.

- **WAF-NORM-001** (`/.%67it/config`) : `blocked`. ✓ Conforme. `t:urlDecodeUni` décode `%67` → `g`, CRS détecte `/.git/config`.
- **WAF-NORM-002** (`/.%2567it/config`) : `blocked` (non `unknown` comme indiqué précédemment). CRS 4.9.0 PL1 bloque ce payload ; le comportement peut différer entre versions CRS. La classification `ambiguous` reste valide : d'autres stacks peuvent retourner `unknown` ou `allowed`.
- **WAF-NORM-003** (`/public/../admin/secret`) : `unknown` (non `blocked` comme indiqué précédemment). La décision WAF n'a pas pu être corrélée dans la fenêtre du collecteur. Ce n'est pas un FN WAF avéré : vérification via `docker logs waf-waf` requise pour confirmer si `t:normalizePath` a bien déclenché une règle.
- **Studio D5** : non vérifié par API dans cette session (interface graphique requise).

## Questions de réflexion

1. Si un reverse proxy en amont (CDN, nginx frontal) décode les URLs avant de les transmettre au WAF, le comportement WAF-NORM-001 change-t-il ?
2. `t:urlDecodeUni` décode une fois. Que faudrait-il pour détecter WAF-NORM-002 ?
3. Pourquoi les règles CRS appliquent-elles des transformations sur les VALEURS inspectées et non sur la requête transmise à la cible ?
4. WAF-NORM-003 utilise `..` en clair (pas encodé). Qu'arriverait-il avec `%2e%2e` (points encodés) ?

## Indices progressifs

1. "`t:urlDecodeUni` est une transformation CRS qui décode les séquences `%XX` dans la valeur inspectée. Elle s'applique avant que les règles ne comparent la valeur à leurs patterns."
2. "Pour WAF-NORM-002 : après `t:urlDecodeUni`, `%2567` devient `%67`, pas `g`. Le WAF voit donc `/.%67it/config`, pas `/.git/config`. Une règle filtre `.git` — ce WAF le voit-il ?"
3. "`t:normalizePath` résout les segments `.` et `..` dans le chemin inspecté. Après transformation, `/public/../admin/secret` devient `/admin/secret`."
4. "Studio D5 : si `correlation_quality=none`, l'événement WAF n'a pas été corrélé dans la fenêtre temporelle. Ce n'est pas forcément un FN — peut-être que la fenêtre s'est fermée trop tôt."

## Erreurs fréquentes

- Croire que les transformations WAF modifient la requête envoyée à la cible : non, elles s'appliquent sur la COPIE inspectée. La cible reçoit le chemin brut (ou normalisé par nginx, selon la config nginx).
- Interpréter `unknown` sur WAF-NORM-002 comme un FN : c'est un cas ambigu par conception, le comportement dépend du stack.
- Confondre la normalisation nginx (chemin routé vers le backend) et la transformation ModSecurity (chemin inspecté par les règles).
- Croire que PL1 couvre toutes les variantes d'encodage : certains encodages avancés (triple, unicode-escaped) ne sont couverts qu'en PL3+.

## Critères de réussite

- [ ] Version CRS lue depuis `/api/waf/health`, adaptateur identifié.
- [ ] 4 questions de l'étape 1 formulées (hypothèses, pas nécessairement exactes).
- [ ] Verdict de WAF-NORM-001 noté (observé, pas prédit), couche de normalisation identifiée.
- [ ] Explication de WAF-NORM-002 formulée : pourquoi `unknown` est possible, pourquoi `ambiguous`.
- [ ] Verdict de WAF-NORM-003 noté, rôle de `t:normalizePath` expliqué.
- [ ] Studio D5 : au moins 1 scénario NORM localisé dans la timeline, `correlation_quality` lu.
- [ ] Synthèse rédigée (4 à 6 lignes) sur les 3 points demandés.

## Correction pédagogique

**Q1 (réflexion) :** Si un CDN normalise les URLs en amont, le WAF reçoit déjà un chemin décodé. WAF-NORM-001 (`/.%67it/config`) arriverait déjà comme `/.git/config` → la règle se déclencherait sur le chemin brut, même sans `t:urlDecodeUni`. L'effet de la transformation WAF devient invisible dans ce cas. En revanche, si le CDN ne normalise pas, la transformation WAF est critique.

**Q2 (réflexion) :** Pour détecter WAF-NORM-002 : il faudrait soit appliquer `t:urlDecodeUni` 2 fois, soit une transformation récursive. CRS n'applique pas de décodage récursif par défaut — c'est intentionnel pour éviter les faux positifs sur du contenu légitimement double-encodé.

**Q3 (réflexion) :** Les transformations s'appliquent sur la COPIE pour permettre au WAF d'inspecter le contenu "normalisé" sans modifier la requête transmise. Si le WAF modifiait la requête, cela créerait des effets de bord sur l'application (contenu modifié, signatures cassées).

**Q4 (réflexion) :** Avec `%2e%2e` : `t:normalizePath` agit APRÈS `t:urlDecodeUni`. Le pipeline serait : `%2e%2e` → (urlDecodeUni) → `..` → (normalizePath) → résolu. Le WAF détecterait donc `/public/%2e%2e/admin/secret` comme `/admin/secret`.

**Étape 1 — Q4 (réponse) :** Les règles CRS s'appliquent en phases (1 à 4) : phase 1 (en-têtes de requête), phase 2 (corps de requête), phase 3 (en-têtes de réponse), phase 4 (corps de réponse). Dans chaque phase, les règles sont évaluées par ID croissant. Les transformations sont appliquées par règle, pas globalement.

## Conservation des preuves

Capturer pour chaque étape :
- Configuration WAF active (version CRS, paranoia level, rule_engine).
- Verdict observé pour chaque scénario NORM (ID scénario + verdict).
- Prédiction avant exécution et explication de l'écart éventuel.
- Screenshot ou sortie Studio D5 pour au moins 1 scénario NORM.
- Synthèse rédigée.

Format : `docs/preuves/T-W-05-qualification-YYYYMMDD.md`.

## Retour à l'état initial

```bash
# Restaurer le mode blocage PL1 si modifié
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

- CRS documentation : OWASP CRS GitHub — transformations disponibles (`t:urlDecodeUni`, `t:normalizePath`).
- REF-01 : tableau des 15 scénarios corpus V1, section WAF-NORM-*.
- Contrat D-46 : `GET /api/runs/{a}/compare/{b}`.
- Studio D5 : timeline, `correlation_quality`, graphe causal.
- WAF-NORM-001/002/003 : fichiers YAML dans `docs/scenarios/`.
