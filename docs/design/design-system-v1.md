# Design System V1 — WAF Playground

**Version :** 1.0
**Thème :** Sombre uniquement (D-22)
**Stack :** React 19 + TypeScript 7 + Tailwind CSS 4 + shadcn/ui + Lucide React
**Contrainte :** 100 % offline — aucun CDN, polices system-ui (voir section 2)

---

## 1. Palette de couleurs

Les tokens sont déclarés dans `src/frontend/src/index.css` via `@theme`. Usage dans le JSX : `var(--color-*)` en valeur arbitraire Tailwind (ex. `text-[var(--color-text-primary)]`) ou classes Tailwind standard pour les teintes de fond/bordure.

### 1.1 Couleurs de fond et surface

| Rôle | Valeur hex | CSS custom property | Usage |
|---|---|---|---|
| Fond principal | `#0f1117` | `--color-bg-primary` | Fond de page, layout root |
| Surface | `#1a1f2e` | `--color-bg-surface` | Cards, panneaux, sidebars |
| Surface élevée | `#232a3b` | `--color-bg-elevated` | Menus flottants, tooltips, dropdowns |
| Bordure | `#2d3748` | `--color-border` | Séparations, outlines, inputs |
| Bordure subtile | `#1e2535` | `--color-border-subtle` | Séparations internes de faible contraste |

### 1.2 Couleurs de texte

| Rôle | Valeur hex | CSS custom property | Usage |
|---|---|---|---|
| Texte principal | `#e2e8f0` | `--color-text-primary` | Corps de texte, labels |
| Texte secondaire | `#94a3b8` | `--color-text-secondary` | Méta-données, placeholders, légendes |
| Texte désactivé | `#4b5563` | `--color-text-disabled` | Éléments non interactifs, champs désactivés |

### 1.3 Couleurs d'accent

| Rôle | Valeur hex | CSS custom property | Usage |
|---|---|---|---|
| Accent principal | `#06b6d4` | `--color-accent` | Actions primaires, liens, focus ring |
| Accent hover | `#0891b2` | `--color-accent-hover` | État hover des éléments d'accent |
| Accent alternatif | `#818cf8` | `--color-accent-alt` | Éléments secondaires, tags, highlights |

### 1.4 Couleurs de sévérité

Ces couleurs correspondent aux niveaux OWASP/CVSSv3. Elles ne doivent **jamais** être utilisées seules pour transmettre une information : toujours associer couleur + libellé + pictogramme (voir `SeverityBadge`).

| Niveau | Valeur hex | CSS custom property | Usage |
|---|---|---|---|
| Critique | `#ef4444` | `--color-sev-critical` | CVSSv3 ≥ 9.0, blocage, FAIL isolation |
| Haute | `#f97316` | `--color-sev-high` | CVSSv3 7.0–8.9, INDÉTERMINÉ isolation |
| Moyenne | `#eab308` | `--color-sev-medium` | CVSSv3 4.0–6.9 |
| Basse | `#3b82f6` | `--color-sev-low` | CVSSv3 0.1–3.9 |
| Info | `#6b7280` | `--color-sev-info` | Informationnel, sans sévérité |
| OK / PASS | `#22c55e` | `--color-sev-ok` | Test passé, règle active, isolation PASS |
| Inconnu | `#6b7280` | `--color-sev-unknown` | Valeur non disponible ou non mesurée |
| Bloqué | `#a855f7` | `--color-sev-blocked` | Isolation non-PASS, campagne désactivée |

> **Règle d'extension :** toute couleur personnalisée doit être déclarée dans `src/frontend/src/index.css` via le bloc `@theme` avec un nom sémantique (`--color-*`). L'écriture de valeurs hex directement dans le JSX (ex. `className="text-[#ef4444]"`) est **interdite** : utiliser `text-[var(--color-sev-critical)]` ou une classe Tailwind standard.

---

## 2. Typographie

### 2.1 Polices

Les polices sont déclarées dans `src/frontend/src/index.css` via `@theme`. Aucune requête réseau externe n'est autorisée (contrainte offline D-21).

| Rôle | Pile de polices | CSS custom property |
|---|---|---|
| Sans-serif (interface) | `'Inter Variable', 'Inter', system-ui, sans-serif` | `--font-sans` |
| Monospace (code, logs) | `'JetBrains Mono', 'Fira Code', monospace` | `--font-mono` |

Déclaration effective dans `src/frontend/src/index.css` :

