# UC-CKPT — Checkpoints, restauration et réinitialisation

**Domaine :** Checkpoints, restauration et réinitialisation pédagogique
**Lots de référence :** LOT-05, LOT-07
**Acteurs :** Admin, Formateur, Apprenant
**Version du document :** 1.0

---

## UC-CKPT-001 — Créer un checkpoint

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin, Formateur |
| Objectif | Capturer l'état courant du laboratoire comme point de référence restaurable |
| Exigences | D-38, SEC-006, UX-006 |
| Lots | LOT-05 |
| Interfaces | CLI, API |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | IMPLÉMENTÉ |
| Testable dès | LOT-05 |
| Bloquant pour | UC-CKPT-002 |

**Critères d'acceptation :**
1. L'entité `LabCheckpoint` est créée et référence un `ConfigurationSnapshot` existant (D-38 : pas de duplication).
2. Le checkpoint inclut `target_mode`, `target_config_snapshot` (JSON + hash fixtures), `target_image_digest`, `scenario_corpus_hash`, `role` et `protected`.
3. Les checkpoints `factory` et `instructor` sont créés avec `protected=True`.
4. La création échoue si le `ConfigurationSnapshot` référencé n'existe pas.

**Tests associés :** T-05-F (checkpoints)
**Qualification :** NON_QUALIFIÉ (VM réelle)

---

## UC-CKPT-002 — Restaurer depuis un checkpoint

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin, Formateur |
| Objectif | Rétablir le laboratoire dans l'état exact d'un checkpoint, avec validation préalable |
| Exigences | D-38, SEC-006 |
| Lots | LOT-05 |
| Interfaces | CLI, API |
| Version cible | V1 |
| Criticité | Critique |
| Maturité | IMPLÉMENTÉ |
| Testable dès | LOT-05 |
| Bloquant pour | UC-PED-003 |

**Préconditions :**
- Checkpoint existant avec `protected=True` si factory/instructor.
- Aucun run en cours.
- Watchdog actif et en état `HEALTHY`.

**Parcours nominal :**
1. Déclencher la restauration via `LabResetService` (CLI ou API).
2. Exécuter les pré-validations PV-1 à PV-12 : config, images digests, corpus hash, état applicatif, isolation réseau, Watchdogs.
3. Si toutes les pré-validations réussissent : appliquer la configuration, restaurer l'état applicatif, recréer les conteneurs si nécessaire.
4. Exécuter les post-validations : vérifier que l'état correspond au checkpoint cible.

**Cas d'erreur :**
- Divergence de hash corpus : restauration bloquée, aucun contournement possible (D-38).
- Divergence de digest image : restauration bloquée. Une migration vers une nouvelle image est une opération distincte (nouveau checkpoint).
- Run actif détecté : restauration refusée.
- Watchdog non HEALTHY : restauration refusée.

**Contraintes de sécurité :**
- `--force` interdit pour contourner les divergences (D-38).
- Les historiques, preuves, checkpoints factory/instructor et AuditLog sont préservés systématiquement.
- `docker compose pull` interdit en VM offline : `--pull never --no-build` obligatoires (D-38).

**Postconditions :**
- État du laboratoire conforme au checkpoint, pré-validations et post-validations PV-1 à PV-12 PASS.

**Tests associés :** T-05-F (restauration checkpoint)
**Qualification :** NON_QUALIFIÉ (VM réelle)

---

## UC-CKPT-003 — Réinitialiser au niveau applicatif

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Remettre à zéro l'état applicatif (données d'exécution) sans toucher à la configuration WAF ni aux preuves |
| Exigences | D-38 |
| Lots | LOT-05 |
| Interfaces | CLI, API |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | IMPLÉMENTÉ |
| Testable dès | LOT-05 |
| Bloquant pour | — |

**Critères d'acceptation :**
1. Les runs, campagnes et observations actifs sont archivés avant suppression.
2. L'AuditLog et les preuves de qualification sont préservés.
3. L'état applicatif revient à l'état `factory` ou `instructor` selon le rôle configuré.
4. La configuration WAF n'est pas modifiée.

**Tests associés :** T-05-F
**Qualification :** NON_QUALIFIÉ

---

