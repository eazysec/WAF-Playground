# CONTEXT — WAF Playground · LOT-01 D5
*Généré le 2026-12-12 à partir du code actuel (source de vérité). Ne pas tenir compte de toute information contradictoire provenant de conversations précédentes.*

---

## Travail en cours : D5 — Cyber Investigation Studio

### Fichier principal

```
docs/design/mockups/d5-cyber-investigation-studio.html
  Taille mesurée : 79 043 octets · 1 418 lignes
  Dernière modification : 2026-12-12 15:24
  Nature : HTML standalone, offline-first (file://), aucune dépendance externe
```

### Référence visuelle

```
docs/design/cyber-investigation-studio-d5-reference.png   ← copie de travail
/home/merlin/Téléchargements/cyber-investigation-studio-d5.png ← original
```

**La fidélité graphique par rapport à cette référence est l'objectif non encore atteint.** Codex effectuait une passe d'amélioration graphique au moment de la rédaction de ce fichier. Le code ci-dessous reflète l'état *avant* la passe Codex.

---

## Architecture du fichier D5

### Structure HTML (ordre dans le DOM)

```
<body>
  #hdr              ← Header 48px : logo, 5 onglets nav, FR/?/⚙
  #ctx-bar          ← Barre contexte 40px : boutons état, GET/URI, verdict, 4 KPI, étape
  #main             ← flex row
    #left-panel     ← 75% largeur
      #topo-section ← 55% hauteur : SVG topologie 1000×320
      #tl-section   ← 45% hauteur : SVG timeline 700×200
    #right-panel    ← 25% largeur : inspector
      #verdict-block
      #score-block
      #insp-tabs    ← 5 onglets : Requête / WAF / Preuves / Réponse / Certitude
  #replay-bar       ← 60px bas : contrôles replay, track 7 marqueurs, speed
```

### Topologie SVG — viewBox="0 0 1000 320"

**Zones (x, largeur) :**
- Zone cliente : x=0–260 (bleu, bordure en pointillés `stroke="#3b82f6"`)
- Périmètre WAF : x=260–740 (rouge, `stroke="#ef4444"`)
- Zone app : x=740–1000 (vert, `stroke="#22c55e"`)

**Composants (positions mesurées dans le code) :**

| Élément | Repère SVG |
|---------|-----------|
| Runner laptop (face avant) | `<rect x="78" y="145" width="100" height="75">` |
| WAF face avant | `<rect x="400" y="96" width="160" height="184" id="waf-face">` |
| WAF face supérieure (iso) | `<polygon points="400,96 560,96 600,65 440,65">` |
| WAF face droite (iso) | `<polygon points="560,96 600,65 600,280 560,280">` |
| Bouclier WAF | `<path d="M480,172 L458,181 ... Z" id="waf-shield-path">` |
| Cible face avant | `<rect x="800" y="120" width="100" height="135" id="target-body">` |
| Canal requête (Runner→WAF) | `<rect x="195" y="136" width="210" height="34">` |
| Canal réponse (WAF→Runner) | `<rect x="195" y="174" width="210" height="34">` |
| Canal forward (WAF→Cible) | `<rect x="600" y="136" width="190" height="34">` |
| Canal retour (Cible→WAF) | `<rect x="600" y="174" width="190" height="34">` |
| Corridor bloqué | `<g id="g-blocked-corridor" opacity="0">` → `<rect x="600" y="128" width="190" height="80">` |
| Barrière ✕ | `<g id="g-barrier" opacity="0">` → `<rect x="560" y="100" width="14" height="184">` |

**Paquets HTTP (180×52px, initialement opacity:0) :**

| ID | Position initiale (SVG transform) |
|----|----------------------------------|
| `pkt-req` | `translate(195px, 127px)` |
| `pkt-resp-wr` | `translate(210px, 161px)` |
| `pkt-fwd` | `translate(595px, 127px)` |
| `pkt-resp-tr` | `translate(600px, 161px)` |

**Callout labels permanents (toujours visibles, mis à jour par `updateTopo()`) :**

