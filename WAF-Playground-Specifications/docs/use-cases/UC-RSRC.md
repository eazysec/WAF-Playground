# UC-RSRC — Ressources et consommation

**Domaine :** Ressources système
**Lots de référence :** LOT-03, LOT-05, LOT-06
**Acteurs :** Admin, Développeur
**Version du document :** 1.0

---

## UC-RSRC-001 — Mesurer la consommation au repos sur profil Minimal

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Mesurer CPU, RAM, disque et I/O au repos sur profil Minimal (2 vCPU / 3,8 Go) |
| Exigences | D-13, D-33, ARC-05 |
| Lots | LOT-03, LOT-06 |
| Interfaces | Bash |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | PRÉVU |
| Testable dès | LOT-03 |
| Bloquant pour | C-06 pour les mesures CPU, RAM et I/O du Watchdog au titre de D-33 |

**Critères d'acceptation :**
1. CPU moyen et crête mesurés par `docker stats` ou cgroup sur chaque service, sans campagne active.
2. RAM RSS + cache mesurés par service (`free`, `docker stats`).
3. Espace disque utilisé par chaque volume Docker mesuré (`df`, `du`).
4. I/O disque mesurés en lecture et écriture (`iostat` ou cgroup blkio).
5. Les mesures de référence du LOT-03 sont conservées dans `docs/preuves/mesures-lot03-*.txt`. Les mesures D-33 du LOT-06 sont datées et enregistrées dans `docs/preuves/mesures-lot06-minimal-*.txt`.
6. Les valeurs obtenues restent en dessous des seuils définis dans ADR-001 §7.2 ou les dépassements sont documentés avec justification.

**Tests associés :** T-03-G, T-06-F
**Qualification :** NON_EXÉCUTÉ (mesures VM non encore réalisées)

---

## UC-RSRC-002 — Mesurer la consommation sous charge sur profil Recommandé

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Mesurer CPU, RAM, disque et I/O pendant une expérience comparative sur profil Recommandé (4 vCPU / 8 Go) |
| Exigences | D-13, D-33, ARC-05 |
| Lots | LOT-05 pour la recette Watchdog et la latence des chemins, LOT-06 pour les mesures de ressources D-33 |
| Interfaces | Bash |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | PRÉVU |
| Testable dès | LOT-05 pour la recette fonctionnelle, LOT-06 pour la preuve de ressources D-33 |
| Bloquant pour | C-06 pour CPU, RAM et I/O du Watchdog. C-05 pour les délais du Watchdog et la latence comparative des chemins. |

**Critères d'acceptation :**
1. Mesures réalisées pendant une expérience comparative A/B/C sur les 15 scénarios du corpus D-32.
2. CPU moyen et crête mesurés par service pendant la charge.
3. RAM RSS + cache mesurés par service.
4. I/O disque mesurés en lecture et écriture.
5. Les délais de détection, de réaction et de mise en sécurité du Watchdog sont documentés dans la recette C-05.
6. Les mesures de ressources D-33 sont horodatées et enregistrées dans `docs/preuves/mesures-lot06-recommande-*.txt`.
7. Le delta de latence entre le chemin A et le chemin C est documenté dans la recette C-05, avec les mesures séparées des opérations de checkpoint.

**Tests associés :** T-05-E, T-05-F, T-06-F
**Qualification :** NON_EXÉCUTÉ (mesures VM non encore réalisées)

---

## UC-RSRC-003 — Surveiller l'espace disque disponible en cours d'exploitation

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Vérifier que l'espace disque disponible reste suffisant pendant l'exploitation continue |
| Exigences | D-13, ARC-05 |
| Lots | LOT-05 |
| Interfaces | Bash, CLI |
| Version cible | V1 |
| Criticité | Normale |
| Maturité | PRÉVU |
| Testable dès | LOT-05 |
| Bloquant pour | — |

**Critères d'acceptation :**
1. L'espace disque utilisé par les volumes Docker (`waf-target-data`, volumes collecteur, AuditLog) est mesurable via `docker system df` et `df -h`.
2. L'occupation disque après 10 checkpoints créés (profil Minimal) est mesurée et documentée (critère C-05).
3. Le comportement du système lorsque le volume du collecteur approche du quota est défini et testé (refus ou rotation).
4. Aucun run ni checkpoint ne supprime silencieusement des données d'historique ou de preuves.

**Tests associés :** T-05-I
**Qualification :** NON_EXÉCUTÉ

---

## UC-RSRC-004 — Nettoyer les artefacts de runs anciens sans perdre les preuves de qualification

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Libérer de l'espace disque en supprimant des runs anciens tout en préservant les preuves de qualification |
| Exigences | D-13, D-38, ARC-05 |
| Lots | LOT-05 |
| Interfaces | CLI, API |
| Version cible | V1 |
| Criticité | Normale |
| Maturité | PRÉVU |
| Testable dès | LOT-05 |
| Bloquant pour | — |

**Critères d'acceptation :**
1. L'opération de nettoyage n'affecte pas les éléments préservés systématiquement : historiques de runs, TestExecutions, Observations, EvaluationResults, rapports (`docs/preuves/`), LabCheckpoints `factory` et `instructor`, AuditLog.
2. La suppression d'artefacts intermédiaires (logs temporaires, fichiers de travail) est distincte de la suppression de données de résultats.
3. L'espace libéré est mesurable avant et après l'opération.
4. L'AuditLog trace chaque opération de nettoyage.

**Tests associés :** T-05-I
**Qualification :** NON_EXÉCUTÉ
