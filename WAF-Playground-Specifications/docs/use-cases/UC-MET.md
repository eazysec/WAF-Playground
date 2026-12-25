# UC-MET — Métriques et rapports

**Domaine :** Calcul des métriques et génération de rapports
**Lots de référence :** LOT-06
**Acteurs :** Analyste, Formateur, Chercheur
**Version du document :** 1.0

---

## UC-MET-001 — Calculer les métriques de détection et prévention par matrices distinctes

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Analyste |
| Objectif | Calculer les métriques TP/TN/FP/FN de détection et de prévention à partir des 5 champs LOT-05, par matrices indépendantes |
| Exigences | D-05, D-41, FUN-006, FUN-010, UX-002, UX-008 |
| Lots | LOT-06 |
| Interfaces | API |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | PRÉVU |
| Testable dès | LOT-06 |
| Bloquant pour | UC-MET-003, UC-MET-004 |

**Critères d'acceptation :**
1. La matrice de détection est calculée sur les cas où `scenario_classification ∈ {malicious, benign}`, `detection_status ∈ {detected, not_detected}` et `provenance ∈ {OBSERVED, INFERRED}`.
2. La matrice de prévention est calculée sur les cas où `scenario_classification ∈ {malicious, benign}`, `action ∈ {blocked, allowed, detected_only}` et `waf_mode = "prevention"`.
3. Les métriques calculées sont : recall_det, FPR_det, FNR_det, précision_det, F1_det, accuracy_det pour la détection ; recall_prev, FPR_prev pour la prévention.
4. Dénominateur zéro : `metric_value=NULL`, `na_reason` renseigné, `numerator` et `denominator` exposés.
5. Mode detection-only, attaque détectée non bloquée : TP_det et `prevention_eligibility="not_applicable"` (pas FN_prev).
6. `waf_mode="unknown"` : `prevention_eligibility="unknown"` (pas `"not_applicable"`).
7. Inconnus, erreurs, non applicables et ambigus sont comptés séparément, jamais dans les dénominateurs des matrices.
8. Un code HTTP 403 n'est pas assimilé à un blocage WAF prouvé : `detection_status` est indépendant du code HTTP.
9. `GET /api/runs/{id}/metrics` retourne toutes les métriques avec `numerator`, `denominator`, `na_reason`, `metric_category`.

**Tests associés :** T-06-D, T-06-E, G20, G21, G22
**Qualification :** NON_EXÉCUTÉ — LOT-06 en attente C-05

---

## UC-MET-002 — Calculer les métriques de performance comparées entre adaptateurs

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Analyste, Chercheur |
| Objectif | Mesurer et comparer les latences par type d'action entre adaptateurs WAF sur un même corpus |
| Exigences | D-05, D-41, FUN-006 |
| Lots | LOT-06 |
| Interfaces | API |
| Version cible | V1 |
| Criticité | Normale |
| Maturité | PRÉVU |
| Testable dès | LOT-06 |
| Bloquant pour | UC-MET-003, UC-MET-004 |

**Critères d'acceptation :**
1. Les latences sont publiées séparément selon `action` : bloquées, passantes, erreur. Elles ne sont pas mélangées dans un P99 commun.
2. P50/P95/P99 en ms, `metric_category="distribution"`. `sample_size` et `percentile_method` sont exposés.
3. `low_sample` est activé quand l'échantillon est insuffisant selon la méthode employée (seuil non figé à 30).
4. L'overhead relatif baseline (A vs C, B vs C) est calculé uniquement sur les scénarios avec même résultat observé.
5. La comparabilité d'une expérience est qualifiée : `comparable` / `comparable_with_reservations` / `not_comparable`. Une comparaison `not_comparable` n'est pas présentée comme un résultat fiable.
6. `GET /api/experiments/{id}/metrics` retourne les métriques A vs C, B vs C, A vs B avec `comparability`.

**Tests associés :** T-06-D, T-06-E
**Qualification :** NON_EXÉCUTÉ — LOT-06 en attente C-05

---

