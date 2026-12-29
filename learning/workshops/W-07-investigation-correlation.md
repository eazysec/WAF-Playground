---
id: W-07
version: "1.0"
status: READY
# lot_minimum: LOT-07 (remplacé par required_capabilities)
required_capabilities: [detection, logging]
requires_checkpoint: true
niveau: 3/5
duree: 60 min (estimé)
modalites: [guidée, semi-guidée]
---

# W-07 — Investigation et corrélation : diagnostiquer un faux positif ou faux négatif

## Objectifs pédagogiques

À l'issue de cet atelier, l'apprenant est capable de :
- Identifier une règle WAF déclenchée à tort (faux positif) ou silencieuse (faux négatif) à partir d'un run réel.
- Naviguer dans le Studio D5 pour relier un événement WAF à la requête cible correspondante.
- Lire et interpréter `correlation_quality` sur une observation.
- Formuler un diagnostic causal documenté : règle, scénario, contexte.
- Distinguer absence d'événement WAF et absence de détection.

## Niveau et durée indicative

Niveau 3/5 (intermédiaire). Prérequis : avoir exécuté au moins une campagne complète (W-03 ou équivalent). Durée : 60 minutes (estimé, non mesuré en contexte pédagogique).

## Prérequis techniques

- LOT-07 accordé : Studio D5 opérationnel (dashboard, graphe causal, timeline).
- Au moins 1 run ModSecurity COMPLETED disponible dans la base.
- Accès au dashboard (navigateur sur l'hôte).

## Prérequis pédagogiques

- W-03 réalisé (modes applicatifs, observations).
- Notions de faux positif (FP) et faux négatif (FN) connues.

## Capacités techniques requises

- `GET /api/campaigns/{id}/runs` : liste des runs COMPLETED.
- Studio D5 : timeline et graphe causal.
- `correlation_quality` exposé dans les observations.

## Versions et configurations de référence

- Corpus de référence V1 (D-32), 15 scénarios.
- Adaptateur ModSecurity CRS, paranoia level 1.
- Checkpoint factory restauré avant l'atelier.

## Interfaces utilisables

- Dashboard WAF Playground (navigateur hôte).
- API REST (optionnel, curl ou navigateur).

## Configuration initiale

1. Vérifier que le Watchdog est HEALTHY (bandeau absent).
2. Restaurer le checkpoint factory : `POST /api/checkpoints/{factory_id}/verify` ou via le formateur.
3. Lancer une campagne complète (15 scénarios) sur ModSecurity PL1 si aucun run COMPLETED n'existe.
4. Attendre la fin du run.

## Scénarios techniques réutilisés

- WAF-NORM-001 à WAF-NORM-015 (corpus V1).
- Scénario incluant une requête SQL injection (WAF-NORM-005 ou similaire).
- Scénario incluant une requête légitime sur une route sensible (susceptible de FP en PL2+).

## Déroulement pratique

### Étape 1 — Ouvrir le Studio D5 et localiser un run (10 min)

1. Naviguer vers `/investigation/studio`.
2. Sélectionner le run COMPLETED le plus récent.
3. Observer : timeline des événements, graphe causal.

Questions :
- Combien d'événements WAF sont affichés dans la timeline ?
- Y a-t-il des observations dont `correlation_quality=none` ? Dans quel contexte est-ce attendu ?

### Étape 2 — Identifier un faux positif (20 min)

1. Changer le paranoia level à 2 via le Rule Lab (`POST /api/waf/config`).
2. Lancer une nouvelle campagne sur le même corpus.
3. Comparer les métriques entre les 2 runs (D-46, `GET /api/runs/{a}/compare/{b}`).
4. Localiser dans la timeline Studio D5 une requête légitime bloquée par le WAF (FP).

Questions :
- Quelle règle CRS a été déclenchée ? (ID, description)
- La requête cible était-elle réellement malveillante ? Comment le savoir ?
- `correlation_quality` est-il `direct`, `indirect` ou `none` pour cet événement ? Pourquoi ?

### Étape 3 — Identifier un faux négatif (20 min)

1. Revenir à paranoia level 1.
2. Choisir un scénario d'attaque dans le corpus (ex. WAF-NORM-005 SQLi).
3. Dans Studio D5, chercher des observations sans événement WAF correspondant.

Questions :
- Y a-t-il des requêtes malveillantes que le WAF n'a pas bloquées en PL1 ?
- `correlation_quality=none` sur une observation dans un run WAF actif signifie-t-il forcément un FN ?
- Comment distinguer "attaque non détectée" de "événement non corrélé" ?

### Étape 4 — Formaliser le diagnostic (10 min)

Rédiger un diagnostic en 3 lignes :
1. Comportement observé : [règle déclenchée / silencieuse, ID, scénario].
2. Cause probable : [PL trop élevé / trop bas, règle agressive, contexte spécifique].
3. Recommandation : [exclusion / ajustement PL / acceptation].

## Observations attendues

- En PL1 : peu de FP sur requêtes légitimes standard. Certains FN sur attaques ciblées.
- En PL2 : hausse des détections, mais aussi des FP potentiels sur paramètres légitimes encodés.
- Studio D5 : graphe causal montre le lien règle → décision → observation.

## Questions de réflexion

1. Un événement WAF avec `correlation_quality=none` est-il toujours un problème ?
2. La valeur de `recall_det` dans les métriques reflète-t-elle les FN de l'étape 3 ?
3. Quelle est la limite d'un diagnostic basé sur 15 scénarios seulement ?
4. Comment un formateur utiliserait-il ce diagnostic pour orienter la configuration ?

## Indices progressifs

- **Indice 1** : Pour trouver la règle déclenchée, chercher l'ID dans les logs WAF (Studio D5, colonne "Règle").
- **Indice 2** : `correlation_quality=none` dans un run WAF actif survient quand la fenêtre temporelle ne contient pas d'événement WAF correspondant à la requête, pas uniquement en passthrough.
- **Indice 3** : Pour comparer 2 runs, utiliser `GET /api/runs/{a}/compare/{b}` — le champ `delta.recall_det` indique la variation de rappel.
- **Indice 4** : Un faux négatif au niveau WAF peut être intentionnel si le scénario est hors périmètre CRS (attaque non couverte par les règles actives).

## Erreurs fréquentes

- Confondre `correlation_quality=none` (absence de corrélation dans la fenêtre) avec FN WAF (attaque non détectée). Ce sont des concepts distincts.
- Interpréter une hausse de `recall_det` entre PL1 et PL2 comme une amélioration sans vérifier l'augmentation de FPR.
- Oublier de restaurer le checkpoint factory à la fin (état lab non cohérent pour l'atelier suivant).

## Pistes de diagnostic

- Si Studio D5 ne montre aucun événement : vérifier que le WAF est actif (adaptateur non passthrough) et que le run n'est pas en mode no-WAF.
- Si `correlation_quality` est toujours `none` : vérifier que `WAF_ADAPTER_TYPE` est un moteur réel (pas `passthrough`).

## Critères de réussite

- [ ] Au moins 1 FP identifié avec l'ID de règle CRS correspondant, contexte documenté.
- [ ] Au moins 1 FN identifié (ou justifié absent) avec explication.
- [ ] `correlation_quality` lu et interprété sur au moins 2 observations.
- [ ] Diagnostic en 3 lignes rédigé.
- [ ] Réponses aux 4 questions de réflexion formulées.
- [ ] Checkpoint factory restauré à la fin.

## Correction pédagogique

**Q1** : Non, `correlation_quality=none` est attendu sur toutes les observations d'un run passthrough (aucun événement WAF à corréler) et peut aussi survenir dans un run WAF quand l'événement ne tombe pas dans la fenêtre temporelle de la requête. Ce n'est un problème que si l'on attendait une corrélation directe.

**Q2** : `recall_det` reflète les vrais positifs (attaques détectées et bloquées). Les FN de l'étape 3 réduisent recall_det si la requête malveillante a reçu une réponse non-bloquage (200/302). Si le WAF a renvoyé 403 mais sans événement corrélé, la classification dépend du mode de calcul.

**Q3** : 15 scénarios couvrent un périmètre défini. Des attaques hors corpus, ou des variations de paramètres non testées, peuvent ne pas être représentées. Un diagnostic sur ce corpus seul ne généralise pas à toutes les requêtes de production.

**Q4** : Un formateur utiliserait le diagnostic pour orienter : exclusion de la règle FP (W-08), ajustement du PL, ou documentation de la limite pour les apprenants futurs.

## Références techniques

- Contrat D-46 : `GET /api/runs/{a}/compare/{b}`.
- Contrat observabilité : `correlation_quality` sur `Observation`.
- Contrat métriques : `recall_det`, `FPR_det` dans `MetricRow`.
- Studio D5 (LOT-07) : timeline, graphe causal React Flow.
- Notes épistémiques Benchmark : "403 ≠ blocage WAF prouvé", "absence événement WAF ≠ absence de détection".

## Conservation des preuves

Conserver :
- Capture du diagnostic rédigé (texte ou screenshot).
- ID du run PL1 et du run PL2 utilisés.
- ID de règle CRS identifiée pour le FP.
- Screenshot Studio D5 montrant la corrélation (ou son absence).

## Retour à l'état initial

1. Restaurer checkpoint factory : `POST /api/learning/workshops/W-07/start` ou procédure formateur.
2. Vérifier `GET /api/checkpoints/env` → `status=healthy`.

## Critères et preuves de qualification

L'atelier est QUALIFIED quand :
- Exécuté sur VM réelle LOT-07 déployé, avec un run COMPLETED réel.
- Critères de réussite ci-dessus tous cochés par un apprenant.
- Preuves datées (captures, ID runs) conservées dans `docs/preuves/`.
- Durée réelle mesurée et corrigée dans le frontmatter.