```css
@theme {
  --font-sans: 'Inter Variable', 'Inter', system-ui, sans-serif;
  --font-mono: 'JetBrains Mono', 'Fira Code', monospace;
}
```

**État en V1 :** aucun fichier de police n'est installé dans `src/frontend/public/fonts/`. Le navigateur utilise la pile de repli (`system-ui`, `monospace`). L'intégration de fichiers WOFF2 locaux (Inter Variable, JetBrains Mono) est différée à post-V1 — elle n'est pas un critère de sortie LOT-01.

### 2.2 Échelle typographique

La taille de base du document est **14 px** (`html, body { font-size: 14px }` dans `index.css`). Les tokens Tailwind ci-dessous s'appliquent relativement à cette base.

| Token Tailwind | Taille | Poids | Usage |
|---|---|---|---|
| `text-xs` | 12 px | 400 | Méta-données, timestamps, légendes |
| `text-sm` | 14 px | 400 | Corps secondaire, labels de formulaire |
| `text-base` | 14 px (= base) | 400 | Corps principal (rem = 1 × 14 px) |
| `text-lg` | 18 px | 500 | Titres de section |
| `text-xl` | 20 px | 600 | Titres de page (h2) |
| `text-2xl` | 24 px | 700 | Titre principal de page (h1) |
| `text-3xl` | 30 px | 700 | Métriques clés (MetricCard) |
| `font-mono text-sm` | 14 px | 400 | Code inline, valeurs HTTP |
| `font-mono text-xs` | 12 px | 400 | Logs, payloads bruts |

---

## 3. Espacement

Base : **4 px**. Tout l'espacement utilise le système Tailwind (multiples de 4 px).

| Token Tailwind | Valeur | Usage type |
|---|---|---|
| `p-1` / `m-1` | 4 px | Espacement interne serré (badges, chips) |
| `p-2` / `m-2` | 8 px | Padding compact (boutons petits, cellules) |
| `p-3` / `m-3` | 12 px | Padding bouton standard |
| `p-4` / `m-4` | 16 px | Padding card, section interne |
| `p-6` / `m-6` | 24 px | Padding page, espacement entre cards |
| `p-8` / `m-8` | 32 px | Marges de layout |
| `gap-2` | 8 px | Espacement entre éléments d'une row |
| `gap-4` | 16 px | Espacement entre cards |
| `gap-6` | 24 px | Espacement entre sections |

---

## 4. Icônes

**Bibliothèque :** Lucide React (licence ISC, tree-shakeable, aucun import global).

```tsx
// Import unitaire obligatoire
import { ShieldAlert } from 'lucide-react'
```

### 4.1 Usage par catégorie

| Catégorie | Icônes recommandées | Exemples d'usage |
|---|---|---|
| État | `CheckCircle`, `XCircle`, `AlertCircle`, `HelpCircle`, `Loader2` | PASS, FAIL, avertissement, inconnu, chargement |
| Sévérité | `Flame`, `AlertTriangle`, `Info`, `Zap`, `Shield` | Critique, Haute, Moyenne, Basse, OK |
| Navigation | `LayoutDashboard`, `Settings`, `ChevronLeft`, `ChevronRight`, `Menu` | Sidebar, collapse, breadcrumb |
| Action | `Play`, `Pause`, `StopCircle`, `Download`, `Upload`, `Copy`, `Trash2` | Lancer campagne, exporter, copier payload |
| Données | `BarChart2`, `Activity`, `Database`, `FileText`, `Terminal` | Métriques, logs, rapports |
| Réseau | `Globe`, `Server`, `Cpu`, `Network` | WAF engine, cible, runner |

### 4.2 Règles d'utilisation