## UC-MET-003 — Générer un rapport HTML

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Analyste, Formateur |
| Objectif | Produire un fichier HTML autonome, consultable offline et sans dépendance externe, contenant les métriques et verdicts d'un run |
| Exigences | D-05, D-41, FUN-006 |
| Lots | LOT-06 |
| Interfaces | CLI, API |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | PRÉVU |
| Testable dès | LOT-06 |
| Bloquant pour | Usage pédagogique offline (ateliers W-06, W-07, W-09) |

**Critères d'acceptation :**
1. Le fichier HTML est autonome : CSS inline, aucune URL externe (`http://`, `https://`, `//` absents du source), aucune font externe.
2. Le contenu non fiable (noms de scénarios, descriptions, valeurs issues des logs) est échappé via `html.escape()` : `<script>` dans un nom devient `&lt;script&gt;`.
3. Le rapport est lisible sans JavaScript (contenu principal sans JS).
4. Structure minimale : en-tête run + snapshot, synthèse métriques, tableau verdicts, inconnues, complétude, notes de comparabilité.
5. `data_completeness != "complete"` : mention explicite dans le rapport.
6. `comparability="not_comparable"` : section de mise en garde présente.
7. Les données avec `impact_simulated=True` sont identifiées visuellement et par `data-simulated="true"`.
8. Le rapport est lisible indépendamment du dashboard LOT-07.

**Tests associés :** T-06-G
**Qualification :** NON_EXÉCUTÉ — LOT-06 en attente C-05

---

## UC-MET-004 — Générer un rapport JSON

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Analyste, Développeur |
| Objectif | Produire un fichier JSON structuré, versionné et réutilisable contenant les métriques complètes d'un run |
| Exigences | D-05, D-41, FUN-006 |
| Lots | LOT-06 |
| Interfaces | CLI, API |
| Version cible | V1 |
| Criticité | Normale |
| Maturité | PRÉVU |
| Testable dès | LOT-06 |
| Bloquant pour | Automatisation de benchmarks, intégration outillage externe |

**Critères d'acceptation :**
1. Le rapport JSON est valide selon le schéma versionné (`schema_version` présent).
2. Les ratios exposent `value`, `numerator`, `denominator`, `na_reason`, `metric_category="ratio"`.
3. Les distributions exposent `value`, `sample_size`, `percentile_method`, `low_sample`, `metric_category="distribution"` ; `numerator` et `denominator` sont absents.
4. `data_completeness` est explicite dans le rapport.
5. `comparability="not_comparable"` : section de mise en garde présente.
6. Les données simulées sont identifiées par `"_simulated": false` ou note explicite.
7. `raw_data` est absent du rapport.

**Tests associés :** T-06-G
**Qualification :** NON_EXÉCUTÉ — LOT-06 en attente C-05

---

## UC-MET-005 — Vérifier que HTML et JSON partagent le même moteur de calcul

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Développeur |
| Objectif | Garantir que les 2 formats de rapport utilisent le même `metrics_engine` sans duplication de logique de calcul |
| Exigences | D-41 |
| Lots | LOT-06 |
| Interfaces | Bash (tests) |
| Version cible | V1 |
| Criticité | Normale |
| Maturité | PRÉVU |
| Testable dès | LOT-06 |
| Bloquant pour | Cohérence des résultats entre formats |

**Critères d'acceptation :**
1. Le module `report_generator` lit les données consolidées via les repositories : il n'implémente pas de logique de calcul de métriques.
2. Le `metrics_engine` est le seul point de calcul des métriques : il est indépendant de l'API et du `report_generator`.
3. Pour un même run, les valeurs produites par le rapport HTML et le rapport JSON sont identiques.
4. `metrics_engine` est déclenché explicitement ou protégé par un verrou applicatif si déclenché périodiquement (prévention des doublons avec plusieurs workers FastAPI).
5. Aucune logique métier de calcul TP/TN/FP/FN ne figure dans le générateur de rapports.

**Tests associés :** T-06-D, T-06-G
**Qualification :** NON_EXÉCUTÉ — LOT-06 en attente C-05
