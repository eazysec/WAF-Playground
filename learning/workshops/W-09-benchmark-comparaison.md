---
id: W-09
version: "1.0"
status: READY
required_capabilities: [detection]
requires_checkpoint: false
nature: practical
destination_path: /benchmark
destination_label: Benchmark
niveau: 4/5
duree: 90-120 min (estimé)
modalites: [guidée, autonome]
---

# W-09 — Comparaison A/B/C et benchmark multi-WAF

## Objectifs pédagogiques

À l'issue de cet atelier, l'apprenant est capable de :
- Concevoir et exécuter un benchmark comparatif entre ModSecurity et Coraza sur un corpus commun.
- Lire et interpréter le rapport de comparaison D-46 (`GET /api/runs/{a}/compare/{b}`).
- Identifier les différences techniques entre les 2 moteurs (variable paranoia, scoring, audit log).
- Choisir une configuration adaptée à un objectif défini (détection maximale, FP minimal, latence contrainte).
- Formuler les limites du benchmark et les conditions de généralisation.

## Niveau et durée indicative

Niveau 4/5 (avancé). Prérequis : W-07 et W-08 réalisés. Durée : 90 à 120 minutes (estimé, non mesuré en contexte pédagogique).

## Prérequis techniques

- Coraza déployé et qualifié, benchmark disponible dans l'UI.
- Corpus V1 (D-32), 15 scénarios disponibles.
- ModSecurity et Coraza accessibles depuis le dashboard.

## Prérequis pédagogiques

- W-07 réalisé (corrélation, FP/FN).
- W-08 réalisé (exclusions, comparaison runs).
- Rapport D-46 compris dans ses grandes lignes.

## Capacités techniques requises

- `POST /api/campaigns` : lancement campagne ModSecurity et Coraza.
- `GET /api/runs/{a}/compare/{b}` : comparaison D-46.
- `configDiff` : versions moteurs et CRS, différences de configuration effective.
- Benchmark UI : section `/benchmark`.

## Versions et configurations de référence

- Corpus de référence V1 (D-32), 15 scénarios.
- ModSecurity CRS, paranoia level 1.
- Coraza CRS, paranoia level 1.
- Checkpoint factory restauré avant chaque série.
- Profil VM Minimal (conditions standard de référence).

## Interfaces utilisables

- Dashboard WAF Playground, section Benchmark.
- API REST pour lancer les campagnes et récupérer les comparaisons.

## Configuration initiale

1. Vérifier que le Watchdog est HEALTHY.
2. Vérifier que ModSecurity et Coraza sont tous 2 déployés et accessibles.
3. Restaurer le checkpoint factory.
4. Lire la configuration initiale des 2 moteurs avant de commencer (`GET /api/waf/config`).

## Scénarios techniques réutilisés

- Corpus V1 complet (15 scénarios) : BENIGN × 3, AMBIG × 2, NORM × 3, PATH × 2, SQLI × 3, XSS × 2.

## Déroulement pratique

### Étape 1 — Comprendre les différences structurelles (15 min)

Avant de lancer des campagnes, lire `configDiff` pour les 2 moteurs.

Questions :
- Quelle variable CRS gère le paranoia level pour chaque moteur (`tx.paranoia_level` vs `TX.paranoia_level`) ?
- Quelle est la différence entre `coraza.score` et `TX:anomaly_score` ?
- Pourquoi SecAuditLog2 est absent sur Coraza ?
- Ces différences ont-elles un impact sur la comparabilité des métriques ?

### Étape 2 — Runs ModSecurity (série 1 et 3) (20 min)

Protocole alternance :
1. Run ModSecurity (run M1) — corpus complet, PL1, checkpoint factory restauré.
2. (Après étape 3 : run Coraza C1.)
3. Run ModSecurity (run M2) — corpus complet, PL1, checkpoint factory restauré.

Après M1 : noter `recall_det`, `FPR_det`, latences `blocked.p50` dans la section Benchmark.

Question :
- Les 2 runs ModSecurity donnent-ils des métriques identiques ? Quelle variabilité observez-vous ?

### Étape 3 — Runs Coraza (séries 2 et 4) (20 min)

