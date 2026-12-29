# LOT-08 — Tuning WAF et rejeu expérimental

**Statut :** CLÔTURÉ — C-08 accordé 22/12/2026. Qualification VM 2026-12-22 : 26P / 0F / 1 INDET. (Mise à jour rétroactive 2026-12-29.)
**Fonctionnalités introduites :** Rule Lab (paranoia level, exclusions, snapshot WAF, rollback)

Prérequis obligatoires avant démarrage :
1. LOT-07 clos (C-07 accordé).
2. Autorisation explicite de démarrage.

Dépendances : LOT-07 accordé et clôturé (dashboard fonctionnel, Rule Lab squelette, Monaco lazy-loaded, Studio D5 complet). LOT-06 accordé et clôturé (C-06) pour les mesures de ressources et les preuves de qualification VM.

Rappels d'implémentation (lors du démarrage autorisé) : capitaliser sur les UC-WAF-003 à UC-WAF-006 (PRÉVU depuis LOT-04, NON_EXÉCUTÉ) et les mécanismes LOT-05 (orchestration, coordination) ; agnosticisme adaptateur strict (D-02) : toute modification passe par le contrat SDK, jamais par un accès direct au moteur ou à Nginx ; TDD tout au long ; boucle GitHub Issues → correction → requalification Codex ; FR et EN qualifiés ; mesurer les ressources sur Minimal et Recommandé ; préserver les non-régressions G1–G39. Principes : SOLID, KISS, DRY, YAGNI, couplage faible, défense en profondeur.

---

## Contexte

LOT-08 active le Rule Lab introduit en LOT-07 (Monaco lazy-loaded, composant squelette) et implante le cycle de tuning V1 :

**Campagne de référence → Investigation D5 → Identification d'un faux positif → Ajustement WAF (paranoia level / exclusion) → Validation SDK → Snapshot → Application → Rejeu → Comparaison mesurable → Conservation ou rollback → Nouvelle itération.**

Chaque itération est reproductible (snapshots immuables, corpus inchangé), traçable (AuditLog complet) et pédagogiquement exploitable (W-08, PJ-005). Ce lot complète aussi l'implémentation de UC-WAF-003 à UC-WAF-006, planifiées depuis LOT-04 mais non exécutées. UC-D5-003 (replay API Studio D5), différé de LOT-07 par D-44, est implémenté ici via le mécanisme standard de run.

---

## Périmètre

| Composant | Contenu fonctionnel |
|-----------|----------------------|
| Rule Lab (backend) | UC-WAF-004 complet : validate + apply via SDK, ConfigurationSnapshot avant/après, AuditLog toutes transitions |
| Rule Lab (UI) | Monaco activation, paranoia level 1–4, exclusions CRS structurées, preview diff, snapshot / rollback |
| Rejeu post-tuning | UC-TUN-003 : nouveau run distinct lié au run source, corpus et fixtures préservés, Watchdog requis |
| Comparaison avant/après | UC-TUN-004 : delta métriques détection + prévention, verdicts modifiés, comparabilité évaluée (D-46) |
| Studio D5 — Replay API | UC-D5-003 : rejeu via run standard, nouvel événement corrélé dans la timeline |

**Hors périmètre :**
- Transition d'adaptateur depuis l'UI : interdit (D-36 — CLI uniquement).
- Modification de configuration pendant un run en vol (PENDING, ADAPTER\_READY, RUNNING, COMPLETING) : interdite côté backend.
- Accès direct au moteur WAF (fichiers de config Nginx, socket Docker) : interdit (D-02, D-36).
- mTLS runner→backend : V2 (D-37).
- Thème clair, PDF export, authentification, multi-agent, CTF : V2/V3 (D-22, D-05, D-25, D-04).
- Toute évolution structurelle du contrat SDK : soumise à arbitrage avant implémentation.

---

## Architecture

### Capitalisation sur UC-WAF-003 à UC-WAF-006

Ces UC sont PRÉVU depuis LOT-04 et NON_EXÉCUTÉ. LOT-08 les implémente sans créer de nouvelles abstractions. Le contrat SDK est déjà défini :

- `UC-WAF-003` : `config_read()` (optionnel, `unsupported` si absent).
- `UC-WAF-004` : validation puis `reload_config()`, blocage si run en vol, ConfigurationSnapshot.
- `UC-WAF-005` : `config_export()` (optionnel).
- `UC-WAF-006` : reset WAF via `reload_config()` si même adaptateur, `docker compose up --pull never --no-build` si adaptateur/env\_file changé (CLI, D-36 pattern).

LOT-08 se concentre sur UC-WAF-004 (cycle complet de modification) et les UC-TUN qui en dépendent.

### Capacités SDK et comportement par adaptateur

LOT-08 réutilise le registre de capacités existant (UC-WAF-001). La capacité `crs.paranoia_level` (1–4) est déjà déclarée comme extension namespacée. LOT-08 ajoute la lecture de capacité `config.hot_reload` (booléen) pour chaque adaptateur.

