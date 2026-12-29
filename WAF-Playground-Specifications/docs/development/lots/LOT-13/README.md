# LOT-13 — HTTPQL, Annotations et Match & Replace

**Statut :** CLÔTURÉ — C-13 accordé 26/12/2026. Qualification VM 2026-12-26. (Mise à jour rétroactive 2026-12-29.)
**Fonctionnalités introduites :** HTTPQL (filtrage avancé), Annotations de shots, Match & Replace

---

## Contexte

LOT-11 a livré le Fuzzer, l'Encoder/Decoder, la Librairie payloads et la Comparaison PL.
LOT-12 a ajouté le routage multi-target (Juice Shop).

L'apprenant peut maintenant envoyer des shots, fuzz en masse et comparer les niveaux de paranoïa.
Ce qu'il ne peut pas encore faire :

- **Retrouver rapidement** un shot spécifique parmi 200 (pas de recherche, pas de filtre).
- **Marquer et annoter** ses découvertes en cours de session (bypass confirmé, cas douteux, à rejouer).
- **Appliquer une transformation systématique** à toute requête sortante sans retoucher chaque payload à la main.

Ces 3 manques bloquent le workflow d'exploration réaliste : sans eux, l'apprenant ne peut pas
travailler comme un pentester, il peut seulement envoyer des shots dans le vide.

---

## Périmètre

| Composant | Contenu fonctionnel |
|-----------|---------------------|
| Backend — `GET /api/playground/shots?q=<httpql>` | Paramètre `q` optionnel. Si absent : comportement actuel. Si présent : filtre Python post-fetch sur les champs HTTPQL (D-58). Retourne `ShotListResponse` avec `query_applied: bool`. |
| Backend — migration `shot_annotations` | Nouvelle table (D-59) : `run_id PK FK → runs(id)`, `tag TEXT CHECK IN ('red','yellow','green') NULLABLE`, `note TEXT NULLABLE`, `bookmarked INTEGER NOT NULL DEFAULT 0`, `created_at TEXT NOT NULL`, `updated_at TEXT NOT NULL`. |
| Backend — `PUT /api/playground/shots/{run_id}/annotation` | Upsert : crée ou met à jour l'annotation du shot. 404 si shot inexistant ou caché. Corps JSON : `{tag?, note?, bookmarked?}`. Retourne l'annotation complète. |
| Backend — `DELETE /api/playground/shots/{run_id}/annotation` | Supprime l'annotation (tous champs à null/0, ligne conservée pour faciliter les migrations). 404 si shot inexistant. |
| Backend — `ShotListItem` enrichi | 3 champs ajoutés : `waf_score: Optional[int]`, `tag: Optional[str]`, `bookmarked: bool`. Calculé par LEFT JOIN `shot_annotations` + enrichissement score (voir D-58). |
| Frontend — barre HTTPQL | Champ texte au-dessus de la liste de shots dans l'onglet Playground. Parsing local de la syntaxe (feedback d'erreur si malformée), envoi au backend via `?q=`. Historique des 5 dernières requêtes (localStorage). |
| Frontend — contrôles d'annotation | Sur chaque ligne de l'historique : pastille couleur (rouge/jaune/vert/gris), icône étoile (bookmark), icône note. Clic pastille → cycle rouge → jaune → vert → aucun (PUT annotation). Clic étoile → toggle bookmark (PUT annotation). Clic note → éditeur inline (PUT annotation). |
| Frontend — Match & Replace | Panel "Transform Rules" (D-60) dans le composeur Playground, section repliable. Liste de règles persistées en localStorage. Chaque règle : `{id, enabled, scope, match, replace}`. Appliquée avant `POST /api/playground/shots` et avant `POST /api/playground/fuzzer/jobs`. |

**Hors périmètre LOT-13 :**
- Timeline des réponses / timing (LOT-14).
- Carte de couverture des endpoints (LOT-14).
- Probe rapide / mini-scan (LOT-14).
- Stockage côté backend des règles Match & Replace (V2, YAGNI : session locale suffit).
- Export des annotations (LOT-15 — reporting).
- Syntaxe HTTPQL complète avec sous-expressions imbriquées (V2 : grammar complète).

