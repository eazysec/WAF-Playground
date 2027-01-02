# Preuve de qualification — F104 : extensibilité corpus déclaratif

**Date** : 2027-01-02  
**Branche** : feat/f104-corpus-declaratif  
**VM** : waf-user@192.168.56.101

---

## Phase 0 — Vérifications statiques

| Contrôle | Résultat | Valeur |
|---|---|---|
| Syntaxe YAML (22 fichiers) | PASS | Aucune exception |
| IDs uniques | PASS | Aucun doublon |
| Tests unitaires ScenarioRegistry | 20/20 PASS | — |
| Cohérence REF-01 ↔ corpus | PASS | 22/22 IDs |

---

## Phase 1 — Découverte automatique

| Contrôle | Résultat | Valeur |
|---|---|---|
| Ajout WAF-TEST-001.yaml (zero code) | PASS | Fichier copié, backend redémarré |
| GET /api/scenarios après restart | PASS | total=23, WAF-TEST-001 présent |
| GET /api/learning/workshops | PASS | QF-01 présent, workspace=administration |
| REF-01 ne mentionne pas WAF-TEST-001 | CONFIRMÉ | Dérive volontairement non reflétée |
| Tests unitaires avec WAF-TEST-001 | 20/20 PASS | Tests auto-référentiels (>= N fichiers) |

---

## Phase 2 — Exécution sur VM réelle

| Contrôle | Résultat | Valeur |
|---|---|---|
| Campagne QF-F104-extensibility-test créée | PASS | ID: 8c3177ef-24fe-4118-b1e3-8e31b1c81aaf |
| corpus_snapshot_json figé à la création | PASS | ['WAF-BENIGN-001', 'WAF-TEST-001'] |
| Expérience démarrée (Coraza CRS) | PASS | ID: 904778f7-e931-4fbc-8754-4b05af5b9024 |
| Résultat WAF-TEST-001 | PASS | allowed (attendu : allowed) |
| Résultat WAF-BENIGN-001 | PASS | allowed (référence) |
| Latence p50 (both allowed) | PASS | 14.5 ms |

---

## Phase 3 — Reports

| Contrôle | Résultat | Valeur |
|---|---|---|
| Campagne QF-F104 dans GET /api/reports | PASS | runId: a4073550-997a-4f3d-bba6-94bb28a41046 |
| 2 verdicts dans le rapport JSON | PASS | WAF-BENIGN-001, WAF-TEST-001 |
| Métriques performance calculées | PASS | latency_p50_ms_passed: 14.5 |

---

## Phase 4 — Versionnage et immutabilité

| Contrôle | Résultat | Valeur |
|---|---|---|
| Hash v1.0 (local) | sha256:be93e37fe22e86c2... | 23 scénarios |
| Hash v1.1 après modif notes+version | sha256:4821dc8155084d61... | Différent ✓ |
| Hash v1.1 (VM) | sha256:4821dc8155084d61... | Identique local=VM ✓ |
| Snapshot campagne v1.0 préservé | PASS | path=/lab/http?qual=f104 |
| Snapshot campagne v1.1 différent | PASS | Hash de snapshot différent |
| 2e campagne créée (v1.1) | PASS | ID: 226043c7-afa1-4a07-a19b-02cbcdb8ab37 |

---

## Phase 5 — Playwright sur VM réelle

| Test | Résultat |
|---|---|
| F104-1 : QF-01 visible onglet Administration | PASS |
| F104-2 : QF-01 absent onglet Expérimentation | PASS |
| F104-3 : QF-01 aucun bouton Démarrer (nature administrative) | PASS |
| F104-4 : WAF-TEST-001 visible dans /scenarios | PASS |
| F104-5 : API /api/scenarios retourne WAF-TEST-001, total ≥ 23 | PASS |
| F104-6 : REF-01 v1.1 — colonnes non dupliquées | PASS |
| F104-7 : POST /start REF-01 — retourne ok, pas de checkpoint | PASS |
| **Total** | **7/7 PASS** |

Suite complète Playwright : 106 passed (8 pre-existants hors périmètre F104).

---

## Phase 6 — Retrait propre

| Contrôle | Résultat | Valeur |
|---|---|---|
| Retrait WAF-TEST-001.yaml (local + VM) | PASS | Fichiers supprimés |
| Retrait QF-01 (local + VM) | PASS | Fichiers supprimés |
| Backend redémarré après retrait | PASS | — |
| GET /api/scenarios : total revenu | PASS | total=22, WAF-TEST-001 absent |
| GET /api/learning/workshops : QF-01 absent | PASS | total=18 |
| Résultats campagne QF-F104 toujours accessibles | PASS | 2 résultats (WAF-BENIGN-001 + WAF-TEST-001) |
| Tests unitaires après retrait | 20/20 PASS | — |

---

## Défauts identifiés et corrections appliquées

| Défaut | Correction | Nature |
|---|---|---|
| Tests `test_loads_22_scenarios` et `test_valid_ids_count` encodaient 22 comme constante absolue | Remplacés par comparaison au nombre réel de fichiers WAF-*.yaml dans le répertoire | Tests auto-référentiels |
| REF-01 dupliquait 5 colonnes disponibles dans GET /api/scenarios (catégorie, classification, difficulté, titre, id complet) | REF-01 v1.1 : 3 colonnes uniquement (ID, Ce qu'il teste, Ateliers). Note de dérive et renvoi vers /scenarios | Contenu pédagogique |

---

## Comportement POST /start pour REF-01

- `nature: administrative` → `ctaType = null` dans WorkshopDialog.tsx (ligne 48)
- Condition `showStartZone && isStartable && ctaType !== null` échoue à la 3e condition
- **Bouton non rendu** pour REF-01 : comportement correct, aucune action corrective nécessaire
- Route `POST /api/learning/workshops/REF-01/start` accessible directement mais sans effet de bord (`requires_checkpoint: false`)

---

## Invariants démontrés (F104)

1. **Zéro code** : ajout, modification et retrait d'un scénario = opérations sur fichier YAML uniquement
2. **Zéro rebuild** : bind mount `./docs/scenarios:/app/docs/scenarios:ro` suffit
3. **Découverte automatique** : ScenarioRegistry charge tous les WAF-*.yaml au démarrage
4. **Snapshot figé** : `corpus_snapshot_json` capture l'état du corpus à la création de campagne
5. **Immutabilité historique** : résultats accessibles après retrait du YAML source
6. **Hash déterministe** : sha256 identique local/VM, sensible au version bump
7. **Dérive REF-01 prouvée** : WAF-TEST-001 non reflété dans REF-01 (non mis à jour) → correction appliquée (v1.1)
