# LOT-09 — Qualification V1 et déploiement Coraza

**Statut :** CLÔTURÉ — C-09 accordé 25/12/2026. Qualification VM 2026-12-25. (Mise à jour rétroactive 2026-12-29.)
**Fonctionnalités introduites :** Coraza (2e adaptateur WAF), qualification V1, télémétrie native

Prérequis obligatoires avant démarrage :
1. LOT-08 clos (C-08 accordé).
2. Autorisation explicite de démarrage.

Rappels d'implémentation (lors du démarrage autorisé) : T-09-A (isolation + watchdog) est un préalable à toute campagne expérimentale — aucun trafic WAF réel avant qualification isolation ; DEV-001 : 1 agent actif à la fois ; TDD tout au long ; boucle GitHub Issues `functional-test lot-09` → correction Claude → requalification Codex → clôture après preuve ; FR et EN qualifiés ; mesurer les ressources sur Minimal et Recommandé séparément ; préserver les non-régressions G1-G49 ; D-47 Alt-C déjà implémenté — T-09-B est qualification prioritaire, corrections TDD si défaut détecté. Principes : SOLID, KISS, DRY, YAGNI, couplage faible, défense en profondeur, agnosticisme WAF (D-02).

---

## Contexte

LOT-09 est le **lot de clôture V1**. Il couvre 5 axes :

1. **Qualification T-03-E (D-39)** : résoudre les 2 INDET check_isolation reportés depuis LOT-03 et qualifier le Watchdog avec le port série VirtualBox. Prérequis à toute nouvelle campagne expérimentale.
2. **Coraza — G41-coraza** : qualifier le moteur Coraza sur VM réelle avec le mécanisme watcher D-47 Alt-C déjà implémenté. Qualification comportementale prioritaire ; corrections TDD si un écart est identifié lors des tests comportementaux.
3. **INDETs LOT-07** : G27-wd, G28, G30-G34, G37-start — résolution des 8 INDETs structurels (port série watchdog, campagnes WAF réelles, correction testid G33, A-07-2 backend).
4. **FUN-011 — challenges guidés** : rédaction de W-07, W-08 et W-09 (3 challenges guidés V1). Pas de nouveau moteur CTF ni d'infrastructure pédagogique distincte.
5. **Benchmark ModSecurity vs Coraza** : qualification V1 du second moteur WAF (D-10, D-14), campagne comparative sur le corpus de référence 15 scénarios.

---

## Périmètre

| Composant | Contenu fonctionnel |
|-----------|---------------------|
| Qualification isolation T-03-E (D-39) | check_isolation_host.sh et check_isolation_vm.sh → exit 0 ; port série VirtualBox → Watchdog HEALTHY/FAILED observable |
| G41-coraza | Qualification watcher Coraza sur VM réelle ; config.hot_reload ; paranoia level 1-4 + exclusions ; tests comportementaux |
| docker-compose.lot-09.coraza.yml | Compose Coraza avec volume waf-config-rw (même pattern que lot-08, image waf-playground-coraza:lot-09) |
| A-07-2 backend | GET /api/learning/workshops + POST /api/learning/workshops/{id}/start |
| Correction G33 (frontend) | data-testid sur wrapper ligne dans MetricRow (Benchmark.tsx) |
| INDETs LOT-07 (G30-G34, G37-start) | Campagnes WAF réelles ; run correlation_quality=none ; run data_completeness=partial ; démarrage atelier A-07-2 |
| W-07, W-08, W-09 (FUN-011) | 3 ateliers rédigés pour V1 : investigation (W-07), tuning (W-08), benchmark multi-WAF (W-09) |
| Benchmark ModSecurity vs Coraza | Protocole comparatif, rapport D-46, documentation différences (D-14), D-10 résolu |
| Qualification V1 globale | VISION-002 V1 checklist, qualification cumulative UC V1, notes de version V1 |