---

## Décisions architecturales

### D-58 — HTTPQL subset V1 (à valider avant T-13-A)

**Problème :** l'historique Playground n'est pas filtrable. Avec 200 shots, l'apprenant ne peut
pas identifier rapidement les quasi-bypasses (`verdict = "allowed" AND score > 0`) ni les shots
vers un endpoint spécifique.

**Solution :** paramètre `q` sur `GET /api/playground/shots`. Le backend fetch tous les shots
de la campagne `__playground__` (cap 500 — YAGNI pour un lab), enrichit chaque shot avec son
score et ses règles, applique le filtre HTTPQL en Python, puis pagine les résultats.

**Sous-ensemble de syntaxe supporté (V1) :**

```
query     = expr
expr      = term (('AND' | 'OR') term)*
term      = 'NOT' term | '(' expr ')' | predicate
predicate = field op value
field     = 'verdict' | 'method' | 'path' | 'score' | 'rule.id' | 'tag' | 'bookmarked'
op        = '=' | '!=' | '>' | '>=' | '<' | '<=' | 'LIKE'
value     = '"' string '"' | number | 'true' | 'false'
```

**Mapping field → source :**

| Field | Source | Type |
|-------|--------|------|
| `verdict` | `ScenarioResult.waf_decision_observed` | string |
| `method` | `payload_data["method"]` | string |
| `path` | `payload_data["path"]` | string (LIKE = wildcard `%`) |
| `score` | `NormalizedEvent` où `detection_status LIKE '%inbound%'` → `raw_waf_event.raw_data["score"]` ou colonne score (voir enrichissement) | int |
| `rule.id` | `NormalizedEvent.rule_id_normalized` (au moins 1 event du run) | string |
| `tag` | `shot_annotations.tag` | string ou 'none' |
| `bookmarked` | `shot_annotations.bookmarked` | bool |

**Enrichissement score :** le backend charge en 1 requête groupée tous les `NormalizedEvent`
dont `run_id IN (run_ids_fetched)` et `event_type LIKE '%anomaly%'`. Extrait le score max
par `run_id`. Pas de modification du schéma NormalizedEvent.

**Erreur de syntaxe :** 400 `{"detail": "HTTPQL syntax error at position N: ..."}`.

**Rejet option « SQL natif » :** un filtre SQLAlchemy dynamique sur champ JSON
(`payload_data`) requiert `JSON_EXTRACT` SQLite — brittle et non testable facilement.
Le fetch Python est préférable en V1 (YAGNI, lab < 500 shots).

---

### D-59 — Table `shot_annotations` (à valider avant T-13-B)

**Contraintes :**
- 1 annotation max par shot (run_id est la PK).
- Upsert (INSERT OR REPLACE) → pas de logique de merge côté client.
- `tag` ∈ `{'red', 'yellow', 'green', null}` — CHECK SQLite.
- `bookmarked` = 0|1 (SQLite INTEGER, pas BOOLEAN natif).
- Ligne conservée après DELETE (les 3 champs remis à null/0) : facilite la détection
  "annotation existante" sans supprimer la ligne, évite les conflits de migration future.
- Migration Alembic sans données existantes affectées (table nouvelle, zéro FK modifiée).

**Schéma :**

```sql
CREATE TABLE shot_annotations (
  run_id      TEXT PRIMARY KEY REFERENCES runs(id) ON DELETE CASCADE,
  tag         TEXT CHECK(tag IN ('red', 'yellow', 'green')) DEFAULT NULL,
  note        TEXT DEFAULT NULL,
  bookmarked  INTEGER NOT NULL DEFAULT 0,
  created_at  TEXT NOT NULL,
  updated_at  TEXT NOT NULL
);
```

---

### D-60 — Match & Replace : frontend uniquement (à valider avant T-13-C)

**Principe :** les règles M&R sont des transformations appliquées par le frontend
avant chaque appel `POST /api/playground/shots` et `POST /api/playground/fuzzer/jobs`.
Le backend reçoit le contenu déjà transformé, sans en avoir connaissance.

