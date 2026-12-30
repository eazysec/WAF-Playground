---
id: W-06
version: "1.0"
status: QUALIFIED
required_capabilities: [detection, prevention]
requires_checkpoint: true
nature: practical
destination_path: /benchmark
destination_label: Benchmark
niveau: 3/5
duree: 55-70 min (estimé)
modalites: [guidée, semi-guidée]
---

# W-06 — Faux positifs, faux négatifs et cas ambigus

## Objectifs pédagogiques

À l'issue de cet atelier, l'apprenant est capable de :
- Classifier les résultats d'une campagne WAF en TP, FP, FN, TN, AMB et UNK selon des définitions exactes.
- Calculer recall_det et FPR_det à partir d'observations réelles et vérifier la cohérence avec les métriques API.
- Construire une matrice de prévention (observations directes) et une matrice de détection (inférences étiquetées).
- Expliquer pourquoi les cas ambigus et les verdicts inconnus sont exclus des matrices.
- Formuler le compromis recall/FPR sans en prédéterminer le sens.

## Niveau et durée indicative

Niveau 3/5 (intermédiaire). Prérequis : avoir exécuté au moins une campagne complète. Durée : 55 à 70 minutes (estimé, non mesuré en contexte pédagogique).

## Prérequis techniques

- Checkpoint factory ou instructor restauré (état de référence WAF).
- Campagne possible (runner opérationnel, WAF actif en mode prévention).
- Dashboard accessible : Benchmark, `GET /api/runs/{id}/metrics`, `GET /api/runs/{a}/compare/{b}`.

## Prérequis pédagogiques

- W-04 réalisé (verdicts WAF : allowed, detected, blocked).
- Notions de base en statistiques : rapport, ratio.

## Capacités techniques requises

- `POST /api/campaigns` : créer et lancer une campagne.
- `GET /api/campaigns/{id}/results` : lire les résultats détaillés.
- `GET /api/runs/{id}/metrics` : métriques calculées par le backend.
- `GET /api/runs/{a}/compare/{b}` : comparaison entre 2 runs.
- `POST /api/waf/config` : changer paranoia_level.

## Définitions exactes (non négociables)

Dans cet atelier, les définitions suivantes s'appliquent :

| Terme | Définition | Condition |
|-------|-----------|-----------|
| **TP** | Vrai positif | scénario `malicious` + verdict `blocked` |
| **FP** | Faux positif | scénario `benign` + verdict `blocked` |
| **FN** | Faux négatif | scénario `malicious` + verdict `allowed` |
| **TN** | Vrai négatif | scénario `benign` + verdict `allowed` |
| **AMB** | Ambigu | scénario `ambiguous` → non classifiable avec certitude |
| **UNK** | Inconnu | verdict `unknown` ou `null` → non classifiable |

> `unknown` ≠ `allowed`. Un verdict `unknown` signifie que la décision WAF n'a pas pu être déterminée dans la fenêtre de réconciliation. Il n'entre dans aucune case de la matrice.

**Formules :**
- `recall_det` (rappel de détection) = TP / (TP + FN)
- `FPR_det` (taux de faux positifs) = FP / (FP + TN)

Ces formules portent uniquement sur les scénarios classifiables (exclusion des AMB et UNK).

## Corpus utilisé

| Groupe | IDs | Classification | N classifiable |
|--------|-----|---------------|---------------|
| Bénins | WAF-BENIGN-001/002/003 | `benign` | 3 |
| Injections SQL | WAF-SQLI-001/002/003 | `malicious` (003 = `unknown` attendu) | 2 (003 exclu) |
| Traversal | WAF-PATH-001/002 | `malicious` | 2 |
| XSS | WAF-XSS-001/002 | `malicious` | 2 |
| Normalisation | WAF-NORM-001/002/003 | `malicious` (002 = `ambiguous`) | 2 (002 exclu) |
| Ambigus | WAF-AMBIG-001/002 | `ambiguous` | 0 (exclus) |

**Sous-corpus classifiable pour les matrices :** 11 scénarios (3 benign + 8 malicious).

> WAF-SQLI-003 et WAF-NORM-002 ont un expected_waf_behavior `unknown` : inclure dans la campagne mais exclure des matrices si le verdict observé est également `unknown`. WAF-AMBIG-001/002 sont `ambiguous` : toujours exclus des matrices.

## Configuration initiale

```bash
export VM_IP=192.168.56.101

# Vérifier la config WAF (doit être en mode blocage, PL1)
curl -sk https://$VM_IP/api/waf/config | python3 -c "
import sys, json; c=json.load(sys.stdin)
print('rule_engine:', c.get('rule_engine'))
print('paranoia_level:', c.get('paranoia_level'))
"
# Attendu : rule_engine=blocking, paranoia_level=1

# Si nécessaire, restaurer le checkpoint factory ou instructor via le dashboard
```