- Taille par défaut : `size={16}` (inline), `size={20}` (actions), `size={24}` (vides d'état).
- Toute icône utilisée seule (sans libellé visible) porte un `aria-label` ou est enveloppée dans un `<span aria-hidden="true">` avec le libellé adjacent visible pour les lecteurs d'écran.
- Les icônes de sévérité ne sont jamais l'unique vecteur d'information : elles accompagnent toujours le libellé textuel.

---

## 5. Composants fondamentaux

### 5.1 SeverityBadge

Affiche le niveau de sévérité avec 3 signaux simultanés : couleur de fond, libellé texte, pictogramme. L'information n'est **jamais** transmise par la couleur seule.

**7 niveaux :** Critique / Haute / Moyenne / Basse / Info / OK / Inconnu

```tsx
type SeverityLevel = 'critical' | 'high' | 'medium' | 'low' | 'info' | 'ok' | 'unknown'

interface SeverityBadgeProps {
  level: SeverityLevel
  size?: 'sm' | 'md'       // défaut : 'md'
  showIcon?: boolean        // défaut : true
  showLabel?: boolean       // défaut : true
}
```

Mappage des niveaux :

| Niveau | Libellé FR | Couleur Tailwind | Icône Lucide |
|---|---|---|---|
| `critical` | Critique | `bg-red-500/20 text-red-400 border-red-500/30` | `Flame` |
| `high` | Haute | `bg-orange-500/20 text-orange-400 border-orange-500/30` | `AlertTriangle` |
| `medium` | Moyenne | `bg-yellow-500/20 text-yellow-400 border-yellow-500/30` | `AlertCircle` |
| `low` | Basse | `bg-blue-500/20 text-blue-400 border-blue-500/30` | `Info` |
| `info` | Info | `bg-slate-500/20 text-slate-400 border-slate-500/30` | `Info` |
| `ok` | OK | `bg-green-500/20 text-green-400 border-green-500/30` | `CheckCircle` |
| `unknown` | Inconnu | `bg-gray-500/20 text-gray-400 border-gray-500/30` | `HelpCircle` |

Chemin : `src/frontend/src/components/app/SeverityBadge.tsx`

---

### 5.2 IsolationStatus

Affiche l'état du check d'isolation de la VM (résultat de `check_isolation_vm`).

**3 états :** PASS / FAIL / INDÉTERMINÉ

```tsx
type IsolationState = 'pass' | 'fail' | 'indeterminate'

interface IsolationStatusProps {
  state: IsolationState
  returnCode?: number       // code retour brut, affiché en tooltip
  compact?: boolean         // défaut : false
}
```

| État | Libellé | Couleur | Icône |
|---|---|---|---|
| `pass` | PASS | `text-green-400` | `ShieldCheck` |
| `fail` | FAIL | `text-red-400` | `ShieldX` |
| `indeterminate` | INDÉTERMINÉ | `text-gray-400` | `ShieldQuestion` |

Chemin : `src/frontend/src/components/app/IsolationStatus.tsx`

---

### 5.3 MetricCard

Card affichant 1 métrique clé avec label, valeur principale, variation optionnelle et unité.

```tsx
interface MetricCardProps {
  label: string
  value: number | string | null    // null → affiche UnknownIndicator
  unit?: string
  delta?: number                   // variation signée (ex. +3, -12)
  deltaLabel?: string
  icon?: LucideIcon
  severity?: SeverityLevel         // colore la bordure gauche
  loading?: boolean
}
```

Chemin : `src/frontend/src/components/app/MetricCard.tsx`

---

### 5.4 EmptyState

Affiché quand une liste ou un jeu de données est vide (aucune donnée, aucun résultat).

```tsx
interface EmptyStateProps {
  title: string
  description?: string
  icon?: LucideIcon               // défaut : Inbox
  action?: {
    label: string
    onClick: () => void
  }
}
```

Chemin : `src/frontend/src/components/app/EmptyState.tsx`

---

### 5.5 LoadingState

Remplace le contenu pendant un chargement. Utilise des skeletons Tailwind animés (`animate-pulse`).

```tsx
interface LoadingStateProps {
  variant?: 'table' | 'cards' | 'chart' | 'full'  // défaut : 'full'
  rows?: number                                     // défaut : 5, pour variant 'table'
  message?: string                                  // optionnel, affiché sous le skeleton
}
```

Respect de `prefers-reduced-motion` : si activé, remplace `animate-pulse` par un indicateur statique avec le texte « Chargement... ».

Chemin : `src/frontend/src/components/app/LoadingState.tsx`

---

### 5.6 UnknownIndicator

Affiche explicitement une valeur non disponible. **Interdiction absolue** de masquer ou d'omettre une valeur inconnue. Toute valeur `null`, `undefined` ou hors plage doit passer par ce composant.

```tsx
interface UnknownIndicatorProps {
  mode?: 'dash' | 'label'   // défaut : 'dash' → affiche "—", 'label' → affiche "Inconnu"
  tooltip?: string           // ex. "Donnée non disponible pour cette campagne"
  inline?: boolean           // défaut : true
}
```

Chemin : `src/frontend/src/components/app/UnknownIndicator.tsx`

---

### 5.7 BlockingBanner

Bandeau affiché en haut de page quand `check_isolation_vm ≠ 0`. La navigation reste accessible, mais les actions de lancement sont désactivées.

```tsx
interface BlockingBannerProps {
  message: string            // message obligatoire, fourni par le composant parent
  detail?: string            // ligne de détail optionnelle (code retour, contexte)
}
```

Affichage : fond `bg-red-950/60 border-red-700/60`, icône `ShieldX` rouge, message en gras. Non dismissible — affiché tant que l'isolation est non-PASS. Les messages distincts par état sont fournis par l'appelant :
- FAIL : « Isolation VM échouée (code 1) — lancement désactivé. »
- INDÉTERMINÉ : « Isolation VM indéterminée — lancement désactivé par précaution. »

Chemin : `src/frontend/src/components/app/BlockingBanner.tsx`

---

## 6. États applicatifs

Chaque page et composant de liste gère l'intégralité de ces états. Aucun état ne peut être omis.

| État | Déclencheur | Rendu |
|---|---|---|
| Normal | Données disponibles | Contenu standard |
| Chargement | Requête API en cours | `LoadingState` avec skeleton adapté au variant |
| Vide | Réponse API vide (`[]`) | `EmptyState` avec message contextuel |
| Erreur | Échec réseau / API ≥ 400 | Card rouge avec message d'erreur et bouton « Réessayer » |
| Bloqué | `check_isolation_vm ≠ 0` | `BlockingBanner` en haut de page, actions désactivées |
| Indisponible | Service backend hors ligne | Bannière distincte de l'erreur : « Service indisponible » |

---

## 7. Accessibilité

**Niveau cible :** WCAG 2.1 AA minimum.

### 7.1 Règles obligatoires

- **Contraste :** ratio minimum 4.5:1 pour le texte normal, 3:1 pour le texte large (≥ 18 px bold ou ≥ 24 px regular).
- **Couleur seule :** toute information transmise par la couleur l'est aussi par un libellé texte ou une icône avec `aria-label`. Les `SeverityBadge` satisfont cette règle par construction.
- **Focus visible :** `focus-visible:ring-2 focus-visible:ring-cyan-500` sur tout élément interactif. Ne jamais supprimer `outline` sans ring de remplacement.
- **Navigation clavier :** ordre de tabulation logique (top→bottom, left→right). Les modales piègent le focus (`focus-trap`). La sidebar peut être fermée avec `Escape`.
- **`aria-label` :** obligatoire sur toute icône sans libellé textuel adjacent visible.
- **Rôles ARIA :** utiliser les rôles natifs HTML5 en priorité (`<button>`, `<nav>`, `<main>`, `<aside>`). N'ajouter `role=` que si nécessaire.
- **`prefers-reduced-motion` :** les animations (`animate-pulse`, transitions) sont désactivées ou réduites si la préférence est active. Utiliser `motion-safe:` et `motion-reduce:` via Tailwind.
- **Textes alternatifs :** tout graphique ECharts expose un résumé textuel via `aria-label` sur son container.

### 7.2 Vérification

Chaque nouveau composant est testé manuellement avec un lecteur d'écran (NVDA ou Orca) avant merge. Le composant `SeverityBadge` est le composant de référence pour valider la double information couleur + texte.

---

## 8. Règles de non-dérogation

Ces règles s'appliquent à tout le codebase frontend. Elles ne peuvent pas être levées sans modification explicite de ce document.

| Règle | Raison |
|---|---|
| Jamais de CDN | Contrainte offline (D-22) : l'application doit fonctionner sans connexion internet |
| Jamais de valeur hex dans le JSX | Maintenabilité : toute couleur passe par `--color-*` dans `index.css` ou par une classe Tailwind standard |
| Jamais masquer une valeur inconnue | Honnêteté de l'interface : un `null` masqué induit en erreur l'utilisateur |
| Jamais couleur seule pour une information | Accessibilité WCAG AA : les daltoniens doivent avoir accès à la même information |
| `SeverityBadge` sur toutes les sévérités | Cohérence visuelle et sémantique dans toute l'application |
| `UnknownIndicator` sur tout `null` / `undefined` | Interdit d'afficher une chaîne vide ou de ne rien afficher |

## Prévisualisation Cyber Investigation Studio D5

La prévisualisation propose des tokens CSS spécifiques aux surfaces bleu nuit, à la lisibilité des flux HTTP et à la distinction entre verdict, sévérité et confiance. Leur mise en commun avec les autres écrans pourra être évaluée après la revue humaine. Le Studio cible WCAG 2.2 AA applicable. [Tokens, comportements et preuves D5](studio-d5.md)
