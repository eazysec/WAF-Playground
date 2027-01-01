---
id: W-08
version: "2.0"
status: READY
required_capabilities: [prevention]
requires_checkpoint: true
nature: practical
destination_path: /rule-lab
destination_label: Rule Lab
niveau: 3/5
duree: 60-90 min (estimé)
modalites: [guidée, semi-guidée]
---

# W-08 — Configuration, exclusions et tuning : éliminer un faux positif sans introduire de faux négatif

## Objectifs pédagogiques

À l'issue de cet atelier, l'apprenant est capable de :
- Appliquer une exclusion de règle CRS ciblée pour supprimer un faux positif identifié.
- Vérifier que l'exclusion ne réduit pas la détection des attaques correspondantes (absence de FN introduit).
- Utiliser le cycle complet de tuning : changement → snapshot → rejeu → comparaison → rollback si nécessaire.
- Lire et interpréter le delta `recall_det` et `FPR_det` entre 2 configurations.
- Documenter une décision de tuning avec sa justification.

## Niveau et durée indicative

Niveau 3/5 (intermédiaire). Prérequis : W-07 réalisé (FP identifié). Durée : 60 à 90 minutes (estimé, non mesuré en contexte pédagogique).

## Prérequis techniques

- Rule Lab opérationnel (paranoia level, exclusions, audit_engine, snapshot, rollback).
- Diagnostic FP disponible (W-07 ou fourni par le formateur) : ID règle CRS + scénario.
- Run COMPLETED de référence (PL1) disponible pour comparaison.

## Prérequis pédagogiques

- W-07 réalisé ou diagnostic FP fourni (ID règle, scénario déclencheur).
- Notions d'exclusion CRS connues (ou expliquées en introduction).

## Capacités techniques requises

