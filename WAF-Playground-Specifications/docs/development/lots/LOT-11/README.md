# LOT-11 — Fonctions pentesting avancées du Playground

**Statut :** PLAN ACCORDÉ — implémentation non démarrée.

Prérequis obligatoires avant démarrage :
1. LOT-10 clos (C-10 accordé).
2. Autorisation explicite de démarrage.
3. D-49 accordé avant T-11-D uniquement (voir Architecture).

Rappels d'implémentation (lors du démarrage autorisé) : réutiliser le runner sans modification (D-31) ; toute destination reste contrainte par la whitelist existante (SEC-001) ; aucun nouveau moteur d'exécution ; TDD tout au long ; boucle GitHub Issues `functional-test lot-11` → correction Claude → requalification Codex → clôture après preuve ; FR et EN qualifiés. Principes : SOLID, KISS, DRY, YAGNI, couplage faible, non-intrusivité.

---

## Contexte

LOT-10 a livré le Repeater : l'apprenant compose → envoie → voit → rejoue. Cette friction est levée mais l'exploration reste manuelle et unitaire. LOT-11 fait passer le Playground d'un Repeater à un outil de pentesting pédagogique à part entière, en ajoutant 4 fonctions :

1. **Encoder/Decoder multi-étapes** : manipuler les encodages avant envoi pour explorer les bypasses par normalisation (lien LEARN-NORM-01).
2. **Librairie de payloads annotée** : bibliothèque OWASP A01-A10 avec contexte CRS (règles associées, PL minimal, comportement attendu), pour guider l'exploration.
3. **Fuzzer Sniper + Pitchfork** : tester N variantes de payload en masse, résultats agrégés par verdict et par règle déclenchée.
4. **Comparaison Paranoia Level** : envoyer le même payload aux PL1, PL2, PL3, PL4 → tableau comparatif des règles qui s'ajoutent à chaque niveau. Différenciateur unique : aucun équivalent dans Burp Suite ou Caido.

---

## Périmètre

| Composant | Contenu fonctionnel |
|-----------|---------------------|
| Backend — migration : `fuzzer_jobs` + `Run.fuzzer_job_id` | Nouvelle table `fuzzer_jobs` (id, strategy, template_method, template_path, template_headers, template_body, positions, payload_lists, status, created_at) ; colonne `fuzzer_job_id TEXT NULLABLE` FK sur `runs`. |
| Backend — `POST /api/playground/fuzzer/jobs` | Crée 1 FuzzerJob + N Runs liés à `__playground__`. Stratégie Sniper : 1 position, 1 liste → N shots. Stratégie Pitchfork : N positions zippées → N shots (longueur de la liste la plus courte). Retourne `{job_id, shot_count}`. Limite : 100 shots/job (422 si dépassé). |
| Backend — `GET /api/playground/fuzzer/jobs/{job_id}` | Résultats agrégés : par verdict (blocked/allowed/detected/unknown), scores d'anomalie, règles déclenchées par payload. Statut global du job (PENDING/RUNNING/COMPLETED). |
| Backend — `DELETE /api/playground/fuzzer/jobs/{job_id}` | Soft delete de tous les shots du job (`hidden=True`). 409 si au moins 1 shot PENDING ou RUNNING. |
| Backend — `GET /api/playground/payloads` | Retourne la librairie statique (≥50 payloads) organisée par catégorie OWASP A01-A10. Données statiques en code, aucune migration. |
| Backend — `POST /api/playground/pl-compare` | Lance 4 shots séquentiels PL1 → PL4 sur le même template, en injectant le header `X-WF-PL`. Requiert D-49 accordé. Retourne `{pl_compare_id}`. |
| Backend — `GET /api/playground/pl-compare/{pl_compare_id}` | Tableau 4 lignes : pl / verdict / score / règles déclenchées. |
| WAF — règle override PL | 1 directive ajoutée dans `waf/modsec-override-audit.conf` : lit `X-WF-PL: N` (N ∈ [1-4]) et positionne `tx.paranoia_level` pour la transaction. Absente des shots normaux → zéro impact sur LOT-10. Requiert D-49. |
| Frontend — onglet Encoder/Decoder | Onglet dédié dans `/investigation` aux côtés de l'onglet Playground. 7 opérations chaînables : URL encode, URL decode, HTML entities encode, Base64 encode, Base64 decode, Hex encode, Unicode escape. Bouton "Envoyer au Playground". |
| Frontend — panel Librairie payloads | Bouton "Librairie" dans le composeur Playground et l'onglet Fuzzer. Modal ou panneau latéral, tabs OWASP A01-A10. Chaque payload : nom, valeur, description, comportement CRS attendu, PL minimal de détection, règles CRS associées. Boutons "Envoyer au Playground" / "Envoyer au Fuzzer". |
| Frontend — onglet Fuzzer | Onglet dédié dans `/investigation`. Template composeur avec marqueurs `§position§` : détection et surlignage automatiques. Liste payloads par position (saisie libre ou import depuis Librairie). Sélecteur stratégie Sniper/Pitchfork. Bouton "Lancer". Résultats : tableau payload × verdict × score × règles, stats agrégées par verdict. |
| Frontend — panneau Comparaison PL | Section dans l'onglet Playground. Composeur standard + bouton "Comparer PL1→4". Tableau 4 lignes : PL / verdict / score / règles déclenchées. Règles additionnelles par rapport au PL précédent surlignées. PL courant du système affiché en info. |
| Impact pédagogique | W-11-01 "Fuzzer SQLi Sniper" (3/5), W-11-02 "Bypass par encodage" (3/5), W-11-03 "Comparaison niveaux de paranoïa" (2/5) |

