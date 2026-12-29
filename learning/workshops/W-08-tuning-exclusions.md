---
id: W-08
version: "1.0"
status: READY
# lot_minimum: LOT-08 (remplacé par required_capabilities)
required_capabilities: [prevention]
requires_checkpoint: true
niveau: 3/5
duree: 60-90 min (estimé)
modalites: [guidée, semi-guidée]
---

# W-08 — Configuration, exclusions et tuning : éliminer un faux positif sans introduire de faux négatif

## Objectifs pédagogiques

À l'issue de cet atelier, l'apprenant est capable de :
- Appliquer une exclusion de règle CRS ciblée pour supprimer un faux positif identifié.
- Vérifier que l'exclusion ne réduit pas la détection des attaques correspondantes (absence de FN introduit).
- Utiliser le cycle complet saga LOT-08 : changement → snapshot → rejeu → comparaison → rollback si nécessaire.
- Lire et interpréter le delta `recall_det` et `FPR_det` entre 2 configurations.
- Documenter une décision de tuning avec sa justification.

## Niveau et durée indicative

Niveau 3/5 (intermédiaire). Prérequis : W-07 réalisé (FP identifié). Durée : 60 à 90 minutes (estimé, non mesuré en contexte pédagogique).

## Prérequis techniques

- LOT-08 accordé : Rule Lab opérationnel (paranoia level, exclusions, snapshot, rollback).
- Diagnostic FP disponible (W-07 ou fourni par le formateur) : ID règle CRS + scénario.
- Run COMPLETED de référence (PL1) disponible pour comparaison.

## Prérequis pédagogiques

- W-07 réalisé ou diagnostic FP fourni (ID règle, scénario déclencheur).
- Notions d'exclusion CRS connues (ou expliquées en introduction).

## Capacités techniques requises

- `POST /api/waf/config` : changement paranoia level, exclusions.
- `GET /api/waf/config/snapshots` : liste des snapshots.
- `POST /api/waf/rollback` : restauration snapshot.
- `GET /api/runs/{a}/compare/{b}` : comparaison runs (D-46).
- Studio D5 : timeline et graphe causal.

## Versions et configurations de référence

- Corpus de référence V1 (D-32), 15 scénarios.
- Adaptateur ModSecurity CRS, paranoia level 1.
- Checkpoint factory restauré avant l'atelier.

## Interfaces utilisables

- Dashboard WAF Playground, Rule Lab (onglet dédié).
- API REST (optionnel, curl).

## Configuration initiale

1. Vérifier que le Watchdog est HEALTHY.
2. Restaurer le checkpoint factory.
3. Identifier l'ID de règle CRS à exclure (depuis W-07 ou fourni).
4. Lancer un run de référence (PL1, 0 exclusion) et noter l'ID du run.

## Scénarios techniques réutilisés

- WAF-NORM-001 à WAF-NORM-015 (corpus V1).
- Scénario incluant la requête déclenchant le FP (identifié en W-07).

## Déroulement pratique

### Étape 1 — Créer un snapshot avant modification (5 min)

1. Dans le Rule Lab, créer un snapshot `S_avant` via `POST /api/waf/config/snapshots`.
2. Vérifier que `GET /api/waf/config/snapshots` retourne `S_avant`.

Question :
- À quoi sert ce snapshot ? Que se passe-t-il si on l'omet ?

### Étape 2 — Appliquer l'exclusion (10 min)

1. Dans le Rule Lab, ajouter l'exclusion : ID règle identifié en W-07.
2. Vérifier que `GET /api/waf/config` retourne l'exclusion dans `exclusions[]`.
3. Vérifier comportementalement : envoyer une requête correspondant à la règle exclue → WAF ne bloque plus.

Questions :
- L'exclusion est-elle globale (toutes les requêtes) ou limitée à un contexte (URL, méthode) ?
- Quelle est la différence entre exclure une règle et la désactiver ?

### Étape 3 — Rejeu et comparaison (20 min)

1. Lancer un run sur le corpus complet avec l'exclusion active. Noter l'ID du run.
2. Comparer les 2 runs : `GET /api/runs/{run_ref}/compare/{run_exclusion}`.
3. Analyser le delta : `recall_det` (détection), `FPR_det` (faux positifs).

Questions :
- `delta.recall_det` est-il négatif, nul ou positif ? Qu'est-ce que cela signifie ?
- `delta.FPR_det` a-t-il diminué ? De combien ?
- Y a-t-il des scénarios où le WAF ne bloque plus quelque chose qu'il bloquait avant ?

### Étape 4 — Décider et documenter (15 min)

Critère de réussite de l'exclusion :
- `delta.FPR_det < 0` (moins de FP) ET `delta.recall_det >= 0` (pas de FN introduit) → exclusion valide.
- Si `delta.recall_det < 0` : l'exclusion masque de vraies attaques → invalide, rollback requis.

1. Documenter la décision en 3 lignes :
   - Règle exclue + justification.
   - Delta FP et FN observés.
   - Verdict : accepté / rejeté.

2. Si rejet : effectuer le rollback (`POST /api/waf/rollback` avec `S_avant`).
3. Vérifier comportementalement après rollback : la règle est à nouveau active.

### Étape 5 (optionnel) — Ajustement du paranoia level (10 min)

1. Passer PL de 1 à 2 (sans exclusion, depuis checkpoint factory).
2. Relancer un run. Comparer avec PL1.
3. Observer le compromis détection/FP.

