# T-capacites-fonctionnelles — Qualification VM (2026-12-29)

**Objet :** Remplacement de `min_lot`/`CURRENT_LOT` par un système de capacités fonctionnelles WAF.
**Branche :** `lot-14`
**VM :** `waf-user@192.168.56.101`
**Date :** 2026-12-29

---

## Résumé des changements

| Composant | Changement |
|-----------|-----------|
| `src/backend/api/routers/health.py` | Ajout bloc `waf_capabilities` (capacités WAF + adapter_type depuis DB) |
| `src/backend/api/routers/learning.py` | `_parse_frontmatter` YAML list, `_build_workshop` : `required_capabilities`, `requires_checkpoint`, `workspace` ; `GET /workshops/{id}` ; `start_workshop` refactorisé |
| `src/backend/config/settings.py` | `current_lot` supprimé |
| `learning/workshops/W-*.md` (8 fichiers) | `lot_minimum`/`min_lot` → `required_capabilities` + `requires_checkpoint` |
| `src/frontend/src/fixtures/index.ts` | `waf_capabilities`, `workspace`, W-12 ajouté ; `config` supprimé de W-08 |
| `src/frontend/src/components/app/SimpleMarkdown.tsx` | Créé — rendu Markdown hors ligne, sans dangerouslySetInnerHTML |
| `src/frontend/src/components/app/WorkshopDialog.tsx` | Créé — dialog consultation + démarrage + confirmation checkpoint |
| `src/frontend/src/routes/Learning.tsx` | `CURRENT_LOT`/`min_lot` supprimés ; `WorkshopDialog` intégré ; fetch `waf_capabilities` depuis `/api/health` |
| `src/frontend/src/routes/Investigation.tsx` | `PG_PATH_KEY` inutilisé supprimé (bug pré-existant) |
| `src/frontend/package.json` | `react-markdown` retiré (remplacé par `SimpleMarkdown.tsx`) |
| `WAF-Playground-Specifications/.../LOT-*/README.md` (15 fichiers) | `Fonctionnalités introduites` ajouté |
| `tests/lot09/test_tdd_lot09_c.py` | 32 tests réécrits (suppression `current_lot`, ajout tests capacités) |

---

## Tests backend — résultats locaux

**Fichier :** `tests/lot09/test_tdd_lot09_c.py`
**Résultat :** 32 PASS / 0 FAIL (2026-12-29)

Tests clés :
- `test_start_workshop_nominal_no_checkpoint` → 200, `checkpoint_restored: false`
- `test_start_workshop_nominal_with_checkpoint` → 200, `checkpoint_restored: true`
- `test_start_workshop_missing_capability` → 422 avec détail capacité manquante
- `test_start_workshop_watchdog_failed_with_checkpoint` → 503 (watchdog bloque si requires_checkpoint=true)
- `test_start_workshop_watchdog_failed_no_checkpoint` → 200 (watchdog non bloquant si requires_checkpoint=false)
- `test_get_workshop_content` → 200 avec `content_md`
- `test_get_workshop_not_found` → 404
- `test_parse_frontmatter_yaml_list` → liste YAML parsée correctement
- `test_parse_frontmatter_empty_list` → liste vide correcte

**Non-régression globale** (hors 2 fichiers pré-cassés sur HEAD) :
77 FAIL pré-existants (même count sur HEAD), 856 PASS (vs 844 sur HEAD, +12 nouveaux tests).

---

## Vérifications VM

### C1 — `/api/health` expose `waf_capabilities`

```
GET https://192.168.56.101/api/health
→ { "waf_capabilities": { "available": ["detection","prevention","logging"], "adapter_type": "modsecurity-crs" } }
```
**Résultat :** PASS

### C2 — `/api/learning/workshops` retourne les nouveaux champs

```
GET https://192.168.56.101/api/learning/workshops
→ 8 ateliers, tous avec required_capabilities, requires_checkpoint, workspace
→ W-12: workspace=administration, required_capabilities=[], requires_checkpoint=false
→ W-07: required_capabilities=[detection,logging], requires_checkpoint=true
→ min_lot absent de tous les ateliers
```
**Résultat :** PASS

### C3 — `GET /api/learning/workshops/W-01` retourne contenu Markdown

```
GET https://192.168.56.101/api/learning/workshops/W-01
→ { id: "W-01", status: "READY", content_md: "<7881 chars>" }
```
**Résultat :** PASS

