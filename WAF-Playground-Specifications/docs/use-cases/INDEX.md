# Catalogue des cas d'utilisation — WAF Playground

**Version :** 1.0
**Date :** 2026-12-14
**Périmètre :** F26 — catalogue transversal, tous lots V1 à V3
**Source de vérité :** les définitions détaillées sont dans les fichiers `UC-{DOMAIN}.md` de ce répertoire.

---

## Domaines

21 domaines fonctionnels. Les UC d'un domaine partagent un préfixe et un fichier.

| Préfixe | Domaine | Fichier | Lots | V |
|---|---|---|---|---|
| UC-INST | Installation et déploiement | [UC-INST.md](UC-INST.md) | LOT-00 | V1 |
| UC-OFFLINE | Préparation offline et transfert | [UC-OFFLINE.md](UC-OFFLINE.md) | LOT-00 | V1 |
| UC-ISOL | Isolation et qualification sécurité | [UC-ISOL.md](UC-ISOL.md) | LOT-00, LOT-04 | V1 |
| UC-WD | Watchdog et mise en sécurité | [UC-WD.md](UC-WD.md) | LOT-00, LOT-04, LOT-05 | V1 |
| UC-TLS | TLS, CA locale, certificats | [UC-TLS.md](UC-TLS.md) | LOT-04 | V1 |
| UC-DATA | Données : sauvegarde, restauration, intégrité | [UC-DATA.md](UC-DATA.md) | LOT-02, LOT-06 | V1 |
| UC-LIFECYCLE | Cycle de vie des composants | [UC-LIFECYCLE.md](UC-LIFECYCLE.md) | LOT-00, LOT-04, LOT-05 | V1 |
| UC-RSRC | Ressources et rétention | [UC-RSRC.md](UC-RSRC.md) | LOT-00, LOT-05 | V1 |
| UC-DEMO | Mode démonstration et simulation | [UC-DEMO.md](UC-DEMO.md) | LOT-04 | V1 |
| UC-TGT | Gestion des cibles | [UC-TGT.md](UC-TGT.md) | LOT-03 | V1 |
| UC-WAF | Gestion des adaptateurs WAF | [UC-WAF.md](UC-WAF.md) | LOT-04 | V1 |
| UC-SCN | Gestion des scénarios | [UC-SCN.md](UC-SCN.md) | LOT-05 | V1 |
| UC-CAMP | Campagnes et expériences A/B/C | [UC-CAMP.md](UC-CAMP.md) | LOT-05 | V1 |
| UC-CKPT | Checkpoints, restauration, réinitialisation | [UC-CKPT.md](UC-CKPT.md) | LOT-05, LOT-07 | V1 |
| UC-OBS | Observabilité et corrélation | [UC-OBS.md](UC-OBS.md) | LOT-06 | V1 |
| UC-MET | Métriques et reporting | [UC-MET.md](UC-MET.md) | LOT-06 | V1 |
| UC-D5 | Investigation D5 — Studio | [UC-D5.md](UC-D5.md) | LOT-07 | V1 |
| UC-TUN | Tuning WAF | [UC-TUN.md](UC-TUN.md) | LOT-08 | V1 |
| UC-PED | Parcours pédagogiques | [UC-PED.md](UC-PED.md) | LOT-07, LOT-08 | V1/V2 |
| UC-EXT | Extensibilité et contribution | [UC-EXT.md](UC-EXT.md) | LOT-09 | V2 |
| UC-ERR | Erreurs, interruptions, dégradé | [UC-ERR.md](UC-ERR.md) | Transversal | V1 |

---

## Index complet

Les qualifications indiquées sont les statuts connus à la date du document. La colonne **Qual.** donne le statut global — les dimensions détaillées (interface, plateforme, profil) sont dans les fichiers de domaine.

Statuts de maturité : `PRÉVU` = prévu dans les specs, non codé · `IMPLÉMENTÉ` = codé et livré
Statuts de qualification : `QUALIFIÉ` · `PART. QUALIFIÉ` · `NON_QUALIFIÉ` · `BLOQUÉ(cause)` · `NON_APPLICABLE`

