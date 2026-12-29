# LOT-10 — HTTP Playground

**Statut :** CLÔTURÉ — C-10 accordé 26/12/2026. Qualification VM 2026-12-25. (Mise à jour rétroactive 2026-12-29.)
**Fonctionnalités introduites :** HTTP Playground (envoi de requêtes HTTP libres, historique)

Prérequis obligatoires avant démarrage :
1. LOT-09 clos (C-09 accordé).
2. Autorisation explicite de démarrage.

Rappels d'implémentation (lors du démarrage autorisé) : réutiliser le runner sans modification (D-31) ; toute destination reste contrainte par la whitelist existante (SEC-001) ; aucun nouveau moteur d'exécution ; TDD tout au long ; boucle GitHub Issues `functional-test lot-10` → correction Claude → requalification Codex → clôture après preuve ; FR et EN qualifiés ; mesurer la latence runner en T-10-A avant tout autre travail. Principes : SOLID, KISS, DRY, YAGNI, couplage faible, non-intrusivité watchdog.

---

## Contexte

L'apprenant doit aujourd'hui créer un scénario, ouvrir une campagne et attendre que le runner exécute le run pour observer la décision WAF. Cette friction bloque l'expérimentation rapide : explorer un payload, tester une variante, rejouer une requête modifiée.

LOT-10 ouvre un **HTTP Playground** dans la vue Investigation existante : composeur de requête ad hoc, envoi via le runner (chemins A et C), affichage immédiat dans les panneaux Runner/WAF/Target existants, historique léger des shots, et comparaison visuelle côte à côte.

L'objectif est une expérience proche de Burp Repeater : composer → envoyer → voir → modifier → rejouer, sans quitter Investigation et sans créer de campagne.

---

## Périmètre

| Composant | Contenu fonctionnel |
|-----------|---------------------|
| Backend — migration : `Campaign.type` | Colonne `type TEXT NOT NULL DEFAULT 'technical'` sur `campaigns` : valeurs `'technical'` \| `'pedagogical'` \| `'playground'`. Classification mutualisée pour les campagnes techniques, pédagogiques et playground. |
| Backend — migration : `Run.hidden` | Colonne `hidden BOOLEAN NOT NULL DEFAULT 0` sur `runs`. Suppression logique des shots playground. |
| Backend — campagne système | Singleton `__playground__` auto-créé au premier shot (`type='playground'`), exclu de `GET /api/campaigns` |
| Backend — `POST /api/playground/shots` | Crée 1 `ScenarioVersion` (`category='playground'`) + 1 `Run` sur `__playground__` ; retourne `{run_id}` |
| Backend — `GET /api/playground/shots?limit=N` | Retourne les N derniers shots (`runs` de la campagne `__playground__`, `hidden=False`, tri `created_at DESC`) |
| Backend — `GET /api/playground/shots/{run_id}` | Résultat complet : Run + ScenarioResult(s) + observations |
| Backend — `DELETE /api/playground/shots/{run_id}` | Soft delete : `hidden=True`. Vérification préalable : run COMPLETED ou FAILED uniquement. |
| Backend — `GET /api/playground/storage` | Métriques de stockage : nombre de shots (visibles + masqués), taille totale estimée, date du plus ancien shot |
| Runner | Aucune modification. Exécute les shots comme des runs ordinaires |
| Frontend — onglet Playground | Onglet dédié dans `/investigation` aux côtés du sélecteur de scénarios existant |
| Frontend — composeur | Méthode (GET/POST/PUT/DELETE/PATCH), chemin relatif (input + autocomplétion depuis le catalogue `/lab/…`), en-têtes optionnels (paires clé/valeur), corps optionnel (si POST/PUT/PATCH) |
| Frontend — bouton Envoyer | POST `/api/playground/shots` → polling `GET /api/playground/shots/{run_id}` toutes les 2 s jusqu'à COMPLETED/FAILED |
| Frontend — affichage résultat | Résultats WAF (chemin A) et baseline (chemin C) dans les panneaux Investigation existants (RunnerPanel/WafPanel/CiblePanel), affichés distinctement |
| Frontend — historique | Liste des 20 derniers shots (`hidden=False`) sous le composeur : timestamp, méthode, chemin, verdict WAF |
| Frontend — rejeu | Bouton Rejouer sur un shot : recharge le composeur et soumet immédiatement |
| Frontend — suppression | Bouton Supprimer sur un shot : confirmation → soft delete |
| Frontend — comparaison | Sélection de 2 shots → panneau côte à côte : requête, verdict WAF, règles déclenchées, comportement cible, réponse HTTP |
| Impact pédagogique | Atelier W-10 "Exploration libre" (niveau 2/5), `learning/` mis à jour |