Mécanisme de rechargement : le backend appelle le SDK, qui appelle l'endpoint interne `/config/reload` de l'adaptateur (HTTP intra-Docker). L'adaptateur container gère son rechargement natif (signal Nginx, endpoint Coraza, etc.) sans exposer le socket Docker ni impliquer la CLI. Cette approche reste dans le périmètre de D-36 (qui régit les transitions d'adaptateur entre runs, pas les modifications intra-adaptateur).

| Adaptateur | config.hot_reload | Comportement |
|-----------|------------------|--------------|
| ModSecurity | À vérifier en T-08-A (nginx -s reload interne attendu) | Si PASS : rechargement sans recréation. Si FAIL : modification bloquée sauf rollback CLI. |
| Coraza | À vérifier en T-08-A (endpoint reload Go attendu) | Idem |
| Generic HTTP | `unsupported` probable | Modification déclarée non supportée, pas de fallback silencieux |
| No-WAF | `unsupported` | Idem |

**Si la vérification T-08-A montre qu'un moteur ne supporte pas `hot_reload` mais nécessite une recréation de conteneur :** soumettre l'arbitrage D-47 (config change via CLI pattern D-36) avant implémentation. Ne pas simuler un rechargement réussi.

**`metadata()` n'est pas une preuve suffisante d'application réelle.** Les tests comportementaux (T-08-B/C) vérifient que le WAF bloque ou laisse passer effectivement après modification.

### Saga de modification de configuration

Une transaction SQLite ne garantit pas l'atomicité d'une modification du moteur WAF externe. La séquence suivante est obligatoire :

```
1. Valider config_params (schéma, plages, capacités déclarées)
2. Vérifier l'absence de run en vol (état système compatible)
3. Acquérir le verrou d'opération tuning (advisory lock DB)
4. Créer ConfigurationSnapshot S_avant (état actuel) → persister
5. Écrire AuditLog (status=INTENT, intent, snapshot_id=S_avant) → persister
6. Appeler adapter.reload_config(config_params) via SDK
7. Lire adapter.config_read() pour vérifier la configuration effective
8. Exécuter test comportemental léger (voir T-08-B) si capacité disponible
9. Si étape 7/8 non concluant : tentative de restauration depuis S_avant →
   si échec : passer en TUNING_UNCERTAIN (bloquer nouveaux runs) + AuditLog(COMPENSATION_FAILED)
10. Créer ConfigurationSnapshot S_après (nouvel état) → persister
11. Mettre à jour AuditLog (status=APPLIED, new_snapshot_id=S_après)
12. Libérer le verrou
```

**État TUNING_UNCERTAIN :** si la configuration effective ne peut pas être déterminée ou restaurée, aucune nouvelle activité expérimentale n'est autorisée jusqu'à résolution manuelle. L'UI affiche un BlockingBanner explicite.

**Réconciliation au redémarrage :** si le backend redémarre entre les étapes 5 et 11, l'AuditLog en status=INTENT détecte l'interruption et déclenche une vérification de l'état effectif du moteur.

### États incompatibles avec une modification de configuration

Une modification est bloquée si l'un des états suivants est actif. Ces états appartiennent à 2 catégories distinctes et sont gérés séparément.

**États de la machine à états des runs (LOT-05) :**

| État run | Raison du blocage |
|----------|-------------------|
| PENDING | Un run peut démarrer à tout moment |
| ADAPTER_READY | Run imminent (adapter-ready signalé par CLI) |
| RUNNING | Run en cours d'exécution |
| COMPLETING | Run en finalisation |

**États de coordination globale du laboratoire (hors machine à états des runs) :**

| État système | Source | Raison du blocage |
|--------------|--------|-------------------|
| TUNING_UNCERTAIN | Saga en échec non récupéré | Configuration effective indéterminée ou non restaurée |
| CHECKPOINT_RESTORE_IN_PROGRESS | LabResetService actif | Opération concurrente sur l'état du laboratoire |

TUNING_UNCERTAIN et CHECKPOINT_RESTORE_IN_PROGRESS n'appartiennent pas à la machine à états des runs : ils appartiennent à la coordination globale du laboratoire. La vérification de ces états est distincte de la lecture de l'état du run courant. L'exclusion mutuelle s'applique entre campagnes, tuning, rollback, reset et restauration de checkpoint, y compris lors des transitions concurrentes.

**La protection est appliquée côté backend**, pas uniquement dans l'UI (désactivation des boutons). Un appel API direct à `POST /api/waf/config` pendant un run RUNNING doit retourner 409 même sans UI.

### Nouvelles API backend

| Méthode | Endpoint | Usage |
|---------|----------|-------|
| `GET` | `/api/waf/config` | Lire la configuration effective (via `config_read()` SDK) |
| `POST` | `/api/waf/config` | Lancer la saga de modification (validate + apply) |
| `GET` | `/api/waf/config/snapshots` | Lister les snapshots de configuration (identifiant, date, paranoia level, résumé exclusions) |
| `POST` | `/api/waf/rollback` | Restaurer le snapshot S_avant de la dernière modification |
| `GET` | `/api/runs/{id_a}/compare/{id_b}` | Comparaison avant/après tuning (D-46) |