## UC-CKPT-004 — Réinitialiser au niveau WAF

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Remettre la configuration du WAF à son état de référence, sans recoupler Nginx |
| Exigences | D-38 |
| Lots | LOT-05 |
| Interfaces | CLI, API |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | IMPLÉMENTÉ |
| Testable dès | LOT-05 |
| Bloquant pour | — |

**Critères d'acceptation :**
1. Si le même adaptateur reste actif : rechargement natif via SDK (`adapter.reset()`), sans recréation du conteneur Nginx.
2. Si l'adaptateur change ou si l'env_file est modifié : recréation du conteneur WAF via `docker compose up -d --no-pull`.
3. Healthcheck du WAF PASS après réinitialisation.
4. Capacités déclarées conformes à la référence du checkpoint.

**Tests associés :** T-05-F
**Qualification :** NON_QUALIFIÉ

---

## UC-CKPT-005 — Réinitialiser globalement

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Remettre le laboratoire entier à l'état factory, avec confirmation explicite obligatoire |
| Exigences | D-38, SEC-006 |
| Lots | LOT-05 |
| Interfaces | CLI, API |
| Version cible | V1 |
| Criticité | Critique |
| Maturité | IMPLÉMENTÉ |
| Testable dès | LOT-05 |
| Bloquant pour | — |

**Critères d'acceptation :**
1. Une confirmation explicite est requise avant tout reset global (D-38 : impossible à contourner).
2. L'opération combine les niveaux applicatif + WAF + checkpoint.
3. L'AuditLog, les preuves de qualification et les checkpoints `protected=True` sont préservés.
4. Les post-validations PV-1 à PV-12 sont exécutées après le reset.

**Contraintes de sécurité :**
- Confirmation interactive obligatoire, sans valeur par défaut destructive.
- Aucune suppression silencieuse de preuves.

**Tests associés :** T-05-F
**Qualification :** NON_QUALIFIÉ

---

## UC-CKPT-006 — Protéger un checkpoint factory / instructor

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Marquer un checkpoint comme non modifiable pour garantir la reproductibilité des ateliers |
| Exigences | D-38 |
| Lots | LOT-05 |
| Interfaces | CLI, API |
| Version cible | V1 |
| Criticité | Critique |
| Maturité | IMPLÉMENTÉ |
| Testable dès | LOT-05 |
| Bloquant pour | UC-PED-003 |

**Critères d'acceptation :**
1. `protected=True` est positionné lors de la création (non modifiable après).
2. Toute tentative de modification ou suppression d'un checkpoint protégé retourne une erreur explicite.
3. La restauration depuis un checkpoint protégé suit les mêmes validations que UC-CKPT-002.

**Tests associés :** T-05-F
**Qualification :** NON_QUALIFIÉ

---

## UC-CKPT-007 — Vérifier qu'une divergence de hash bloque la restauration

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Confirmer que toute divergence entre le hash stocké dans le checkpoint et l'état réel bloque la restauration sans contournement possible |
| Exigences | D-38, SEC-006 |
| Lots | LOT-05 |
| Interfaces | CLI, API |
| Version cible | V1 |
| Criticité | Critique |
| Maturité | IMPLÉMENTÉ |
| Testable dès | LOT-05 |
| Bloquant pour | Qualification sécurité V1 |

**Préconditions :**
- Checkpoint existant avec hash corpus ou digest image connus.
- Capacité à injecter une divergence (fixture de test).

**Parcours nominal (test négatif) :**
1. Modifier artificiellement le corpus de scénarios ou l'image Docker (fixture).
2. Déclencher une restauration depuis le checkpoint.
3. Vérifier que la pré-validation échoue sur le hash divergent.
4. Vérifier que la restauration est bloquée et que le message d'erreur identifie la cause.
5. Vérifier qu'aucune option `--force` ou équivalent ne permet de contourner.

**Critères d'acceptation :**
1. Divergence corpus hash → restauration bloquée, message d'erreur explicite.
2. Divergence image digest → restauration bloquée, message d'erreur explicite.
3. Aucune option de contournement disponible (D-38).
4. L'état du laboratoire reste inchangé après l'échec de restauration.

**Contraintes de sécurité :**
- Ce test doit être exécuté en test négatif (RED) avant tout test positif (GREEN).
- La fixture de divergence doit être défaite après le test, avec vérification.

**Tests associés :** T-05-F (test négatif hash divergence)
**Qualification :** NON_QUALIFIÉ (VM réelle)
