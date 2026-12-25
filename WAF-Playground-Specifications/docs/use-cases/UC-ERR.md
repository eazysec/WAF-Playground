# UC-ERR — Erreurs, interruptions et dégradé

**Domaine :** Gestion des erreurs, interruptions et situations dégradées
**Lots de référence :** Transversal (LOT-00 à LOT-05)
**Acteurs :** Admin
**Version du document :** 1.0

---

## UC-ERR-001 — Réagir à la défaillance d'un service Docker

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Identifier, diagnostiquer et corriger la défaillance d'un service Docker sans perdre l'isolation |
| Exigences | ARC-04, SEC-006, D-19 |
| Lots | LOT-00, LOT-04 |
| Interfaces | Bash |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | IMPLÉMENTÉ |
| Testable dès | LOT-00 |
| Bloquant pour | — |

**Critères d'acceptation :**
1. `docker compose ps` identifie le service en état `unhealthy` ou `exited`.
2. `docker compose logs <service>` expose la cause de l'erreur.
3. Le redémarrage du service (UC-LIFECYCLE-003) restaure l'état `healthy`.
4. L'isolation réseau n'est pas affectée par la défaillance (contrôle post-rétablissement).

**Tests associés :** T-00-G (défaillance service simulée : stop manuel + redémarrage + vérification healthcheck)
**Qualification :** BLOQUÉ(VM réelle) · Calendrier : C-05 rattrapage LOT-00

---

## UC-ERR-002 — Réagir à une rupture d'isolation détectée

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Arrêter le laboratoire en toute sécurité lorsqu'une rupture d'isolation est détectée par le watchdog ou un contrôle manuel |
| Exigences | SEC-006, ARC-04, D-30 |
| Lots | LOT-00, LOT-04, LOT-05 |
| Interfaces | Bash |
| Version cible | V1 |
| Criticité | Critique |
| Maturité | IMPLÉMENTÉ |
| Testable dès | LOT-00 |
| Bloquant pour | Qualification sécurité V1 |

**Préconditions :**
- Watchdog actif.
- Services Docker démarrés.
- Capacité à injecter une rupture d'isolation (fixture contrôlée).

**Parcours nominal :**
1. Le watchdog (cycle 30 s) ou un contrôle manuel détecte une rupture d'isolation.
2. Le watchdog déclenche l'arrêt des services (fail-closed).
3. Les campagnes en cours passent en état `INTERRUPTED`.
4. L'admin est alerté.
5. L'admin corrige la cause de la rupture.
6. L'admin recertifie l'isolation (UC-ISOL-001, UC-ISOL-002).
7. Les services peuvent être redémarrés uniquement après recertification réussie.

**Cas d'erreur :**
- Watchdog non actif lors d'une rupture : l'admin détecte manuellement via `check_isolation_host.sh` ou `check_isolation_vm.sh`.
- Recertification impossible (H-3 INDÉTERMINÉ) : les campagnes restent interdites.

**Contraintes de sécurité :**
- Fail-closed : toute isolation absente, non vérifiée ou échouée interdit le lancement de campagnes (SEC-006).
- Aucun contournement du fail-closed pour maintenir une activité pédagogique.
- Ce test doit être réalisé avec une fixture réseau contrôlée : jamais sur un réseau de production.

**Postconditions :**
- Services arrêtés. Isolation recertifiée avant tout redémarrage.

**Tests associés :** T-00-H (watchdog), T-00-I (fixture rupture)
**Qualification :** NON_QUALIFIÉ (VM réelle, service watchdog complet LOT-04)

---

## UC-ERR-003 — Reprendre après interruption d'un run

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Gérer un run passé en état INTERRUPTED et décider de sa suite |
| Exigences | D-35, D-38 |
| Lots | LOT-05 |
| Interfaces | CLI, API |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | IMPLÉMENTÉ |
| Testable dès | LOT-05 |
| Bloquant pour | — |

**Critères d'acceptation :**
1. Un run interrompu passe en état `INTERRUPTED`, non `FAILED`.
2. Les résultats partiels sont préservés (non supprimés).
3. L'admin peut décider de : annuler le run, le considérer comme partiel, ou relancer un nouveau run.
4. Un run `INTERRUPTED` ne bloque pas le lancement d'un nouveau run.

**Tests associés :** T-05-C (états run)
**Qualification :** NON_QUALIFIÉ

---

## UC-ERR-004 — Diagnostiquer et corriger un problème TLS

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Identifier et résoudre une erreur TLS (certificat expiré, SAN incorrect, CA non importée) |
| Exigences | D-15, D-37 |
| Lots | LOT-04 |
| Interfaces | Bash, CLI |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | PRÉVU |
| Testable dès | LOT-04 |
| Bloquant pour | — |

**Critères d'acceptation :**
1. L'erreur TLS produit un message d'erreur explicite identifiant la cause (expiré / SAN / CA manquante).
2. Le renouvellement d'un certificat (UC-TLS-004) résout l'erreur sans redémarrage global.
3. Aucune connexion `verify=False` n'est acceptée silencieusement (UC-TLS-006).

**Tests associés :** T-04-B (TLS négatif : cert invalide → refus)
**Qualification :** NON_QUALIFIÉ (LOT-04 non implémenté)

---

## UC-ERR-005 — Récupérer depuis un état incohérent de la base de données

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Rétablir un état cohérent de la base SQLite après une corruption ou un arrêt brutal |
| Exigences | D-28, D-40 |
| Lots | LOT-02 |
| Interfaces | CLI |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | IMPLÉMENTÉ |
| Testable dès | LOT-02 |
| Bloquant pour | — |

**Critères d'acceptation :**
1. `alembic current` identifie l'état de la migration.
2. `alembic upgrade head` ou `alembic downgrade` corrige l'état de migration (UC-DATA-003).
3. La restauration depuis sauvegarde (UC-DATA-002) est l'option finale si la migration échoue.
4. L'AuditLog reste intact après récupération.

**Tests associés :** T-02-E (rollback Alembic)
**Qualification :** NON_QUALIFIÉ

---

## UC-ERR-006 — Gérer un adaptateur WAF ne répondant plus au healthcheck

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Détecter et corriger l'absence de réponse du healthcheck d'un adaptateur WAF |
| Exigences | D-36, SEC-006 |
| Lots | LOT-04 |
| Interfaces | Bash, CLI |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | PRÉVU |
| Testable dès | LOT-04 |
| Bloquant pour | — |

**Critères d'acceptation :**
1. Un adaptateur en état `unhealthy` bloque tout lancement de run (SEC-006 : fail-closed).
2. La CLI détecte l'état `unhealthy` avant tout basculement (D-36).
3. Le redémarrage du conteneur WAF rétablit la réponse healthcheck.
4. Aucun fallback automatique vers no-WAF n'est déclenché (D-36).

**Tests associés :** T-04-C (healthcheck WAF), T-05-B (basculement avec healthcheck KO)
**Qualification :** NON_QUALIFIÉ (LOT-04 non implémenté)
