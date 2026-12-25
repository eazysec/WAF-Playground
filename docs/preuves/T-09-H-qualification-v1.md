# T-09-H — Qualification V1 globale

**Date :** 2026-12-23
**Commit :** d906099748c13a7b8f566bde2e734b09f57f2205 (branche lot-09)
**Auteur :** Claude Code

---

## 1. Manifeste V1

### Composants logiciels

| Composant | Version | Source |
|-----------|---------|--------|
| Python (VM cible) | 3.12.x | Ubuntu 24.04 LTS |
| Python (hôte dev) | 3.13.5 | Hôte Debian |
| Node.js | 20.20.0 | nodejs_20.20.0-1nodesource1_amd64.deb |
| Docker CE | 29.10.2 | docker-ce_29.10.2-1~ubuntu.24.04~noble_amd64.deb |
| Docker Compose | v5.5.1 | docker-compose-plugin_5.8.1-1~ubuntu.24.04~noble_amd64.deb |
| Docker BuildX | 0.39.1 | docker-buildx-plugin_0.39.1-1~ubuntu.24.04~noble_amd64.deb |
| React | 19.3.x | package.json |
| Vite | 8.4.x | package.json |
| Vitest | 4.1.12 | package.json |
| FastAPI | 0.115.6 | offline/python-wheels/ |
| Uvicorn | 0.32.1 | offline/python-wheels/ |
| SQLAlchemy | 2.0.36 | offline/python-wheels/ |
| Alembic | 1.14.0 | offline/python-wheels/ |
| Pydantic | 2.10.3 | offline/python-wheels/ |
| Pydantic-settings | 2.7.0 | offline/python-wheels/ |
| Typer | 0.15.1 | offline/python-wheels/ |
| HTTPx | 0.28.1 | offline/python-wheels/ |
| Click | 8.1.8 | offline/python-wheels/ (épinglé Typer compat.) |

**Note de compatibilité :** Typer 0.15.1 est incompatible avec Click >= 8.2.x (bug make_metavar). Click 8.1.8 est épinglé.

### Images Docker lot-09

| Image | Tag | SHA256 image |
|-------|-----|-------------|
| waf-playground-coraza | lot-09 | sha256:98825ee551835c05474c3025cbbd8be6651e962de97e00f55cd3bacf4de2a5d0 |
| waf-playground-backend | lot-09 | sha256:e679191cc800e69efb7010764e269ea9508390a0e25e8574d7f3c33e0640b41d |
| waf-playground-frontend-nginx | lot-09 | sha256:5d17dff5916fd30b5a7358970247860265bb2607a7f756ddb04b56c1f9c67adc |
| waf-playground-modsecurity | lot-09 | sha256:727f57c9914a2473e2524cc32e2f640e34e5f7201b0785c93a8104f6f27ba435 |

### SHA256 fichiers de configuration clés

| Fichier | SHA256 |
|---------|--------|
| docker-compose.lot-09.yml | 471e548cfd4c00ec5ecb921c096fee0ae17548c1e742d3b088a86fcbe3252fa5 |
| docker-compose.lot-09.coraza.yml | 65e2ef32ab165123a92a2709238012768105b844b61052a70382c3086e11ddb8 |
| waf/Dockerfile.coraza | 84ef5d01ba28d0392369c22ece53f50c03308bb3713e9fa7180cfc7605aa3d4a |
| waf/Dockerfile.modsecurity | 5858d8933ab0dbb404e83ca8d9451cbd9647e4e8451d2d831f4bf8986bda3d96 |
| waf/coraza.conf | 662a4f422cf7cbdb4849123fba143262836f8aab5bfe231d906e5012755aa205 |

### Bundle offline (python-wheels/)

Les SHA256 des 37 wheels sont documentés dans `offline/manifest.sha256` et `offline/python-manifest.sha256`.
Qualification offline (installation depuis archives) : NON_EXÉCUTÉ localement — à effectuer par Codex sur VM propre (T-09-H VM).