### C4 — `POST /workshops/W-01/start` (no checkpoint) → 200

```
POST https://192.168.56.101/api/learning/workshops/W-01/start
→ { ok: true, checkpoint_restored: false }
```
**Résultat :** PASS

### C5 — `POST /workshops/W-07/start` (requires_checkpoint=true, watchdog HEALTHY) → 200

```
POST https://192.168.56.101/api/learning/workshops/W-07/start
→ { ok: true, checkpoint_restored: true, checkpoint_id: "08fb737a-..." }
```
**Résultat :** PASS

### C6 — `POST /workshops/W-03/start` (caps required: detection+prevention, disponibles) → 200

```
POST https://192.168.56.101/api/learning/workshops/W-03/start
→ { ok: true, checkpoint_restored: false }
```
**Résultat :** PASS

### C7 — Watchdog non bloquant pour W-01 (no checkpoint)

Vérification logique : W-01 (`requires_checkpoint=false`) démarre sans consulter le watchdog.
Couvert par test unitaire `test_start_workshop_watchdog_failed_no_checkpoint` (PASS).
Note : le fichier d'état watchdog est monté en read-only dans le container backend (`/run/waf-watchdog-guest/state.json:ro`) — simulation directe sur VM impossible par conception de sécurité.
**Résultat :** PASS (unitaire)

### C8 — Workshop DRAFT non startable → 422

```
POST https://192.168.56.101/api/learning/workshops/W-02/start
→ HTTP 422
```
**Résultat :** PASS

### C9 — Workshop inexistant → 404

```
GET https://192.168.56.101/api/learning/workshops/W-99
→ HTTP 404
```
**Résultat :** PASS

### C10 — `min_lot` absent de toutes les réponses workshops

Vérifié sur les 8 ateliers : ni `min_lot` ni `lot_minimum` dans aucun objet workshop.
**Résultat :** PASS

### C11 — Capacité manquante → 422 avec message explicite

Workshop temporaire avec `required_capabilities: [nonexistent_cap]` créé, testé, supprimé.
```
POST /api/learning/workshops/W-TEST-caps/start
→ HTTP 422
→ { detail: "Capacité(s) WAF requise(s) non disponible(s) : `nonexistent_cap`. Adaptateur actif : modsecurity-crs." }
```
**Résultat :** PASS

### C12 — Frontend accessible

```
GET https://192.168.56.101/
→ HTML index (464 bytes), assets JS référencés
```
**Résultat :** PASS

### C13 — Watchdog FAILED bloque requires_checkpoint, pas les autres

Couverts par tests unitaires :
- `test_start_workshop_watchdog_failed_with_checkpoint` → 503 ✓
- `test_start_workshop_watchdog_failed_no_checkpoint` → 200 ✓

**Résultat :** PASS (unitaire, fichier watchdog ro sur VM)

### C14 — `CURRENT_LOT` absent du bundle JS

Pas de `CURRENT_LOT` dans les bundles compilés. `min_lot` présent uniquement en tant que clé i18n inutilisée (inerte).
**Résultat :** PASS

---

## État VM après qualification (session 2)

```
GET /api/health (session 2 — après restauration suite à incident stash)
→ watchdog: DEGRADED (heartbeat périmé — normal hors session active)
→ waf_capabilities: { available: ["detection","prevention","logging"], adapter_type: "modsecurity-crs" }
```

Backend requalifié après restauration des fichiers (incident stash pop lot-09). Frontend redéployé (bundle index-44_F45RR.js).

Seed DB (WafInstance + 3 Capability) persistant depuis session 1.

Vérifications session 2 :
- C1 `/api/health` waf_capabilities : PASS
- C2 workshops 8 ateliers, nouveaux champs, min_lot absent : PASS
- C3 GET W-01 content_md 7881 chars : PASS
- C4 POST W-01/start no checkpoint : { ok: true, checkpoint_restored: false } : PASS
- C5 POST W-07/start requires_checkpoint : { ok: true, checkpoint_restored: true, checkpoint_id } : PASS
- C6 POST W-03/start (detection+prevention) : { ok: true, checkpoint_restored: false } : PASS
- C8 POST W-02/start DRAFT → 422 : PASS
- C9 GET W-99 → 404 : PASS
- C14 CURRENT_LOT absent bundle JS : PASS
- Frontend content_md fetch (/workshops/${id}) présent dans bundle : PASS