| UC ID | Intitulé | Acteur | Lots | V | Criticité | Maturité | Qual. |
|---|---|---|---|---|---|---|---|
| UC-INST-001 | Préparer le poste hôte Debian | Admin | LOT-00 | V1 | Critique | IMPLÉMENTÉ | PART. QUALIFIÉ |
| UC-INST-002 | Préparer le poste hôte Windows | Admin | LOT-00 | V1 | Critique | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-INST-003 | Créer et configurer la VM VirtualBox | Admin | LOT-00 | V1 | Critique | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-INST-004 | Installer Docker et les services dans la VM | Admin | LOT-00 | V1 | Critique | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-INST-005 | Vérifier l'installation initiale | Admin | LOT-00 | V1 | Critique | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-INST-006 | Désinstaller proprement le laboratoire | Admin | LOT-00 | V1 | Normale | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-OFFLINE-001 | Assembler le bundle offline (phase BUILD) | Admin | LOT-00 | V1 | Haute | IMPLÉMENTÉ | PART. QUALIFIÉ |
| UC-OFFLINE-002 | Vérifier l'intégrité du bundle | Admin | LOT-00 | V1 | Haute | IMPLÉMENTÉ | PART. QUALIFIÉ |
| UC-OFFLINE-003 | Transférer le bundle vers la VM | Admin | LOT-00 | V1 | Haute | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-OFFLINE-004 | Installer depuis le bundle en environnement isolé | Admin | LOT-00 | V1 | Critique | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-ISOL-001 | Vérifier l'isolation hôte | Admin | LOT-00 | V1 | Critique | IMPLÉMENTÉ | PART. QUALIFIÉ |
| UC-ISOL-002 | Vérifier l'isolation VM (V-1 à V-11) | Admin | LOT-00 | V1 | Critique | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-ISOL-003 | Qualifier le filtrage nftables hôte (H-3) | Admin | LOT-00 | V1 | Critique | IMPLÉMENTÉ | BLOQUÉ(chantier H-3) |
| UC-ISOL-004 | Recertifier l'isolation après modification | Admin | LOT-00 | V1 | Critique | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-WD-001 | Démarrer le watchdog | Admin | LOT-00, LOT-04 | V1 | Critique | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-WD-002 | Vérifier l'état du watchdog | Admin | LOT-04 | V1 | Haute | PRÉVU | NON_QUALIFIÉ |
| UC-WD-003 | Détecter une rupture d'isolation | Admin | LOT-04, LOT-05 | V1 | Critique | PRÉVU | NON_QUALIFIÉ |
| UC-WD-004 | Mettre le laboratoire en sécurité | Admin | LOT-04, LOT-05 | V1 | Critique | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-TLS-001 | Générer la CA locale | Admin | LOT-04 | V1 | Critique | PRÉVU | NON_QUALIFIÉ |
| UC-TLS-002 | Émettre les certificats des services | Admin | LOT-04 | V1 | Critique | PRÉVU | NON_QUALIFIÉ |
| UC-TLS-003 | Importer la CA dans la VM et le navigateur | Admin | LOT-04 | V1 | Haute | PRÉVU | NON_QUALIFIÉ |
| UC-TLS-004 | Renouveler les certificats | Admin | LOT-04 | V1 | Haute | PRÉVU | NON_QUALIFIÉ |
| UC-TLS-005 | Détecter l'expiration imminente | Admin | LOT-04 | V1 | Haute | PRÉVU | NON_QUALIFIÉ |
| UC-TLS-006 | Vérifier qu'aucune connexion n'accepte un cert. invalide | Admin | LOT-04 | V1 | Critique | PRÉVU | NON_QUALIFIÉ |
| UC-DATA-001 | Sauvegarder la base SQLite | Admin | LOT-02 | V1 | Haute | IMPLÉMENTÉ | PART. QUALIFIÉ |
| UC-DATA-002 | Restaurer la base depuis une sauvegarde | Admin | LOT-02 | V1 | Haute | IMPLÉMENTÉ | PART. QUALIFIÉ |
| UC-DATA-003 | Rejouer une migration Alembic | Admin | LOT-02 | V1 | Haute | IMPLÉMENTÉ | PART. QUALIFIÉ |
| UC-DATA-004 | Vérifier l'intégrité de la base | Admin | LOT-02 | V1 | Haute | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-DATA-005 | Exporter un rapport (HTML ou JSON) | Chercheur | LOT-06 | V1 | Normale | PRÉVU | NON_QUALIFIÉ |
| UC-DATA-006 | Protéger l'AuditLog (immuabilité) | Admin | LOT-02 | V1 | Critique | IMPLÉMENTÉ | PART. QUALIFIÉ |
| UC-LIFECYCLE-001 | Démarrer les services | Admin | LOT-00 | V1 | Critique | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-LIFECYCLE-002 | Arrêter proprement les services | Admin | LOT-00 | V1 | Haute | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-LIFECYCLE-003 | Redémarrer un service après erreur | Admin | LOT-00 | V1 | Haute | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-LIFECYCLE-004 | Vérifier la santé des services | Admin | LOT-00, LOT-04 | V1 | Haute | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-LIFECYCLE-005 | Basculer vers un autre adaptateur WAF | Admin | LOT-04, LOT-05 | V1 | Critique | PRÉVU | NON_QUALIFIÉ |
| UC-LIFECYCLE-006 | Vérifier boot offline (aucune connexion externe) | Admin | LOT-00 | V1 | Critique | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-RSRC-001 | Mesurer la consommation au repos (Minimal) | Admin | LOT-05 | V1 | Haute | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-RSRC-002 | Mesurer la consommation sous charge (Recommandé) | Admin | LOT-05 | V1 | Haute | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-RSRC-003 | Surveiller l'espace disque disponible | Admin | LOT-00 | V1 | Normale | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-RSRC-004 | Nettoyer les artefacts obsolètes | Admin | LOT-05 | V1 | Faible | PRÉVU | NON_QUALIFIÉ |
| UC-DEMO-001 | Démarrer en mode démonstration | Formateur | LOT-04 | V1 | Normale | PRÉVU | NON_QUALIFIÉ |
| UC-DEMO-002 | Identifier les données simulées | Formateur | LOT-04 | V1 | Haute | PRÉVU | NON_QUALIFIÉ |
| UC-DEMO-003 | Désactiver les opérations d'admin en mode démo | Admin | LOT-04 | V1 | Haute | PRÉVU | NON_QUALIFIÉ |
| UC-TGT-001 | Enregistrer une cible | Admin | LOT-03 | V1 | Haute | PRÉVU | NON_QUALIFIÉ |
| UC-TGT-002 | Vérifier la disponibilité d'une cible | Admin | LOT-03 | V1 | Haute | PRÉVU | NON_QUALIFIÉ |
| UC-TGT-003 | Envoyer une requête vers un module opérationnel | Chercheur | LOT-03 | V1 | Haute | PRÉVU | NON_QUALIFIÉ |
| UC-TGT-004 | Envoyer une requête vers un stub | Chercheur | LOT-03 | V1 | Normale | PRÉVU | NON_QUALIFIÉ |
| UC-TGT-005 | Changer le mode de la cible | Admin | LOT-03 | V1 | Haute | PRÉVU | NON_QUALIFIÉ |
| UC-TGT-006 | Réinitialiser les observations d'une cible | Admin | LOT-03 | V1 | Haute | PRÉVU | NON_QUALIFIÉ |
| UC-TGT-007 | Autoriser le mode vulnérable | Admin | LOT-03 | V1 | Critique | PRÉVU | NON_QUALIFIÉ |
| UC-TGT-008 | Consulter les observations instrumentées | Analyste | LOT-03 | V1 | Normale | PRÉVU | NON_QUALIFIÉ |
| UC-WAF-001 | Déclarer les capacités d'un adaptateur | Admin | LOT-04 | V1 | Haute | PRÉVU | NON_QUALIFIÉ |
| UC-WAF-002 | Vérifier la santé d'un adaptateur | Admin | LOT-04 | V1 | Haute | PRÉVU | NON_QUALIFIÉ |
| UC-WAF-003 | Lire la configuration active | Admin | LOT-04 | V1 | Normale | PRÉVU | NON_QUALIFIÉ |
| UC-WAF-004 | Appliquer une modification de configuration | Admin | LOT-04 | V1 | Haute | PRÉVU | NON_QUALIFIÉ |
| UC-WAF-005 | Exporter la configuration courante | Admin | LOT-04 | V1 | Normale | PRÉVU | NON_QUALIFIÉ |
| UC-WAF-006 | Réinitialiser la configuration WAF | Admin | LOT-04 | V1 | Haute | PRÉVU | NON_QUALIFIÉ |
| UC-WAF-007 | Basculer vers un autre adaptateur | Admin | LOT-04, LOT-05 | V1 | Critique | PRÉVU | NON_QUALIFIÉ |
| UC-WAF-008 | Comparer ModSecurity et Coraza | Chercheur | LOT-04, LOT-05 | V1 | Haute | PRÉVU | NON_QUALIFIÉ |
| UC-SCN-001 | Valider un scénario YAML | Admin | LOT-05 | V1 | Haute | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-SCN-002 | Enregistrer un scénario | Admin | LOT-05 | V1 | Haute | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-SCN-003 | Consulter le catalogue | Chercheur | LOT-05 | V1 | Normale | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-SCN-004 | Modifier un scénario existant | Admin | LOT-05 | V1 | Normale | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-SCN-005 | Vérifier l'absence de destination libre | Admin | LOT-05 | V1 | Critique | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-SCN-006 | Vérifier la cohérence du corpus initial (D-32) | Admin | LOT-05 | V1 | Haute | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-CAMP-001 | Créer une campagne | Chercheur | LOT-05 | V1 | Haute | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-CAMP-002 | Lancer un run sur un chemin unique (A, B ou C) | Chercheur | LOT-05 | V1 | Haute | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-CAMP-003 | Lancer une expérience comparative A↔B↔C | Chercheur | LOT-05 | V1 | Haute | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-CAMP-004 | Annuler ou interrompre un run | Chercheur | LOT-05 | V1 | Normale | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-CAMP-005 | Consulter les résultats d'un run | Chercheur | LOT-05 | V1 | Normale | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-CAMP-006 | Comparer les résultats de plusieurs runs | Chercheur | LOT-05 | V1 | Haute | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-CAMP-007 | Vérifier l'authentification runner→backend | Admin | LOT-05 | V1 | Critique | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-CKPT-001 | Créer un checkpoint | Admin | LOT-05 | V1 | Haute | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-CKPT-002 | Restaurer depuis un checkpoint | Admin | LOT-05 | V1 | Critique | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-CKPT-003 | Réinitialiser au niveau applicatif | Admin | LOT-05 | V1 | Haute | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-CKPT-004 | Réinitialiser au niveau WAF | Admin | LOT-05 | V1 | Haute | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-CKPT-005 | Réinitialiser globalement | Admin | LOT-05 | V1 | Critique | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-CKPT-006 | Protéger un checkpoint factory / instructor | Admin | LOT-05 | V1 | Critique | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-CKPT-007 | Vérifier qu'une divergence de hash bloque la restauration | Admin | LOT-05 | V1 | Critique | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-OBS-001 | Collecter les événements WAF natifs | Admin | LOT-06 | V1 | Haute | PRÉVU | NON_QUALIFIÉ |
| UC-OBS-002 | Normaliser les événements WAF | Admin | LOT-06 | V1 | Critique | PRÉVU | NON_QUALIFIÉ |
| UC-OBS-003 | Corréler une observation avec un run | Analyste | LOT-06 | V1 | Haute | PRÉVU | NON_QUALIFIÉ |
| UC-OBS-004 | Identifier la provenance d'une observation | Analyste | LOT-06 | V1 | Haute | PRÉVU | NON_QUALIFIÉ |
| UC-OBS-005 | Consulter les observations d'un run | Analyste | LOT-06 | V1 | Normale | PRÉVU | NON_QUALIFIÉ |
| UC-OBS-006 | Vérifier l'absence de données natives non masquées | Admin | LOT-06 | V1 | Critique | PRÉVU | NON_QUALIFIÉ |
| UC-MET-001 | Calculer les métriques de détection/prévention | Chercheur | LOT-06 | V1 | Haute | PRÉVU | NON_QUALIFIÉ |
| UC-MET-002 | Calculer les métriques de performance comparées | Chercheur | LOT-06 | V1 | Haute | PRÉVU | NON_QUALIFIÉ |
| UC-MET-003 | Générer un rapport HTML | Chercheur | LOT-06 | V1 | Haute | PRÉVU | NON_QUALIFIÉ |
| UC-MET-004 | Générer un rapport JSON | Chercheur | LOT-06 | V1 | Haute | PRÉVU | NON_QUALIFIÉ |
| UC-MET-005 | Vérifier la cohérence HTML/JSON (moteur commun) | Admin | LOT-06 | V1 | Normale | PRÉVU | NON_QUALIFIÉ |
| UC-D5-001 | Accéder au Studio D5 | Analyste | LOT-07 | V1 | Normale | PRÉVU | NON_APPLICABLE |
| UC-D5-002 | Visualiser le graphe de causalité | Analyste | LOT-07 | V1 | Haute | PRÉVU | NON_APPLICABLE |
| UC-D5-003 | Rejouer une requête depuis le Studio | Analyste | LOT-07 | V1 | Haute | PRÉVU | NON_APPLICABLE |
| UC-D5-004 | Consulter la timeline d'un événement | Analyste | LOT-07 | V1 | Normale | PRÉVU | NON_APPLICABLE |
| UC-D5-005 | Corréler une décision WAF avec les observations target | Analyste | LOT-07 | V1 | Haute | PRÉVU | NON_APPLICABLE |
| UC-TUN-001 | Modifier les règles actives d'un adaptateur | Chercheur | LOT-08 | V1 | Haute | PRÉVU | NON_APPLICABLE |
| UC-TUN-002 | Ajuster le paranoia level (CRS, niveaux 1 à 4) | Chercheur | LOT-08 | V1 | Haute | PRÉVU | NON_APPLICABLE |
| UC-TUN-003 | Rejouer les scénarios après modification | Chercheur | LOT-08 | V1 | Haute | PRÉVU | NON_APPLICABLE |
| UC-TUN-004 | Comparer les résultats avant/après tuning | Chercheur | LOT-08 | V1 | Haute | PRÉVU | NON_APPLICABLE |
| UC-PED-001 | Accéder au catalogue d'ateliers | Apprenant | LOT-00 | V1 | Faible | IMPLÉMENTÉ | PART. QUALIFIÉ |
| UC-PED-002 | Démarrer un atelier pédagogique | Apprenant | LOT-07 | V1 | Normale | PRÉVU | NON_APPLICABLE |
| UC-PED-003 | Restaurer l'état de référence d'un atelier | Formateur | LOT-05, LOT-07 | V1 | Haute | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-PED-004 | Rejouer les étapes d'un atelier | Apprenant | LOT-07 | V1 | Normale | PRÉVU | NON_APPLICABLE |
| UC-PED-005 | Consulter les résultats d'un atelier (formateur) | Formateur | LOT-07 | V1 | Normale | PRÉVU | NON_APPLICABLE |
| UC-EXT-001 | Développer un nouvel adaptateur WAF | Développeur | LOT-09 | V2 | Haute | PRÉVU | NON_APPLICABLE |
| UC-EXT-002 | Développer une nouvelle cible | Développeur | LOT-09 | V2 | Normale | PRÉVU | NON_APPLICABLE |
| UC-EXT-003 | Contribuer des scénarios YAML | Développeur | LOT-09 | V2 | Normale | PRÉVU | NON_APPLICABLE |
| UC-EXT-004 | Publier le projet en open source | Admin | LOT-09 | V2 | Normale | PRÉVU | NON_APPLICABLE |
| UC-ERR-001 | Réagir à la défaillance d'un service Docker | Admin | Transversal | V1 | Haute | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-ERR-002 | Réagir à une rupture d'isolation détectée | Admin | Transversal | V1 | Critique | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-ERR-003 | Reprendre après interruption d'un run | Admin | LOT-05 | V1 | Haute | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-ERR-004 | Diagnostiquer un problème TLS / certificat | Admin | LOT-04 | V1 | Haute | PRÉVU | NON_QUALIFIÉ |
| UC-ERR-005 | Récupérer depuis un état incohérent de la base | Admin | LOT-02 | V1 | Haute | IMPLÉMENTÉ | NON_QUALIFIÉ |
| UC-ERR-006 | Gérer un adaptateur WAF ne répondant plus | Admin | LOT-04 | V1 | Haute | PRÉVU | NON_QUALIFIÉ |