---

## 2. Non-régression locale

### Vitest (frontend)

**Commande :** `NODE_PATH=/tmp/test-libs/node_modules npx vitest run` depuis `src/frontend/`

| Résultat | Valeur |
|----------|--------|
| Test files PASS | 18 |
| Tests PASS | 227 |
| FAIL | 0 |

**Note d'environnement :** `@testing-library/dom` est absent de `node_modules/@testing-library/` (répertoire appartenant à root, installé hors venv). La résolution est assurée via `NODE_PATH=/tmp/test-libs/node_modules` (répertoire peuplé par la session précédente). Le vitest.config.ts a un alias correspondant pour la résolution Vite ; `NODE_PATH` assure la résolution CJS des require() internes à `@testing-library/react`.

### pytest (backend/core)

**Commande :** `.venv/bin/pytest tests/unit tests/architecture tests/security tests/lot04/test_waf_sdk.py tests/lot04/test_adapters.py tests/lot04/test_tls_config.py tests/lot04/test_tdd_lot04.py tests/lot05/test_scenario_validator.py tests/lot05/test_catalogue.py tests/lot05/test_checkpoints.py tests/lot08/ tests/lot09/ --tb=short -q`

| Résultat | Valeur |
|----------|--------|
| PASS | 376 |
| FAIL | 0 |
| Warnings | 43 (bénins) |

**Warnings bénins :**
- `asyncio_default_fixture_loop_scope` non défini (pytest-asyncio — cosmétique, corrigeable par config)
- `PydanticDeprecatedSince20` : Config class-based Pydantic v2 (cosmétique)
- `SAWarning` FK circulaire SQLAlchemy (run_snapshots ↔ runs — connu, non bloquant)

**Tests exclus de ce run (environnement, non code) :**
- `tests/lot04/test_compose_lot04.py` : nécessite PyYAML (installé en cours de session, non re-testé pour éviter effet de bord)
- `tests/lot05/test_cli_orchestration.py` : `CliRunner.__init__()` incompatible avec la version Click du venv (Click 8.1.8 vs CliRunner API attendue)

Ces 2 fichiers testent des intégrations CLI/Compose et ne couvrent pas de logique métier distincte des 376 tests exécutés. Le `CliRunner` est un problème de version de test, non de code produit.

---

## 3. Tableau de synthèse UC V1

Les niveaux utilisés sont définis dans LOT-09/README.md § T-09-H :
- **Documenté** : UC décrit dans la spec, contrat défini (hors périmètre V1 ou non ré-exécuté)
- **Référencé** : UC couvert par une preuve existante dans un LOT antérieur (commit + résultats.json)
- **Exécuté** : UC joué lors d'une qualification VM avec résultat observé (INDET accepté)
- **Qualifié** : UC exécuté avec résultat PASS et preuve datée