**Hors périmètre :**
- Chemin B (passthrough WAF — aucun filtrage, même réseau que A) : exclure en V1. Pédagogiquement, A et C suffisent pour montrer la décision WAF vs comportement direct.
- Coraza est un **adaptateur WAF**, pas un chemin. Un shot chemin A utilise l'adaptateur actif (ModSecurity ou Coraza selon la configuration). La distinction Coraza/ModSecurity est transparente pour l'apprenant dans le Playground.
- Sélection de la destination par l'apprenant : interdit (SEC-001).
- Sauvegarde nommée de shots ou collections (YAGNI — V2).
- Purge automatique de l'historique (YAGNI — surveillance exposée via `GET /api/playground/storage`).
- Comparaison métrologique D-46 (non applicable : pas de corpus commun ni de ground truth).
- Lien direct shot → D5 Studio (V2 — complémentaire, pas intégré en V1).

---

## Architecture

### D-48 — Classification des campagnes et Playground HTTP

**Classification mutualisée :**

`Campaign.type` est la notion d'origine unifiée pour toutes les campagnes :

| Valeur | Usage | Visible dans la liste campagnes |
|--------|-------|--------------------------------|
| `'technical'` | Campagnes d'expérimentation et de benchmark (défaut) | Oui |
| `'pedagogical'` | Campagnes créées depuis les ateliers Learning | Oui |
| `'playground'` | Campagne système `__playground__` uniquement | Non |

Les campagnes existantes reçoivent `type='technical'` via le DEFAULT de migration (aucun backfill actif requis).

**Chemins A, B, C — clarification :**

| Chemin | Description | Destination runner | Playground V1 |
|--------|------------|-------------------|---------------|
| A | WAF actif (adaptateur en place : ModSec ou Coraza) | WAF port 443 → target | Oui |
| B | Passthrough WAF (réseau WAF, aucun filtrage) | WAF port 443, mode passthrough | Non — V2 si besoin |
| C | Baseline direct (cible sans WAF) | target-baseline port 8001 | Oui |

Coraza n'est pas un chemin. C'est un adaptateur pour le chemin A, interchangeable avec ModSecurity (D-02, D-14).

**Comportement dual-path :**

Le runner envoie en parallèle vers le chemin A (WAF port 443) et le chemin C (target-baseline port 8001) au sein d'un même run. Les 2 résultats produisent 2 `ScenarioResult` distincts, stockés normalement. L'absence d'interférence entre les 2 chemins est **démontrée expérimentalement en T-10-A** (test dédié G58), pas présumée.

**Watchdog et Playground :**

Aucune logique spécifique au Playground. Les shots suivent exactement les mêmes règles que `POST /api/campaigns/{id}/runs` pour chaque état watchdog. L'état effectif utilisé est celui retourné par `GET /api/health` au moment du shot. La règle applicable (bloquer ou autoriser) est lue depuis la logique campagne existante, pas réimplémentée. Les états STALE et UNKNOWN sont traités comme les campagnes les traitent : si l'état watchdog ne garantit plus les protections critiques, les shots sont bloqués au même titre que les runs. T-10-B vérifie que le comportement Playground est identique au comportement campagne pour chaque état (HEALTHY, STALE, UNKNOWN, FAILED).

**Affichage du moteur WAF actif :**

Le composeur affiche, avant l'envoi du shot, le moteur WAF actif et sa configuration effective (nom de l'adaptateur, niveau de paranoïa, exclusions actives), lus depuis `GET /api/waf/config` (existant depuis LOT-08). Ces informations sont affichées dans le résultat du shot, dans le WafPanel, pour que l'apprenant comprenne dans quel contexte la décision a été prise.

