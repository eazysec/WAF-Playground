# Preuve complémentaire — F95 / F-RLB

**Date** : 2027-01-03
**VM** : 192.168.56.101 (waf-user)
**Moteur actif** : ModSecurity v3.0.12, CRS 4.9.0 (inchangé depuis T-RLB-W08-qualification-modsec-20270102.md)
**Branche** : feat/f-rlb-rule-lab-w08

Ce document complète la preuve initiale en documentant les tests manquants identifiés lors
de la revue de validation humaine.

---

## 1. Tests unitaires — résultat complet (mesuré 2027-01-03)

**39/39 PASS** `tests/unit/test_rlb_conc_and_rollback.py`

| Classe | Tests | Résultat |
|--------|-------|---------|
| `TestGetPendingIntent` | 2 | PASS |
| `TestRollbackBlockedByIntent` | 2 | PASS |
| `TestExperimentStartBlockedByIntent` | 2 | PASS |
| `TestMigrationPrecheck` | 3 | PASS |
| `TestRollbackParams` | 3 | PASS |
| `TestSdkCustomFragment` | 8 | PASS |
| `TestSdkAuditEngine` | 16 | PASS |
| `TestIntegrityErrorConcurrentApply` | 3 | PASS ← **ajoutés** |

**350/350 PASS** suite complète (unit + lot14), mesuré 2027-01-03.

---

## 2. Tests IntegrityError DB-level — ajoutés (F-RLB-CONC)

3 tests ajoutés dans `tests/unit/test_rlb_conc_and_rollback.py`, classe `TestIntegrityErrorConcurrentApply`.
Utilisent une DB SQLite en mémoire réelle avec l'index partiel appliqué via `CREATE UNIQUE INDEX`.

| Test | Vérifie | Résultat |
|------|---------|---------|
| `test_second_intent_raises_integrity_error` | 2e INSERT INTENT → IntegrityError DB-level | PASS |
| `test_failed_application_allows_new_intent` | Après FAILED_APPLICATION commité, nouvelle INTENT possible | PASS |
| `test_intent_still_blocks_during_uncommitted_failed_application` | Pendant compensation non commitée, la 2e session est bloquée | PASS |

**Conclusion** : l'exclusion mutuelle est maintenue au niveau DB pendant toute la durée d'une INTENT,
y compris pendant la phase de compensation avant commit. Elle se lève uniquement après le commit
de la transition vers FAILED_APPLICATION ou COMPENSATED.

---

## 3. Playwright E2E F-RLB-02 / F-RLB-03 / F-RLB-04 — résultat contre VM (mesuré 2027-01-03)

**9/11 PASS, 2 SKIP**

`VM_IP=192.168.56.101 npx playwright test e2e/f-rlb-rule-lab-and-benchmark.spec.ts`

| Test | Résultat | Note |
|------|---------|------|
| G-RLB-02-01 — audit_engine Off → description mode Off | PASS | |
| G-RLB-02-02 — RelevantOnly → description | PASS | |
| G-RLB-02-03 — On → description | PASS | |
| G-RLB-02-04 — changement → avertissement hétérogène | PASS | |
| G-RLB-02-05 — sans changement → avertissement absent | PASS | |
| G-RLB-03-01 — lien Playground présent | PASS | |
| G-RLB-03-02 — lien pointe vers `/investigation?tab=playground` | PASS | |
| G-RLB-04-01 — section config-diff présente | PASS | |
| G-RLB-04-02 — exclusionsAdded affichées | SKIP | RunSnapshot limitation : exclusions absentes des runs VM actuels |
| G-RLB-04-03 — paranoiaLevel différents | SKIP | Aucune paire avec PLs distincts dans les 20 premiers runs |
| G-RLB-04-04 — "configurations identiques" | PASS | |

**Bugs corrigés dans le fichier de tests** (avant cette qualification) :
1. Filtre `r.status === 'COMPLETED'` → supprimé (l'API `/api/reports` ne retourne pas ce champ).
2. `return res.json()` → `return await res.json()` dans `getCompare()` (APIResponse disposed entre itérations).
3. Plafond 20 items sur les boucles G-RLB-04-02/03/04 (O(n²) sur 100 items provoquait un timeout 30 s).

**Causes des 2 SKIP** :
- G-RLB-04-02 : limitation documentée RunSnapshot (`transition_to_adapter_ready` ne capture pas la config WAF live → `configDiff.exclusionsAdded` toujours vide sur VM). La section `config-diff` est rendue (G-RLB-04-01 PASS) mais sans contenu d'exclusion.
- G-RLB-04-03 : parmi les 20 premiers runs disponibles, aucune paire n'a des niveaux de paranoïa distincts dans le compare endpoint. Le rendu des paranoiaLevel distincts n'est pas vérifié sur cette VM.

---

## 4. Anomalie détectée — isActive Coraza vs conteneur actif

`GET /api/adapters` retourne `Coraza CRS : isActive=true`, `ModSecurity : isActive=false`.
Mais `GET /api/waf/config/effective` retourne `product_version: "3.0.12"` (ModSecurity).
Le conteneur actif est `waf-playground-modsecurity:lot-14`.

**Cause probable** : lors d'une session de qualification précédente, un switch vers Coraza a été enregistré
dans la DB mais le conteneur Coraza n'était pas en production. La DB d'état adapters et l'état réel
du conteneur WAF sont désynchronisés.

**Impact** : le Rule Lab affiche l'adaptateur actif comme "Coraza" (champ DB), mais les Apply/Rollback
s'exécutent sur ModSecurity (conteneur actif). Pas d'erreur fonctionnelle car les adaptateurs partagent
le même volume de config. La discordance est visuelle dans l'UI Adapters.

**Non bloquant pour W-08** : la qualification W-08 (cycle Apply/Rollback) s'appuie sur les logs docker
et `GET /api/waf/config/effective` — ces 2 sources lisent l'état réel du conteneur ModSecurity.

---

## 5. Qualifications restant à réaliser

| Point | Statut | Prérequis |
|-------|--------|-----------|
| custom_fragment restauré VM | NON RÉALISÉ | Nécessite un Apply avec custom_fragment sur VM, puis Rollback |
| Coraza W-08 qualification | NON RÉALISÉE | Nécessite arrêt ModSecurity + démarrage `waf-playground-coraza:lot-09` |
| Anomalie isActive Coraza | Non corrigée | Corriger la DB ou redémarrer avec Coraza actif réel |
| G-RLB-04-02/03 avec données réelles | SKIP structurel | Nécessite des runs avec configDiff peuplé (RunSnapshot limitation) |
| F26 Codex qualification | NON RÉALISÉE | Identifier les G-xx F-RLB et appliquer le protocole FQ-01-10 |