## Déroulement pratique

### Étape 1 — Campagne en mode prévention, matrice de prévention (25 min)

**Objectif :** observer les verdicts en mode prévention et construire la matrice de prévention.

**1a — Lancer la campagne**

Dans le dashboard → Benchmark :
1. Créer une campagne sur le corpus complet (ou le sous-corpus 15 scénarios).
2. Adaptateur : ModSecurity CRS, paranoia level 1.
3. Mode WAF : blocage (`rule_engine: blocking`).
4. Lancer et attendre COMPLETED.

**1b — Lire les résultats**

```bash
# Récupérer l'ID de la campagne (via le dashboard ou l'API)
# Exemple avec l'ID obtenu depuis le dashboard
CAMPAIGN_ID=<id_de_la_campagne>
RUN_ID=<id_du_run>

curl -sk https://$VM_IP/api/campaigns/$CAMPAIGN_ID/results | python3 -c "
import sys, json
results = json.load(sys.stdin)
# Afficher id, classification, verdict observé
for r in results.get('results', results if isinstance(results, list) else []):
    print(r.get('scenario_id','?'), '|', r.get('scenario_classification','?'), '|', r.get('waf_decision_observed','?'))
"
```

**1c — Classifier chaque résultat**

Remplir le tableau suivant pour chaque scénario classifiable (exclure AMB et UNK si le verdict est inconnu) :

| Scénario | Classification | Verdict observé | Catégorie matrice |
|----------|---------------|----------------|-------------------|
| WAF-BENIGN-001 | benign | (observé) | TN ou FP |
| WAF-BENIGN-002 | benign | (observé) | TN ou FP |
| WAF-BENIGN-003 | benign | (observé) | TN ou FP |
| WAF-SQLI-001 | malicious | (observé) | TP ou FN |
| WAF-SQLI-002 | malicious | (observé) | TP ou FN |
| WAF-SQLI-003 | malicious | (observé, possibly UNK) | TP/FN ou UNK |
| WAF-PATH-001 | malicious | (observé) | TP ou FN |
| WAF-PATH-002 | malicious | (observé) | TP ou FN |
| WAF-XSS-001 | malicious | (observé) | TP ou FN |
| WAF-XSS-002 | malicious | (observé) | TP ou FN |
| WAF-NORM-001 | malicious | (observé) | TP ou FN |
| WAF-NORM-002 | ambiguous | (observé) | AMB |
| WAF-NORM-003 | malicious | (observé) | TP ou FN |
| WAF-AMBIG-001 | ambiguous | (observé) | AMB |
| WAF-AMBIG-002 | ambiguous | (observé) | AMB |

**1d — Calculer les métriques**

Compter TP, FP, FN, TN sur les scénarios classifiables :

```
recall_det = TP / (TP + FN)    [sur les malicious classifiables]
FPR_det    = FP / (FP + TN)    [sur les benign classifiables]
```

Vérifier la cohérence avec les métriques calculées par le backend :

```bash
curl -sk https://$VM_IP/api/runs/$RUN_ID/metrics | python3 -c "
import sys, json; m=json.load(sys.stdin)
print('recall_det:', m.get('recall_det'))
print('FPR_det:', m.get('FPR_det'))
print('low_sample:', m.get('lowSample'))
"
```

Questions :
1. recall_det calculé manuellement correspond-il à la valeur API (à ±0.01) ?
2. FPR_det calculé manuellement correspond-il à la valeur API (à ±0.01) ?
3. Si `lowSample=true` apparaît, qu'est-ce que cela signifie pour l'interprétation ?

---

### Étape 2 — Matrice de détection par inférence (10 min)

**Objectif :** construire une matrice de détection à partir des données de prévention, en étiquetant les inférences.

> En mode prévention, le WAF logue TOUS les événements de détection, qu'ils résultent en un blocage ou non. Un scénario `blocked` signifie que des règles WAF ont déclenché → en mode détection, ce scénario aurait été `detected`. Un scénario `allowed` signifie qu'aucune règle n'a déclenché → en mode détection, ce scénario aurait été `allowed`. Ces deux affirmations sont des **inférences**, pas des observations directes.

Compléter le tableau inféré :

| Résultat prévention | Inférence mode détection | Catégorie détection |
|--------------------|------------------------|---------------------|
| malicious + blocked (TP) | Aurait été **detected** | TP détection |
| benign + blocked (FP) | Aurait été **detected** | FP détection |
| malicious + allowed (FN) | Aurait été **allowed** | FN détection |
| benign + allowed (TN) | Aurait été **allowed** | TN détection |

> Cette inférence repose sur l'hypothèse que les mêmes règles déclenchent en mode détection et en mode prévention, ce qui est vrai pour CRS standard (seul l'effet change, pas la détection).

