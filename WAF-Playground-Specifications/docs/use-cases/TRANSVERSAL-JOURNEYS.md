# Parcours transversaux — WAF Playground

**Version :** 1.0
**Date :** 2026-12-14

Chaque parcours couvre un usage complet, de bout en bout, mobilisant plusieurs UC de domaines différents. Les parcours ne sont pas un nouveau moteur : ils réutilisent les UC, scénarios et fixtures existants. Ils guident la conception et l'exécution des tests fonctionnels de bout en bout.

Identifiants stables : `PJ-{NNN}`. Jamais réattribués.

---

## PJ-001 — Installer et qualifier le laboratoire

**Objectif :** Partir d'un poste vierge et obtenir un laboratoire opérationnel et isolé.

**UC mobilisés (dans l'ordre) :**
UC-OFFLINE-001 → UC-OFFLINE-002 → UC-OFFLINE-003 → UC-OFFLINE-004 →
UC-INST-001 → UC-INST-003 → UC-INST-004 → UC-INST-005 →
UC-ISOL-001 → UC-ISOL-002 → UC-LIFECYCLE-001 → UC-LIFECYCLE-006

**Lots :** LOT-00
**Testable dès :** LOT-00
**Interfaces :** Bash
**Profils :** Minimal + Recommandé
**Criticité :** Critique

**Critère de réussite :** check_isolation_host.sh et check_isolation_vm.sh retournent 0, tous les services démarrent, aucune connexion externe observée.

**État de qualification :** BLOQUÉ(VM réelle)

---

## PJ-002 — Restaurer un état de référence et lancer une expérience

**Objectif :** Partir d'un état quelconque, restaurer le checkpoint `instructor`, sélectionner une cible, choisir un corpus et lancer une campagne.

**UC mobilisés :**
UC-CKPT-002 → UC-TGT-001 → UC-TGT-002 → UC-SCN-003 →
UC-WAF-002 → UC-CAMP-001 → UC-CAMP-002

**Lots :** LOT-05
**Testable dès :** LOT-05
**Interfaces :** CLI, API
**Criticité :** Haute

**Critère de réussite :** Checkpoint restauré (PV-1 à PV-12 PASS), run A complété avec résultats persistés.

**État de qualification :** BLOQUÉ(VM réelle)

---

## PJ-003 — Exécuter une expérience comparative A/B/C

**Objectif :** Lancer une expérience comparant les 3 chemins sur le corpus D-32 avec 2 adaptateurs, puis obtenir les résultats comparatifs.

**UC mobilisés :**
UC-WAF-001 → UC-WAF-007 → UC-CAMP-003 →
UC-CAMP-005 → UC-CAMP-006 → UC-OBS-003 → UC-OBS-005

**Lots :** LOT-05, LOT-06
**Testable dès :** LOT-05 (résultats bruts), LOT-06 (métriques)
**Interfaces :** CLI, API
**Criticité :** Haute

**Critère de réussite :** 3 runs (A, B, C) complétés, comparaison A↔B↔C disponible, différences ModSecurity/Coraza documentées.

**État de qualification :** BLOQUÉ(LOT-06 non autorisé)

---

## PJ-004 — Investiguer une décision WAF et interpréter les événements

**Objectif :** Partir d'une décision WAF inattendue, retrouver les événements corrélés, rejouer la requête et interpréter la causalité.

**UC mobilisés :**
UC-OBS-003 → UC-OBS-004 → UC-OBS-005 →
UC-D5-001 → UC-D5-002 → UC-D5-003 → UC-D5-004 → UC-D5-005

**Lots :** LOT-06, LOT-07
**Testable dès :** LOT-06 (corrélation API), LOT-07 (Studio D5)
**Interfaces :** API, UI
**Criticité :** Haute

**Critère de réussite :** Événements corrélés au run et au scénario, graphe de causalité affiché, replay confirmé.

**État de qualification :** BLOQUÉ(LOT-07 non autorisé)

---

## PJ-005 — Modifier la configuration WAF, rejouer et comparer

**Objectif :** Ajuster le paranoia level ou des règles, rejouer le même corpus et comparer les résultats avant/après tuning.

**UC mobilisés :**
UC-CKPT-001 → UC-WAF-004 → UC-TUN-002 →
UC-CAMP-002 → UC-CAMP-006 → UC-MET-001 → UC-MET-002

**Lots :** LOT-05, LOT-06, LOT-08
**Testable dès :** LOT-05 (run + replay), LOT-08 (tuning Rule Lab)
**Interfaces :** CLI, API, UI
**Criticité :** Haute

**Critère de réussite :** Checkpoint créé avant modification, résultats avant/après comparés, métriques delta disponibles.

**État de qualification :** BLOQUÉ(LOT-08 non autorisé)

---

## PJ-006 — Générer un rapport et restaurer l'état initial

**Objectif :** À l'issue d'une expérience, générer un rapport HTML et JSON offline, puis restaurer le laboratoire à l'état factory.

**UC mobilisés :**
UC-MET-003 → UC-MET-004 →
UC-DATA-005 → UC-CKPT-005

**Lots :** LOT-05, LOT-06
**Testable dès :** LOT-06
**Interfaces :** CLI, API
**Criticité :** Normale

**Critère de réussite :** Rapport HTML lisible sans serveur, rapport JSON valide, laboratoire restauré à l'état factory avec preuves préservées.

**État de qualification :** BLOQUÉ(LOT-06 non autorisé)

---

## PJ-007 — Réagir à une défaillance de sécurité

**Objectif :** Détecter une rupture d'isolation, arrêter le laboratoire, diagnostiquer, corriger et recertifier avant de reprendre.

**UC mobilisés :**
UC-ERR-002 → UC-WD-003 → UC-WD-004 →
UC-ISOL-001 → UC-ISOL-002 → UC-ISOL-004 →
UC-LIFECYCLE-001 → UC-LIFECYCLE-004

**Lots :** LOT-00, LOT-04, LOT-05
**Testable dès :** LOT-04 (service watchdog complet)
**Interfaces :** Bash
**Criticité :** Critique

**Critère de réussite :** Rupture détectée, services arrêtés, isolation recertifiée, démarrage autorisé après recertification.

**État de qualification :** BLOQUÉ(watchdog LOT-04)

---

## PJ-008 — Conduire un atelier pédagogique complet

**Objectif :** Préparer un atelier, le démarrer avec l'état de référence instructor, guider un apprenant et vérifier les résultats.

**UC mobilisés :**
UC-PED-001 → UC-CKPT-002 → UC-PED-002 → UC-PED-003 →
UC-CAMP-002 → UC-MET-001 → UC-PED-005

**Lots :** LOT-05, LOT-07
**Testable dès :** LOT-07
**Interfaces :** CLI, API, UI
**Criticité :** Normale

**Critère de réussite :** Atelier démarré depuis checkpoint instructor, apprenant complète les étapes, formateur consulte les résultats.

**État de qualification :** BLOQUÉ(LOT-07 non autorisé)

---

## Couverture des parcours

| PJ | Testable dès | Lots | Criticité | État |
|---|---|---|---|---|
| PJ-001 | LOT-00 | LOT-00 | Critique | BLOQUÉ(VM réelle) |
| PJ-002 | LOT-05 | LOT-05 | Haute | BLOQUÉ(VM réelle) |
| PJ-003 | LOT-05 | LOT-05, LOT-06 | Haute | BLOQUÉ(LOT-06 non autorisé) |
| PJ-004 | LOT-06 | LOT-06, LOT-07 | Haute | BLOQUÉ(LOT-07 non autorisé) |
| PJ-005 | LOT-05 | LOT-05, LOT-06, LOT-08 | Haute | BLOQUÉ(LOT-08 non autorisé) |
| PJ-006 | LOT-06 | LOT-05, LOT-06 | Normale | BLOQUÉ(LOT-06 non autorisé) |
| PJ-007 | LOT-04 | LOT-00, LOT-04, LOT-05 | Critique | BLOQUÉ(watchdog LOT-04) |
| PJ-008 | LOT-07 | LOT-05, LOT-07 | Normale | BLOQUÉ(LOT-07 non autorisé) |

## Domaines sans parcours transversal dédié

| Domaine | Raison | Couverture |
|---|---|---|
| DEMO | Fonctionnalité autonome (LOT-04) : mode affichage seul, aucun enchaînement multi-domaine. | Tests UC-DEMO-001 à 003 indépendants |
| RSRC | Préoccupation transversale : budgets CPU/RAM/disque/I/O exercés lors de tout parcours sous charge réelle. | PJ-002 et PJ-003 (charge réelle) · contrôles UC-RSRC-001 à 004 |