1. Basculer l'adaptateur sur Coraza (ou utiliser le compose Coraza).
2. Restaurer le checkpoint factory.
3. Run Coraza (run C1) — corpus complet, PL1.
4. (Après M2 : run Coraza C2.)

Après C1 : noter les mêmes métriques.

Question :
- Coraza et ModSecurity donnent-ils des verdicts identiques sur tous les scénarios ? Chercher les divergences.

### Étape 4 — Comparaison A/B : M1 vs C1 (20 min)

1. `GET /api/runs/{M1}/compare/{C1}`.
2. Lire : `delta.recall_det`, `delta.FPR_det`, `configDiff`, `comparabilityReasons`.
3. Identifier les scénarios où les verdicts divergent.

Questions :
- `delta.recall_det` est-il proche de 0 ? Une différence significative a-t-elle un sens ?
- Y a-t-il des `comparabilityReasons` listées ? Lesquelles ?
- Sur quels scénarios les moteurs divergent-ils ? Quelle règle CRS est en cause ?

### Étape 5 — Choisir une configuration (15 min)

Situation : un formateur veut maximiser la détection des injections SQL et minimiser les FP sur les modules HTTP et Fichiers.

1. Analyser les métriques des 2 moteurs sur ces scénarios spécifiques.
2. Choisir le moteur et la configuration (PL, exclusions éventuelles) qui satisfait le mieux l'objectif.
3. Documenter la recommandation avec ses limites.

### Étape 6 — Formuler les limites du benchmark (10 min)

Rédiger un paragraphe de 5 lignes maximum :
- Corpus limité (15 scénarios) : types d'attaques couverts vs non couverts.
- 1 profil CRS, 1 configuration : d'autres configurations peuvent donner des résultats différents.
- Conditions VM contrôlées : latences non représentatives d'un trafic réel.
- Facteurs de confusion non neutralisés : différences structurelles moteurs.

## Observations attendues