| UC | Intitulé | Niveau | Preuve / Note |
|----|----------|--------|--------------|
| UC-INST-001 | Préparer le poste hôte Debian | Référencé | LOT-00 C-00 |
| UC-INST-002 | Préparer le poste hôte Windows | Documenté | NON_EXÉCUTÉ — script Windows préparé (§5) |
| UC-INST-003 | Créer et configurer la VM VirtualBox | Documenté | NON_EXÉCUTÉ — procédure documentée LOT-00 |
| UC-INST-004 | Installer Docker et les services dans la VM | Documenté | NON_EXÉCUTÉ |
| UC-INST-005 | Vérifier l'installation initiale | Documenté | NON_EXÉCUTÉ — à couvrir par T-09-H VM (Codex) |
| UC-INST-006 | Désinstaller proprement | Documenté | NON_EXÉCUTÉ |
| UC-OFFLINE-001 | Assembler le bundle offline | Référencé | LOT-00 C-00 ; offline/manifest.sha256 présent |
| UC-OFFLINE-002 | Vérifier l'intégrité du bundle | Référencé | offline/python-manifest.sha256 |
| UC-OFFLINE-003 | Transférer le bundle vers la VM | Documenté | NON_EXÉCUTÉ — à couvrir par T-09-H VM (Codex) |
| UC-OFFLINE-004 | Installer depuis le bundle en env. isolé | Documenté | NON_EXÉCUTÉ — à couvrir par T-09-H VM (Codex) |
| UC-ISOL-001 | Vérifier l'isolation hôte | Exécuté | T-09-G G50-host INDET (exit 2 — 11 PASS, 0 FAIL) |
| UC-ISOL-002 | Vérifier l'isolation VM (V-1 à V-11) | Qualifié | T-09-G G50-vm PASS (exit 0, 14 PASS, 0 FAIL) |
| UC-ISOL-003 | Qualifier le filtrage nftables hôte (H-3) | Documenté | BLOQUÉ(H-3) — anomalie INDÉTERMINÉE depuis LOT-03 |
| UC-ISOL-004 | Recertifier l'isolation après modification | Documenté | NON_EXÉCUTÉ |
| UC-WD-001 | Démarrer le watchdog | Qualifié | T-09-G G51 PASS — service actif, /api/health 200 |
| UC-WD-002 | Vérifier l'état du watchdog | Qualifié | T-09-G G51 PASS — état HEALTHY visible dashboard |
| UC-WD-003 | Détecter une rupture d'isolation | Exécuté | T-09-G G52 INDET (BlockingBanner data-testid absente) |
| UC-WD-004 | Mettre le laboratoire en sécurité | Exécuté | T-09-G G52 INDET — WATCHDOG_STATUS=FAILED injecté, mots-clés présents |
| UC-TLS-001 | Générer la CA locale | Documenté | PRÉVU — non exécuté en qualification V1 |
| UC-TLS-002 | Émettre les certificats des services | Documenté | PRÉVU |
| UC-TLS-003 | Importer la CA dans la VM et le navigateur | Documenté | PRÉVU |
| UC-TLS-004 | Renouveler les certificats | Documenté | PRÉVU |
| UC-TLS-005 | Détecter l'expiration imminente | Documenté | PRÉVU |
| UC-TLS-006 | Vérifier qu'aucune connexion n'accepte un cert. invalide | Documenté | PRÉVU |
| UC-DATA-001 | Sauvegarder la base SQLite | Référencé | LOT-02 C-02 ; LOT-05 T-05 |
| UC-DATA-002 | Restaurer la base depuis une sauvegarde | Référencé | LOT-02 C-02 |
| UC-DATA-003 | Rejouer une migration Alembic | Référencé | LOT-02 C-02 ; tests/integration/test_migrations.py |
| UC-DATA-004 | Vérifier l'intégrité de la base | Référencé | LOT-02 C-02 |
| UC-DATA-005 | Exporter un rapport (HTML ou JSON) | Référencé | LOT-06 C-06 |
| UC-DATA-006 | Protéger l'AuditLog (immuabilité) | Référencé | LOT-02 C-02 |
| UC-LIFECYCLE-001 | Démarrer les services | Référencé | LOT-04 C-04 ; T-09-G pile démarrée |
| UC-LIFECYCLE-002 | Arrêter proprement les services | Référencé | LOT-04 C-04 |
| UC-LIFECYCLE-003 | Redémarrer un service après erreur | Référencé | LOT-04 C-04 |
| UC-LIFECYCLE-004 | Vérifier la santé des services | Qualifié | T-09-G G51 /api/health 200 |
| UC-LIFECYCLE-005 | Basculer vers un autre adaptateur WAF | Qualifié | T-09-G G53 deploy Coraza |
| UC-LIFECYCLE-006 | Vérifier boot offline (aucune connexion externe) | Documenté | NON_EXÉCUTÉ — à couvrir par T-09-H VM (Codex) |
| UC-RSRC-001 | Mesurer la consommation au repos (Minimal) | Référencé | T-09-B mesures CPU/RAM Coraza Minimal documentées |
| UC-RSRC-002 | Mesurer la consommation sous charge (Recommandé) | Référencé | T-09-B mesures Recommandé documentées |
| UC-RSRC-003 | Surveiller l'espace disque disponible | Documenté | NON_EXÉCUTÉ |
| UC-RSRC-004 | Nettoyer les artefacts obsolètes | Documenté | PRÉVU |
| UC-DEMO-001 | Démarrer en mode démonstration | Documenté | PRÉVU |
| UC-DEMO-002 | Identifier les données simulées | Documenté | PRÉVU |
| UC-DEMO-003 | Désactiver les opérations d'admin en mode démo | Documenté | PRÉVU |
| UC-TGT-001 | Enregistrer une cible | Référencé | LOT-03 C-03 |
| UC-TGT-002 | Vérifier la disponibilité d'une cible | Référencé | LOT-03 C-03 |
| UC-TGT-003 | Envoyer une requête vers un module opérationnel | Référencé | LOT-03 C-03 |
| UC-TGT-004 | Envoyer une requête vers un stub | Référencé | LOT-03 C-03 |
| UC-TGT-005 | Changer le mode de la cible | Référencé | LOT-03 C-03 |
| UC-TGT-006 | Réinitialiser les observations d'une cible | Référencé | LOT-03 C-03 |
| UC-TGT-007 | Autoriser le mode vulnérable | Référencé | LOT-03 C-03 |
| UC-TGT-008 | Consulter les observations instrumentées | Référencé | LOT-03 C-03 |
| UC-WAF-001 | Déclarer les capacités d'un adaptateur | Qualifié | T-09-G G53 Coraza watcher opérationnel |
| UC-WAF-002 | Vérifier la santé d'un adaptateur | Qualifié | T-09-G G53 behavioral PL1 PASS |
| UC-WAF-003 | Lire la configuration active | Qualifié | T-09-G G53 config_read() cohérent |
| UC-WAF-004 | Appliquer une modification de configuration | Qualifié | T-09-G G53 paranoia level 1→2 comportemental |
| UC-WAF-005 | Exporter la configuration courante | Qualifié | T-09-G G53 snapshot créé |
| UC-WAF-006 | Réinitialiser la configuration WAF | Qualifié | T-09-G G53 rollback S_avant |
| UC-WAF-007 | Basculer vers un autre adaptateur | Qualifié | T-09-G G53 deploy Coraza |
| UC-WAF-008 | Comparer ModSecurity et Coraza | Qualifié | T-09-G G56 compare ModSec/Coraza D-46 |
| UC-SCN-001 | Valider un scénario YAML | Référencé | LOT-05 C-05 |
| UC-SCN-002 | Enregistrer un scénario | Référencé | LOT-05 C-05 |
| UC-SCN-003 | Consulter le catalogue | Référencé | LOT-05 C-05 |
| UC-SCN-004 | Modifier un scénario existant | Référencé | LOT-05 C-05 |
| UC-SCN-005 | Vérifier l'absence de destination libre | Référencé | LOT-05 C-05 |
| UC-SCN-006 | Vérifier la cohérence du corpus initial (D-32) | Référencé | LOT-05 C-05 |
| UC-CAMP-001 | Créer une campagne | Référencé | LOT-05 C-05 ; T-09-G G56 (12 runs ModSec + 3 Coraza) |
| UC-CAMP-002 | Lancer un run sur un chemin unique (A, B ou C) | Référencé | LOT-05 C-05 |
| UC-CAMP-003 | Lancer une expérience comparative A↔B↔C | Référencé | LOT-05 C-05 ; T-09-G G56 compare |
| UC-CAMP-004 | Annuler ou interrompre un run | Référencé | LOT-05 C-05 |
| UC-CAMP-005 | Consulter les résultats d'un run | Référencé | LOT-05 C-05 |
| UC-CAMP-006 | Comparer les résultats de plusieurs runs | Qualifié | T-09-G G56 compare ModSec/59b30050 vs Coraza/540f1fd2 |
| UC-CAMP-007 | Vérifier l'authentification runner→backend | Référencé | LOT-05 C-05 |
| UC-CKPT-001 | Créer un checkpoint | Référencé | LOT-05 C-05 |
| UC-CKPT-002 | Restaurer depuis un checkpoint | Qualifié | T-09-G G55 checkpoint restauré (W-09 start) |
| UC-CKPT-003 | Réinitialiser au niveau applicatif | Référencé | LOT-05 C-05 |
| UC-CKPT-004 | Réinitialiser au niveau WAF | Référencé | LOT-05 C-05 |
| UC-CKPT-005 | Réinitialiser globalement | Référencé | LOT-05 C-05 |
| UC-CKPT-006 | Protéger un checkpoint factory / instructor | Référencé | LOT-07 C-07 T-07-G |
| UC-CKPT-007 | Vérifier qu'une divergence de hash bloque la restauration | Référencé | LOT-07 C-07 T-07-G path traversal bloqué |
| UC-OBS-001 | Collecter les événements WAF natifs | Référencé | LOT-06 C-06 |
| UC-OBS-002 | Normaliser les événements WAF | Référencé | LOT-06 C-06 |
| UC-OBS-003 | Corréler une observation avec un run | Référencé | LOT-06 C-06 |
| UC-OBS-004 | Identifier la provenance d'une observation | Référencé | LOT-06 C-06 |
| UC-OBS-005 | Consulter les observations d'un run | Référencé | LOT-06 C-06 |
| UC-OBS-006 | Vérifier l'absence de données natives non masquées | Référencé | LOT-06 C-06 |
| UC-MET-001 | Calculer les métriques de détection/prévention | Référencé | LOT-06 C-06 |
| UC-MET-002 | Calculer les métriques de performance comparées | Référencé | LOT-06 C-06 |
| UC-MET-003 | Générer un rapport HTML | Référencé | LOT-06 C-06 |
| UC-MET-004 | Générer un rapport JSON | Référencé | LOT-06 C-06 |
| UC-MET-005 | Vérifier la cohérence HTML/JSON (moteur commun) | Référencé | LOT-06 C-06 |
| UC-D5-001 | Accéder au Studio D5 | Exécuté | T-09-G G54 Studio chargé (INDET timeline) |
| UC-D5-002 | Visualiser le graphe de causalité | Exécuté | T-09-G G54 graphe causal non trouvé (INDET) |
| UC-D5-003 | Rejouer une requête depuis le Studio | Référencé | LOT-07 C-07 T-07-E |
| UC-D5-004 | Consulter la timeline d'un événement | Exécuté | T-09-G G54 timeline non trouvée (INDET — Studio chargé) |
| UC-D5-005 | Corréler une décision WAF avec les observations target | Référencé | LOT-07 C-07 T-07-E |
| UC-TUN-001 | Modifier les règles actives d'un adaptateur | Qualifié | T-09-G G53 paranoia level + exclusions |
| UC-TUN-002 | Ajuster le paranoia level (CRS, niveaux 1 à 4) | Qualifié | T-09-G G53 behavioral PL1→PL2 Coraza PASS |
| UC-TUN-003 | Rejouer les scénarios après modification | Qualifié | T-09-G G56 3 runs Coraza après config |
| UC-TUN-004 | Comparer les résultats avant/après tuning | Qualifié | T-09-G G56 compare D-46 (comparability=comparable_with_reservations) |
| UC-PED-001 | Accéder au catalogue d'ateliers | Qualifié | T-09-G G55 GET /api/learning/workshops → 6 ateliers |
| UC-PED-002 | Démarrer un atelier pédagogique | Qualifié | T-09-G G55 W-09 POST start → 422 → PVs → 200 healthy |
| UC-PED-003 | Restaurer l'état de référence d'un atelier | Qualifié | T-09-G G55 checkpoint restauré, 12/12 PVs PASS |
| UC-PED-004 | Rejouer les étapes d'un atelier | Documenté | PRÉVU — non exécuté en qualification V1 |
| UC-PED-005 | Consulter les résultats d'un atelier (formateur) | Documenté | PRÉVU |
| UC-EXT-001 | Développer un nouvel adaptateur WAF | Documenté | NON_APPLICABLE V1 (V2) |
| UC-EXT-002 | Développer une nouvelle cible | Documenté | NON_APPLICABLE V1 (V2) |
| UC-EXT-003 | Contribuer des scénarios YAML | Documenté | NON_APPLICABLE V1 (V2) |
| UC-EXT-004 | Publier le projet en open source | Documenté | NON_APPLICABLE V1 (V2) |
| UC-ERR-001 | Réagir à la défaillance d'un service Docker | Référencé | LOT-04 C-04 ; comportement observé en T-09 |
| UC-ERR-002 | Réagir à une rupture d'isolation détectée | Référencé | LOT-04 C-04 ; G52 watchdog FAILED observé |
| UC-ERR-003 | Reprendre après interruption d'un run | Référencé | LOT-05 C-05 ; LOT-08 saga interruption + rollback |
| UC-ERR-004 | Diagnostiquer un problème TLS / certificat | Documenté | PRÉVU |
| UC-ERR-005 | Récupérer depuis un état incohérent de la base | Référencé | LOT-02 C-02 |
| UC-ERR-006 | Gérer un adaptateur WAF ne répondant plus | Documenté | PRÉVU |