**Avantages :**
- Zéro migration, zéro endpoint supplémentaire.
- Comportement identique au composeur manuel : l'apprenant voit le résultat
  transformé dans l'aperçu avant envoi.
- Réversible : désactiver la règle suffit.

**Contraintes :**
- Persistance en localStorage (clé `waf-playground.match-replace-rules`).
- Max 20 règles (validation UI).
- Match : string littérale ou regex JS (détectée par `/regex/flags` syntax).
- Replace : string littérale, avec `$1` `$2` pour captures regex.
- Scope : `'path'` | `'body'` | `'header:<nom>'` | `'all'`.
- Ordre d'application : ordre de la liste, top → bottom.
- Application dans le Fuzzer : sur chaque payload individuel, après substitution des
  marqueurs `§position§`, avant envoi au backend.
- Si la règle produit un path vide ou invalide → erreur affichée, shot bloqué.

**Rejet option backend :** un stockage backend des règles M&R n'apporte rien en V1
(lab mono-utilisateur, session courte). Le localStorage est suffisant et élimine
toute synchronisation état UI/DB.

---

## Architecture — HTTPQL

```
GET /api/playground/shots?q=verdict%3D%22blocked%22+AND+score+%3E+5

Backend :
  1. fetch_all_runs(campaign=__playground__, limit=500, hidden=False)
  2. batch_enrich(runs) → {run_id: {score, rules, tag, bookmarked}}
  3. parse_httpql(q) → AST
  4. filter(runs, AST) → runs_matched
  5. paginate(runs_matched, limit=requested_limit)
  6. → ShotListResponse + query_applied=True
```

Le parser HTTPQL est un module Python autonome `backend/lib/httpql.py` :
- `parse(q: str) → Expr` : lève `HttpqlSyntaxError` si malformé.
- `evaluate(expr: Expr, record: dict) → bool` : prend un dict de champs normalisés.
- Aucune dépendance SQLAlchemy : testable unitairement sans DB.

---

## Architecture — Annotations

```
Côté frontend :
  Clic tag rouge sur shot abc-123
    → PUT /api/playground/shots/abc-123/annotation {"tag": "red"}
    → 200 {"run_id":"abc-123","tag":"red","note":null,"bookmarked":false,...}
    → Update état local (optimistic update)

GET /api/playground/shots?limit=20
    → ShotListItem inclut tag, bookmarked pour chaque shot (LEFT JOIN shot_annotations)
```

L'annotation est toujours affichée en lecture même sur les shots d'un Fuzzer job
(visibles via run_id individuel).

---

## Architecture — Match & Replace

```
Composeur Playground :
  règles actives = [{scope:'path', match:'§', replace:'%C2%A7'}, ...]
  avant POST :
    path_transformed = apply_rules(path_original, rules, scope='path')
    body_transformed = apply_rules(body_original, rules, scope='body')
    headers_transformed = apply_rules(headers, rules, scope='header:*')
  → POST /api/playground/shots {method, path:path_transformed, body:body_transformed, ...}

Fuzzer (avant envoi du job) :
  pour chaque payload_i dans payload_lists :
    payload_i_transformed = apply_rules(payload_i, rules, scope='all')
  → payload_lists_transformed envoyées au backend
```

---

## T-13-A — HTTPQL

**Objectif :** permettre à l'apprenant de retrouver des shots par critère dans l'historique.
Prérequis : D-58 validé. Bloquant pour T-13-B.