---

## Couverture par lot

| Lot | UCs concernés | IMPLÉMENTÉ | PRÉVU | QUALIFIÉ | PART. QUALIFIÉ | NON_QUALIFIÉ | BLOQUÉ |
|---|---|---|---|---|---|---|---|
| LOT-00 | UC-INST, UC-OFFLINE, UC-ISOL, UC-WD-001/004, UC-LIFECYCLE-001-004/006, UC-RSRC-003, UC-PED-001 | 18 | 0 | 0 | 5 | 13 | 1 |
| LOT-02 | UC-DATA-001-004/006, UC-ERR-005 | 6 | 0 | 0 | 4 | 2 | 0 |
| LOT-03 | UC-TGT-001-008 | 0 | 8 | 0 | 0 | 8 | 0 |
| LOT-04 | UC-TLS, UC-WD-002/003, UC-WAF, UC-LIFECYCLE-005, UC-DEMO, UC-ERR-004/006 | 1 | 18 | 0 | 0 | 19 | 0 |
| LOT-05 | UC-SCN, UC-CAMP, UC-CKPT, UC-RSRC-001/002/004, UC-PED-003, UC-ERR-003 | 20 | 1 | 0 | 0 | 21 | 0 |
| LOT-06 | UC-OBS, UC-MET, UC-DATA-005 | 0 | 11 | 0 | 0 | 11 | 0 |
| LOT-07+ | UC-D5, UC-TUN, UC-PED-002/004/005, UC-EXT | 0 | 18 | 0 | 0 | 0 | 0 |

---

## Parcours transversaux

Voir [TRANSVERSAL-JOURNEYS.md](TRANSVERSAL-JOURNEYS.md) pour les 8 parcours complets mobilisant plusieurs UC et plusieurs lots.

---

## Conventions

**Identifiants stables :** un ID UC attribué n'est jamais réattribué à un autre UC, même après suppression.

**NON_APPLICABLE :** UC hors périmètre V1 (lot non autorisé) ou hors de la plateforme / interface considérée. Distinct de NON_EXÉCUTÉ (testable mais pas encore exécuté).

**BLOQUÉ(cause) :** UC testable en principe, mais bloqué par une cause externe explicite.

**SIMULÉ :** qualification par simulation uniquement, sans preuve réelle. Ne constitue pas une qualification.

**Évolution :** toute modification d'un UC existant incrémente sa version. Les anciens critères d'acceptation sont conservés avec leur date de révision pour préserver la reproductibilité historique.