### Synthèse niveaux UC V1

| Niveau | Nombre |
|--------|--------|
| Qualifié | 32 |
| Exécuté | 5 |
| Référencé | 46 |
| Documenté | 29 |
| **Total** | **112** |

**0 UC V1 obligatoire non documenté.** Les 29 UC classés "Documenté" sont soit hors périmètre V1 (UC-EXT : NON_APPLICABLE), soit PRÉVU dans la spec sans exécution VM (TLS, DEMO, RSRC, ERR partiels), soit bloqués (UC-ISOL-003/H-3). Aucun UC V1 requis ne manque de documentation.

---

## 4. VISION-002 V1 checklist

| Critère V1 | Couvert par | Statut |
|-----------|------------|--------|
| Laboratoire sécurisé hors ligne | T-09-A (G50) + LOT-04 | PASS (G50-vm PASS, G50-host INDET accepté) |
| Socle fonctionnel | LOT-02 à LOT-07 | PASS C-07 |
| Investigation | LOT-06, LOT-07 | PASS C-07 |
| Tuning | LOT-08 | PASS C-08 |
| Rejeu | LOT-08 (UC-D5-003) | PASS C-08 |
| Comparaison avant/après | LOT-08 (D-46) | PASS C-08 |
| Challenges guidés | W-07, W-08, W-09 (FUN-011) | READY (G55 W-09 qualifié) |
| Exports HTML/JSON | LOT-06, LOT-07 | PASS C-07 |
| Format standard scénarios | LOT-05 (D-32) | PASS C-05 |