**Hors périmètre V1 :**
- HTTPQL historique (LOT-12).
- Annotations/tags sur les shots, Timeline timing, Carte couverture endpoints (LOT-12).
- Match & Replace automatique, Probe rapide / mini-scan (LOT-13).
- Fuzzer Librairie PL simultané (fuzzer + compare PL en même temps) : V2.
- Stratégies Fuzzer Cluster Bomb et Battering Ram : V2 (YAGNI).
- Export des résultats Fuzzer vers rapport : V2.
- Ajout d'une target par l'apprenant : traité en F38, hors LOT-11.

---

## Architecture

### D-49 — Override Paranoia Level par requête (à valider avant T-11-D)

**Problème :** le niveau de paranoïa est une configuration globale du WAF. Tester le même payload à PL1, PL2, PL3 et PL4 nécessite 4 contextes WAF distincts.

**Option A — Header-based (recommandée) :**

Ajouter dans `waf/modsec-override-audit.conf` :

```apache
# D-49-A : override PL par requête via header X-WF-PL
SecRule REQUEST_HEADERS:X-WF-PL "@rx ^[1-4]$" \
  "id:900001, phase:1, nolog, pass, t:none, setvar:tx.paranoia_level=%{MATCHED_VAR}"
```

Le backend injecte `X-WF-PL: N` dans la requête transmise au runner pour les shots PL-compare. Le runner l'inclut dans la requête envoyée au WAF. ModSecurity applique `tx.paranoia_level=N` pour cette seule transaction. Le header est absent des shots normaux → zéro impact sur LOT-10. 4 shots peuvent s'exécuter en parallèle sans sérialisation.

**Option B — Config swap (déconseillée) :** PATCH /api/waf/config (paranoia_level=N) → WAF reload → shot → restore PL original. Lent (~4-8 s par reload × 4 = 16-32 s), risqué (shots d'autres utilisateurs reçoivent le mauvais PL pendant le swap, non récupérable en cas d'erreur).

**Décision : D-49-A accordé avant démarrage de T-11-D.**

---

### Architecture — Fuzzer

**Modèle de données :**

```
fuzzer_jobs (nouvelle table)
  id          TEXT PK  — UUID
  strategy    TEXT     — "sniper" | "pitchfork"
  template_method   TEXT
  template_path     TEXT
  template_headers  TEXT (JSON)
  template_body     TEXT  — avec marqueurs §position§
  positions   TEXT (JSON) — liste des noms de position
  payload_lists TEXT (JSON) — liste de listes de payloads
  status      TEXT     — "PENDING" | "RUNNING" | "COMPLETED" | "FAILED"
  created_at  TEXT

runs (colonne ajoutée)
  fuzzer_job_id TEXT NULLABLE FK → fuzzer_jobs(id)
```

