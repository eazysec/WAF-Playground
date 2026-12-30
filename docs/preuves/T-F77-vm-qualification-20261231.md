# Preuve de qualification — F77 : Correction data_completeness

**Date** : 2026-12-31
**Branche** : transversal/lot14-cloture
**Commit** : 05b9b6d
**VM** : waf-user@192.168.56.101

---

## 1. Contexte

F77 corrige la sémantique de `data_completeness` dans `run_evaluation.py` et la restitution
pédagogique dans le frontend et les rapports HTML/JSON.

Ancienne sémantique fautive : `frozen + finalized audit cursor + events → "partial"` (implicite :
des données ont été perdues), alors qu'il s'agit d'un run normal sans perte connue.

Nouvelle sémantique :
- Pertes détectées → `partial` (inchangé)
- Non frozen (collecte en cours) → `unknown`
- Frozen + WAF applicable + audit finalisé + événements → `unknown` (exhaustivité non garantie)
- Frozen + WAF applicable sans événements → `incomplete`
- Frozen + WAF non applicable + événements HTTP target → `unknown`
- Frozen + WAF non applicable sans événements → `incomplete`

---

## 2. Tests locaux — résultats avant commit

### Backend (276 PASS)

```
pytest tests/lot06 tests/lot10 tests/lot14 tests/glossary tests/security tests/architecture -q
4 failed (pré-existants), 276 passed
```

Échecs pré-existants inchangés :
- `test_comparison_requires_matching_snapshot_and_outcome` (clé `study_variable_differences` extra)
- `test_no_stacktrace_in_404`, `test_cors_no_wildcard`, `test_sql_integrity_after_injection_attempt`
  (tests sécurité — besoin d'un contexte différent)

### TDD F77 spécifiques (16 PASS)

```
pytest tests/lot14/test_tdd_lot14_f77.py -v
16 passed
```

Chemins couverts :
- Drops → `partial` (dropped_count + drop_reasons)
- Non frozen → `unknown`
- Frozen + WAF applicable + audit finalisé + WafEvent → `unknown`
- Frozen + WAF applicable + audit finalisé + target_event → `unknown`
- Frozen + WAF applicable + audit finalisé, pas d'événements → `incomplete`
- Frozen + WAF applicable, audit non finalisé → `incomplete`
- Frozen + WAF applicable, pas de curseurs → `incomplete`
- Frozen + no-waf + target_event → `unknown`
- Frozen + no-waf, pas d'événements → `incomplete`
- Fallback adapter_type=None : curseur source_name="audit" → WAF applicable
- Fallback adapter_type=None : pas de curseur audit → WAF non applicable
- adapter_type explicite prime sur fallback

### Frontend (261 PASS)

```
npx vitest run  (depuis src/frontend)
5 failed (pré-existants), 261 passed
```

Échecs pré-existants inchangés :
- t07c (2) : modifications F76 en cours sur Adapters.tsx — non F77
- t07g (1), t08 (2) : pré-existants depuis avant F77

Tests F77 passants :
- `t07f.test.tsx` : 20/20 (HTML viewer, partial notice, camelCase fixtures)
- `t09-ux.test.tsx` : 21/21 (complétude traduite FR/EN, fixtures corrigées)

### TypeScript

```
npx tsc --noEmit → aucune erreur
```

---

## 3. Qualification VM

### Backend déployé

Fichiers copiés sur `/home/waf-user/src/` :
- `src/backend/services/run_evaluation.py`
- `src/backend/api/routers/observability.py`
- `src/core/services/report_generator.py`

Backend redémarré : `docker restart waf-backend` → `healthy` en < 10 s.

### Vérification /api/reports

```
curl -sk https://192.168.56.101/api/reports
HTTP 200
```

Runs sélectionnés pour vérification :

| runId (préfixe) | adapterType | Expected | Obtenu |
|---|---|---|---|
| `ba6a4639` | modsecurity-crs | `unknown` | ✓ `unknown` |
| `f357a039` | modsecurity-crs | `incomplete` | ✓ `incomplete` |

### Vérification /api/runs/{id}/completeness

```
GET /api/runs/ba6a4639.../completeness
→ {"data_completeness":"unknown","dropped_count":0,"drop_reasons":[]}

GET /api/runs/f357a039.../completeness
→ {"data_completeness":"incomplete","dropped_count":0,"drop_reasons":[]}
```

### Vérification rapports HTML (libellés FR)

**Run `ba6a4639` (unknown) :**
- Label : `Indéterminée` ✓
- Notice : `Collecte terminée` ✓
- CSS : `notice-info` ✓
- Attribut : `data-simulated="true"` ✓

**Run `f357a039` (incomplete) :**
- Label : `Incomplète` ✓
- Notice : `Données insuffisantes` ✓
- CSS : `notice-info` ✓
- Attribut : `data-simulated="true"` ✓

---

## 4. Fichiers modifiés

| Fichier | Nature |
|---|---|
| `src/backend/services/run_evaluation.py` | Logique `_completeness()` + kwarg `adapter_type` |
| `src/backend/api/routers/observability.py` | 4 call sites — passage de `adapter_type` |
| `src/core/services/report_generator.py` | Libellés FR + `notice-info` + notices état |
| `src/frontend/src/lib/formatCompleteness.ts` | Traductions `incomplete`/`unknown` |
| `src/frontend/src/routes/Reports.tsx` | 3 notices distinctes par état |
| `src/frontend/src/test/t07f.test.tsx` | Fixtures camelCase + `mockFetchWithHtmlReport` |
| `src/frontend/src/test/t09-ux.test.tsx` | Fixtures camelCase (cassées depuis F75) |
| `tests/lot06/test_persisted_telemetry.py` | Mise à jour l.362 : `"partial"` → `"unknown"` |
| `tests/lot06/test_synthetic_evaluation.py` | Mise à jour l.59, 213 : libellés FR |
| `tests/lot14/test_tdd_lot14_f77.py` | 16 TDD couvrant tous les chemins |

---

## 5. Résultat

Qualification VM réussie. F77 est DONE.