**Sur l'usage de GET pour la comparaison :** les runs sont immuables après COMPLETED, les métriques déjà persistées en base. Pour V1 (15 scénarios), le calcul des deltas est estimé rapide (à mesurer en T-08-H, pas un résultat acquis). GET avec ETag est retenu comme solution la plus simple. L'ETag est calculé sur : id des runs, hashes de complétude des observations, identifiants de snapshots, périmètre comparé. L'immuabilité d'un run COMPLETED ne garantit pas celle des observations tant que leur collecte n'est pas finalisée : une réconciliation tardive modifiant la complétude invalide l'ETag. Si V2 nécessite une comparaison asynchrone (corpus large), cela fera l'objet d'une évolution distincte.

**UC-D5-003 :** le rejeu depuis le Studio D5 crée un run standard via `POST /api/campaigns` avec un corpus d'1 scénario. Aucun endpoint `/api/studio/replay` dédié. La source du rejeu (scénario autorisé, disponible) est vérifiée côté backend avant création du run.

### Rule Lab (UI)

Monaco Editor activé (lazy-loading qualifié en T-07-A). Intégré à l'espace Lab Management (route `/lab`). Aucune nouvelle route racine.

Composants :
- Sélecteur paranoia level (1–4), capacité vérifiée avant affichage (si `crs.paranoia_level=unsupported` : absent avec note explicite).
- Éditeur exclusions Monaco : exclusions **structurées** (liste d'identifiants de règles validés), pas de directives arbitraires. Validation avant `POST /api/waf/config`.
- Preview diff : affichage des modifications pendantes avant application.
- Panneau snapshot : liste `/api/waf/config/snapshots`, bouton Rollback avec confirmation explicite.

**Distinctions obligatoires dans l'UI :**
- Annotations pédagogiques (commentaires dans les fichiers de règles, non interprétées par le moteur) vs paramètres effectivement appliqués au moteur.
- Capacités disponibles pour l'adaptateur actif vs fonctionnalités de l'UI désactivées si non supportées.
- Configuration demandée vs configuration effective (afficher les 2 après application).

Contraintes : boutons Appliquer et Rollback désactivés si run en vol (état run) ou TUNING\_UNCERTAIN (coordination globale). Monaco ne rend aucun contenu API comme HTML exécutable. `raw_data` absent. WCAG 2.2 AA.

---

## T-08-A — Contrat SDK, capacités et vérification comportementale

**Objectif :** vérifier que le contrat `reload_config()` / `config_read()` est opérationnel pour ModSecurity et Coraza, qualifier la capacité `config.hot_reload`, et établir un test comportemental léger réutilisable dans la saga.

**Tests TDD T-08-A :**
- `ModSecurityAdapter.capabilities()['config.hot_reload']` : lire la valeur réelle, documenter (ne pas supposer True) PASS.
- `CorazaAdapter.capabilities()['config.hot_reload']` : idem PASS.
- `GenericHttpAdapter.capabilities()['config.hot_reload']` = `unsupported` PASS.
- `ModSecurityAdapter.reload_config({'paranoia_level': 2})` → retour sans erreur PASS.
- `CorazaAdapter.reload_config({'paranoia_level': 2})` → retour sans erreur PASS.
- `ModSecurityAdapter.config_read()` après reload → `paranoia_level == 2` **et** test comportemental (requête SQLi → WAF répond conformément au nouveau niveau) PASS.
- `CorazaAdapter.config_read()` après reload → idem PASS.
- `reload_config({'paranoia_level': 5})` → `ValidationError` avant appel SDK PASS.
- `reload_config({'unknown_param': 'x'})` → `ValidationError` avant appel SDK PASS.
- `reload_config()` avec run PENDING → HTTP 409, config inchangée, verrou non acquis PASS.
- `reload_config()` avec run RUNNING → HTTP 409 PASS.
- Saga interruption après étape 5 (AuditLog INTENT, pas d'appel SDK) : redémarrage → reconciliation détecte INTENT non finalisé, déclenche vérification d'état PASS.
- Si `config.hot_reload=unsupported` pour un adaptateur : `POST /api/waf/config` → HTTP 422, message explicite "configuration modification not supported for this adapter" PASS.
- AuditLog status=INTENT créé à l'étape 5, mis à jour en APPLIED ou FAILED\_APPLICATION selon le résultat PASS.
- AuditLog status=REFUSED créé si validation ou vérification d'état préalable échoue (tentative tracée, pas silencieuse) PASS.
- Si `config.hot_reload=False` pour ModSecurity ou Coraza : soumettre D-47 avant implémentation (ce test devient bloquant) PASS.

---

## T-08-B — Paranoia level CRS

**Objectif :** valider le cycle complet de modification du paranoia level pour les 4 niveaux sur les 2 adaptateurs, avec vérification comportementale réelle (pas uniquement `metadata()`).

**Tests TDD T-08-B :**
- Niveau 1 → 2 → 3 → 4 → 1 : cycle complet ModSecurity, `config_read()` cohérent à chaque étape PASS.
- Idem Coraza PASS.
- Niveau 2, ModSecurity : requête SQLi qui passe en PL1 → bloquée en PL2 (test comportemental sur WAF réel) PASS.
- Niveau 2, Coraza : idem PASS.
- Snapshot S\_avant créé avant chaque modification, liste `/api/waf/config/snapshots` incrémentée PASS.
- Snapshot S\_après créé après application réussie PASS.
- S\_avant : `paranoia_level == niveau précédent` PASS.
- S\_après : `paranoia_level == niveau demandé` PASS.
- Rechargement sans recréation de conteneur (si `config.hot_reload=True`) : ID de conteneur inchangé avant/après PASS.
- UI : sélecteur affiche le niveau actif (`GET /api/waf/config`) PASS.
- UI : tentative en run RUNNING → message d'erreur, bouton Appliquer reste disponible pour retry PASS.
- Preview diff : affiche "paranoia_level : 1 → 2" avant confirmation PASS.
- FR/EN : libellés niveau paranoïa corrects PASS.

---

## T-08-C — Exclusions et annotations CRS

**Objectif :** valider les exclusions structurées et les annotations, distinguer les paramètres effectifs des annotations pédagogiques, et vérifier la preview diff.

**Tests TDD T-08-C :**
- Exclusion `930110` soumise → validée par SDK, appliquée, `config_read()['exclusions']` contient `930110` PASS.
- Test comportemental : requête correspondant à la règle `930110` → WAF ne bloque plus après exclusion PASS.
- Exclusion syntaxiquement invalide → `ValidationError` avant appel SDK, 0 modification en base PASS.
- Directive non autorisée (ex. `SecRuleEngine Off`) → `ValidationError` PASS.
- Annotation pédagogique (commentaire, non interprétée) : identifiée comme telle dans l'UI, non envoyée dans `config_params` effectifs PASS.
- Preview diff : exclusion pendante affichée avant application PASS.
- AuditLog : champ `before` = config S\_avant, champ `after` = config S\_après, identifiants de snapshots PASS.
- Exclusion déjà présente → idempotente, AuditLog en APPLIED, 0 doublon dans config\_read() PASS.
- Portée de l'exclusion affichée dans l'UI (règle concernée, groupe CRS, description courte) PASS.
- FR/EN : messages de validation et libellés Monaco corrects PASS.

---

## T-08-D — Rejeu post-tuning (UC-TUN-003)

**Objectif :** valider que le rejeu génère un run distinct lié au run source, préserve le corpus et les fixtures, et ne modifie jamais les résultats historiques.

**Tests TDD T-08-D :**
- Run de rejeu créé avec `config_snapshot_id = S_après` (config modifiée) PASS.
- Run de rejeu a un champ `source_run_id` pointant vers le run original PASS.
- `corpus_hash` du rejeu = `corpus_hash` du run source (corpus inchangé) PASS.
- `fixture_version` du rejeu = `fixture_version` du run source PASS.
- Sous-ensemble de scénarios sélectionnable ; `effectiveScope.isPartial = true` dans les métadonnées du run PASS.
- Corpus complet sélectionnable ; `isPartial = false` PASS.
- Rejeu partiel non présenté comme directement comparable à une campagne complète : champ `comparability_reasons` inclut "partial\_replay\_run\_B" si applicable PASS.
- Run de rejeu exécuté via orchestration standard (D-35, D-36) : même mécanisme que les runs A/B/C d'expérience PASS.
- Watchdog FAILED → démarrage bloqué, message explicite PASS.
- Run d'origine non modifié par le rejeu (verdicts, métriques, snapshots du run source inchangés) PASS.
- Tentative en run RUNNING → 409, run non créé PASS.
- FR/EN : libellés rejeu et sélection corpus corrects PASS.

---

## T-08-E — Comparaison avant/après tuning (UC-TUN-004) + D-46

**Objectif :** valider la comparaison de 2 runs sur le même corpus, l'exposition complète des deltas, la gestion des inconnues et la comparabilité.

### Contrat D-46 (accordé 21/12/2026)

`GET /api/runs/{id_a}/compare/{id_b}` — ETag calculé sur : id des runs, hashes de complétude des observations, identifiants de snapshots, périmètre comparé. Une réconciliation tardive modifiant la complétude invalide l'ETag.

```json
{
  "runA": {
    "id": "uuid", "startedAt": "ISO8601", "completedAt": "ISO8601",
    "configSnapshotId": "uuid"
  },
  "runB": {
    "id": "uuid", "startedAt": "ISO8601", "completedAt": "ISO8601",
    "configSnapshotId": "uuid"
  },
  "configDiff": {
    "adapterId":      {"a": "modsecurity", "b": "modsecurity"},
    "engineVersion":  {"a": "3.0.9",       "b": "3.0.9"},
    "crsVersion":     {"a": "4.0.0",       "b": "4.0.0"},
    "paranoiaLevel":  {"a": 1,             "b": 2},
    "exclusionsAdded":    ["930110"],
    "exclusionsRemoved":  [],
    "annotationsChanged": {}
  },
  "comparability": "comparable | comparable_with_reservations | not_comparable",
  "comparabilityReasons": [],
  "effectiveScope": {
    "scenarioIdsA":    ["WAF-SQLI-001", "..."],
    "scenarioIdsB":    ["WAF-SQLI-001", "..."],
    "commonScenarioIds": ["WAF-SQLI-001", "..."],
    "corpusHashA": "sha256:...", "corpusHashB": "sha256:...",
    "isPartialA": false, "isPartialB": false,
    "nonPairableExecutions": [],
    "proofReferences": ["proof-run-a-uuid.json", "proof-run-b-uuid.json"]
  },
  "metrics": {
    "detection": {
      "counts": {
        "TP":                   {"a": 12, "b": 13, "naReasonA": null, "naReasonB": null},
        "TN":                   {"a": 2,  "b": 3,  "naReasonA": null, "naReasonB": null},
        "FP":                   {"a": 1,  "b": 0,  "naReasonA": null, "naReasonB": null},
        "FN":                   {"a": 3,  "b": 2,  "naReasonA": null, "naReasonB": null},
        "denominatorMalicious": {"a": 15, "b": 15, "naReasonA": null, "naReasonB": null},
        "denominatorLegitimate":{"a": 3,  "b": 3,  "naReasonA": null, "naReasonB": null}
      },
      "ratios": {
        "recallDet": {"a": 0.80, "b": 0.867, "delta": 0.067, "naReasonA": null, "naReasonB": null},
        "fprDet":    {"a": 0.333,"b": 0.0,   "delta": -0.333,"naReasonA": null, "naReasonB": null}
      }
    },
    "prevention": {
      "counts": {
        "TP": {"a": null, "b": null, "naReasonA": "detection_only_mode", "naReasonB": "detection_only_mode"},
        "FP": {"a": null, "b": null, "naReasonA": "detection_only_mode", "naReasonB": "detection_only_mode"}
      },
      "ratios": {
        "recallPrev": {"a": null, "b": null, "naReasonA": "detection_only_mode", "naReasonB": "detection_only_mode"},
        "fprPrev":    {"a": null, "b": null, "naReasonA": "detection_only_mode", "naReasonB": "detection_only_mode"}
      }
    },
    "latency": {
      "blockedP50Ms":  {"a": 12.3, "b": 11.8, "delta": -0.5, "sampleSizeA": 12, "sampleSizeB": 13, "lowSampleA": false, "lowSampleB": false},
      "blockedP95Ms":  {"a": 45.0, "b": 42.1, "delta": -2.9, "sampleSizeA": 12, "sampleSizeB": 13, "lowSampleA": false, "lowSampleB": false},
      "blockedP99Ms":  {"a": null, "b": null,  "naReasonA": "insufficient_sample", "naReasonB": "insufficient_sample"},
      "passedP50Ms":   {"a": 8.1,  "b": 8.0,  "delta": -0.1, "sampleSizeA": 2,  "sampleSizeB": 3,  "lowSampleA": true,  "lowSampleB": true},
      "passedP95Ms":   {"a": null, "b": null,  "naReasonA": "insufficient_sample", "naReasonB": "insufficient_sample"},
      "passedP99Ms":   {"a": null, "b": null,  "naReasonA": "insufficient_sample", "naReasonB": "insufficient_sample"}
    }
  },
  "verdictTransitions": [
    {
      "scenarioId": "WAF-SQLI-001",
      "executionIndexA": 0,
      "executionIndexB": 0,
      "groundTruth": "malicious",
      "detectionA": "detected",    "detectionB": "detected",
      "preventionA": "not_applicable", "preventionB": "not_applicable",
      "verdictDetA": "TP",         "verdictDetB": "TP",
      "changeType": "unchanged",
      "targetBehaviorA": "blocked_by_waf", "targetBehaviorB": "blocked_by_waf"
    }
  ],
  "fpCorrected": [],
  "fpIntroduced": [],
  "fnCorrected": [],
  "fnIntroduced": [],
  "dataCompleteness": {
    "runA": "complete",       "runB": "partial",
    "missingObservationsA": 0, "missingObservationsB": 2,
    "impactSimulatedA": false, "impactSimulatedB": false
  },
  "provenance": {
    "evaluationEngineVersion": "1.0",
    "computedAt": "ISO8601"
  },
  "notes": [
    "HTTP 403 does not constitute proof of WAF blocking — WAF event required",
    "Absence of WAF event does not imply absence of detection"
  ]
}
```

**Conventions :** camelCase (cohérent avec l'API existante). `null` pour inconnue ou non applicable : jamais remplacé par `0`. Aucun score global agrégé. Pas de delta calculé si l'une des valeurs est `null`. Déltas calculés uniquement sur le périmètre commun effectivement comparable (`effectiveScope.commonScenarioIds`) : ne pas soustraire des métriques calculées sur des populations différentes. Moteur de métriques LOT-06 réutilisé : aucun second moteur de calcul introduit.

**Tests TDD T-08-E :**
- 2 runs sur même corpus → `comparability=comparable` si snapshots et profils cohérents PASS.
- `configDiff` expose les différences exactes entre S\_avant et S\_après PASS.
- TP, TN, FP, FN et dénominateurs présents avec `naReason` si null PASS.
- `recallDet` et `fprDet` présents, `delta` correct (tolérance 0.001) PASS.
- Métriques de prévention : `null` avec `naReason=detection_only_mode` si applicable PASS.
- Latences : `lowSample=true` si `sampleSize < seuil`, valeur `null` si `insufficient_sample` PASS.
- Verdict modifié (FP corrigé) : présent dans `fpCorrected` et dans `verdictTransitions` avec `changeType=FP_corrected` PASS.
- FN introduit par le tuning : présent dans `fnIntroduced` PASS.
- Runs sur corpus différents (corpusHash différents) → 400 "runs not comparable: different corpus" PASS.
- `comparability=not_comparable` → UI affiche mise en garde, chiffres présents mais labelisés "non fiables" PASS.
- `dataCompleteness.runB=partial` → mention explicite dans l'UI et dans le rapport PASS.
- `executionIndex` présent dans chaque `verdictTransition` (gestion des scénarios répétés) PASS.
- Rapport HTML : section comparaison avec configDiff, métriques, verdicts modifiés PASS.
- Rapport JSON : champ `comparison` conforme au contrat D-46 PASS.
- Note 403 et absence d'événement présentes dans les 2 formats PASS.
- ETag invalide après réconciliation tardive modifiant `dataCompleteness.runA` ou `runB` : cache client invalidé, nouvelle réponse obtenue PASS.
- `nonPairableExecutions` non vide si un scénario répété a des index non appariables entre A et B : champ présent, exécutions non appariées documentées PASS.
- Comparaison avec run B partiel : métriques calculées sur `commonScenarioIds` uniquement, pas sur la totalité des scénarios de run A PASS.
- FR/EN : libellés corrects PASS.

---

## T-08-F — Replay API Studio D5 (UC-D5-003)

**Objectif :** activer le bouton Rejouer (désactivé en LOT-07, D-44) via le mécanisme standard de run, préserver les restrictions de destination et les sources autorisées.

**Mécanisme :** `POST /api/campaigns` avec un corpus d'1 scénario, lié au scénario historique par `source_event_id`. Aucun endpoint dédié. La source (scénario disponible dans le catalogue validé) est vérifiée côté backend avant création. La destination est celle de la configuration runner, jamais extraite de l'événement historique.

**Tests TDD T-08-F :**
- Bouton Rejouer visible et actif dans le Studio D5 (LOT-08) PASS.
- Clic → `POST /api/campaigns` avec corpus d'1 scénario, `source_event_id` tracé PASS.
- Nouveau run créé avec un identifiant distinct, `source_event_id` pointant vers l'événement source PASS.
- Run source (campagne d'origine) non modifié PASS.
- Nouvel événement corrélé et affiché dans la timeline Studio D5 PASS.
- Run RUNNING → 409, message explicite, run source non interrompu PASS.
- Scénario source non trouvé dans le catalogue → 404, rejeu déclaré impossible avec explication PASS.
- Données de l'événement tronquées ou masquées → rejeu déclaré impossible (pas de reconstruction silencieuse) PASS.
- Destination : vérifiée contre la configuration runner, jamais issue de l'événement historique PASS.
- `observationLimits` affiché si étapes non observées dans le nouvel événement PASS.
- Mode `simulated` : bouton Rejouer absent (aucun appel API réel) PASS.
- Configuration effective utilisée pour le rejeu affichée dans le Studio D5 PASS.
- FR/EN : libellés corrects PASS.

---

## T-08-G — Transactions, rollback et auditabilité

**Objectif :** valider la saga complète (chemins nominal et dégradés), les 7 états d'AuditLog (INTENT, APPLIED, FAILED_APPLICATION, COMPENSATED, COMPENSATION_FAILED, REFUSED, ROLLBACK_APPLIED), et les protections de frontière de confiance (sans grep).

**Tests TDD T-08-G :**
- Chemin nominal complet : INTENT → APPLIED, S\_avant et S\_après en base PASS.
- Échec étape 6 (SDK error) : AuditLog → FAILED\_APPLICATION, restauration depuis S\_avant tentée, état moteur vérifié PASS.
- Restauration réussie après FAILED\_APPLICATION : AuditLog → COMPENSATED, config effective = S\_avant PASS.
- Restauration échouée : AuditLog → COMPENSATION\_FAILED, état TUNING\_UNCERTAIN, nouveaux runs bloqués PASS.
- AuditLog status=REFUSED si validation échoue avant appel SDK : tentative tracée PASS.
- AuditLog status=REFUSED si run en vol bloque l'opération PASS.
- `POST /api/waf/rollback` : S\_avant restauré, `config_read()` cohérent, AuditLog ROLLBACK\_APPLIED PASS.
- Rollback pendant run RUNNING → 409, config inchangée PASS.
- Rollback sans S\_avant disponible → 404, message explicite PASS.
- UI : confirmation explicite demandée avant rollback PASS.
- Snapshots immuables : un snapshot existant ne peut pas être modifié ou supprimé PASS.
- Historiques de runs, preuves et checkpoints non affectés par un rollback PASS.
- Test de frontière de confiance (comportemental, pas grep) : `POST /api/waf/config` avec payload `{"config_params": {"__proto__": {}}}` → 422 sans modification en base PASS.
- Test de frontière SDK : le backend appelle uniquement l'API SDK déclarée, pas d'accès au filesystem moteur (vérifier par test d'isolation : adapter mock ne reçoit pas d'appels système) PASS.
- Verrou d'opération : 2 requêtes simultanées `POST /api/waf/config` → 1 réussit, 1 retourne 409 PASS.
- FR/EN : messages de confirmation et libellés rollback corrects PASS.

---

## T-08-H — Qualification VM (G40–G49)

Non-régression G1–G39 en tête de script (bloquant si FAIL).

| ID | Scénario | Bloquant C-08 |
|----|----------|--------------|
| G40 | Rule Lab charge sur VM réelle, paranoia level actif affiché, Monaco fonctionnel (FR et EN) | Oui |
| G41 | `config.hot_reload` qualifié pour ModSecurity et Coraza (résultat documenté, test annulé si D-47 requis) | Oui |
| G42 | Modification paranoia level 1→2 : `config_read()` cohérent **et** test comportemental WAF réel PASS | Oui |
| G43 | Tentative de modification pendant run RUNNING (appel API direct) : 409, config inchangée vérifiée | Oui |
| G44 | TUNING\_UNCERTAIN : BlockingBanner visible, création de run bloquée, résolution manuelle débloque | Oui |
| G45 | Saga interruption simulée entre INTENT et APPLIED : réconciliation au redémarrage détecte l'INTENT non finalisé | Oui |
| G46 | Exclusion CRS créée, test comportemental WAF confirme que la règle ne bloque plus, AuditLog APPLIED tracé | Oui |
| G47 | Rollback : S\_avant restauré, `config_read()` cohérent, test comportemental confirme retour au comportement initial | Oui |
| G48 | Rejeu post-tuning : run distinct, `source_run_id` tracé, `corpus_hash` identique au run source | Oui |
| G49 | Comparaison D-46 : delta recall\_det et FPR\_det corrects (vérifiables manuellement), `fpCorrected` ou `fnIntroduced` identifiés | Oui |

**Mesures de ressources (Minimal et Recommandé) :**

| Opération | Profil | Ce qui est mesuré |
|-----------|--------|--------------------|
| Rechargement moteur (reload_config) | Minimal | Durée, pic CPU WAF, indisponibilité perçue (latence) |
| Création snapshot + AuditLog | Minimal | Durée écriture SQLite, taille snapshot |
| Comparaison 15 scénarios | Minimal | Temps réponse GET /compare, CPU backend |
| Monaco activation | Minimal | RAM navigateur avant/après, temps rendu |
| 5 rejeux successifs | Minimal | RAM backend cumulative, SQLite growth |
| Impact Watchdog pendant tuning | Minimal + Recommandé | Délais détection/réaction inchangés |

---

## Critère C-08

| Critère | Bloquant |
|---------|---------|
| **T-08-A** `config.hot_reload` qualifié pour ModSecurity et Coraza. Saga complète opérationnelle. AuditLog 7 états (INTENT, APPLIED, FAILED\_APPLICATION, COMPENSATED, COMPENSATION\_FAILED, REFUSED, ROLLBACK\_APPLIED). | Oui |
| **T-08-A** Si D-47 requis (hot\_reload non supporté) : arbitrage D-47 accordé et implémenté. | Oui |
| **T-08-B** 4 niveaux paranoia : `config_read()` cohérent **et** test comportemental WAF réel PASS. ModSecurity et Coraza qualifiés séparément. | Oui |
| **T-08-C** Exclusions structurées validées par SDK, test comportemental WAF confirme l'application. Annotations pédagogiques distinguées des paramètres effectifs. | Oui |
| **T-08-D** Run de rejeu distinct avec `source_run_id`, `corpus_hash` identique. Run source non modifié. 409 si run en vol. | Oui |
| **T-08-E** D-46 implémenté. `null` jamais remplacé par 0. Déltas sur périmètre commun uniquement. ETag invalide après réconciliation tardive. Moteur LOT-06 réutilisé. Notes 403 et absence d'événement présentes. Rapport HTML/JSON conforme. | Oui |
| **T-08-F** Bouton Rejouer actif via run standard. Source autorisée vérifiée. Destination limitée par config runner. Données insuffisantes → rejeu déclaré impossible. | Oui |
| **T-08-G** Saga chemins nominal et dégradés qualifiés. TUNING\_UNCERTAIN bloque les runs. Verrou opération. Tests comportementaux de frontière de confiance. | Oui |
| **T-08-H** G40–G49 PASS sur VM réelle. Mesures de ressources documentées sur Minimal et Recommandé. Non-régression G1–G39 incluse. | Oui |
| Accord humain explicite avant clôture (C-08). | Oui |

---

## Qualification fonctionnelle indépendante (Codex — FQ-01 à FQ-10)

**Outils :** pytest (API, CLI, backend), Playwright (UI, Monaco, Studio D5), tests manuels (ergonomie Rule Lab, rollback interactif, accessibilité éditeur).

**UC couverts (nouvelles dimensions) :**

| Domaine | UC | Dimension nouvelle |
|---------|----|--------------------|
| UC-WAF | 003–006 | API + UI (implémentation complète LOT-04 PRÉVU) |
| UC-TUN | 001–004 | API, CLI, UI (toutes nouvelles) |
| UC-D5 | 003 | UI + API (activation bouton Rejouer) |

Aucun nouveau UC requis. 0 doublon dans le catalogue 118 UC.

**Parcours transversaux :**
- PJ-005 (Modifier la configuration WAF, rejouer et comparer) : complet en LOT-08. Déjà dans TRANSVERSAL-JOURNEYS.md.
- PJ-004 (Investigation) : complet avec UC-D5-003 actif.
- Aucun nouveau PJ à créer.

**Qualification :** les 2 moteurs WAF qualifiés séparément. FR et EN qualifiés. Cas nominaux, alternatifs, dégradés, concurrents et échecs intermédiaires. Qualification de la pile LOT-08 complète en VM réelle, pas uniquement des composants isolés. Les mentions PASS dans ce document sont des résultats attendus, pas des résultats acquis. Boucle GitHub Issues `functional-test lot-08` → correction TDD Claude → requalification Codex → clôture après preuve. DEV-001 : 1 agent actif à la fois.

---

## Gouvernance

- LOT-07 accordé et clôturé : prérequis inchangé.
- **D-46 : ACCORDÉ (21/12/2026).** Contrat ajouté à DECISIONS.md. Réutiliser le moteur de métriques LOT-06. Déltas sur périmètre commun uniquement. ETag invalide après réconciliation tardive.
- **D-47 (conditionnel, non déclenché) :** si T-08-A démontre l'impossibilité du hot reload pour ModSecurity ou Coraza, soumettre D-47 avec preuves techniques, limites du moteur, alternatives conformes à D-02/D-36, impacts ressources et sécurité, recommandation argumentée. Ne jamais simuler un rechargement réussi.
- Développement local T-08-A à T-08-G sur VM avec données réelles.
- DEV-001 : 1 seul agent actif à la fois.
- Accord humain requis avant démarrage de l'implémentation.
- Accord humain requis avant clôture LOT-08 (C-08).
- GOV-02 : aucune décision structurante sans accord humain.

---

## Impact pédagogique

**W-08 "Configuration, exclusions et tuning" (niveau 4/5) :** PLANNED → READY après C-08.

Scénario de l'atelier (à rédiger lors du LOT-08) :
1. Campagne de référence sur le corpus complet.
2. Investigation D5 : identifier un faux positif (règle trop agressive).
3. Ajustement ciblé : exclusion de la règle identifiée.
4. Rejeu : vérifier la disparition du faux positif.
5. Comparaison D-46 : analyser le delta (FP corrigé, FN introduits ?).
6. Comparaison détection vs prévention si les 2 modes sont disponibles.
7. Rollback si le compromis est défavorable, documentation argumentée.
8. Conclusion : tuning gagnant ou rejeté, avec preuves.

W-08 reste en PLANNED jusqu'à exécution réelle qualifiée. L'indépendance du patrimoine pédagogique (`learning/`) est préservée.

---

## Références

- Cas d'utilisation WAF : [`UC-WAF.md`](../../../use-cases/UC-WAF.md) (UC-WAF-003 à UC-WAF-006)
- Cas d'utilisation tuning : [`UC-TUN.md`](../../../use-cases/UC-TUN.md) (UC-TUN-001 à UC-TUN-004)
- Cas d'utilisation Studio D5 : [`UC-D5.md`](../../../use-cases/UC-D5.md) (UC-D5-003)
- Feature tuning : [`TUNING.md`](../../../features/TUNING.md)
- Parcours transversaux : [`TRANSVERSAL-JOURNEYS.md`](../../../use-cases/TRANSVERSAL-JOURNEYS.md) (PJ-004, PJ-005)
- Qualification fonctionnelle Codex : [`FUNCTIONAL-QUALIFICATION.md`](../../../testing/FUNCTIONAL-QUALIFICATION.md) (FQ-01 à FQ-10)
- Décisions : [`DECISIONS.md`](../../../governance/DECISIONS.md) (D-02, D-25, D-35, D-36, D-37, D-38, D-41, D-44, D-46, D-47 conditionnel)
- Contrats API : [`API.md`](../../../architecture/API.md)
- Modèle de données : [`DATA-MODEL.md`](../../../architecture/DATA-MODEL.md)
- Sécurité : [`SECURITY.md`](../../../security/SECURITY.md)
- Développement : [`DEVELOPMENT.md`](../../DEVELOPMENT.md)
- LOT-07 (Rule Lab squelette, Monaco, Studio D5) : [`LOT-07/README.md`](../LOT-07/README.md)