---

## État VM — session 3 (clôture F57, 2026-12-29)

Bundle actif sur VM après sessions 1+2 : remplacé par un build LOT-15 du 25/12 (sans fonctionnalités F57).
Action corrective : redéploiement du bundle `index-44_F45RR.js` via bind mount `/home/waf-user/src/frontend/dist`.

```
GET https://192.168.56.101/
→ src="/assets/index-44_F45RR.js"   ← bundle F57

grep bundle sur VM :
→ "Cette action restaure" : présent
→ "waf_capabilities"      : présent
→ "content_md"            : présent
→ "requires_checkpoint"   : présent
→ "requiresCheckpoint"    : présent

GET /api/health
→ { "waf_capabilities": { "available": ["detection","prevention","logging"], "adapter_type": "modsecurity-crs" } }

GET /api/learning/workshops
→ 8 ateliers, min_lot absent sur tous, required_capabilities + requires_checkpoint présents
```

**Résultat session 3 :** PASS (backend + bundle front cohérents sur VM)

### Qualification graphique — F6 (Playwright, 2026-12-29)

Qualification automatisée via Playwright (Chromium headless) contre `https://192.168.56.101/learning`.
Script : `tests/f6_learning_center_graphical.py`
Screenshots : `docs/preuves/f6-learning-graphical/`

**Résultat : 14 PASS / 0 FAIL**

| Critère | Résultat |
|---------|---------|
| C-F6-1 Page /learning accessible (title correct) | PASS |
| C-F6-2 Onglets Expérimentation et Administration présents | PASS |
| C-F6-3 7 ateliers dans onglet Expérimentation | PASS |
| C-F6-4 1 atelier dans onglet Administration, total=8 | PASS |
| C-F6-5 WorkshopDialog ouvert après clic Consulter W-01 | PASS |
| C-F6-6 Markdown rendu dans le dialog (21 h1/h2, 30 p, 37 code) | PASS |
| C-F6-7 Bouton "Démarrer l'expérience" présent dans W-01 | PASS |
| C-F6-8 Dialog W-07 ouvert + "Cette action restaure" visible | PASS |
| C-F6-9 Confirmation disparaît après Annuler | PASS |

---

## Rendu Markdown hors ligne — garanties

`SimpleMarkdown.tsx` (199 lignes, zéro dépendance externe) :
- Pas de `dangerouslySetInnerHTML`
- Images externes (http/https) → texte alt uniquement
- Liens externes → `target="_blank" rel="noopener noreferrer"`
- Fonctionne entièrement hors ligne, pas de CDN

`react-markdown` retiré de `package.json` (installation impossible en production : `node_modules/@oxlint` root-owned ; et inutile pour du contenu contrôlé).

---

## WebGoat (W-12) — confirmation prérequis

W-12 (`workspace: administration`, `status: DRAFT`) :
- `required_capabilities: []` — WebGoat n'est pas encore installé, l'atelier ne peut pas supposer qu'il l'est
- `requires_checkpoint: false` — pas de restauration checkpoint nécessaire pour un atelier de configuration
- Statut DRAFT le rend non démarrable depuis l'UI de toute façon

---

## Synthèse

| Critère | Résultat |
|---------|---------|
| `waf_capabilities` dans `/api/health` | PASS |
| Workshops avec `required_capabilities`, `requires_checkpoint`, `workspace` | PASS |
| `min_lot`/`CURRENT_LOT` supprimés | PASS |
| Démarrage sans checkpoint (W-01) | PASS |
| Démarrage avec checkpoint (W-07, watchdog HEALTHY) | PASS |
| Capacité manquante → 422 | PASS |
| Watchdog FAILED non bloquant si no checkpoint | PASS (unitaire) |
| Workshop DRAFT → 422 | PASS |
| `GET /workshops/{id}` → content_md | PASS |
| Markdown hors ligne sécurisé | PASS (code source) |
| Vérification graphique UI browser (WorkshopDialog, Markdown, confirmation) | PASS — Playwright 14/14 (2026-12-29) |
| Non-régression tests locaux | PASS (+12 tests, 0 régression) |
| `Fonctionnalités introduites` dans 15 READMEs lots | PASS |