**Tests TDD T-13-A — backend :**
- `parse_httpql('verdict = "blocked"')` → Expr valide PASS.
- `parse_httpql('score > 5 AND verdict != "blocked"')` → Expr valide PASS.
- `parse_httpql('path LIKE "/lab/sql%"')` → Expr valide, LIKE avec wildcard `%` PASS.
- `parse_httpql('rule.id = "942100"')` → Expr valide PASS.
- `parse_httpql('tag = "red"')` → Expr valide PASS.
- `parse_httpql('bookmarked = true')` → Expr valide PASS.
- `parse_httpql('verdict =')` → `HttpqlSyntaxError` PASS.
- `parse_httpql('verdict = "blocked" AND')` → `HttpqlSyntaxError` PASS.
- `evaluate({'verdict':'blocked','score':8}, parse('verdict = "blocked"'))` → True PASS.
- `evaluate({'verdict':'allowed','score':3}, parse('score > 5'))` → False PASS.
- `evaluate({'path':'/lab/sql?id=1'}, parse('path LIKE "/lab/sql%"'))` → True PASS.
- `GET /api/playground/shots?q=verdict%3D%22blocked%22` → 200, tous items ont `waf_decision = "blocked"` PASS.
- `GET /api/playground/shots?q=invalid_syntax` → 400 avec `detail` contenant "HTTPQL" PASS.
- `GET /api/playground/shots` (sans `q`) → comportement actuel inchangé, `query_applied=False` PASS.
- `ShotListItem` inclut `waf_score: Optional[int]` dans la réponse PASS.
- Enrichissement score : pour un shot COMPLETED avec score connu, `waf_score` correct PASS.
- Enrichissement score : pour un shot COMPLETED sans NormalizedEvent, `waf_score = null` PASS.
- Cap 500 : avec 600 shots en DB, GET shots?q=... ne lève pas d'erreur, retourne ≤ limit PASS.

**Tests TDD T-13-A — frontend :**
- Champ HTTPQL visible au-dessus de la liste de shots PASS.
- Saisie `verdict = "blocked"` + Entrée → requête envoyée avec `?q=...` PASS.
- Réponse reçue → liste mise à jour, indicateur "filtre actif" visible PASS.
- Effacer le champ → requête sans `?q`, liste revenue à l'état non filtré PASS.
- Syntaxe invalide côté frontend → message d'erreur affiché, aucune requête envoyée PASS.
- Historique localStorage : 5 dernières requêtes valides accessibles par flèche haut/bas PASS.
- FR/EN : placeholder, label, messages d'erreur PASS.
- Responsive 390 px : champ HTTPQL pleine largeur PASS.

---

## T-13-B — Annotations

**Objectif :** permettre à l'apprenant de marquer ses découvertes en cours de session.
Prérequis : T-13-A PASS.

**Tests TDD T-13-B — backend :**
- Migration Alembic : table `shot_annotations` créée, contraintes PK + CHECK + FK présentes PASS.
- Données existantes (`runs`, `scenario_results`, etc.) non affectées PASS.
- `PUT /api/playground/shots/{run_id}/annotation {"tag":"red"}` → 200, `tag="red"` PASS.
- `PUT /api/playground/shots/{run_id}/annotation {"bookmarked":true}` → 200, `bookmarked=true` PASS.
- `PUT /api/playground/shots/{run_id}/annotation {"note":"bypass confirmé"}` → 200, note persistée PASS.
- Upsert : 2e PUT sur même run_id → update, pas de doublon PASS.
- `PUT` avec `tag` invalide (ex. `"purple"`) → 422 PASS.
- `PUT` sur run_id inexistant → 404 PASS.
- `PUT` sur run_id caché → 404 PASS.
- `DELETE /api/playground/shots/{run_id}/annotation` → 200, tous champs remis à null/0 PASS.
- `DELETE` sur run_id sans annotation existante → 200 (idempotent) PASS.
- `GET /api/playground/shots?limit=20` : champs `tag` et `bookmarked` présents dans chaque item PASS.
- Shot sans annotation : `tag=null`, `bookmarked=false` PASS.
- Shot avec annotation : valeurs correctes retournées PASS.
- `GET /api/playground/shots?q=tag%3D%22red%22` → seuls shots avec tag=red PASS.
- `GET /api/playground/shots?q=bookmarked%3Dtrue` → seuls shots bookmarkés PASS.

**Tests TDD T-13-B — frontend :**
- Pastille couleur visible sur chaque ligne de l'historique (grise si sans tag) PASS.
- Clic pastille → cycle : sans → rouge → jaune → vert → sans (PUT à chaque étape) PASS.
- Étoile vide → clic → étoile pleine + PUT ; re-clic → étoile vide + PUT PASS.
- Icône note → zone de saisie inline → validation par Entrée ou blur → PUT PASS.
- Mise à jour optimiste : UI change immédiatement, rollback si PUT échoue PASS.
- Filtre rapide "bookmarked seulement" (bouton étoile en tête de liste) PASS.
- FR/EN : libellés tag (rouge=bypass, jaune=à investiguer, vert=attendu), tooltip note PASS.
- Responsive 390 px : pastille + étoile visibles sans overflow PASS.