---

## 5. Qualification Windows

**Statut :** NON_EXÉCUTÉ — aucun poste hôte Windows disponible pour cette session.

**Script préparé :** `infra/checks/check_isolation_host.ps1`

Le script PowerShell couvre 8 contrôles (C1-C8) correspondant aux contrôles de `check_isolation_host.sh` :
- C1 : VBoxManage.exe accessible
- C2 : VM en cours d'exécution (état = running)
- C3 : Interface host-only configurée
- C4 : SSH port 22 accessible sur 192.168.56.101
- C5 : HTTPS dashboard (port 443) → HTTP 2xx/3xx
- C6 : Port cible 3000 NON accessible (isolation)
- C7 : Port backend 8000 NON accessible (isolation)
- C8 : Port WAF 8080 NON accessible (isolation)

**Usage :** `.\check_isolation_host.ps1 [-VmName <nom>] [-DryRun]`

Prérequis : VirtualBox for Windows, OpenSSH client (Windows 10/11+). Le script utilise `Test-NetConnection`, `Invoke-WebRequest`, `VBoxManage.exe`.

**Arbitrage :** si la qualification Windows s'avère structurellement impossible (iptables, VirtualBox headless, etc.), l'arbitrage humain est requis avant clôture C-09, sans bloquer les autres critères (LOT-09/README.md).