**Soft delete et stockage :**

`hidden=True` exclut un shot de l'historique visible et de `GET /api/playground/shots/{run_id}` (404). Les données sous-jacentes sont préservées (FK RESTRICT). Les shots masqués restent comptabilisés dans la surveillance de stockage existante : avant d'ajouter un endpoint `GET /api/playground/storage`, vérifier en T-10-A si les mécanismes existants (observability_retention, storage_pressure, `GET /api/health`) couvrent déjà les shots playground. N'ajouter un endpoint dédié que s'il manque un indicateur utile.

Les shots playground n'appartiennent pas à des preuves de qualification formelles. Un shot ne peut pas être masqué s'il est PENDING ou RUNNING (409).

**Flux d'exécution :**

```
Apprenant
  → [composeur] méthode + chemin + en-têtes + corps
  → POST /api/playground/shots
  → Backend crée ScenarioVersion(category='playground') + Run(execution_path='A') sur __playground__
  → Runner long-poll GET /api/jobs → job disponible immédiatement
  → Runner exécute dual-path : WAF (port 443) + baseline (port 8001) en parallèle
  → Runner POST /api/jobs/{run_id}/results (2 ScenarioResults : chemin A + chemin C)
  → Runner POST /api/runs/{run_id}/complete → COMPLETED
  → Frontend polling GET /api/playground/shots/{run_id} → résultat
  → Affichage dans panneaux Investigation existants
Latence cible : <2 s (idéal), <5 s (nominal sur VM Minimal)
Si médiane >10 s en T-10-A : analyser causes, proposer la correction la plus simple
```

**Réutilisation :**

| Composant | Modifié | Réutilisé |
|-----------|---------|-----------|
| Runner | 0 ligne | Intégralement |
| RunnerPanel, WafPanel, CiblePanel | 0 ligne | Intégralement |
| `ScenarioVersion` | Existant (`category='playground'`) | Schéma inchangé |
| `Run.execution_path` | Existant (`'A'`) | Inchangé |
| `ScenarioResult` | Existant | Lecture seule |
| `GET /api/campaigns` | Filtre étendu (`type != 'playground'`) | Logique filtre réutilisée |
| `GET /api/waf/config` | 0 ligne | Moteur actif + config effective dans le résultat shot |
| Surveillance stockage existante | Auditée en T-10-A | Étendue uniquement si indicateur manquant |
| Migration Alembic | 2 nouvelles colonnes | Pattern existant |

**Cohérence avec Investigation Studio D5 :**

Le Studio D5 (`/investigation/studio`) affiche des scénarios simulés pré-câblés avec timeline et replay. Le Playground affiche des résultats réels dans les panneaux Investigation (`/investigation`). Les 2 vues sont complémentaires et indépendantes en V1. La cohérence visuelle est assurée par les composants partagés (PageHeader, Panel, palette).

---

## T-10-A — Mesure de latence runner et validation D-48

**Objectif :** vérifier que la latence runner est compatible avec l'UX Playground. Bloquant avant T-10-B.

