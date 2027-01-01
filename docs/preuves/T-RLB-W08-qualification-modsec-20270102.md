# Preuve de qualification — W-08 / F-RLB-01 à F-RLB-04

**Date** : 2026-12-27
**VM** : 192.168.56.101 (waf-user)
**Moteur** : ModSecurity v3.0.13, CRS 4.9.0
**Branche** : feat/f-rlb-rule-lab-w08

---

## 1. Contrôle positif — règle 941100 se déclenche avant exclusion

**Requête** : `GET /?xss=<script>alert(1)</script>` via HTTP Playground (shot `43d49a49`)
**Logs natifs (07:41:26)** : 5 règles déclenchées, score 20
- 941100 : XSS Attack Detected via libinjection
- 941110 : XSS Filter - Category 1: Script Tag Vector
- 941160 : NoScript XSS InjectionChecker: HTML Injection
- 941390 : Javascript method detected
- 949110 : Inbound Anomaly Score Exceeded (Total Score: 20)

---

## 2. Apply exclusion 941100 → in_sync=true

**Opération** : `POST /api/waf/config` `{"params":{"paranoia_level":1,"rule_engine":"blocking","exclusions":["941100"],"audit_engine":"On"}}`
**Résultat** : `in_sync=true` (ACK watcher confirmé)
**z-98-tuning-exclusions.conf** : `SecRuleRemoveById 941100`

---

## 3. Vérification comportementale — exclusion effective

**Requête** : même XSS via Playground (shot `90cf8a24`, 07:43:29)
**Logs natifs** : 4 règles, score 15 — 941100 **absente**
- 941110, 941160, 941390 : toujours déclenchées
- 949110 : score 15 (941100 retirait 5 points)

Concordance Playground + logs natifs : exclusion confirmée au niveau moteur.

---

## 4. Apply sans exclusion → vérification rollback

**Opération** : `POST /api/waf/config` `{"params":{"paranoia_level":1,"rule_engine":"blocking","exclusions":[]}}`
**in_sync=true** (ACK 08:06:09)
**Logs natifs (08:06:28)** : score 20, 5 règles dont 941100 — **941100 revenue**.

---

## 5. Rollback → restauration exclusion 941100

**Opération** : `POST /api/waf/rollback`
**Résultat** : `{"ok":true, "restored_to": {"exclusions":["941100"]}}`
**in_sync=true** (ACK 08:06:42)
**Logs natifs (08:06:56)** : score 15, 4 règles — **941100 absente à nouveau**.

---

## 6. Tableau synthétique — preuve native cycle complet

| Étape | Timestamp | Score | 941100 | in_sync |
|-------|-----------|-------|--------|---------|
| Contrôle positif (avant) | 07:41:26 | 20 | présente | — |
| Apply exclusion | 07:43 | 15 | absente | true |
| Apply sans exclusion | 08:06:28 | 20 | présente | true |
| Rollback | 08:06:56 | 15 | absente | true |

---

## 7. Run de campagne — métriques benchmark

**Run** : `cf1f1e25` (W-08-qual-exclusion-941100-run, modsecurity-crs, COMPLETED)
**Scenarios** : 15 (corpus complet V1), tous exécutés
**Métriques** : null (data_completeness: unknown)

**Limitation documentée** : les métriques sont indéterminées sur cette VM car le volume des logs WAF (`waf-playground_waf-logs-lot04`) n'est monté que dans le container `waf-waf`, pas dans backend/runner → NormalizedEvent non peuplée → recall_det/FPR_det = null. C'est une contrainte de déploiement de la VM, pas une limitation de la fonctionnalité.

**configDiff** : l'endpoint `/api/runs/A/compare/B` retourne la structure `configDiff` (exclusionsAdded/Removed, paranoiaLevel). Les exclusions n'apparaissent pas dans les snapshots car `RunSnapshot` ne capture pas la config WAF live (limitation backend, hors périmètre F-RLB-04).

---

## 8. Assertions du plan — bilan

| Assertion | Résultat |
|-----------|---------|
| Apply → snapshot créé | ✅ APPLIED (op_id vérifié) |
| Apply → in_sync | ✅ true |
| Apply → comportement natif Playground | ✅ 941100 absente (score 15) |
| Apply → comportement natif logs | ✅ logs docker confirment |
| Rollback → dimensions restaurées | ✅ exclusions:["941100"] |
| Rollback → in_sync | ✅ true |
| Rollback → comportement natif | ✅ 941100 absente après rollback |
| custom_fragment restauré | Non testé (hors périmètre du cycle W-08) |
| Métriques run post-exclusion | INDET — limitation déploiement VM (documentée) |

---

## 9. Limitations runtime VM

1. **NormalizedEvent vide** : pipeline collecte (modsec_audit_reader → collector) non opérationnel car volume logs WAF non monté côté backend/runner → metrics null.
2. **RunSnapshot sans config live** : `transition_to_adapter_ready` ne lit pas la config WAF courante → exclusions absentes du `configDiff` Benchmark.
3. **BASELINE_URL** : corrigé de `https://` → `http://target-baseline:8001` pendant la qualification (cible HTTP-only).
4. **adapter_repository.py** : modèle sans champs F76 → modèle mis à jour via bind mount.
5. **Rollback sur snapshot pré-F85** : audit_engine non restauré (limitation documentée dans W-08 et dans le code).

Ces limitations n'invalident pas la qualification : le comportement natif (logs docker) est une source indépendante du pipeline applicatif et constitue la preuve de référence pour W-08.