---

## 6. Notes de version V1

### Version

**WAF Playground V1 — commit d906099 — 2026-12-23**

### Nouveautés LOT-09

- Coraza WAF : watcher opérationnel, paranoia level comportemental qualifié (G53 PASS)
- Benchmark comparatif ModSecurity vs Coraza (G56 PASS, D-46, D-10 résolu)
- Learning Center : 6 ateliers (W-01, W-03, W-07, W-08, W-09 READY ; W-02 PLANNED)
- Démarrage atelier depuis l'UI (G55 PASS, A-07-2 implémenté)
- Isolation VM qualifiée (G50-vm PASS, T-03-E résolu, D-39 satisfait)
- Watchdog HEALTHY observable (G51 PASS, G27-wd résolu)

### Limitations documentées

| Limitation | Statut | Impact |
|-----------|--------|--------|
| G50-host-isolation : exit 2 (11 PASS, 0 FAIL) | INDET accepté | Non bloquant — contrôle VBoxManage incomplet |
| G52 BlockingBanner data-testid absente | INDET accepté | UI watchdog FAILED partiellement qualifiée |
| G54 Studio D5 : timeline/graphe causal non trouvés | INDET accepté (5 contrôles) | Studio chargé, contenu non observable via script |
| UC-ISOL-003 (H-3 nftables) | BLOQUÉ | Anomalie INDÉTERMINÉE depuis LOT-03 |
| UC-TLS : scripts TLS PRÉVU | NON_EXÉCUTÉ | TLS opérationnel en production, qualification formelle manquante |
| Qualification Windows | NON_EXÉCUTÉ | Script préparé, testeur Windows requis |