**Hors périmètre V1 :**
- UC-EXT (V2 — D-02 et D-14 satisfaits par l'agnosticisme démontré).
- Moteur CTF, scoring, gamification (V2/V3 — CTF-01 PLANNED).
- Thème clair, PDF export, multi-utilisateurs, multi-agent (V2/V3).
- Qualification Windows hôte : NON_EXÉCUTÉ jusqu'à preuve réelle. Objectif V1 pour les alternants (D-16) ; scripts de qualification à préparer en T-09-H ; si impossible pour des raisons structurelles, arbitrage humain avant clôture C-09.

---

## Architecture

### C-09 — Exigence permanente : watchdog non intrusif

**Décision architecturale (LOT-09, 2026-12-24) :** le watchdog ne bloque pas et n'interrompt pas le parcours apprenant. Cette règle est un critère bloquant de C-09.

Conséquences techniques :
- Le mécanisme `env_status` (singleton SQLite healthy/needs-verification) est supprimé. `GET /api/jobs`, `POST /runs/{id}/adapter-ready` et `POST /experiments/{id}/start` ne vérifient plus l'état de l'environnement.
- L'endpoint `POST /api/watchdog/alert` est supprimé. Le watchdog hôte (N1) ne notifie plus le backend via HTTP ; il journalise les incidents localement et arrête la VM (fail-closed) si nécessaire.
- Le frontend affiche l'état watchdog à titre informatif (`WatchdogStatus`, `role=alert` si FAILED) sans bloquer la création de campagnes.
- Le backend est la **source de vérité unique** pour l'évaluation de l'état watchdog : `GET /api/health` retourne `watchdog.status` (HEALTHY/FAILED/STALE/UNKNOWN). Le frontend ne recalcule pas cet état.

### D-47 Alt-C — état réel de l'implémentation (LOT-08)

D-47 Alt-C est **entièrement implémenté** pour Coraza et ModSecurity depuis LOT-08 :

- `waf/coraza-watcher.sh` : surveille `/var/waf-config/config-request.json` (volume `waf-config-rw` en lecture seule), applique les changements via `99-paranoia.conf` et `98-exclusions.conf`, exécute `nginx -s reload`, réconciliation au démarrage.
- `waf/coraza-entrypoint.sh` : démarre le watcher en arrière-plan au démarrage du conteneur.
- `waf/Dockerfile.coraza` : inclut `coraza-watcher.sh`, `jq`, volume `/var/waf-config`.

Différences Coraza vs ModSecurity (documentées, non masquées — D-14) :

| Aspect | Coraza | ModSecurity |
|--------|--------|-------------|
| Moteur | Go (libcoraza) | C (libmodsecurity3) |
| Variable paranoia | `tx.paranoia_level` (minuscule) | `TX.paranoia_level` + `TX.blocking_paranoia_level` (CRS 4.x) |
| SecAction id override | 900099 | 900001 |
| Fichier override | `99-paranoia.conf` + `98-exclusions.conf` | `z-99-tuning-paranoia.conf` + `z-98-tuning-exclusions.conf` |
| Score natif | `coraza.score` (non comparable à `TX:anomaly_score`) | `TX:anomaly_score` |
| SecAuditLog2 | Absent | Présent |

**T-09-B est qualification prioritaire** : déployer Coraza, exécuter les tests comportementaux, documenter les résultats. Si un écart entre le comportement attendu et le comportement observé est détecté, appliquer TDD/F26 pour le corriger.

### G33 — diagnostic de l'INDET

Le composant `MetricRow` (`src/frontend/src/routes/Benchmark.tsx`) génère dynamiquement les testIds suffixés :

- `{testIdPrefix}-value` quand `metric.value !== null`.
- `{testIdPrefix}-na` quand `metric.value === null`.

Le testId `recall-det` (sans suffixe) **n'existe pas par conception**. Le script G33 cherchait un testId inexistant, ce qui explique l'INDET même lorsque des métriques étaient disponibles.

Cause duale confirmée :
1. Runs sans `recall_det` calculé lors de la qualification LOT-07 (tous les G30-G34 dans `results.json` : "Aucun run COMPLETED").
2. Même avec un run réel, `data-testid="recall-det"` n'existerait pas.

Correction : ajouter `data-testid={testIdPrefix}` sur l'élément wrapper de la ligne dans `MetricRow`. Ce testId identifie sémantiquement la ligne de métrique (niveau "row"), ce qui est légitime et non artificiel. Les testIds `-value` et `-na` restent présents. `t07f.test.tsx` mis à jour en conséquence.

**Qualification G33 indépendante — 6 cas à couvrir :**
1. Ligne présente dans le DOM (`data-testid="recall-det"` existant).
2. Valeur numérique présente (`recall-det-value`).
3. Valeur N/A (`recall-det-na`, `recall_det=null`).
4. Données partielles (`data_completeness=partial`) : valeur ou N/A selon ce qui est calculé.
5. Données inconnues (`data_completeness=unknown`) : valeur ou N/A selon ce qui est calculé.
6. Sans run COMPLETED : ligne absente ou comportement défini explicitement par le composant.

### G30-G34 — cause réelle

Dans `docs/preuves/T-07-vm-qualification-20261221/results.json`, tous les INDETs G30-G34 indiquent "Aucun run COMPLETED". La description dans C-07 accord pour G33 ("Métriques API disponibles mais testid absent") reflète une passe antérieure où un run existait mais avec `recall_det=null`. Les 2 causes se cumulent.

### G32 — 2 scénarios distincts

`correlation_quality=none` sur une `Observation` survient dans 2 contextes différents, tous 2 valides :

1. **Run passthrough (no-WAF)** : aucun événement WAF à corréler → toutes les observations restent `correlation_quality=none`. L'absence d'événement WAF n'est pas une défaillance de corrélation : c'est l'état attendu sans moteur actif.
2. **Run WAF actif avec corrélation ratée** : événements WAF présents mais aucun ne correspond à l'observation (attributs de corrélation non trouvés dans la fenêtre temporelle) → `correlation_quality=none` sur ces observations spécifiques.

Les 2 scénarios sont pédagogiquement distincts et doivent être qualifiés séparément. G32 porte sur la visibilité du Studio D5 dans les 2 cas, pas sur le fait que l'un serait un "problème".

### G34 — condition précise

`data_completeness=partial` sur un run requiert `dropped_count > 0` OU `drop_reasons` présents dans `CollectorCursor`. Un run CANCELLED ou INTERRUPTED seul ne produit pas `data_completeness=partial` — il peut avoir `data_completeness=incomplete` (collecteur gelé) ou `unknown` (aucune perte mesurée). Pour qualifier G34, utiliser un run **COMPLETED** dont la collecte a effectivement enregistré des événements perdus (profil Minimal sous pression, ou scénario de débit élevé). Ne pas simuler un état incomplet artificiellement ni confondre CANCELLED avec COMPLETED/partial.

### Séquencement obligatoire

| Axe | Bloque | Raison |
|-----|--------|--------|
| T-09-A | T-09-B, T-09-D, T-09-F, T-09-G | Aucune campagne avant isolation qualifiée |
| T-09-C (A-07-2) | G37-start dans T-09-D | Backend requis pour démarrage atelier |
| T-09-B (Coraza) | T-09-F (benchmark) | Coraza doit être qualifié avant la comparaison |
| T-09-B + T-09-D | T-09-G | Runs réels requis pour G50-G56 |
| T-09-A à T-09-F | T-09-H | Qualification V1 en dernier |

T-09-B et T-09-C peuvent avancer en parallèle après T-09-A.

---

## T-09-A — Isolation VM et Watchdog (T-03-E, D-39)

**Objectif :** résoudre les 2 INDET T-03-E (check_isolation scripts → exit 2) et rendre le Watchdog observable en HEALTHY/FAILED via le port série VirtualBox. Prérequis à toute campagne expérimentale.

**Rappel T-03-E :** 11 contrôles V-LOT03 PASS. 2 INDET persistants : `check_isolation_host.sh` et `check_isolation_vm.sh` → exit 2 (inconclusive). Ces scripts vérifient l'isolation IPv4/IPv6, le non-transit, la non-exposition des cibles. D-39 les reporte à LOT-09 comme point de qualification V1 complète.

**Rappel G27-wd, G28 :** le Watchdog retournait UNKNOWN car le port série VirtualBox n'était pas configuré (`aucune ligne Serial Port trouvée` dans le script de qualification).

**Exigence d'efficacité opérationnelle :** les tests T-09-A ne se limitent pas à observer les codes de sortie des scripts. Chaque contrôle d'isolation est démontré par une tentative réelle (tenter de joindre une cible depuis l'hôte hors proxy backend, tenter un transit depuis la VM vers Internet, tenter d'accéder au port cible depuis une interface non autorisée) et constater l'échec attendu. Un exit 0 du script sans tentative réelle documentée n'est pas une preuve suffisante.

**Tests TDD T-09-A :**
- `check_isolation_host.sh` → exit 0 (PASS) sur la pile V1 complète (lot-09) PASS.
- `check_isolation_vm.sh` → exit 0, tous les contrôles PASS PASS.
- Isolation IPv4 démontrée : tentative depuis l'hôte (hors proxy backend) vers cible → échec documenté PASS.
- Isolation IPv6 démontrée : tentative en IPv6 depuis l'hôte → échec documenté PASS.
- Non-transit démontré : VM ne relaie pas de trafic hôte↔Internet (tentative documentée et bloquée) PASS.
- Non-exposition démontrée : aucun port cible accessible depuis l'interface host-only (scan documenté) PASS.
- Port série VirtualBox configuré : Watchdog invité écrit son état sur `/dev/ttyS0` ou équivalent PASS.
- Watchdog HEALTHY observable depuis l'API (`GET /api/health`) PASS.
- Watchdog HEALTHY reflété dans le dashboard (G27-wd) PASS.
- Watchdog FAILED simulé (arrêt service watchdog-guest) → état FAILED observable depuis l'UI et l'API (G28) PASS.
- Watchdog FAILED affiché en `role=alert` dans le composant WatchdogStatus (non bloquant pour les campagnes — C-09 non-intrusivité) PASS.
- Non-régression V-LOT03-1 à V-LOT03-11 : toujours PASS PASS.

---

## T-09-B — Coraza qualification G41-coraza

**Objectif :** qualifier le watcher Coraza sur VM réelle ; établir `config.hot_reload=True` pour Coraza ; qualification comportementale paranoia level et exclusions conformément à la saga LOT-08.

**Prérequis :** T-09-A PASS.

**Livrable :** `docker-compose.lot-09.coraza.yml` — même pattern que `docker-compose.lot-08.yml` (volume `waf-config-rw` : backend rw, Coraza ro) avec l'image `waf-playground-coraza:lot-09`. L'image est construite à partir de `waf/Dockerfile.coraza`. Si les tests comportementaux révèlent un écart, les corrections sont appliquées via TDD/F26 et documentées.

**Tests TDD T-09-B :**
- `CorazaAdapter.capabilities()['config.hot_reload']` → `True` (watcher opérationnel sur VM) PASS.
- Watcher démarre avec le conteneur Coraza, log visible dans `docker logs` PASS.
- Modification paranoia_level 1→2 : `config_read()` → `paranoia_level == 2` PASS.
- Test comportemental PL1→PL2 : requête SQLi passant en PL1 → bloquée en PL2 sur Coraza PASS.
- Cycle complet 1→2→3→4→1 : `config_read()` cohérent à chaque étape PASS.
- Exclusion `930110` soumise → `config_read()['exclusions']` contient `930110` PASS.
- Test comportemental exclusion : requête correspondant à `930110` → Coraza ne bloque plus après exclusion PASS.
- Snapshot S_avant et S_après créés, liste `/api/waf/config/snapshots` incrémentée PASS.
- Saga interruption après étape 5 (AuditLog INTENT, pas d'appel SDK) : redémarrage conteneur Coraza → watcher réconcilie (config-request.json présent → rechargement automatique) PASS.
- Rollback : S_avant restauré via `POST /api/waf/rollback`, `config_read()` cohérent, test comportemental confirme retour au comportement initial PASS.
- ID de conteneur inchangé avant/après reload (rechargement sans recréation de conteneur) PASS.
- Comportements divergents entre Coraza et ModSecurity documentés (noms variables CRS, SecAuditLog2 absent, scoring distinct) PASS.
- Mesures : durée reload Coraza (Minimal), pic CPU Coraza, comparaison avec ModSecurity documentée PASS.

---

## T-09-C — A-07-2 backend

**Objectif :** implémenter les endpoints manquants du Learning Center. Spécification définie dans LOT-07/T-07-G — implémentation différée de LOT-07.

**Endpoints :**

`GET /api/learning/workshops` : backend sert les fichiers `learning/` en lecture seule. Retourne la liste des ateliers avec les métadonnées (id, titre, statut, lot_minimum, niveau, durée, prérequis, capacités requises). Protection path traversal stricte. ETag/Last-Modified sur les fichiers (modifications `learning/` détectées sans redémarrage). Lecture à la demande, pas de scan récursif systématique. Moteur fonctionnel sans contenu pédagogique (liste vide, pas d'erreur fatale). Contenu malveillant dans les métadonnées : échappé côté frontend (React JSX par défaut) ou refusé à la lecture si non valide.

`POST /api/learning/workshops/{id}/start` : vérifie statut READY + lot_minimum qualifié + capacités disponibles + Watchdog HEALTHY + 0 run actif + checkpoint factory ou instructor disponible. Restaure le checkpoint via `LabResetService.restore_checkpoint()`. Les préconditions définies dans D-36 (état lab cohérent avant restauration) et D-38 (hash corpus) sont vérifiées à l'exécution, pas uniquement à la planification : si l'état courant du lab diverge du checkpoint (hash corpus différent selon D-38), la restauration est bloquée et une confirmation explicite de l'apprenant est requise. Retourne les consignes de démarrage de l'atelier.

**Tests TDD T-09-C :**
- `GET /api/learning/workshops` → liste avec W-01 et W-03 (READY) ; W-04 à W-11 (PLANNED) PASS.
- Atelier PLANNED → retourné avec `status=planned`, sans bouton Démarrer côté frontend PASS.
- Path traversal `?path=../../etc/passwd` → 400/404 PASS.
- ETag : fichier `learning/` modifié → ETag invalide, nouvelle réponse obtenue PASS.
- Backend sans contenu `learning/` → liste vide sans erreur fatale PASS.
- `POST /api/learning/workshops/{id}/start` : atelier READY, checkpoint instructor, 0 run actif → 200, checkpoint restauré, consignes retournées PASS.
- Atelier PLANNED → 422, message explicite PASS.
- Lot_minimum non atteint → 422, message explicite PASS.
- Run actif → 409 PASS.
- Watchdog FAILED → 503, blocage explicite PASS.
- Checkpoint factory/instructor absent → 422, message explicite PASS.
- Divergence hash corpus entre checkpoint et état courant (D-38) → blocage, message explicite PASS.
- État lab divergent (D-36) → vérification à l'exécution, non silencieuse PASS.
- FR/EN : libellés corrects pour tous les états PASS.

---

## T-09-D — INDETs LOT-07 (G30-G34, G37-start)

**Objectif :** résoudre les 6 INDETs restants de LOT-07 nécessitant des campagnes WAF réelles ou des corrections frontend.

**Prérequis :** T-09-A PASS (watchdog et isolation) ; T-09-C PASS (A-07-2 pour G37-start).

### Correction G33 — MetricRow frontend

Ajouter `data-testid={testIdPrefix}` sur l'élément wrapper de la ligne dans `MetricRow` (`Benchmark.tsx`). Identifie sémantiquement la ligne de métrique (niveau "row"). Les testIds `{testIdPrefix}-value` et `{testIdPrefix}-na` restent présents et inchangés. Mise à jour de `t07f.test.tsx` : `screen.getByTestId('recall-det')` pour l'existence de la ligne ; `recall-det-value` pour la présence d'une valeur numérique. Non-régression des autres lignes de métriques.

Les 6 cas G33 (ligne présente, valeur, N/A, partial, unknown, sans run) sont tous couverts par des tests unitaires dans `t07f.test.tsx`.

### Campagnes WAF réelles pour G30-G34

G30 à G34 requièrent des runs COMPLETED avec données réelles. Les campagnes du benchmark T-09-F fournissent naturellement ces runs. T-09-D exploite ces runs pour qualifier G30-G34.

Contraintes spécifiques :
- **G32** (`correlation_quality=none`) : qualifier les 2 scénarios distincts (voir § G32 dans Architecture). Scénario 1 : run passthrough (no-WAF) — aucun événement WAF, toutes observations à `none`. Scénario 2 : run WAF actif avec au moins 1 observation dont les attributs de corrélation ne matchent aucun événement WAF dans la fenêtre temporelle. Les 2 cas sont documentés et signalés dans le Studio D5 sans invention de causalité.
- **G34** (`data_completeness=partial`) : run COMPLETED avec `dropped_count > 0` mesuré dans `CollectorCursor`. Utiliser un run sous profil Minimal sur un scénario de débit élevé. Ne pas utiliser un run CANCELLED pour ce critère.

**Tests TDD T-09-D :**
- G30 : Studio D5 → timeline d'un run ModSecurity réel → événements WAF affichés en ordre chronologique, champs corrects PASS.
- G31 : graphe causal React Flow → nœuds règles et décision corrects sur un run WAF réel PASS.
- G32-passthrough : run passthrough → `correlation_quality=none` sur toutes les observations, affiché sans invention PASS.
- G32-waf-miss : run WAF actif avec au moins 1 observation non corrélée → `correlation_quality=none` sur ces observations PASS.
- G33-row : run réel → `data-testid="recall-det"` présent dans le DOM PASS.
- G33-value : run réel avec recall_det calculé → `data-testid="recall-det-value"` présent, valeur correcte PASS.
- G33-na : run avec recall_det=null → `data-testid="recall-det-na"` présent PASS.
- G34 : run COMPLETED avec `dropped_count > 0` → `data_completeness=partial` affiché explicitement dans métriques et Live Monitor PASS.
- G37-start : atelier READY démarrable depuis l'UI → checkpoint restauré, consignes affichées, run possible PASS.
- FR/EN : libellés corrects pour tous les nouveaux cas PASS.

---

## T-09-E — FUN-011 — Ateliers W-07, W-08, W-09

**Objectif :** couvrir FUN-011 "challenges guidés" par les 3 ateliers V1. LOT-09 rédige W-07, W-08 et W-09 pour la livraison V1. Un challenge guidé a des objectifs mesurables, des indices progressifs, des critères de réussite et des preuves expérimentales — sans moteur CTF ni scoring dédié.

**Couverture FUN-011 par les ateliers V1 :**

| Atelier | Challenge guidé | Critère objectif | Lot min | Statut cible C-09 |
|---------|----------------|------------------|---------|------------------|
| W-07 "Investigation et corrélation" | Identifier la cause d'un FP/FN dans le Studio D5 | Règle déclenchée identifiée, corrélation documentée | LOT-06+07 | READY |
| W-08 "Configuration, exclusions et tuning" | Éliminer un FP par exclusion sans introduire de FN | delta FP corrigé > 0, FN introduits documentés | LOT-08 | READY |
| W-09 "Comparaison A/B/C et benchmark multi-WAF" | Comparer ModSecurity et Coraza, choisir la configuration la plus adaptée | rapport D-46 produit, différences documentées | LOT-05 | READY |

W-07, W-08 et W-09 sont tous rédigés dans LOT-09 pour la livraison V1. Le moteur technique est prêt pour les 3 (lot_minimum atteint). W-04 à W-06, W-10, W-11 restent PLANNED — rédaction indépendante du calendrier LOT-09.

**Tests TDD T-09-E :**
- W-07 rédigé et validé contre `learning/MODEL.md` : objectifs, prérequis, critères de réussite, indices, preuves PASS.
- W-08 rédigé et validé contre `learning/MODEL.md` : objectifs, prérequis, critères de réussite, indices, preuves PASS.
- W-09 rédigé et validé contre `learning/MODEL.md` PASS.
- W-07/W-08/W-09 : contenu non fiable échappé (aucun rendu Markdown dynamique) PASS.
- Backend : W-07 (`status=ready`, `lot_minimum=LOT-06`), W-08 (`status=ready`, `lot_minimum=LOT-08`), W-09 (`status=ready`, `lot_minimum=LOT-05`) retournés par `GET /api/learning/workshops` PASS.
- Path traversal sur W-07/W-08/W-09 bloqué PASS.

---

## T-09-F — Benchmark comparatif ModSecurity vs Coraza

**Objectif :** qualifier Coraza comme second moteur V1 (D-14) ; comparer les 2 moteurs sur le corpus de référence ; résoudre D-10.

**Prérequis :** T-09-B PASS (Coraza qualifié) ; T-09-A PASS (isolation).

### Protocole de benchmark

Garantir la comparabilité expérimentale sans supposer une équivalence parfaite :

- **Corpus :** 15 scénarios V1 (D-32), validés humainement. Corpus inchangé entre les 2 séries.
- **Moteurs :** ModSecurity (lot-08) et Coraza (lot-09). Versions des moteurs et du CRS identifiées et documentées dans `configDiff`.
- **Configuration de départ :** checkpoint factory restauré avant chaque run. Paranoia level 1, exclusions vides. Identifier et documenter les différences de configuration effective (`config_read()` comparé entre les 2 moteurs avant le premier run).
- **Profil VM :** Minimal (2 vCPU / 3,8 Go) et Recommandé (4 vCPU / 8 Go), mesurés séparément.
- **Ordre :** alternance contrebalancée — ModSec, Coraza, ModSec, Coraza, ModSec, Coraza — 3 runs par moteur. L'alternance réduit les effets de cache et d'état VM (mémoire JIT, charge disque) qui biaiseraient systématiquement le dernier moteur passé. Délai entre chaque run documenté.
- **Répétitions :** 3 runs minimum par moteur sur corpus complet. `lowSample=true` si l'échantillon est insuffisant pour les percentiles de latences.
- **Facteurs de confusion à documenter :** moteur Go vs C, scoring distinct (`coraza.score` vs `TX:anomaly_score`), comportements CRS légèrement différents selon les implémentations, absence de SecAuditLog2 Coraza.

### Comparaison D-46

`GET /api/runs/{id_modsec}/compare/{id_coraza}` : delta recall_det, FPR_det, latences bloquées/passantes. `configDiff` expose les versions réelles des 2 moteurs et du CRS, les différences de configuration effective. `comparabilityReasons` documente les facteurs de confusion connus.

Ne pas déclarer un moteur "globalement supérieur" : corpus de 15 scénarios, 1 profil CRS, 1 profil VM. Documenter les différences observées, les limites du benchmark et les cas où les verdicts divergent (ces cas sont pédagogiquement précieux).

**D-10 résolu par ce résultat :** Coraza qualifié V1 sur le corpus de référence avec preuves datées, différences documentées (D-14), agnosticisme démontré.

**Tests TDD T-09-F :**
- 3 runs ModSecurity + 3 runs Coraza sur corpus complet (15 scénarios), ordre alternance contrebalancée PASS.
- `configDiff` expose les versions réelles des 2 moteurs et du CRS PASS.
- `comparability` évalué ; `comparabilityReasons` explicite si applicable PASS.
- `lowSample=true` indiqué si échantillon insuffisant pour les latences PASS.
- Différences comportementales documentées : scénarios où les verdicts divergent entre les 2 moteurs PASS.
- Limitations du benchmark documentées : corpus limité, 1 version CRS, conditions VM contrôlées, facteurs de confusion PASS.
- Rapport HTML : section benchmark avec configDiff, métriques, verdicts modifiés, notes 403 et absence événement PASS.
- Rapport JSON : champ `comparison` conforme au contrat D-46 PASS.
- Mesures ressources Coraza (Minimal + Recommandé) documentées, comparées à ModSecurity PASS.
- Run passthrough (no-WAF) exécuté pour G32-passthrough (`correlation_quality=none`) : timeline Studio D5 affiche l'état sans invention PASS.
- FR/EN : libellés corrects PASS.

---

## T-09-G — Qualification VM (G50-G56)

Non-régression G1–G49 en tête de script (bloquant si FAIL).

| ID | Scénario | Bloquant C-09 |
|----|----------|--------------|
| G50 | check_isolation_host.sh et check_isolation_vm.sh → exit 0 sur pile V1 complète (T-03-E résolu, D-39) | Oui |
| G51 | Watchdog HEALTHY observable via port série (G27-wd résolu) | Oui |
| G52 | Watchdog FAILED simulé : état FAILED visible dans WatchdogStatus (`role=alert`), campagne créable sans blocage (C-09 non-intrusivité — G28 résolu) | Oui |
| G53 | Coraza : watcher opérationnel, paranoia level 1→2 comportemental PASS, exclusion comportementale PASS (G41-coraza) | Oui |
| G54 | Studio D5 : timeline/graphe sur run WAF réel (G30-G31) ; recall_det dans DOM G33 (6 cas : row, value, N/A, partial, unknown, sans run) ; correlation_quality=none scénario passthrough et scénario WAF-miss (G32) ; data_completeness=partial sur run COMPLETED avec drops (G34) | Oui |
| G55 | Démarrage atelier W-09 depuis l'UI : checkpoint restauré, consignes affichées, run possible (G37-start résolu, A-07-2) | Oui |
| G56 | Benchmark ModSecurity vs Coraza : rapport D-46 sur 15 scénarios produit, différences documentées (D-10, D-14) | Oui |

**Mesures de ressources (Minimal et Recommandé) :**

| Opération | Profil | Ce qui est mesuré |
|-----------|--------|--------------------|
| Run Coraza complet (15 scénarios) | Minimal + Recommandé | CPU Coraza, RAM, latences, comparaison ModSecurity |
| Reload Coraza via watcher | Minimal | Durée, pic CPU, disponibilité perçue |
| Benchmark comparatif complet (3+3 runs alternés) | Minimal | RAM cumulée backend + WAF, disque growth, CPU par run |
| Démarrage atelier (A-07-2 + restore checkpoint) | Minimal | Temps réponse POST start, I/O SQLite |

---

## T-09-H — Qualification V1 globale

**Objectif :** vérifier la conformité du produit V1 complet. Ne pas ré-exécuter les preuves existantes validées — vérifier leur cohérence, compléter les points non encore qualifiés, produire les notes de version.

**UC V1 encore non qualifiés (à date C-08) :**

| UC | Statut | Action LOT-09 |
|----|--------|---------------|
| UC-WAF-001/002 dimensions Coraza | NON_EXÉCUTÉ | Couverts en T-09-B/F |
| UC-PED-001 à UC-PED-004 dimensions backend A-07-2 | NON_EXÉCUTÉ | Couverts en T-09-C/D |
| UC-EXT-001 à UC-EXT-003 | NON_APPLICABLE V1 (V2) | Documenter statut NON_APPLICABLE |

**VISION-002 V1 checklist :**

| Critère V1 | Couvert par | Statut cible |
|-----------|------------|--------------|
| Laboratoire sécurisé hors ligne | T-09-A (T-03-E) + LOT-04 | PASS C-09 |
| Socle fonctionnel | LOT-02 à LOT-07 | PASS C-07 |
| Investigation | LOT-06, LOT-07 | PASS C-07 |
| Tuning | LOT-08 | PASS C-08 |
| Rejeu | LOT-08 (UC-D5-003) | PASS C-08 |
| Comparaison avant/après | LOT-08 (D-46) | PASS C-08 |
| Challenges guidés | W-07, W-08, W-09 (FUN-011) | READY C-09 |
| Exports HTML/JSON | LOT-06, LOT-07 | PASS C-07 |
| Format standard scénarios | LOT-05 (D-32) | PASS C-05 |

**Qualification cumulative F26 — niveaux distincts :**

La qualification V1 n'exige pas que chaque UC soit entièrement ré-exécuté. Elle distingue :
- **Documenté** : UC décrit dans la spec, contrat défini, hors périmètre V1 explicitement (ex. UC-EXT).
- **Référencé** : UC couvert par une preuve existante dans un LOT antérieur (commit + résultats.json cités).
- **Exécuté** : UC joué lors d'une qualification VM avec résultat observé.
- **Qualifié** : UC exécuté avec résultat PASS ou INDET accepté et preuve datée.

T-09-H produit le tableau de synthèse avec le niveau atteint par chaque UC V1.

**Qualification Windows :**
- Objectif V1 déclaré (D-16 : alternants). Scripts de qualification à préparer en T-09-H (cloneables depuis les scripts Debian).
- Statut : NON_EXÉCUTÉ jusqu'à preuve réelle.
- Si la qualification Windows s'avère impossible pour des raisons structurelles (dépendances Linux, iptables, VirtualBox headless) : arbitrage humain avant clôture C-09, sans bloquer les autres critères.

**Packaging et déploiement V1 :**
- Les Compose lot-spécifiques (`docker-compose.lot-09.coraza.yml`, etc.) sont les interfaces de qualification, pas l'interface de déploiement V1 principale.
- T-09-H vérifie que la pile V1 (LOT-09) démarre correctement depuis les images importées. Si un mécanisme global de déploiement V1 (ex. `docker-compose.v1.yml`) est souhaitable, le signaler comme décision à arbitrer sans le bloquer.

**Tests TDD T-09-H :**
- Installation offline depuis un environnement propre : images importables depuis `.tar`, `npm ci --offline` PASS.
- **Expérience premier utilisateur** : installation complète sans dépôt git cloné (depuis archives uniquement), guide d'installation suivi pas à pas, pile V1 démarrée, 1 campagne exécutée jusqu'à rapport — aucun prérequis non documenté ne bloque PASS.
- Manifeste V1 (versions + SHA256 composants) : vérifié PASS.
- Pile complète (lot-09) : démarrage et arrêt propres, sans erreur PASS.
- Non-régression suites pytest complètes + Vitest PASS.
- Tableau synthèse UC V1 : chaque UC avec niveau (documenté/référencé/exécuté/qualifié) PASS.
- 0 UC V1 obligatoire non documenté PASS.
- Scripts qualification Windows préparés (exécutables par un testeur Windows) PASS.
- Notes de version V1 produites : versions, limitations, INDETs résiduels, plateformes (Debian PASS, Windows NON_EXÉCUTÉ) PASS.
- Revue Codex DEV-006 : verdict DONE PASS.

---

## Critère C-09

| Critère | Bloquant |
|---------|---------|
| **T-09-A** check_isolation_host.sh et check_isolation_vm.sh → exit 0. Watchdog HEALTHY/FAILED observable via port série. Isolation démontrée par tentatives réelles documentées. T-03-E résolu (D-39). | Oui |
| **T-09-B** G41-coraza PASS : config.hot_reload=True qualifié sur VM réelle ; cycle paranoia 1-4 et exclusions avec tests comportementaux ; saga interruption et rollback Coraza. Corrections TDD si défaut. | Oui |
| **T-09-C** A-07-2 implémenté : GET /api/learning/workshops + POST start opérationnels ; path traversal bloqué ; lot_minimum et état lab vérifiés à l'exécution (D-36, D-38). | Oui |
| **T-09-D** G30-G34 PASS (run WAF réel, recall-det dans DOM 6 cas, correlation_quality=none 2 scénarios distincts, data_completeness=partial sur run COMPLETED avec drops) ; G37-start PASS. | Oui |
| **T-09-E** W-07, W-08, W-09 rédigés, critères objectifs, preuves expérimentales. FUN-011 couvert par les 3 ateliers. | Oui |
| **T-09-F** Benchmark Coraza vs ModSecurity : 3 runs minimum par moteur en alternance contrebalancée, rapport D-46, différences documentées. D-10 résolu, D-14 satisfait. | Oui |
| **T-09-G** G50-G56 PASS sur VM réelle. Non-régression G1-G49 incluse. Mesures ressources Coraza documentées sur Minimal et Recommandé. | Oui |
| **T-09-H** VISION-002 V1 checklist complète. UC V1 qualifiés cumulativement avec niveaux distincts. Expérience premier utilisateur qualifiée. Scripts Windows préparés. Notes de version V1 produites. Revue Codex DONE. | Oui |
| Accord humain explicite avant clôture (C-09). | Oui |

---

## Qualification fonctionnelle indépendante (Codex — FQ-01 à FQ-10)

**Outils :** pytest (SDK Coraza, benchmark, A-07-2, isolation), Playwright (UI Learning Center démarrage atelier, benchmark frontend, G50-G56), tests manuels (benchmark Coraza vs ModSecurity interactif, démarrage atelier complet, qualification isolation réseau).

**UC couverts (nouvelles dimensions) :**

| Domaine | UC | Dimension nouvelle |
|---------|----|--------------------|
| UC-WAF | 001-002 | Coraza (watcher, config.hot_reload, tuning comportemental) |
| UC-WAF | 003-006 | Coraza (cycle complet tuning sur second moteur) |
| UC-PED | 001-005 | Backend A-07-2 réel (GET workshops + POST start + consignes) |
| UC-TUN | 001-004 | Coraza (saga complète sur second moteur) |

**Parcours transversaux :**
- PJ-005 (Tuning Coraza) : complet sur Coraza — campagne, investigation D5, ajustement, rejeu, comparaison. Exécuté séparément de PJ-005 sur ModSecurity.
- PJ-008 (Pédagogie) : complet avec A-07-2 implémenté, atelier W-09 démarrable.
- Non-régression PJ-002, PJ-004, PJ-006 PASS.

**Qualification :** les 2 moteurs WAF qualifiés séparément. FR et EN qualifiés. Cas nominaux, alternatifs, dégradés, concurrents. Boucle GitHub Issues `functional-test lot-09` → correction Claude → requalification Codex → clôture après preuve. DEV-001 : 1 agent actif à la fois.

---

## Gouvernance

- LOT-08 accordé et clôturé (C-08 accordé 22/12/2026) : prérequis satisfait.
- **LOT-09 : PLAN ACCORDÉ.** Intégration des corrections finales effectuée (22/12/2026).
- **D-10 : À résoudre en T-09-F.** Coraza qualifié V1 sur corpus 15 scénarios avec preuves datées.
- **D-14 : À satisfaire en T-09-B/F.** Différences documentées, agnosticisme démontré.
- **D-39 : À résoudre en T-09-A.** check_isolation scripts → exit 0, preuves datées.
- **D-47 Alt-C : ACCORDÉ et IMPLÉMENTÉ (21/12/2026, LOT-08).** T-09-B est qualification prioritaire, corrections TDD si défaut.
- **D-16 (Windows alternants) :** scripts de qualification à préparer en T-09-H ; statut NON_EXÉCUTÉ jusqu'à preuve ; arbitrage humain si structurellement impossible.
- DEV-001 : 1 seul agent actif à la fois.
- Accord humain requis avant démarrage de l'implémentation.
- Accord humain requis avant clôture LOT-09 (C-09).
- GOV-02 : aucune décision structurante sans accord humain.

---

## Impact pédagogique

- **W-07 "Investigation et corrélation" (niveau 3/5) :** PLANNED → READY après C-09.
- **W-08 "Configuration, exclusions et tuning" (niveau 3/5) :** PLANNED → READY après C-09.
- **W-09 "Comparaison A/B/C et benchmark multi-WAF" (niveau 4/5) :** PLANNED → READY après C-09.
- **FUN-011 couverture :** W-07 (investigation, challenge FP/FN), W-08 (tuning, challenge exclusions), W-09 (benchmark, challenge comparatif) — 3 challenges guidés avec critères objectifs et preuves expérimentales. Pas de moteur CTF ni scoring dédié en V1 (CTF-01 PLANNED V2).
- W-04 à W-06, W-10, W-11 : PLANNED — lot_minimum atteint après C-09, rédaction indépendante du calendrier technique.

---

## Références

- Watcher et images WAF : [`waf/coraza-watcher.sh`](../../../../../waf/coraza-watcher.sh), [`waf/modsec-watcher.sh`](../../../../../waf/modsec-watcher.sh), [`waf/Dockerfile.coraza`](../../../../../waf/Dockerfile.coraza)
- Compose Coraza tuning : [`docker-compose.lot-04.coraza.yml`](../../../../../docker-compose.lot-04.coraza.yml) (base), [`docker-compose.lot-08.yml`](../../../../../docker-compose.lot-08.yml) (pattern waf-config-rw)
- Catalogue pédagogique : [`learning/README.md`](../../../../../learning/README.md), [`learning/MODEL.md`](../../../../../learning/MODEL.md)
- Preuves T-03-E : [`docs/preuves/T-03-E-20261213.txt`](../../../../../docs/preuves/T-03-E-20261213.txt)
- G33 frontend : [`src/frontend/src/routes/Benchmark.tsx`](../../../../../src/frontend/src/routes/Benchmark.tsx), [`src/frontend/src/test/t07f.test.tsx`](../../../../../src/frontend/src/test/t07f.test.tsx)
- Qualification LOT-07/08 : [`docs/preuves/C-07-accord-20261221.md`](../../../../../docs/preuves/C-07-accord-20261221.md), [`docs/preuves/T-07-vm-qualification-20261221/results.json`](../../../../../docs/preuves/T-07-vm-qualification-20261221/results.json)
- Cas d'utilisation : [`UC-WAF.md`](../../../use-cases/UC-WAF.md), [`UC-PED.md`](../../../use-cases/UC-PED.md), [`UC-EXT.md`](../../../use-cases/UC-EXT.md)
- Parcours transversaux : [`TRANSVERSAL-JOURNEYS.md`](../../../use-cases/TRANSVERSAL-JOURNEYS.md) (PJ-005, PJ-008)
- Qualification fonctionnelle Codex : [`FUNCTIONAL-QUALIFICATION.md`](../../../testing/FUNCTIONAL-QUALIFICATION.md) (FQ-01 à FQ-10)
- Décisions : [`DECISIONS.md`](../../../governance/DECISIONS.md) (D-10, D-14, D-16, D-36, D-38, D-39, D-47 Alt-C, D-02, D-32)
- Architecture qualification : [`ARCHITECTURE-QUALIFICATION.md`](../../../architecture/ARCHITECTURE-QUALIFICATION.md) (QUA-A à QUA-N)
- LOT-08 (tuning WAF, D-47 Alt-C, comparaison D-46) : [`LOT-08/README.md`](../LOT-08/README.md)