- `POST /api/waf/config` : changement paranoia level, exclusions, audit_engine — crée automatiquement un snapshot APPLIED avant application.
- `GET /api/waf/config/snapshots` : liste des snapshots.
- `POST /api/waf/rollback` : restauration snapshot (toutes dimensions sauf audit_engine sur snapshots antérieurs à la fonctionnalité d'audit — voir limitation ci-dessous).
- `GET /api/runs/{a}/compare/{b}` : comparaison runs (accessible via RunSelector onglet "Comparaison libre").
- HTTP Playground (`/investigation?tab=playground`) : envoi de requêtes réelles vers le WAF, observation des `waf_events` retournés.

## Versions et configurations de référence

- Corpus de référence V1 (D-32), 15 scénarios.
- Adaptateur ModSecurity CRS, paranoia level 1.
- Checkpoint factory restauré avant l'atelier.

## Note préliminaire — audit_engine et collecte

Le Rule Lab permet de configurer le mode d'audit du WAF (`audit_engine`). Ce mode influe sur quelles transactions sont journalisées et donc sur les événements disponibles pour le Benchmark.

| Mode | Ce qui est inscrit |
|------|-------------------|
| `Off` | Aucune transaction. Aucun événement WAF transmis via ce canal. |
| `RelevantOnly` | Transactions bloquées et codes 4xx/5xx hors 404 (selon critères CRS). Les requêtes bénignes passantes ne sont pas inscrites. |
| `On` | Toutes les transactions. Les entrées avec `messages=[]` permettent d'estimer le taux de faux positifs (`not_detected`). |

**Pour mesurer le FPR_det, audit_engine doit être `On`.** Comparer 2 runs réalisés sous des modes d'audit différents donnera des métriques hétérogènes — le Rule Lab l'indique par un avertissement non bloquant.

## Les 4 niveaux de précision d'une exclusion

Toutes les exclusions ne se valent pas. Plus une exclusion est large, plus elle risque de masquer de vraies attaques sur d'autres requêtes. Le tableau ci-dessous ordonne les 4 approches du moins précis au plus précis.

| Niveau | Approche | Syntaxe ModSecurity | Portée | Risque FN |
|--------|----------|---------------------|--------|-----------|
| 1 — Global | Désactiver toute la règle | `SecRuleRemoveById 942100` | Toutes les requêtes, toutes les routes | Élevé : aucune requête ne sera plus filtrée par cette règle |
| 2 — Variable | Exclure un paramètre d'une règle | `SecRuleRemoveTargetById 942100 "ARGS:username"` | La règle s'applique toujours, sauf sur ce paramètre spécifique | Moyen : les autres paramètres restent inspectés |
| 3 — URL | Exclure pour une route spécifique | `SecRule REQUEST_URI "@beginsWith /api/safe" "ctl:ruleRemoveById=942100"` | La règle est désactivée seulement sur ce chemin | Faible : les autres routes restent protégées |
| 4 — Conditionnel | Exclure par combinaison de critères | `SecRule REQUEST_URI "@beginsWith /api/safe" "chain"` + `SecRule REQUEST_METHOD "@streq POST" "ctl:ruleRemoveById=942100"` | La règle est désactivée uniquement si toutes les conditions sont réunies | Très faible : exclusion chirurgicale |

**Vérification systématique après exclusion :** quel que soit le niveau choisi, relancer le corpus complet et vérifier que `delta.recall_det >= 0` (aucun FN introduit). Une exclusion de niveau 3 ou 4 peut encore masquer de vraies attaques si l'URL ou les conditions choisies sont trop larges.

**Disponibilité dans ce lab :**
- Le Rule Lab (UI) supporte uniquement l'exclusion par ID numérique (niveau 1). C'est l'approche la plus simple, mais aussi la plus large.
- Les niveaux 2, 3 et 4 requièrent un `custom_fragment` dans le Rule Lab (section "Règles personnalisées"), avec des `SecRule` en syntaxe complète. Les IDs personnalisés doivent rester dans la plage 1-8999.

---

## Interfaces utilisables

- Rule Lab (`/rule-lab`).
- HTTP Playground (`/investigation?tab=playground`) : test comportemental sur requête réelle.
- Benchmark (`/benchmark`) onglet "Comparaison libre" via RunSelector.
- Logs natifs du conteneur WAF (`docker logs <conteneur-modsec>`) : vérification indépendante du pipeline de collecte.

## Configuration initiale

1. Vérifier que le Watchdog est HEALTHY.
2. Restaurer le checkpoint factory.
3. Identifier l'ID de règle CRS à exclure (depuis W-07 ou fourni).
4. Vérifier que `audit_engine=On` dans le Rule Lab (nécessaire pour collecter les données de faux positifs).
5. Lancer un run de référence (PL1, 0 exclusion) et noter l'ID du run.

## Scénarios techniques réutilisés

- Corpus V1 complet (15 scénarios). Note : WAF-NORM-* = bypass par encodage/normalisation. Les injections SQL sont WAF-SQLI-*.
- Scénario incluant la requête déclenchant le FP (identifié en W-07).

## Déroulement pratique

### Étape 1 — Contrôle positif : confirmer le déclenchement de la règle (5 min)

Avant d'exclure une règle, vérifier qu'elle se déclenche réellement sur la requête ciblée.

1. Dans HTTP Playground (`/investigation?tab=playground`), envoyer une requête correspondant au FP identifié.
2. Vérifier que `waf_events` retourne l'ID de règle attendu.
3. Confirmer dans les logs natifs : `docker logs <conteneur-modsec> | grep <ID_règle>` — la même règle doit apparaître.

**Pourquoi c'est nécessaire** : Playground et Benchmark puisent dans le même pipeline de collecte (NormalizedEvent). Les logs natifs constituent une source indépendante. Si les 2 concordent, le déclenchement est confirmé.

Questions :
- La règle s'est-elle déclenchée dans les logs ET dans les `waf_events` ? Concordent-ils ?
- Quel est le statut de détection retourné (`detected`, `blocked`) ?

### Étape 2 — Appliquer l'exclusion (10 min)

1. Dans le Rule Lab, ajouter l'exclusion : ID règle identifié en W-07.
2. Cliquer "Appliquer". Le backend crée automatiquement un snapshot avant d'appliquer la modification.
3. Vérifier que le panneau "Configuration effective" passe en `✓ Synchronisée` (in_sync=true).
4. Vérifier que `GET /api/waf/config` retourne l'exclusion dans `exclusions[]`.

**Navigation post-Apply** : des liens vers le HTTP Playground et les Campagnes s'affichent sous le bouton Appliquer.

Questions :
- L'exclusion est-elle globale (toutes les requêtes) ou limitée à un contexte (URL, méthode) ?
- Quelle est la différence entre exclure une règle et la désactiver ?

### Étape 3 — Vérification comportementale native (5 min)

1. Dans HTTP Playground, renvoyer la même requête qu'en étape 1.
2. Vérifier que la règle est absente de `waf_events` (ou que la requête n'est plus bloquée).
3. Confirmer dans les logs natifs : `docker logs <conteneur-modsec> | grep <ID_règle>` — l'entrée ne doit plus apparaître pour cette requête.

Si Playground indique "non détecté" et les logs natifs confirment l'absence : l'exclusion est effective.

### Étape 4 — Rejeu et comparaison (20 min)

1. Lancer un run sur le corpus complet avec l'exclusion active. Noter l'ID du run.
2. Dans Benchmark (`/benchmark`), ouvrir RunSelector (bouton "Sélectionner une analyse"), onglet "Comparaison libre".
3. Sélectionner le run de référence (Run A) et le run avec exclusion (Run B). Cliquer "Comparer".
4. Analyser le delta : `recall_det` (détection), `FPR_det` (faux positifs).
5. Vérifier la section "Configuration comparée" : l'exclusion ajoutée doit apparaître dans "Exclusions ajoutées (dans B, absentes de A)".

Questions :
- `delta.recall_det` est-il négatif, nul ou positif ? Qu'est-ce que cela signifie ?
- `delta.FPR_det` a-t-il diminué ? De combien ?
- Y a-t-il des scénarios où le WAF ne bloque plus quelque chose qu'il bloquait avant ?

### Étape 5 — Décider et documenter (15 min)

Critère de réussite de l'exclusion :
- `delta.FPR_det < 0` (moins de FP) ET `delta.recall_det >= 0` (pas de FN introduit) → exclusion valide.
- Si `delta.recall_det < 0` : l'exclusion masque de vraies attaques → invalide, rollback requis.

1. Documenter la décision en 3 lignes :
   - Règle exclue + justification.
   - Delta FP et FN observés.
   - Verdict : accepté / rejeté.

2. Si rejet : cliquer "Rollback" dans le Rule Lab. Vérifier que le panneau "Configuration effective" repasse en synchronisé.
3. Vérifier comportementalement après rollback : renvoyer la requête dans HTTP Playground → la règle doit à nouveau apparaître dans `waf_events` ET dans les logs natifs.

**Limitation rollback** : si le snapshot de référence a été créé avant l'ajout du champ `audit_engine` dans la plateforme (snapshots anciens), le rollback ne restaure pas ce champ. La valeur courante d'`audit_engine` est conservée telle quelle. Ce n'est pas une restauration incomplète sur les snapshots récents.

### Étape 6 (optionnel) — Ajustement du paranoia level (10 min)

1. Passer PL de 1 à 2 (sans exclusion, depuis checkpoint factory).
2. Relancer un run. Comparer avec PL1 via RunSelector "Comparaison libre".
3. Observer le compromis détection/FP.

Question :
- Entre l'exclusion ciblée (étape 2) et la réduction du PL (étape 6), quelle approche préserve le mieux la détection ?

## Observations attendues

- Exclusion correctement appliquée : FPR_det baisse, recall_det stable ou légèrement affecté.
- Exclusion trop large : recall_det baisse (FN introduits) → rollback.
- Snapshot + rollback : configuration revenue à l'état avant Apply, vérifiable comportementalement (Playground + logs natifs).
- Section "Configuration comparée" dans Benchmark : exclusion visible dans "Exclusions ajoutées".

## Questions de réflexion

1. Quelle est la limite d'une exclusion de règle par ID seul (sans contexte URL/méthode) ?
2. Comment déterminer qu'une exclusion est acceptable en production (environnement non contrôlé) ?
3. `lowSample=true` dans les métriques de latence — qu'est-ce que cela indique sur la fiabilité de la mesure ?
4. Dans quel cas préfère-t-on une réduction du PL à une exclusion ciblée ?
5. Playground et Benchmark proviennent du même pipeline de collecte. Quel avantage apporte la vérification dans les logs natifs ?

## Indices progressifs

- **Indice 1** : Si `delta.recall_det` est négatif, l'exclusion a masqué de vraies attaques. L'ID de règle exclu est probablement trop large ou trop critique.
- **Indice 2** : Pour une exclusion contextuelle (URL spécifique), consulter la documentation CRS des exclusions par `SecRuleRemoveById` (l'UI du Rule Lab accepte des IDs numériques uniquement).
- **Indice 3** : Le rollback restaure la configuration à l'état du snapshot créé par le dernier Apply. Vérifier comportementalement en renvoyant une requête via HTTP Playground.
- **Indice 4** : `comparabilityReasons` dans la réponse compare peut lister des facteurs rendant la comparaison moins fiable (ex. conditions différentes entre les runs).
- **Indice 5** : Si Playground montre la règle absente des `waf_events` mais les logs natifs l'indiquent encore déclenchée, il peut y avoir un délai de synchronisation ou un problème de rechargement du moteur WAF.

## Erreurs fréquentes

- Appliquer l'exclusion sans faire le contrôle positif préalable (étape 1) → impossible de distinguer "exclusion effective" de "règle jamais déclenchée".
- Comparer des runs avec des modes `audit_engine` différents → métriques hétérogènes (l'avertissement du Rule Lab le signale).
- Confondre exclusion globale et exclusion contextuelle (toutes les requêtes vs une URL spécifique).
- Accepter une exclusion sans vérifier que `delta.recall_det >= 0`.
- Oublier de restaurer le checkpoint factory à la fin.

## Pistes de diagnostic

- Si `config_read()['exclusions']` ne contient pas l'ID ajouté : vérifier que l'ID est un entier et non une chaîne.
- Si le WAF bloque encore après l'exclusion : vérifier dans les logs natifs que le moteur a rechargé (`docker logs <conteneur-modsec> | grep reload`).
- Si le rollback ne rétablit pas le comportement attendu : vérifier que le snapshot référencé correspond à l'état souhaité (snapshot "avant Apply" = dernier snapshot APPLIED avant la modification).
- Si `in_sync=false` persiste après Apply : vérifier l'état du watcher (`GET /api/waf/config/effective`).

## Critères de réussite

- [ ] Contrôle positif réalisé : règle confirmée déclenchée (Playground ET logs natifs, étape 1).
- [ ] Exclusion appliquée, in_sync=true confirmé, vérifiée via `config_read()`.
- [ ] Vérification comportementale : règle inactive après exclusion (Playground + logs natifs, étape 3).
- [ ] Run de comparaison exécuté via RunSelector "Comparaison libre", delta lu (`recall_det`, `FPR_det`).
- [ ] Section "Configuration comparée" : exclusion visible dans Benchmark.
- [ ] Décision documentée en 3 lignes avec verdict explicite.
- [ ] Si rejet : rollback effectué et vérifié comportementalement (Playground + logs natifs).
- [ ] Réponses aux 5 questions de réflexion formulées.
- [ ] Checkpoint factory restauré à la fin.

## Correction pédagogique

**Q1** : Une exclusion par ID seul s'applique à toutes les requêtes, quelle que soit l'URL ou la méthode. Elle peut masquer des attaques sur d'autres routes si la règle est légitime ailleurs. Les exclusions contextuelles (par URL ou paramètre) sont plus précises mais plus complexes à maintenir.

**Q2** : En production, l'acceptation se base sur : fréquence observée du FP en production, criticité de la règle pour les types d'attaques ciblés, analyse des requêtes légitimes déclenchant le FP. Sans données de production, le corpus de 15 scénarios donne une indication mais ne suffit pas.

**Q3** : `lowSample=true` indique que l'échantillon de latences est trop petit pour que les percentiles (p95, p99) soient statistiquement fiables. Avec peu de requêtes bloquées, p99 peut être biaisé par des outliers non représentatifs.

**Q4** : On préfère la réduction du PL quand les FP sont systémiques (toute une catégorie de requêtes) et que le PL supérieur apporte peu en détection sur ce corpus. On préfère l'exclusion ciblée quand le FP est localisé (1 règle, 1 type de requête) et que les autres règles du PL sont utiles.

**Q5** : Playground et Benchmark passent tous 2 par la normalisation NormalizedEvent. Un bug dans ce pipeline (watcher arrêté, drop silencieux) peut masquer un déclenchement réel. Les logs natifs du conteneur WAF sont écrits directement par le moteur, indépendamment du pipeline applicatif. Ils constituent donc une preuve indépendante.

## Références techniques

- Contrat D-46 : `GET /api/runs/{a}/compare/{b}` (accessible via RunSelector "Comparaison libre").
- Cycle de tuning : `POST /api/waf/config` (crée snapshot automatiquement), `POST /api/waf/rollback`.
- WafTuningOperation statuts : INTENT, APPLIED, ROLLBACK_APPLIED (vérifiable dans l'historique Rule Lab).
- HTTP Playground : `/investigation?tab=playground`.
- Logs natifs WAF : `docker logs <conteneur-modsec>`.

## Conservation des preuves

Conserver :
- ID snapshot créé par l'Apply (visible dans l'historique Rule Lab).
- ID des 2 runs comparés.
- Extrait JSON de la réponse `compare` (delta recall_det, FPR_det).
- Décision documentée (texte).
- Capture HTTP Playground avant/après exclusion (waf_events).
- Extrait logs natifs confirmant le déclenchement (étape 1) et l'absence (étape 3).

## Retour à l'état initial

1. Rollback si exclusion rejetée : cliquer "Rollback" dans le Rule Lab, vérifier in_sync.
2. Restaurer checkpoint factory : `POST /api/learning/workshops/W-08/start` ou procédure formateur.
3. Vérifier `GET /api/checkpoints/env` → `status=healthy`.