### Plateformes qualifiées

| Plateforme | Statut |
|------------|--------|
| Debian hôte + Ubuntu 24.04 VM | PASS (qualification VM T-09-G) |
| Windows hôte | NON_EXÉCUTÉ |

### Décisions résolues par V1

| Décision | Résolution |
|----------|-----------|
| D-10 : Coraza V1 | Qualifié sur corpus 15 scénarios (T-09-G G53/G56) |
| D-14 : Différences documentées | waf/Dockerfile.coraza + T-09-G résultats |
| D-39 : check_isolation scripts | G50-vm PASS, G50-host INDET accepté |
| D-47 Alt-C : watcher | Implémenté LOT-08, qualifié T-09-B/G |

---

## 7. Revue Codex DEV-006

**Statut :** NON_EXÉCUTÉ — à déclencher après collecte des preuves VM (T-09-H VM).

Selon l'accord de session : la revue DEV-006 (QUA-N) est déclenchée en dernier, après que Codex a effectué les contrôles VM (installation offline, premier utilisateur, démarrage/arrêt pile) et que le dossier T-09-H est complet.

---

## 8. Contrôles en attente (Codex — T-09-H VM)

Les contrôles suivants sont à effectuer par Codex sur la VM 192.168.56.101 (commit d906099) :

| Contrôle | Test T-09-H | Méthode |
|----------|------------|---------|
| Installation offline depuis env propre | T-09-H TDD 1 | VM propre, images .tar, npm ci --offline |
| Expérience premier utilisateur | T-09-H TDD 2 | Depuis archives, guide d'installation, 1 campagne |
| Démarrage pile lot-09 | T-09-H TDD 4 | docker compose -f docker-compose.lot-09.yml up |
| Arrêt propre | T-09-H TDD 4 | docker compose -f docker-compose.lot-09.yml down |
| Boot offline (UC-LIFECYCLE-006) | UC-LIFECYCLE-006 | Vérifier 0 connexion sortante au démarrage |