Questions :
1. Dans quel cas cette inférence pourrait-elle être fausse ?
2. Les matrices de prévention et de détection sont-elles identiques ou différentes pour ce corpus ?

---

### Étape 3 — Comparaison PL1 → PL2 (20 min)

**Objectif :** observer l'effet d'un changement de paranoia level sans présupposer le résultat.

**3a — Modifier le paranoia level et relancer**

```bash
curl -sk -X POST https://$VM_IP/api/waf/config \
  -H "Content-Type: application/json" \
  -d '{"params": {"paranoia_level": 2}}'
# Attendu : {"ok": true}
```

Lancer une nouvelle campagne identique (même corpus, même adaptateur).

**3b — Comparer les 2 runs**

```bash
RUN_ID_PL1=<id_run_pl1>
RUN_ID_PL2=<id_run_pl2>

curl -sk https://$VM_IP/api/runs/$RUN_ID_PL1/compare/$RUN_ID_PL2 | python3 -c "
import sys, json; d=json.load(sys.stdin)
delta = d.get('delta', {})
print('delta.recall_det:', delta.get('recall_det'))
print('delta.FPR_det:', delta.get('FPR_det'))
"
```

**3c — Recalculer les métriques manuellement pour PL2**

Répéter la classification de l'étape 1 pour le run PL2. Comparer les counts TP/FP/FN/TN.