| ID | Rôle | Position SVG |
|----|------|-------------|
| `ch-req-callout` | Label requête sur canal bleu | x=208, y=107, w=168, h=30 |
| `cl-meth` | Méthode HTTP (ex. GET) | text dans `ch-req-callout` |
| `cl-uri` | URI tronquée à 22 chars | text dans `ch-req-callout` |
| `ch-resp-callout` | Label réponse sur canal rouge | x=208, y=176, w=158, h=30 |
| `cl-code` | Code HTTP (ex. 403) | text dans `ch-resp-callout` |
| `cl-rlabel` | Label (ex. Forbidden) | text dans `ch-resp-callout` |
| `cl-resp-bg` | Border couleur réponse | rect dans `ch-resp-callout` |
| `cl-resp-accent` | Strip gauche couleur | rect dans `ch-resp-callout` |
| `cl-resp-arr` | Flèche directionnelle | polygon dans `ch-resp-callout` |

**IDs SVG contrôlés par JS (liste complète) :**

```
waf-face, waf-shield-path, waf-shield-icon, waf-dec-bg, waf-dec-txt,
waf-halo, waf-score-fill, waf-score-txt, waf-led-status, waf-led-lbl,
waf-led-cpu (← animé par gotoStep), waf-inspect-ring,
scan1, scan2, scan3,
target-state-txt, target-body, target-halo, target-badge-txt, target-badge-bg,
t-led1, t-led2, t-led3, t-led4,
r-screen, r-screen2, r-method-badge, r-led,
pkt-req-meth, pkt-req-uri, pkt-wr-code, pkt-wr-label, pkt-fwd-meth, pkt-fwd-uri,
pkt-tr-code, pkt-block-stamp,
g-blocked-corridor, g-barrier,
ctx-method, ctx-uri, ctx-verdict, ctx-rule, ctx-score, ctx-http, ctx-target, ctx-step-val
```

---

## Architecture JavaScript

### Design tokens
```js
const COLOR = { blue:'#3b82f6', red:'#ef4444', green:'#22c55e', amber:'#f59e0b', gray:'#64748b' }
```

### STATES — 4 objets (clés : `allowed`, `detected`, `blocked`, `unknown`)

Champs de chaque état (tous présents, tous requis) :

```js
{
  color, label, http,          // couleur accent, label UI, code HTTP affiché
  rule, score, scoreMax,       // règle ID ou '—', score numérique, max (5)
  method, uri,                 // méthode et URI de la requête
  explain, icon,               // texte explication inspector, emoji icône
  waf: { mode, decision, score, threshold, rules: [{id,desc,sev,pts,match,ref}] },
  req: { method, uri, host, campaign, scenario },
  target: { reached, conf },   // OBJET — NE JAMAIS passer à setText() directement
  resp: { code, source, sourceConf },
  ledStatus, ledColor,
  shieldIcon, shieldStroke, shieldFill, haloFill,
  decBorderColor, decTextColor, decBg, decText,
  ruleId, ruleDesc, ruleDescSev,
  scoreColor, scoreFillWidth,  // scoreFillWidth défini mais non utilisé (calcul dynamique)
  targetTxt,                   // ← STRING d'affichage pour la cible (utiliser ceci, pas s.target)
  targetColor, targetHaloFill,
  targetBadgeTxt, targetBadgeBorder,
  channelBlocked,              // boolean — contrôle corridor hachuré et barrière
}
```

**Point critique : `s.target` est un objet `{reached, conf}`.** Passer `s.target` à `setText()` produit "[object Object]". Toujours utiliser `s.targetTxt` pour l'affichage.

**Ce bug existe dans `d4-c1-vectorielle-professionnelle.html`** à la ligne qui appelle `setText('kpi-target', s.target)`. Il n'existe PAS dans D5 (utilise `s.targetTxt` partout).

### REPLAY_STEPS — 4 × N étapes

- `blocked` : 7 étapes
- `allowed` : 7 étapes
- `detected` : 7 étapes
- `unknown` : 3 étapes

Format d'une étape :
```js
{
  desc,                            // description texte de l'étape
  pktReq:   { x, y, op },         // position et opacité du paquet requête
  pktRespWr:{ x, y, op },         // paquet réponse WAF→Runner
  pktFwd:   { x, y, op },         // paquet forward WAF→Cible
  pktRespTr:{ x, y, op },         // paquet réponse Cible→Runner
  barrier,                         // opacité barrière ✕ (0 ou 1)
  ring,                            // opacité inspection ring WAF
  scans,                           // opacité des 3 scan lines
  stamp,                           // opacité BLOQUÉ stamp sur paquet
  corridor,                        // opacité corridor hachuré (cumul avec channelBlocked)
  ledWaf,                          // couleur led-cpu du WAF (animée par étape)
  r2,                              // texte r-screen2 (← 403 Forbidden, etc.)
}
```