---

## T-13-C — Match & Replace

**Objectif :** permettre d'appliquer une transformation systématique à toute requête sortante.
Prérequis : T-13-B PASS.

**Tests TDD T-13-C — frontend :**
- Panel "Transform Rules" visible dans le composeur Playground, replié par défaut PASS.
- Bouton "Ajouter une règle" → modal : champs scope, match, replace, description PASS.
- Règle scope=`path`, match=`' `, replace=`%27` → shot envoyé avec `%27` à la place de `'` dans le path PASS.
- Règle scope=`body`, match regex `/1=1/`, replace=`1 = 1` → body transformé avant envoi PASS.
- Règle scope=`header:User-Agent`, match=`waf-runner`, replace=`Mozilla/5.0` → header modifié PASS.
- Règle désactivée (toggle OFF) → non appliquée PASS.
- Plusieurs règles actives → appliquées dans l'ordre top → bottom PASS.
- Règle produisant un path vide → erreur affichée, shot bloqué (bouton Envoyer désactivé) PASS.
- Persistance localStorage : règles conservées après rechargement de la page PASS.
- Fuzzer Sniper : règle scope=`body` appliquée à chaque payload avant envoi PASS.
- Fuzzer Pitchfork : règle appliquée à chaque payload de chaque position PASS.
- Compteur "N règles actives" visible même quand le panel est replié PASS.
- Max 20 règles : bouton Ajouter grisé et message affiché à la 21e PASS.
- FR/EN : libellés scope, match, replace, description PASS.
- Responsive 390 px : panel repliable, modal pleine largeur PASS.

---

## T-13-D — Qualification VM (G86-G93)

Non-régression G1-G85 en tête de script (bloquant si FAIL).

| ID | Scénario | Bloquant C-13 |
|----|----------|--------------|
| G86 | HTTPQL `verdict = "blocked"` sur historique avec ≥5 shots → seuls les shots blocked retournés, `query_applied=true` | Oui |
| G87 | HTTPQL `path LIKE "/lab/sql%"` → seuls les shots vers `/lab/sql*` retournés | Oui |
| G88 | HTTPQL `score > 5` → seuls les shots avec score > 5 retournés (vérifier score correct dans la liste) | Oui |
| G89 | HTTPQL syntax invalide → 400 avec message d'erreur lisible | Oui |
| G90 | Annotation tag=red + note + bookmark sur un shot → `GET /api/playground/shots` retourne le shot avec `tag="red"`, `bookmarked=true` | Oui |
| G91 | `GET /api/playground/shots?q=tag%3D%22red%22` → seuls les shots annotés red retournés | Oui |
| G92 | Règle M&R scope=`body`, match=`'`, replace=`%27` active → shot envoyé via Playground avec `'` dans le body → body reçu par le WAF contient `%27` (vérifier via `GET /api/playground/shots/{run_id}`) | Oui |
| G93 | Règle M&R active dans le Fuzzer Sniper → chaque payload transformé, vérifiable dans les résultats du job | Oui |

**Mesures de ressources (VM Minimal) :**

| Opération | Ce qui est mesuré |
|-----------|--------------------|
| HTTPQL sur 50 shots | Latence réponse backend (Python filter) |
| 50 annotationssuccessives | Croissance SQLite (`shot_annotations`) |
| Fuzzer 20 shots + M&R 5 règles | Latence end-to-end vs Fuzzer sans M&R |

---

## Réutilisation