Le Fuzzer crée ses shots via la même logique que `POST /api/playground/shots` : réutilise `_get_or_create_playground_campaign()`, crée des `ScenarioVersion(category='playground')` et des `Run` liés à `__playground__`. Le runner les traite comme des runs ordinaires, sans modification.

**Flux Sniper (1 position, 1 liste, N payloads) :**
1. Backend reçoit `POST /api/playground/fuzzer/jobs` : template, positions=["pos1"], payload_lists=[["p1","p2",…"pN"]].
2. Backend crée 1 FuzzerJob(strategy='sniper') + N Runs (1 par payload : template avec §pos1§ remplacé par pN).
3. Chaque Run → Run.fuzzer_job_id = FuzzerJob.id.
4. Runner exécute chaque Run (dual-path A+C).

**Flux Pitchfork (N positions, N listes, zip) :**
1. Backend reçoit N positions, N listes de même longueur L.
2. Crée L Runs : pour chaque index i, le template a toutes ses positions remplacées simultanément par payload_list[n][i].
3. Longueur minimum des listes = nombre de shots créés. Listes de longueurs inégales : tronquer à la plus courte (422 si l'une est vide).

**Validation :**
- Template sans marqueur `§…§` : 422.
- Plus de 100 payloads combinés : 422.
- Pitchfork : nombre de listes ≠ nombre de positions : 422.

---

### Architecture — Encoder/Decoder

Composant frontend pur `EncoderDecoder.tsx`, aucune modification backend. État local : liste de steps `{op, label}`. Chaque step prend en entrée la sortie du step précédent (ou l'input initial). Le résultat final est affiché et peut être copié ou envoyé au composeur Playground (pré-remplit le body ou le path).

7 transformations :
- `url-encode` / `url-decode` (encodeURIComponent / decodeURIComponent)
- `html-entities-encode` (entités HTML : `<` → `&lt;`, etc.)
- `base64-encode` / `base64-decode` (btoa / atob)
- `hex-encode` (chaque octet → `%XX`)
- `unicode-escape` (`\uXXXX`)

---

### Architecture — Librairie payloads

Données statiques dans le backend (dict Python ou fichier JSON inlineable dans `playground.py`).
`GET /api/playground/payloads` : pas de migration, aucune DB.

Structure de réponse :

```json
{
  "categories": [
    {
      "id": "A03",
      "name": "Injection",
      "payloads": [
        {
          "id": "sqli-basic-01",
          "name": "OR 1=1 basique",
          "value": "' OR 1=1--",
          "description": "Injection SQL booléenne classique. Cherche à court-circuiter une clause WHERE.",
          "expected_crs": "blocked",
          "min_paranoia_level": 1,
          "crs_rules": ["942100", "942360"]
        }
      ]
    }
  ]
}
```

≥50 payloads couvrant au moins : A01 (IDOR), A02 (secrets exposés), A03 (SQLi basique/avancé/encodé, XSS réfléchi/stocké/DOM), A04 (XXE, insecure deserialization), A05 (misconfiguration), A06 (CVE connues), A07 (auth bypass), A08 (SSRF), A09 (log injection), A10 (path traversal, command injection).

---

### Réutilisation

| Composant | Modifié | Réutilisé |
|-----------|---------|-----------|
| Runner | 0 ligne | Intégralement |
| RunnerPanel, WafPanel, CiblePanel | 0 ligne | Intégralement |
| `_get_or_create_playground_campaign()` | 0 ligne | Intégralement (Fuzzer + PL-compare) |
| `ScenarioVersion(category='playground')` | 0 ligne | Schéma inchangé |
| `POST /api/playground/shots` | 0 ligne | Logique réutilisée dans Fuzzer |
| `GET /api/waf/config` | 0 ligne | Affichage PL courant dans panneau Compare |
| `GET /api/playground/shots/{run_id}` | 0 ligne | Chaque shot Fuzzer consultable individuellement |
| `PlaygroundTab()` | Étendu | Ajout sections Encoder, Librairie, Comparaison PL |

---

## T-11-A — Encoder/Decoder multi-étapes

**Objectif :** outiller l'apprenant pour transformer ses payloads avant envoi et explorer les bypasses par normalisation. Prérequis : aucun. Bloquant pour T-11-B.

**Tests TDD T-11-A :**
- `url-encode` : `/lab/sql?id=1' OR 1=1--` → sortie correcte (apostrophe → `%27`, espace → `%20`) PASS.
- `url-decode` : entrée déjà encodée → décodage correct PASS.
- `base64-encode` → `base64-decode` sur même input : idempotence PASS.
- `hex-encode` : chaque octet → `%XX` PASS.
- `unicode-escape` : `<script>` → `\u003cscript\u003e` PASS.
- `html-entities-encode` : `<`, `>`, `&`, `"` → entités HTML PASS.
- Chaîne de 3 steps : sortie step N = entrée step N+1 PASS.
- Input vide → chaque transformation retourne chaîne vide PASS.
- Bouton "Envoyer au Playground" : pré-remplit le body du composeur avec le résultat final PASS.
- Bouton "Envoyer au Playground" sur un chemin encodé : pré-remplit le path PASS.
- Ajout / suppression de steps dynamiques PASS.
- FR/EN : libellés des 7 transformations PASS.
- Responsive 390 px : chaîne de 3 steps lisible PASS.

---

## T-11-B — Librairie de payloads annotée

**Objectif :** guider l'apprenant dans le choix de payloads pertinents par catégorie OWASP. Prérequis : T-11-A PASS. Bloquant pour T-11-C.

**Tests TDD T-11-B :**
- `GET /api/playground/payloads` → 200, structure `{categories: [...]}` PASS.
- ≥5 catégories OWASP présentes PASS.
- ≥50 payloads au total PASS.
- Chaque payload : champs `id`, `name`, `value`, `description`, `expected_crs`, `min_paranoia_level`, `crs_rules` présents et non vides PASS.
- `min_paranoia_level` ∈ [1, 2, 3, 4] PASS.
- `expected_crs` ∈ ["blocked", "detected", "allowed"] PASS.
- Frontend : bouton "Librairie" visible dans le composeur Playground PASS.
- Clic "Librairie" → modal ouverte PASS.
- Tabs OWASP A01-A10 navigables au clavier PASS.
- "Envoyer au Playground" → composeur pré-rempli (path et/ou body selon payload) PASS.
- "Envoyer au Fuzzer" → payload ajouté à la liste active du Fuzzer ; grisé si onglet Fuzzer non ouvert PASS.
- FR/EN : libellés catégories, champs, boutons PASS.

---

## T-11-C — Fuzzer Sniper + Pitchfork

**Objectif :** automatiser l'envoi de N variantes de payload et agréger les résultats pour identifier les patterns de blocage. Prérequis : T-11-B PASS. Bloquant pour T-11-D.

**Tests TDD T-11-C — backend :**
- Migration Alembic : table `fuzzer_jobs` créée, contraintes présentes ; données existantes non affectées PASS.
- Migration Alembic : `Run.fuzzer_job_id` nullable ; données existantes non affectées PASS.
- `POST /api/playground/fuzzer/jobs` strategy=sniper, 1 position, 10 payloads → 10 Runs créés, `job_id` retourné, chaque Run.fuzzer_job_id = job_id PASS.
- `POST /api/playground/fuzzer/jobs` strategy=pitchfork, 2 positions, 5 payloads par liste → 5 Runs créés PASS.
- Template sans marqueur `§` → 422, aucun Run créé PASS.
- Payloads combinés > 100 → 422, aucun Run créé PASS.
- Pitchfork : nombre de listes payload ≠ nombre de positions → 422 PASS.
- `GET /api/playground/fuzzer/jobs/{job_id}` sur job COMPLETED → champs `verdict_stats`, `shots` présents PASS.
- `verdict_stats` : comptage par verdict (blocked, allowed, detected, unknown) PASS.
- `GET /api/playground/fuzzer/jobs/{job_id}` sur job inexistant → 404 PASS.
- `DELETE /api/playground/fuzzer/jobs/{job_id}` sur job COMPLETED → tous shots `hidden=True` PASS.
- `DELETE` sur job avec shot PENDING → 409 PASS.
- Non-régression : `GET /api/playground/shots?limit=20` exclut les shots Fuzzer `hidden=True` PASS.
- Non-régression : shots Fuzzer visibles via `GET /api/playground/shots/{run_id}` individuellement PASS.
- `GET /api/playground/storage` comptabilise les shots Fuzzer (visibles + masqués) PASS.

**Tests TDD T-11-C — frontend :**
- Onglet "Fuzzer" visible dans `/investigation`, navigable au clavier PASS.
- Template composeur : saisie libre, marqueurs `§position§` détectés et surlignés PASS.
- Stratégie Sniper : 1 position détectée → 1 zone liste payload visible PASS.
- Stratégie Pitchfork : N positions détectées → N zones liste payload PASS.
- Pitchfork : validation côté frontend — avertissement si listes de longueurs inégales PASS.
- Bouton "Lancer" désactivé si template vide ou liste vide PASS.
- Bouton "Lancer" → spinner, polling `GET /api/playground/fuzzer/jobs/{job_id}` toutes les 2 s PASS.
- Job COMPLETED → tableau payload × verdict × score × règles affiché PASS.
- Stats par verdict (blocked N / allowed N / detected N / unknown N) affichées PASS.
- Bouton "Supprimer le job" → confirmation → DELETE → job absent PASS.
- FR/EN : libellés template, stratégie, liste, résultats PASS.
- Responsive 390 px : tableau résultats défilable PASS.

---

## T-11-D — Comparaison Paranoia Level

**Prérequis :** D-49-A accordé + T-11-C PASS.

**Objectif :** montrer concrètement quelles règles s'ajoutent à chaque niveau de paranoïa sur un payload donné. Différenciateur unique du Playground.

**Tests TDD T-11-D — WAF :**
- Règle D-49-A présente dans `waf/modsec-override-audit.conf` et chargée au démarrage ModSecurity PASS.
- Shot avec header `X-WF-PL: 2` → `tx.paranoia_level=2` appliqué (preuve : règle PL2-only déclenchée sur payload spécifique) PASS.
- Shot avec header `X-WF-PL: 4` → règles PL3+PL4 déclenchées sur même payload PASS.
- Shot sans header `X-WF-PL` → PL courant du système inchangé (non-régression LOT-10) PASS.
- Header `X-WF-PL: 5` → non lu par la règle (regexp `^[1-4]$`), PL inchangé PASS.

**Tests TDD T-11-D — backend :**
- `POST /api/playground/pl-compare` → 4 Runs créés (PL1-4), `pl_compare_id` retourné PASS.
- `GET /api/playground/pl-compare/{pl_compare_id}` sur compare COMPLETED → tableau 4 lignes PASS.
- Chaque ligne : `pl`, `verdict`, `score`, `rules` PASS.
- PL hors [1-4] passé dans le payload → 422 PASS.
- `pl_compare_id` inexistant → 404 PASS.

**Tests TDD T-11-D — frontend :**
- Section "Comparer PL1→4" visible dans l'onglet Playground PASS.
- Composeur Playground : bouton "Comparer PL1→4" disponible PASS.
- Bouton "Comparer" → spinner, polling `GET /api/playground/pl-compare/{id}` toutes les 2 s PASS.
- Compare COMPLETED → tableau 4 lignes affiché PASS.
- Règles présentes à PL N mais absentes à PL N-1 → surlignées PASS.
- PL courant du système affiché en info (depuis `GET /api/waf/config`) PASS.
- FR/EN PASS.

---

## T-11-E — Qualification VM (G65-G70)

Non-régression G1-G64 en tête de script (bloquant si FAIL).

| ID | Scénario | Bloquant C-11 |
|----|----------|--------------|
| G65 | Encoder : URL-double encode `<script>alert(1)</script>` → "Envoyer au Playground" → shot COMPLETED, payload encodé visible dans le body de la requête | Oui |
| G66 | Librairie A03 SQLi basique → "Envoyer au Playground" → shot COMPLETED, verdict blocked, règle CRS affichée | Oui |
| G67 | Fuzzer Sniper : template `/lab/sql?id=§val§`, liste 10 payloads SQLi → 10 shots COMPLETED, stats par verdict (≥1 blocked), règle CRS la plus fréquente visible | Oui |
| G68 | Fuzzer Pitchfork : 2 positions × 5 payloads → 5 shots COMPLETED, chaque combinaison correcte dans le tableau résultats | Oui |
| G69 | PL compare : payload SQLi sensible PL2 → PL1 verdict `allowed`, PL2 verdict `blocked`, règles additionnelles PL2 surlignées dans le tableau | Oui |
| G70 | Librairie "Envoyer au Fuzzer" → payload visible dans la liste de la position active du Fuzzer | Oui |

**Mesures de ressources (VM Minimal) :**

| Opération | Ce qui est mesuré |
|-----------|-------------------|
| Fuzzer Sniper 10 shots | Latence end-to-end job COMPLETED, croissance SQLite (`fuzzer_jobs` + 10 `runs` + 20 `ScenarioResult`) |
| PL-compare (4 shots séquentiels) | Latence end-to-end, overhead inférence D-49-A vs shot normal |
| 50 shots Fuzzer successifs | RAM backend cumulative, croissance SQLite totale |

---

## Critère C-11

| Critère | Bloquant |
|---------|---------|
| **T-11-A** Encoder/Decoder : 7 transformations correctes, chaînable, "Envoyer au Playground" FR/EN | Oui |
| **T-11-B** Librairie : ≥50 payloads, ≥5 catégories OWASP, "Envoyer au Playground", "Envoyer au Fuzzer" | Oui |
| **T-11-C** Fuzzer Sniper + Pitchfork : migration sans régression, ≤100 shots/job, résultats agrégés par verdict, non-régression shots Playground | Oui |
| **T-11-D** PL compare : D-49-A accordé et implémenté ; tableau PL1-4, règles additionnelles surlignées, non-régression shots normaux | Oui |
| **T-11-E** G65-G70 PASS sur VM réelle ; mesures de ressources documentées ; non-régression G1-G64 incluse | Oui |
| Accord humain explicite avant clôture (C-11) | Oui |

---

## Impact pédagogique

**W-11-01 "Fuzzer SQLi — Sniper" (niveau 3/5) :** PLANNED → READY après C-11.

Scénario de l'atelier :
1. Ouvrir Investigation → onglet Fuzzer.
2. Saisir le template `/lab/sql?id=§val§`.
3. Ouvrir la Librairie → A03 → charger les payloads SQLi dans la liste.
4. Lancer en mode Sniper → observer les résultats agrégés (taux de blocage, règles).
5. Identifier les payloads non bloqués (verdict `allowed`) → relier à W-08 (tuning WAF).

**W-11-02 "Bypass par encodage" (niveau 3/5) :** PLANNED → READY après C-11.

Scénario de l'atelier :
1. Ouvrir Investigation → onglet Encoder/Decoder.
2. Saisir un payload XSS (`<script>alert(1)</script>`) → appliquer URL-encode → URL-encode une 2e fois (double encodage).
3. Envoyer au Playground → comparer le verdict avec le payload brut.
4. Relier à LEARN-NORM-01 : le WAF normalise-t-il avant d'évaluer les règles ?

**W-11-03 "Comparaison niveaux de paranoïa" (niveau 2/5) :** PLANNED → READY après C-11.

Scénario de l'atelier :
1. Ouvrir Investigation → onglet Playground.
2. Choisir un payload SQLi dans la Librairie (PL minimal = 2).
3. Cliquer "Comparer PL1→4" → observer le tableau.
4. Identifier les règles qui s'ajoutent de PL1 à PL2 → relier à W-08 : choisir le PL adapté à son contexte.

---

## Gouvernance

- DEV-001 : 1 seul agent actif à la fois.
- Accord humain requis sur D-49 avant T-11-D.
- Accord humain requis avant démarrage de l'implémentation (C-10 accordé + autorisation explicite).
- Accord humain requis avant clôture LOT-11 (C-11).
- GOV-02 : aucune décision structurante sans accord humain.

---

## Références

- Décisions : [`DECISIONS.md`](../../../governance/DECISIONS.md) (D-02, D-14, D-31, D-48, D-49 à créer)
- Sécurité : [`SECURITY.md`](../../../security/SECURITY.md) (SEC-001)
- Contrats API : [`API.md`](../../../architecture/API.md)
- Modèle de données : `src/backend/infrastructure/db/models.py` (Campaign, Run, ScenarioVersion, ScenarioResult)
- Vue Investigation : `src/frontend/src/routes/Investigation.tsx`
- Router Playground : `src/backend/api/routers/playground.py`
- WAF override config : `waf/modsec-override-audit.conf`
- LOT-10 (HTTP Playground) : [`LOT-10/README.md`](../LOT-10/README.md)
- LOT-08 (tuning WAF, Rule Lab) : [`LOT-08/README.md`](../LOT-08/README.md)