- ModSecurity et Coraza proches sur recall_det et FPR_det pour les mêmes scénarios.
- Divergences possibles sur certains scénarios (différences d'implémentation CRS, scoring distinct).
- `coraza.score` non comparable à `TX:anomaly_score` : ne pas interpréter les valeurs absolues comme équivalentes.
- Variabilité inter-runs faible sur un corpus contrôlé.

## Questions de réflexion

1. Un moteur avec `recall_det` légèrement supérieur sur 15 scénarios est-il "meilleur" en production ? Pourquoi ?
2. Que signifie `lowSample=true` sur les latences de Coraza en Minimal ? Comment interpréter p99 dans ce cas ?
3. Comment l'alternance des runs (M, C, M, C...) réduit-elle les biais par rapport à un ordre fixe (M, M, M, C, C, C) ?
4. `comparabilityReasons` liste des facteurs de confusion connus. Peut-on toujours les neutraliser ? Lesquels restent structurels ?

## Indices progressifs

- **Indice 1** : Pour trouver les divergences, comparer les `verdicts` scénario par scénario dans la réponse `compare` — chercher les lignes où `verdict_a != verdict_b`.
- **Indice 2** : Si `configDiff` montre des versions CRS différentes entre les 2 moteurs, ajouter ce facteur dans `comparabilityReasons` lors de la documentation.
- **Indice 3** : Pour l'étape 5, filtrer les métriques par type de scénario (SQL, HTTP, fichiers) si l'API le permet. Sinon, les identifier manuellement dans la timeline Studio D5.
- **Indice 4** : Un delta de 2 % sur recall_det avec 15 scénarios correspond à environ 0.3 vrai positif. Ce n'est pas une différence statistiquement significative — le préciser dans les limites.

## Erreurs fréquentes

- Comparer `coraza.score` et `TX:anomaly_score` comme des valeurs équivalentes. Ces scores ne sont pas comparables directement.
- Oublier de restaurer le checkpoint factory entre les runs → état initial non identique → comparaison invalide.
- Conclure qu'un moteur est "globalement supérieur" sur 15 scénarios sans préciser les limites.
- Ne pas documenter les `comparabilityReasons` → conclusions trompeuses.

## Pistes de diagnostic

- Si les métriques Coraza sont toutes `null` : vérifier que l'adaptateur est bien `coraza-crs` et que le watcher est opérationnel.
- Si `configDiff` montre des versions CRS différentes : documenter la différence mais ne pas invalider la comparaison — l'indiquer dans les limites.
- Si les latences sont `lowSample=true` : ne pas interpréter p99. Utiliser p50 uniquement pour la comparaison.

## Critères de réussite

- [ ] `configDiff` lu et différences structurelles identifiées avant les runs.
- [ ] 3 runs ModSecurity + 3 runs Coraza exécutés sur corpus complet (alternance M/C/M/C/M/C).
- [ ] Comparaison D-46 lue pour au moins 1 paire M/C.
- [ ] Au moins 1 divergence de verdict identifiée et expliquée (ou justifiée absente).
- [ ] `comparabilityReasons` documentés.
- [ ] Recommandation de configuration formulée pour le scénario de l'étape 5.
- [ ] Limites du benchmark rédigées (5 lignes max).
- [ ] Réponses aux 4 questions de réflexion formulées.
- [ ] Checkpoint factory restauré à la fin.

## Correction pédagogique

**Q1** : Non. 15 scénarios couvrent un périmètre défini et contrôlé. En production, la distribution des requêtes légitimes et malveillantes est différente, les variantes d'attaques sont plus nombreuses et les contextes applicatifs varient. Un moteur légèrement supérieur sur ces 15 scénarios peut être moins pertinent sur un autre corpus.

**Q2** : `lowSample=true` indique que l'échantillon de latences est insuffisant pour p95 et p99 fiables. Avec peu de requêtes bloquées, p99 est dominé par des outliers. Dans ce cas, comparer p50 uniquement entre les 2 moteurs, et noter explicitement l'incertitude de p99.

**Q3** : L'alternance réduit les biais d'ordre : si la VM est légèrement plus chargée en début de série (JIT, cache froid), un ordre fixe M/C favoriserait systématiquement le moteur passé en second. L'alternance distribue ces effets sur les 2 moteurs.

**Q4** : Certains facteurs sont neutralisables par protocole (état initial via checkpoint factory, même corpus). D'autres sont structurels et ne peuvent pas être neutralisés : différences d'implémentation CRS, moteur Go vs C, absence de SecAuditLog2 sur Coraza, scoring non comparable. Ces facteurs structurels doivent être documentés dans `comparabilityReasons` mais ne rendent pas la comparaison invalide — ils la contextualisent.

## Architecture et différences structurelles : Coraza vs ModSecurity

Cette section explique les différences observables entre les 2 moteurs et leurs causes racines.
Elle complète `configDiff` et `comparabilityReasons` vus à l'étape 1.

### Coraza : bibliothèque Go intégrable

Coraza est une réécriture complète de ModSecurity en Go. Ce n'est pas un module chargé
dynamiquement dans un serveur web : c'est une bibliothèque embarquée. Chaque requête HTTP
crée une **transaction** (`waf.NewTransaction()`) gérée en mémoire Go, thread-safe, indépendante.

```
Requête HTTP → nginx → module coraza-nginx → NewTransaction() → ProcessURI() →
ProcessRequestHeaders() → WriteRequestBody() → ProcessRequestBody() → verdict
```

ModSecurity 3.x (libmodsecurity3) est un module C dynamique chargé dans nginx. La transaction
est un objet C++ alloué à chaque requête dans le processus nginx.

| Aspect | Coraza (Go) | ModSecurity 3.x (C) |
|--------|------------|---------------------|
| **Type** | Bibliothèque Go intégrable | Module C dynamique (nginx) |
| **Transactions** | Thread-safe, Go runtime | Object C++, processus nginx |
| **Moteur regex** | RE2 (Go stdlib) | PCRE (Perl Compatible) |
| **Logging audit** | JSON events (D-37) | SecAuditLog2 (format multi-section) |
| **Score d'anomalie** | `coraza.score` (propriétaire) | `TX:anomaly_score` (propriétaire) |
| **Compatibilité SecLang** | ~95 % des directives CRS | Référence d'implémentation |

### Moteur regex : RE2 vs PCRE — différence observable

**C'est la différence la plus structurelle.** ModSecurity utilise PCRE, qui supporte les
lookaheads, lookbehinds et backreferences. Coraza (Go) utilise RE2, qui ne supporte pas
ces constructions avancées.

OWASP CRS 4.x essaie d'éviter PCRE-only pour maintenir la compatibilité Coraza, mais des
règles à haute paranoïa (PL3/PL4) peuvent contenir des patterns PCRE-only. Si une règle
utilise un lookahead (`(?=...)`), le comportement peut diverger.

**Observation dans W-09 :** si une divergence de verdict apparaît sur un scénario précis,
vérifier si la règle CRS déclenchante utilise des lookaheads. C'est une cause possible de
différence réelle (pas une erreur de configuration).

### Logging : formats non interchangeables

| Format | ModSecurity | Coraza |
|--------|------------|--------|
| SecAuditLog2 | Présent (format Apache multi-section A-K) | **Absent** |
| JSON events | Via collecteur WAF Playground (D-37) | Via collecteur WAF Playground (D-37) |
| Champs disponibles | `TX:anomaly_score`, rule ID, message | `coraza.score`, rule ID, message |
| SecAuditLogParts | Configurable (A B C D E F H I J K Z) | Non applicable |

L'absence de SecAuditLog2 sur Coraza n'est pas un bug : Coraza implémente son propre format
de logging JSON. Les 2 formats ne sont pas interchangeables — ne pas les comparer champ à champ.

### SecLang : directives non supportées par Coraza

Coraza implémente la quasi-totalité de SecLang, mais certaines directives ModSecurity sont
absentes ou ont un comportement légèrement différent :

| Directive | ModSecurity | Coraza |
|-----------|------------|--------|
| `SecAuditLog2` | Supporté | **Non supporté** |
| `SecAuditLogParts` | Supporté | Non applicable |
| `SecGeoLookupDb` | Supporté | Non supporté (pas de GeoIP natif) |
| `SecCollectionTimeout` | Supporté | Non garanti selon l'implémentation |
| `@rx` avec PCRE avancé | Supporté | Limité à RE2 |

CRS 4.x est testé sur les 2 moteurs et vise la compatibilité. Les différences de comportement
apparaissent surtout à PL3/PL4 ou sur des règles utilisant des variables peu communes.

### Implications pour l'interprétation du benchmark

1. **`coraza.score` ≠ `TX:anomaly_score`** : les 2 valeurs représentent le même concept
   (score d'anomalie CRS) mais sont calculées par des implémentations différentes et ne
   sont pas comparables numériquement.
2. **SecAuditLog2 absent** : la section "audit log" de Coraza dans `configDiff` sera vide
   ou référencera le collecteur JSON — ce n'est pas une erreur.
3. **Divergences RE2/PCRE** : si un scénario donne un verdict différent entre les 2 moteurs,
   la règle déclenchante mérite d'être inspectée pour des patterns PCRE avancés.
4. **Latences** : Coraza (Go runtime) peut avoir un profil de latence différent de ModSecurity
   (C module) sur la même VM. Sur un corpus de 15 scénarios, ces différences sont dans le
   bruit statistique — `lowSample=true` peut apparaître plus souvent sur Coraza.

## Références techniques

- Contrat D-46 : `GET /api/runs/{a}/compare/{b}`, `configDiff`, `comparabilityReasons`.
- Différences Coraza vs ModSecurity (D-14) : `tx.paranoia_level` vs `TX.paranoia_level`, `coraza.score` vs `TX:anomaly_score`, SecAuditLog2 absent.
- Benchmark UI : section `/benchmark`, MetricRow (recall_det, FPR_det, latences).
- Watcher D-47 Alt-C : rechargement Coraza et ModSecurity sans recréation de conteneur.
- Corpus V1 (D-32) : 15 scénarios validés humainement.
- Coraza GitHub : transactions thread-safe, `waf.NewTransaction()`, `ProcessRequestBody()`.
- RE2 (Go) vs PCRE : différences de support des lookaheads et backreferences.

## Conservation des preuves

Conserver :
- IDs des 6 runs (M1, C1, M2, C2, M3, C3).
- Extrait JSON de la comparaison `compare` (delta, configDiff, comparabilityReasons).
- Recommandation de configuration documentée.
- Paragraphe de limites rédigé.
- Screenshot Benchmark UI montrant les métriques des 2 moteurs.

## Retour à l'état initial

1. Restaurer checkpoint factory.
2. Vérifier `GET /api/checkpoints/env` → `status=healthy`.

