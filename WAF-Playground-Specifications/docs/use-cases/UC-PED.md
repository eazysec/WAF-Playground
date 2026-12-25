# UC-PED — Pédagogie et ateliers

**Domaine :** Catalogue pédagogique et exécution des ateliers
**Lots de référence :** LOT-05, LOT-07, LOT-08
**Acteurs :** Apprenant, Formateur, Admin
**Version du document :** 1.0

---

## UC-PED-001 — Accéder au catalogue d'ateliers

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Apprenant, Formateur |
| Objectif | Consulter la liste des ateliers disponibles avec leur statut, lot minimum et niveau |
| Exigences | FUN-008, FUN-009, D-34, UX-005 |
| Lots | LOT-05 |
| Interfaces | Bash (fichier), UI (LOT-07) |
| Version cible | V1 |
| Criticité | Normale |
| Maturité | IMPLÉMENTÉ |
| Testable dès | LOT-00 |
| Bloquant pour | — |

**Critères d'acceptation :**
1. Le fichier `learning/README.md` liste tous les ateliers avec `ID`, `Titre`, `Statut`, `Lot minimum` et `Niveau`.
2. Les statuts valides sont : `PLANNED`, `DRAFT`, `READY`, `QUALIFIED`, `TO_REVALIDATE`.
3. 3 ateliers sont actuellement enregistrés avec statut READY ou DRAFT : W-01 (READY, LOT-00), W-02 (DRAFT, LOT-04), W-03 (READY, LOT-03).
4. La structure `learning/` est indépendante du moteur technique : une modification pédagogique ne modifie ni le code métier ni les images Docker.
5. Le script `infra/checks/check_learning_independence.sh` vérifie que `src/`, les Dockerfiles et les fichiers Compose ne dépendent pas de `learning/`.

**Tests associés :** T-05-B (validation catalogue scénarios)
**Qualification :** PASS (catalogue lisible, structure créée, 3 ateliers enregistrés)

---

## UC-PED-002 — Démarrer un atelier pédagogique

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Apprenant, Formateur |
| Objectif | Initialiser l'environnement lab dans l'état requis par un atelier et recevoir les consignes de départ |
| Exigences | FUN-008, FUN-009, D-34, D-38 |
| Lots | LOT-07 |
| Interfaces | UI, CLI |
| Version cible | V1 |
| Criticité | Normale |
| Maturité | PRÉVU |
| Testable dès | LOT-07 |
| Bloquant pour | UC-PED-003, UC-PED-004 |

**Critères d'acceptation :**
1. Le démarrage d'un atelier restaure le checkpoint `factory` ou `instructor` correspondant via `LabResetService.restore_checkpoint()`.
2. Les pré-validations sont effectuées avant restauration (Watchdog HEALTHY, aucun run RUNNING, hashes corpus et digests images cohérents).
3. Les consignes de l'atelier sont affichées à l'apprenant après restauration réussie.
4. Si la restauration échoue, l'environnement passe en `needs-verification` et l'atelier ne démarre pas.
5. L'atelier démarre uniquement si le lot minimum requis est qualifié.

**Tests associés :** T-05-I, T-07
**Qualification :** NON_EXÉCUTÉ — LOT-07 en attente LOT-06

---

## UC-PED-003 — Restaurer l'état de référence d'un atelier

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Formateur |
| Objectif | Remettre l'environnement dans l'état de référence `instructor` d'un atelier (LabCheckpoint instructor, D-38) |
| Exigences | FUN-009, D-34, D-38 |
| Lots | LOT-05 |
| Interfaces | CLI, API |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | PRÉVU |
| Testable dès | LOT-05 |
| Bloquant pour | UC-PED-002 |

**Critères d'acceptation :**
1. `waf checkpoint restore <name> [--dry-run]` restaure le checkpoint `instructor` désigné.
2. `POST /api/checkpoints/{id}/restore` effectue la même restauration via API.
3. Les pré-validations bloquantes sont toutes effectuées avant application (6 contrôles : checkpoint valide, hash corpus cohérent, digest image cible cohérent, digest image WAF cohérent, aucun run RUNNING, Watchdog HEALTHY).
4. La post-validation PV-1 à PV-12 est exécutée automatiquement après restauration.
5. Échec sur n'importe quel point de post-validation : environnement en `needs-verification`, nouveaux runs bloqués.
6. Les historiques de runs, preuves et checkpoints `factory`/`instructor` ne sont jamais supprimés par la restauration.
7. La commande CLI demande confirmation interactive (l'utilisateur tape le nom du checkpoint).

**Tests associés :** T-05-I
**Qualification :** NON_EXÉCUTÉ — LOT-05 qualification VM réelle en attente

---

## UC-PED-004 — Rejouer les étapes d'un atelier en autonomie

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Apprenant |
| Objectif | Progresser à son rythme dans les étapes d'un atelier, avec possibilité de créer des checkpoints personnels et de revenir en arrière |
| Exigences | FUN-008, FUN-009, D-34, D-38 |
| Lots | LOT-07 |
| Interfaces | UI, CLI |
| Version cible | V1 |
| Criticité | Normale |
| Maturité | PRÉVU |
| Testable dès | LOT-07 |
| Bloquant pour | Usage pédagogique W-05, W-06, W-09, W-10 |

**Critères d'acceptation :**
1. L'apprenant peut créer des checkpoints `user` à tout moment hors run actif (`POST /api/checkpoints`, `waf checkpoint save <name>`).
2. L'apprenant peut restaurer ses propres checkpoints `user` sans restriction.
3. Les checkpoints `factory` et `instructor` sont protégés : non supprimables, non modifiables par l'apprenant.
4. La création d'un checkpoint est refusée si un run est RUNNING (message explicatif, run non interrompu).
5. Les checkpoints `user` créés, modifiés et supprimés librement n'affectent pas les historiques de runs ni les preuves.

**Tests associés :** T-05-I, T-07
**Qualification :** NON_EXÉCUTÉ — LOT-07 en attente LOT-06

---

## UC-PED-005 — Consulter les résultats d'un atelier (formateur)

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Formateur |
| Objectif | Accéder aux résultats des runs effectués par un apprenant pendant un atelier et vérifier les critères de réussite |
| Exigences | FUN-008, FUN-009, D-34, D-41 |
| Lots | LOT-07 |
| Interfaces | UI, API |
| Version cible | V1 |
| Criticité | Normale |
| Maturité | PRÉVU |
| Testable dès | LOT-07 |
| Bloquant pour | Usage pédagogique en modalité évaluation |

**Critères d'acceptation :**
1. Le formateur peut lister tous les runs associés à une session d'atelier.
2. Pour chaque run, les métriques (recall_det, FPR_det, verdicts par scénario) sont consultables.
3. Les rapports HTML et JSON sont accessibles et exportables pour archivage.
4. `data_completeness` est affiché explicitement pour chaque run : un résultat partiel est identifié comme tel.
5. Les données `impact_simulated=True` sont identifiées séparément.
6. L'historique des runs est préservé par les opérations de reset (jamais supprimé, D-38).

**Tests associés :** T-06-G, T-07
**Qualification :** NON_EXÉCUTÉ — LOT-07 en attente LOT-06