Question :
- Entre l'exclusion ciblée (étape 2) et la réduction du PL (étape 5), quelle approche préservez-vous le mieux la détection ?

## Observations attendues

- Exclusion correctement appliquée : FPR_det baisse, recall_det stable ou légèrement affecté.
- Exclusion trop large : recall_det baisse (FN introduits) → rollback.
- Snapshot + rollback : configuration revenue à l'état `S_avant`, vérifiable comportementalement.

## Questions de réflexion

1. Quelle est la limite d'une exclusion de règle par ID seul (sans contexte URL/méthode) ?
2. Comment déterminer qu'une exclusion est acceptable en production (environnement non contrôlé) ?
3. `lowSample=true` dans les métriques de latence — qu'est-ce que cela indique sur la fiabilité de la mesure ?
4. Dans quel cas préfère-t-on une réduction du PL à une exclusion ciblée ?

## Indices progressifs

- **Indice 1** : Si `delta.recall_det` est négatif, l'exclusion a masqué de vraies attaques. L'ID de règle exclu est probablement trop large ou trop critique.
- **Indice 2** : Pour une exclusion contextuelle (URL spécifique), consulter la documentation CRS des exclusions par `SecRuleUpdateTargetById` ou `SecRuleRemoveById`.
- **Indice 3** : Le rollback restaure `config_read()` à l'état du snapshot. Vérifier comportementalement en renvoyant une requête qui devait être bloquée.
- **Indice 4** : `comparabilityReasons` dans la réponse compare peut lister des facteurs rendant la comparaison moins fiable (ex. nombre de runs différents).

## Erreurs fréquentes

- Oublier de créer le snapshot avant modification → rollback impossible.
- Confondre exclusion globale et exclusion contextuelle (toutes les requêtes vs une URL spécifique).
- Accepter une exclusion sans vérifier que `delta.recall_det >= 0`.
- Oublier de restaurer le checkpoint factory à la fin.

## Pistes de diagnostic

- Si `config_read()['exclusions']` ne contient pas l'ID ajouté : vérifier que l'ID est un entier et non une chaîne.
- Si le WAF bloque encore après l'exclusion : vérifier que le rechargement a bien eu lieu (log watcher dans `docker logs`).
- Si le rollback ne rétablit pas le comportement attendu : vérifier que le snapshot référencé correspond à l'état souhaité.

## Critères de réussite

- [ ] Snapshot `S_avant` créé avant toute modification.
- [ ] Exclusion appliquée, vérifiée via `config_read()`.
- [ ] Vérification comportementale : règle inactive après exclusion.
- [ ] Run de comparaison exécuté, delta lu (`recall_det`, `FPR_det`).
- [ ] Décision documentée en 3 lignes avec verdict explicite.
- [ ] Si rejet : rollback effectué et vérifié comportementalement.
- [ ] Réponses aux 4 questions de réflexion formulées.
- [ ] Checkpoint factory restauré à la fin.

## Correction pédagogique

**Q1** : Une exclusion par ID seul s'applique à toutes les requêtes, quelle que soit l'URL ou la méthode. Elle peut masquer des attaques sur d'autres routes si la règle est légitime ailleurs. Les exclusions contextuelles (par URL ou paramètre) sont plus précises mais plus complexes à maintenir.

**Q2** : En production, l'acceptation se base sur : fréquence observée du FP en production, criticité de la règle pour les types d'attaques ciblés, analyse des requêtes légitimes déclenchant le FP. Sans données de production, le corpus de 15 scénarios donne une indication mais ne suffit pas.

**Q3** : `lowSample=true` indique que l'échantillon de latences est trop petit pour que les percentiles (p95, p99) soient statistiquement fiables. Avec peu de requêtes bloquées, p99 peut être biaisé par des outliers non représentatifs.

**Q4** : On préfère la réduction du PL quand les FP sont systémiques (toute une catégorie de requêtes) et que le PL supérieur apporte peu en détection sur ce corpus. On préfère l'exclusion ciblée quand le FP est localisé (1 règle, 1 type de requête) et que les autres règles du PL sont utiles.

## Références techniques

- Contrat D-46 : `GET /api/runs/{a}/compare/{b}`.
- Saga tuning (LOT-08) : `POST /api/waf/config`, `POST /api/waf/config/snapshots`, `POST /api/waf/rollback`.
- AuditLog états : INTENT, APPLIED, COMPENSATED, ROLLBACK_APPLIED.
- Contrat watcher D-47 Alt-C : rechargement sans recréation de conteneur.

## Conservation des preuves

Conserver :
- ID snapshot `S_avant` et ID snapshot `S_après` (si conservé).
- ID des 2 runs comparés.
- Extrait JSON de la réponse `compare` (delta recall_det, FPR_det).
- Décision documentée (texte).
- Screenshot Rule Lab montrant l'exclusion active.

## Retour à l'état initial

1. Rollback si exclusion rejetée : `POST /api/waf/rollback` avec `S_avant`.
2. Restaurer checkpoint factory : `POST /api/learning/workshops/W-08/start` ou procédure formateur.
3. Vérifier `GET /api/checkpoints/env` → `status=healthy`.

## Critères et preuves de qualification

L'atelier est QUALIFIED quand :
- Exécuté sur VM réelle LOT-08 déployé, avec runs COMPLETED réels.
- Critères de réussite ci-dessus tous cochés par un apprenant.
- Preuves datées conservées dans `docs/preuves/`.
- Durée réelle mesurée et corrigée dans le frontmatter.