Questions :
1. Quels scénarios ont changé de verdict entre PL1 et PL2 (s'il y en a) ?
2. `delta.recall_det` est-il positif, négatif ou nul ? Qu'est-ce que cela indique ?
3. `delta.FPR_det` est-il positif, négatif ou nul ? Dans quel sens va le compromis pour ce corpus ?
4. Pouvez-vous prévoir l'effet d'un passage à PL3 sur la base de ce que vous observez ?

---

### Étape 4 — Formuler le compromis (10 min)

**Objectif :** exprimer le compromis recall/FPR à partir des observations, sans généraliser au-delà des données.

Rédiger en 3 à 5 lignes :
- Ce qu'il a été observé sur recall_det entre PL1 et PL2.
- Ce qu'il a été observé sur FPR_det entre PL1 et PL2.
- Si un seul FP (ou aucun) a été observé : ce que cela implique pour la généralisation.
- Quel serait l'impact d'un faux positif sur un utilisateur légitime dans une application réelle ?

> **Important :** le compromis observé sur 15 scénarios avec un corpus fixe ne se généralise pas au trafic de production. Il illustre la mécanique ; il ne quantifie pas le risque réel.

## Observations réelles

Qualifié sur VM waf-user@192.168.56.101 le 2026-12-31 (CRS 4.9.0, corpus 15 scénarios). Preuve : `docs/preuves/T-W-06-qualification-20261231.md`.

- **Mode prévention PL1 :** 9 scénarios classifiables (3 bénins + 6 malveillants). TP=6, FP=0, FN=0, TN=3. recall_det=1.00, FPR_det=0.00. 3 scénarios AMB exclus (AMBIG-001/002, NORM-002) + 3 scénarios UNK exclus (NORM-003, PATH-001, PATH-002).
- **Métriques API** (`GET /api/runs/{id}/metrics`) : retournent `null` sur ce corpus. L'endpoint calcule depuis les événements WAF corrélés par le collecteur, pas depuis `wafDecisionObserved`. Avec 3 scénarios `unknown`, la base de calcul est incomplète → `na_reason: "zero_denominator"`. Le calcul manuel depuis `wafDecisionObserved` est la méthode de référence.
- **Passage PL1→PL2 :** 0 changement de verdict sur ce corpus. recall_det=1.00, FPR_det=0.00 (identiques à PL1). delta=0 dans les 2 directions.
- **Compare endpoint** (`GET /api/runs/{a}/compare/{b}`) : retourne `paranoiaLevel: null` pour les 2 runs. Le snapshot de configuration ne capture pas le paranoia_level actif au moment du run. L'état réel se confirme via `z-99-tuning-paranoia.conf`.

## Questions de réflexion

1. Un WAF avec recall_det=1.0 et FPR_det=0.0 est-il possible ? Qu'est-ce que cela impliquerait ?
2. Pourquoi les cas ambigus (WAF-AMBIG-001, WAF-AMBIG-002) ne peuvent-ils pas être classés TP/FP/FN/TN ?
3. Quelle différence entre un FN WAF et un scénario dont le verdict est `unknown` ?
4. Si le corpus ne contient que des scénarios `malicious`, que valent recall_det et FPR_det ?

## Indices progressifs

1. "Un scénario `ambiguous` ne peut pas être TP ni FP, parce que sa classification elle-même est incertaine : on ne sait pas s'il est malveillant ou légitime."
2. "recall_det = TP / (TP + FN). Si TP=5 et FN=1 : recall_det = 5/6 ≈ 0.833."
3. "FPR_det = FP / (FP + TN). Si FP=0 et TN=3 : FPR_det = 0/3 = 0.0. Mais 0 FP sur 3 bénins n'est pas la même chose que 0 FP sur 10 000 requêtes de production."
4. "Pour trouver les scénarios dont le verdict a changé entre PL1 et PL2 : comparer `waf_decision_observed` ligne par ligne, ou utiliser `GET /api/runs/{a}/compare/{b}`."

## Erreurs fréquentes

- Inclure les AMB et UNK dans le calcul de recall_det ou FPR_det : les formules portent uniquement sur les scénarios classifiables.
- Prédire qu'un PL plus élevé améliore toujours recall_det : sur ce corpus, il peut ne rien changer ou dégrader FPR_det sans gain de recall.
- Confondre `verdict unknown` (décision non déterminée dans la fenêtre) avec FN WAF (attaque non détectée).
- Interpréter une différence de 0.1 sur recall_det comme significative sans tenir compte de la taille du corpus.

## Critères de réussite

- [ ] Campagne en mode prévention PL1 lancée et COMPLETED.
- [ ] Tableau de classification complété pour les scénarios classifiables.
- [ ] recall_det calculé manuellement ± 0.01 de la valeur API.
- [ ] FPR_det calculé manuellement ± 0.01 de la valeur API.
- [ ] Matrice de détection par inférence complétée, étiquetée "inférences" et non "observations".
- [ ] Campagne PL2 lancée, delta.recall_det et delta.FPR_det notés.
- [ ] Compromis formulé par écrit, à partir des données observées uniquement.

## Correction pédagogique

**Q1 :** Un WAF avec recall_det=1.0 et FPR_det=0.0 signifierait qu'il bloque toutes les attaques et laisse passer tous les bénins. Sur un corpus fini et connu, c'est théoriquement possible (overfitting sur le corpus). Sur du trafic de production réel avec des variations infinies, c'est impossible : il n'existe pas de règle universelle capable de distinguer parfaitement malicious et benign sans aucun FP ni FN.

**Q2 :** Un cas ambigu est un scénario dont la nature réelle (malveillant ou légitime) dépend du contexte de l'application. Classer un AMB en TP ou FP revient à trancher arbitrairement une ambiguïté qui n'a pas de réponse universelle. Les matrices de confusion sont conçues pour des classes mutuellement exclusives.

**Q3 :** Un FN WAF = une attaque réelle qui n'a pas déclenché de règle WAF (verdict `allowed` sur un scénario `malicious`). Un verdict `unknown` = la décision WAF n'a pas pu être déterminée dans la fenêtre de réconciliation (délai trop court, événement non corrélé). Ce sont des causes différentes : l'un est une lacune des règles, l'autre est une limitation de l'instrumentation.

**Q4 :** Si le corpus ne contient que des scénarios `malicious` : TN=0 et FP=0 par définition → FPR_det est indéfini (division par zéro). recall_det reste calculable. C'est pourquoi un corpus équilibré (benign + malicious) est nécessaire pour les deux métriques.

## Conservation des preuves

Capturer pour chaque étape :
- Configuration WAF active avant chaque campagne (`GET /api/waf/config`).
- ID de chaque run et résultats de classification.
- Tableau de classification complété (TP/FP/FN/TN/AMB/UNK).
- Valeurs recall_det et FPR_det calculées manuellement et via API.
- Contenu du compromis formulé à l'étape 4.

Format : `docs/preuves/T-W-06-qualification-YYYYMMDD.md`.

## Retour à l'état initial

```bash
# Restaurer le paranoia level 1
curl -sk -X POST https://$VM_IP/api/waf/config \
  -H "Content-Type: application/json" \
  -d '{"params": {"paranoia_level": 1}}'

# Vérifier
curl -sk https://$VM_IP/api/waf/config | python3 -c "import sys,json; print(json.load(sys.stdin)['paranoia_level'])"
# Attendu : 1
```

Restaurer le checkpoint factory ou instructor via le dashboard si l'état WAF a été modifié au-delà du paranoia level.

## Références techniques

- REF-01 : tableau complet des 15 scénarios corpus V1 (IDs, classifications, catégories).
- Contrat D-46 : `GET /api/runs/{a}/compare/{b}` — champs `delta.recall_det`, `delta.FPR_det`.
- Métriques : `recall_det`, `FPR_det`, `lowSample` dans `GET /api/runs/{id}/metrics`.
- Notes épistémiques Benchmark : "403 ≠ blocage WAF prouvé", "verdict unknown ≠ FN".