**Tests TDD T-10-A :**
- `POST /api/playground/shots` retourne `{run_id}` en <500 ms (hors exécution runner) PASS.
- Runner reçoit le job en <1 s après création du shot (long-poll immédiat) : mesuré sur VM Minimal PASS.
- Run atteint COMPLETED en <5 s (médiane 10 shots consécutifs, dual-path) sur VM Minimal PASS.
- Run atteint COMPLETED en <10 s (percentile 95 sur 10 shots) sur VM Minimal PASS.
- Si médiane >10 s : analyser la distribution (long-poll, temps d'exécution WAF, temps réseau), identifier la cause dominante, proposer la correction la plus simple. Ne pas démarrer T-10-B avant résolution. BLOQUANT.
- Vérification dual-path : 2 `ScenarioResult` distincts créés par run (chemin A + chemin C) PASS.
- Vérification d'interférence dual-path (G58) : envoyer un shot avec payload SQLi → vérifier que le `ScenarioResult` chemin C (baseline) n'est pas affecté par la décision WAF chemin A (verdict, contenu réponse baseline indépendants) PASS.
- Vérification comparabilité cibles : `target` (via WAF) et `target-baseline` (direct) ont le même `target_mode` et la même version image au moment du shot PASS.
- Stockage : vérifier si `observability_retention`, `storage_pressure` ou `GET /api/health` couvrent déjà les runs `origin=playground`. Documenter ce qui est couvert et ce qui manque. N'ajouter `GET /api/playground/storage` que si un indicateur utile est absent PASS.
- Croissance SQLite après 20 shots : taille totale mesurée via les mécanismes existants (runs + ScenarioVersions + ScenarioResults) PASS.
- Shot avec chemin absolu (`https://…`) → HTTP 422, run non créé PASS.
- Shot avec corps >64 Ko → HTTP 413, run non créé PASS.
- `DELETE` sur run PENDING → HTTP 409, `hidden` inchangé PASS.
- `DELETE` sur run COMPLETED → `hidden=True`, absent de `GET /api/playground/shots?limit=20`, visible dans `GET /api/playground/storage` PASS.
- `GET /api/playground/shots/{run_id}` sur run `hidden=True` → HTTP 404 PASS.
- `GET /api/playground/shots/{run_id}` sur run d'une campagne `type!='playground'` → HTTP 404 PASS.

---

## T-10-B — Backend : migration, campagne système, endpoints

**Prérequis :** T-10-A PASS (latence confirmée).

**Tests TDD T-10-B :**
- Migration Alembic : `Campaign.type` présent, DEFAULT `'technical'` ; données existantes non affectées PASS.
- Migration Alembic : `Run.hidden` présent, DEFAULT `0` ; données existantes non affectées PASS.
- Campagne `__playground__` créée au premier shot (`type='playground'`), absente des shots suivants PASS.
- `GET /api/campaigns` exclut les campagnes `type='playground'` PASS.
- `GET /api/campaigns?type=pedagogical` retourne uniquement les campagnes `type='pedagogical'` PASS.
- `GET /api/scenarios` exclut les `ScenarioVersion` avec `category='playground'` PASS.
- `POST /api/playground/shots` → 201, run PENDING, `ScenarioVersion` avec `category='playground'` créée PASS.
- `GET /api/playground/shots/{run_id}` sur shot COMPLETED → 200, 2 `ScenarioResult`s + observations présents PASS.
- `GET /api/playground/shots/{run_id}` sur shot PENDING → 200, `status='PENDING'`, résultats absents PASS.
- Shot sans corps : `payload_data.body` absent ou `null` PASS.
- 2 shots simultanés : chacun crée un run distinct, pas de collision PASS.
- `DELETE` sur shot RUNNING → 409 PASS.
- `DELETE` sur shot COMPLETED → `hidden=True`, `GET /api/playground/shots?limit=20` ne le retourne plus PASS.
- `GET /api/playground/storage` : nombre de shots visibles + masqués, somme des tailles des `ScenarioResult`s + `ScenarioVersion`s associés PASS.
- Watchdog FAILED → `POST /api/playground/shots` → même code HTTP que `POST /api/campaigns/{id}/runs` pour FAILED (vérifier la valeur réelle dans le code existant, ne pas supposer 503) PASS.
- Watchdog STALE → comportement identique à celui des campagnes pour STALE (bloquant ou non — lire la logique existante, ne pas réimplémenter) PASS.
- Watchdog UNKNOWN → idem : comportement identique aux campagnes PASS.
- Watchdog HEALTHY → shots autorisés PASS.
- `GET /api/waf/config` retourne le moteur actif et sa config effective (paranoia level, exclusions) ; ces données sont incluses dans la réponse `GET /api/playground/shots/{run_id}` via le snapshot du run PASS.

---

## T-10-C — Frontend : composeur, polling, affichage, historique, comparaison

**Prérequis :** T-10-B PASS.

**Tests TDD T-10-C (Vitest) :**
- Onglet "Playground" visible dans `/investigation`, navigable au clavier PASS.
- Sélecteur méthode : GET/POST/PUT/DELETE/PATCH présents PASS.
- Corps visible si POST/PUT/PATCH, absent si GET/DELETE PASS.
- Autocomplétion chemins `/lab/…` depuis le catalogue PASS.
- Bouton "Envoyer" désactivé si chemin vide PASS.
- Bouton "Envoyer" désactivé pendant un shot en cours (pas de double submit) PASS.
- Clic "Envoyer" → POST `/api/playground/shots` → spinner visible PASS.
- Polling toutes les 2 s jusqu'à COMPLETED ou FAILED PASS.
- COMPLETED → résultat WAF (chemin A) et baseline (chemin C) affichés distinctement PASS.
- Résultat WAF : verdict (blocked/allowed/detected/unknown), score d'anomalie, règles déclenchées (id + score + description) PASS.
- Résultat WAF : moteur actif (ex. "ModSecurity v3.0.12") et configuration effective (paranoia level, exclusions actives) affichés dans le WafPanel PASS.
- Résultat baseline : comportement cible (atteinte/non atteinte/inconnu), réponse HTTP (statut, en-têtes, corps extrait) PASS.
- État watchdog affiché de façon informative (badge), cohérent avec l'état affiché dans le Dashboard existant PASS.
- FAILED → message d'erreur affiché, composeur réactivé PASS.
- Watchdog FAILED → bouton Envoyer désactivé, message explicite PASS.
- Historique : liste des 20 derniers shots (`hidden=False`) visible sous le composeur PASS.
- Chaque entrée historique : timestamp, méthode, chemin, verdict WAF PASS.
- Clic sur un shot historique → recharge le composeur (méthode, chemin, en-têtes, corps) PASS.
- Bouton "Rejouer" → POST nouveau shot avec mêmes paramètres PASS.
- Bouton "Supprimer" → confirmation → DELETE → shot disparu de l'historique PASS.
- Sélection de 2 shots → bouton "Comparer" actif PASS.
- Comparaison : panneau côte à côte — requête, verdict WAF, règles (id + score), comportement cible, réponse HTTP PASS.
- Comparaison : différences visuellement mises en évidence (verdict WAF, statut HTTP) PASS.
- Comparaison : shots avec verdict identique → libellé "Résultats identiques" PASS.
- FR/EN : libellés composeur, historique, comparaison, suppression corrects PASS.
- Responsive 390 px : composeur lisible, historique défilable PASS.

---

## T-10-D — Qualification VM (G57–G64)

Non-régression G1–G56 en tête de script (bloquant si FAIL). G50–G56 définis dans LOT-09.

| ID | Scénario | Bloquant C-10 |
|----|----------|--------------|
| G57 | Shot envoyé et COMPLETED en <5 s (médiane 10 shots, dual-path) sur VM Minimal — latence mesurée et documentée | Oui |
| G58 | 2 `ScenarioResult`s distincts par shot (chemin A WAF + chemin C baseline) ; instances cibles distinctes confirmées (`target` vs `target-baseline`) | Oui |
| G59 | Payload SQLi → WAF bloque → verdict `blocked`, règle déclenchée (id + score) affichés ; baseline : cible atteinte avec même payload | Oui |
| G60 | Requête légitime → WAF laisse passer → verdict `allowed` ; baseline cohérente | Oui |
| G61 | Historique : 20 shots visibles ; rechargement composeur ; rejeu fonctionnel | Oui |
| G62 | Soft delete : shot masqué absent de l'historique ; `GET /api/playground/storage` le comptabilise toujours | Oui |
| G63 | Comparaison 2 shots : tous les champs affichés (requête, verdict, règles, cible, réponse HTTP) ; différences de verdict mises en évidence | Oui |
| G64 | Destination arbitraire via appel API direct → HTTP 422, run non créé, aucune connexion réseau hors whitelist | Oui |

**Mesures de ressources (VM Minimal) :**

| Opération | Ce qui est mesuré |
|-----------|-------------------|
| Shot dual-path (médiane 10 shots) | Latence end-to-end, taille `ScenarioVersion` + `ScenarioResult` × 2 en SQLite |
| 20 shots successifs | Croissance SQLite totale, RAM backend cumulative |
| Polling frontend 2 s × 5 shots | Connexions HTTP backend, charge réseau intra-VM |
| `GET /api/playground/storage` après 20 shots + 5 suppressions | Comptage visibles/masqués, taille totale réelle vs estimée |

---

## Critère C-10

| Critère | Bloquant |
|---------|---------|
| **T-10-A** Latence médiane shot COMPLETED <5 s (dual-path) sur VM Minimal. P95 <10 s. Si médiane >10 s : cause identifiée et correction la plus simple appliquée avant T-10-B. | Oui |
| **T-10-A** Destinations invalides bloquées (422). Corps >64 Ko bloqués (413). DELETE sur run PENDING bloqué (409). | Oui |
| **T-10-A** Interférence dual-path démontrée absente expérimentalement (G58). Comparabilité cibles vérifiée (target_mode, version image identiques). | Oui |
| **T-10-A** Stockage : mécanismes existants audités ; endpoint dédié ajouté uniquement si un indicateur utile manque. | Oui |
| **T-10-B** `Campaign.type` : migration sans régression. `GET /api/campaigns` exclut `type='playground'`. `GET /api/scenarios` exclut `category='playground'`. | Oui |
| **T-10-B** Soft delete : `hidden=True`, GET 404, liste nettoyée, runs masqués visibles dans la surveillance de stockage existante. | Oui |
| **T-10-B** Watchdog : comportement Playground identique aux campagnes pour chaque état (HEALTHY/STALE/UNKNOWN/FAILED). Aucune logique spécifique Playground. | Oui |
| **T-10-C** Composeur FR/EN, responsive 390 px. Bouton Envoyer désactivé si chemin vide ou shot en cours. | Oui |
| **T-10-C** Résultat : chemin A (WAF) et chemin C (baseline) distincts. Verdict, score, règles, comportement cible, réponse HTTP. | Oui |
| **T-10-C** Historique : recharge, rejeu, suppression avec confirmation. Comparaison 2 shots : tous les champs, différences visuelles. | Oui |
| **T-10-D** G57–G64 PASS sur VM réelle. Mesures de ressources documentées sur Minimal. Non-régression G1–G56 incluse. | Oui |
| Accord humain explicite avant clôture (C-10). | Oui |

---

## Impact pédagogique

**W-10 "Exploration libre — HTTP Playground" (niveau 2/5) :** PLANNED → READY après C-10.

Scénario de l'atelier (à rédiger lors du LOT-10) :
1. Ouvrir Investigation → onglet Playground.
2. Envoyer une requête légitime : observer chemin A (WAF) et chemin C (baseline) côte à côte.
3. Introduire un payload SQLi : observer le blocage WAF (chemin A, règle déclenchée) vs la requête atteignant la cible sur chemin C.
4. Modifier le payload, rejouer, comparer avec le shot précédent via l'historique.
5. Relier l'observation à un tuning (W-08) : identifier la règle, envisager une exclusion ciblée.

W-10 reste en PLANNED jusqu'à exécution qualifiée. L'indépendance de `learning/` est préservée.

---

## Gouvernance

- DEV-001 : 1 seul agent actif à la fois.
- Accord humain requis avant démarrage de l'implémentation (C-09 accordé + autorisation).
- Accord humain requis avant clôture LOT-10 (C-10).
- GOV-02 : aucune décision structurante sans accord humain.

---

## Références

- Décisions : [`DECISIONS.md`](../../../governance/DECISIONS.md) (D-02, D-14, D-25, D-31, D-35, D-37, D-48)
- Sécurité : [`SECURITY.md`](../../../security/SECURITY.md) (SEC-001 à SEC-006)
- Contrats API : [`API.md`](../../../architecture/API.md)
- Modèle de données : `src/backend/infrastructure/db/models.py` (Campaign, Run, ScenarioVersion, ScenarioResult)
- Vue Investigation : `src/frontend/src/routes/Investigation.tsx`
- LOT-08 (runs, comparaison D-46) : [`LOT-08/README.md`](../LOT-08/README.md)
- LOT-09 (qualification V1, G50–G56) : [`LOT-09/README.md`](../LOT-09/README.md)