Remarque : si `x` est `undefined` dans une sous-clé, `gotoStep()` ne repositionne pas le paquet (préserve la position courante).

### TL_DATA — events par état pour la timeline

```js
const LANE_Y = [45, 106, 167]  // y-centers des 3 couloirs (Runner, WAF, Cible)
// Chaque event : { lane:0|1|2, x, label, icon, color, step, decision? }
```

### Fonctions principales

| Fonction | Rôle |
|---------|------|
| `setState(key)` | Charge un état : updateTopo + renderTimeline + renderSummary + renderDetail + buildReplayBar |
| `updateTopo(key)` | Met à jour tous les IDs SVG du topologie et la barre contexte |
| `gotoStep(n)` | Applique une étape REPLAY_STEPS (positions, opacités, LEDs) |
| `renderTimeline(key)` | Injecte les events dans `#tl-events` via innerHTML |
| `highlightTlEvent(step)` | Éclaire les events ≤ step, grise les suivants |
| `renderSummary(key)` | Met à jour verdict-badge, score gauge, rule chip |
| `renderDetail(key)` | Remplit les 5 panes inspector avec innerHTML |
| `buildReplayBar(key)` | Crée dynamiquement les `.rb-marker` et `.rb-step-label` |
| `updateReplayUI()` | Met à jour progress-line, step-num, markers actifs/passés |
| `replayReset()` | Remet les paquets à leurs positions initiales, barrière selon `channelBlocked` |
| `replayToggle()` | Lance/arrête `setInterval(gotoStep, SPEED)` |
| `rbTrackClick(e)` | Click sur la track → `gotoStep` au step le plus proche |
| `selectNode(id)` | Drop-shadow sur g-runner/g-waf/g-target, switch onglet inspector |
| `switchTab(t)` | Active un onglet navigation (placeholder — seul Investigation est implémenté) |
| `switchDetail(t)` | Active un onglet inspector |

**Boot :** `setState('blocked')` — l'état initial est "bloqué".

---

## Autres fichiers LOT-01

| Fichier | Description |
|---------|------------|
| `docs/archives/2026-12-12/mockups/d4-c1-vectorielle-professionnelle.html` | Topologie C1 retenue (D4) — paquets 180×52px. Bug [object Object] ligne ~718 |
| `docs/archives/2026-12-12/mockups/d4-c2-semi-isometrique.html` | Variante D4 non retenue |
| `docs/archives/2026-12-12/mockups/d4-c3-packet-intelligence.html` | Variante D4 non retenue |
| `docs/archives/2026-12-12/mockups/d4-gallery.html` | Galerie comparaison côte à côte des 3 variantes D4 |
| `docs/archives/2026-12-12/preuves/T-01-H-20261212-d5.txt` | Preuve d'implémentation D5, contrôles effectués, écarts résiduels |
| `handoffs/2026-12-12-1556-handoff.md` | Handoff de session pour reprise en nouvelle conversation |

---

## Points non vérifiables par lecture de code

Les éléments suivants **ne peuvent pas être vérifiés** par lecture statique du fichier. Ils nécessitent un rendu navigateur :

1. **Fidélité graphique vs référence** — le code est lisible mais le rendu SVG (glow, halos, superpositions) n'est vérifiable qu'en navigateur. La passe Codex doit améliorer ce point.
2. **Comportement des transitions CSS** (`transition: transform 0.6s ease, opacity 0.3s ease`) — confirmé dans le code, fluidité non mesurée.
3. **Rendu `color-mix(in srgb,...)`** dans les state-btn et verdict-badge — requiert un navigateur moderne (Chrome 111+, Firefox 113+).
4. **Chargement `prefers-reduced-motion`** — présent dans le CSS (`*{transition:none!important}`), non testé.
5. **Positionnement précis des callout labels** (`ch-req-callout` et `ch-resp-callout`) — les coordonnées sont dans le code, le rendu final dépend du rapport d'aspect du viewport.

---

## Ce qui reste à faire

1. Intégrer / évaluer les corrections Codex sur D5 (topologie SVG)
2. Valider D5 visuellement contre la référence (ouvrir dans navigateur)
3. Corriger le bug [object Object] dans `d4-c1-vectorielle-professionnelle.html`
4. Décider avec l'utilisateur de la suite LOT-01 : intégration dans le composant React `RequestJourney` (accord requis)