| Composant | Modifié | Réutilisé |
|-----------|---------|-----------|
| Runner | 0 ligne | Intégralement |
| `POST /api/playground/shots` | 0 ligne | Inchangé — reçoit le body déjà transformé par M&R |
| `POST /api/playground/fuzzer/jobs` | 0 ligne | Inchangé — reçoit les payload_lists déjà transformées |
| `GET /api/playground/shots` | Étendu | Ajout paramètre `q`, enrichissement score, LEFT JOIN annotations |
| `ShotListItem` | Étendu | +`waf_score`, `+tag`, `+bookmarked` |
| `_get_or_create_playground_campaign()` | 0 ligne | Inchangé |
| Investigation.tsx | Étendu | Ajout barre HTTPQL, contrôles annotation, panel M&R |
| FuzzerTab.tsx | Étendu | Application M&R sur payload_lists avant envoi |

---

## Critère C-13

| Critère | Bloquant |
|---------|---------|
| **D-58** validé avant T-13-A | Oui |
| **D-59** validé avant T-13-B | Oui |
| **D-60** validé avant T-13-C | Oui |
| **T-13-A** HTTPQL : parser sans erreur, filtre correct, `waf_score` dans la liste, 400 sur syntax invalide, non-régression `GET` sans `q` | Oui |
| **T-13-B** Annotations : migration sans régression, upsert, DELETE idempotent, champs tag/bookmarked dans la liste, filtre HTTPQL `tag=` et `bookmarked=` | Oui |
| **T-13-C** Match & Replace : localStorage, application Playground + Fuzzer, règle désactivée inactive, path vide bloqué | Oui |
| **T-13-D** G86-G93 PASS sur VM réelle ; mesures de ressources documentées ; non-régression G1-G85 incluse | Oui |
| Accord humain explicite avant clôture (C-13) | Oui |

---

## Impact pédagogique

**W-13-01 "HTTPQL — Identifier les quasi-bypasses" (niveau 3/5) :** PLANNED → READY après C-13.

Scénario :
1. Lancer un Fuzzer Sniper sur `/lab/sql?id=§val§` avec 20 payloads SQLi.
2. Dans la barre HTTPQL saisir `verdict = "allowed" AND score > 0`.
3. Observer les shots qui passent malgré un score non nul → candidats bypass à investiguer.
4. Relier à W-11-03 (comparaison PL) : augmenter le PL pour couvrir ces cas ?

**W-13-02 "Annotation d'un bypass" (niveau 2/5) :** PLANNED → READY après C-13.

Scénario :
1. Après un Fuzzer, identifier un shot avec `verdict = "allowed"`.
2. Annoter : tag rouge + note "bypass confirmé — double URL encode".
3. Filtrer `tag = "red" AND verdict = "allowed"` → liste des bypasses documentés.
4. Exporter (copie manuelle) pour le rapport.

**W-13-03 "Match & Replace — encodage systématique" (niveau 4/5) :** PLANNED → READY après C-13.

Scénario :
1. Ajouter une règle M&R : scope=`all`, match=`'`, replace=`%27` (URL encode des apostrophes).
2. Lancer le même Fuzzer SQLi qu'en W-11-01.
3. Comparer les taux de blocage : avant règle vs après règle.
4. Question pédagogique : le WAF normalise-t-il les URLs avant évaluation (LEARN-NORM-01) ?

---

## Gouvernance

- DEV-001 : 1 seul agent actif à la fois.
- Accord humain requis sur D-58, D-59, D-60 avant démarrage de l'implémentation.
- Accord humain requis avant clôture LOT-13 (C-13).
- GOV-02 : aucune décision structurante sans accord humain.

---

## Références

- Décisions : [`DECISIONS.md`](../../../governance/DECISIONS.md) (D-58, D-59, D-60 — à valider)
- Contrats API : [`API.md`](../../../architecture/API.md)
- Modèle de données : `src/backend/infrastructure/db/models.py` (Run, ScenarioResult, NormalizedEvent)
- Router Playground : `src/backend/api/routers/playground.py`
- Vue Investigation : `src/frontend/src/routes/Investigation.tsx`
- Composant Fuzzer : `src/frontend/src/components/app/FuzzerTab.tsx`
- LOT-11 (Fuzzer, Encoder, Librairie) : [`LOT-11/README.md`](../LOT-11/README.md)
- LOT-12 (targets multiples) : [`LOT-12/README.md`](../LOT-12/README.md)
