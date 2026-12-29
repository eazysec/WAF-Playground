# LOT-01 — UX/UI, design system et skeleton frontend

**Statut :** CLÔTURÉ — C-01 accordé 11/12/2026. (Mise à jour rétroactive 2026-12-29 — README resté au statut "Implémentation en cours" par oubli.)
**Fonctionnalités introduites :** Design system, squelette frontend, router, composants de base
**Décisions applicables :** D-20, D-21, D-22, D-23, D-24, D-25
**Dépendances :** LOT-00 terminé (accord de principe 11/12/2026)
**Bloquant pour :** LOT-07 (frontend fonctionnel)

---

## Objectif

Produire le design system, les wireframes, les maquettes visuelles et le skeleton frontend du WAF Playground, et obtenir la validation humaine de tous les livrables de conception avant tout développement fonctionnel.

---

## Périmètre

**Dans le périmètre :**
- Validation de la stack technologique frontend offline (T-01-A)
- Design system documenté : palette, typographie, icônes, composants, états, sévérités, accessibilité (T-01-B)
- Architecture de navigation V1 : écrans, routes, inventaire composants (T-01-C)
- Wireframes textuels pour les 13 écrans V1 (T-01-D)
- Maquettes HTML statiques pour les 5 écrans prioritaires (T-01-E)
- Skeleton React : projet Vite initialisé, toutes routes stubées, composants fondamentaux (T-01-F)
- Prototype `RequestJourney` avec React Flow (T-01-G)
- Parcours utilisateur V1 formalisés (T-01-H)
- Validation humaine de tous les livrables de conception (T-01-I)

**Hors périmètre :**
- Pages React fonctionnelles (LOT-07)
- Thème clair (V2 — D-22)
- Authentification / rôles (post-V1 — D-25)
- PDF export (V2)
- Monaco fonctionnel Rule Lab (LOT-08)
- Packs communautaires, gamification (V2)
- Multi-agent UI (V3)

---

## Décisions applicables

| ID | Décision |
|---|---|
| D-20 | LOT-01 inclut skeleton React (routes stubées, composants fondamentaux, smoke tests). Développement fonctionnel en LOT-07. |
| D-21 | Maquettes au format HTML statique (offline, versionnable git). |
| D-22 | Thème sombre uniquement en V1. |
| D-23 | React Flow retenu pour RequestJourney, à confirmer offline en T-01-G. |
| D-24 | Port dev : 5173 (Vite défaut). Port production : à définir LOT-02. |
| D-25 | Pas d'authentification en V1. Lab local mono-utilisateur. |

---

## Stack technologique validée (D-20, UX-007)

| Outil | Version | Licence | Rôle |
|---|---|---|---|
| React | 18.x | MIT | Framework UI |
| TypeScript | 5.x | Apache 2.0 | Typage statique |
| Vite | 5.x | MIT | Build tool + dev server |
| Tailwind CSS | 3.x | MIT | Styles utilitaires |
| shadcn/ui | latest | MIT | Composants (copiés localement) |
| Lucide React | latest | ISC | Icônes |
| ECharts | 5.x | Apache 2.0 | Graphiques (préféré à Recharts) |
| React Flow | 11.x | MIT | Trajet interactif RequestJourney |
| Monaco Editor | latest | MIT | Éditeur règles Rule Lab (lazy-loaded) |
| React Router | 6.x | MIT | Routing |
| Playwright | 1.x | Apache 2.0 | Tests E2E |
| Vitest | 1.x | MIT | Tests unitaires |
| Testing Library | latest | MIT | Tests composants |

**Contrainte offline :** toutes les dépendances dans `node_modules`, aucun CDN, polices hébergées localement.

---

## Limites du TDD pour la conception graphique

Le cycle RED/GREEN/REFACTOR suppose un résultat binaire mesurable. La conception visuelle et UX ne produit pas ce type de résultat.

| Activité | TDD applicable | Alternative |
|---|---|---|
| Choix palette, typographie, layout | Non | Revue humaine (T-01-I) |
| Wireframes et maquettes | Non | Revue humaine avec critères explicites |
| Cohérence design system | Partiellement | Vérification token Tailwind, snapshots |
| Accessibilité (contraste, ARIA, focus) | Oui | axe-core via Playwright |
| Rendu composants React | Oui | Vitest + Testing Library |
| Routing et navigation | Oui | Playwright |
| États vides / erreur / chargement | Oui | Playwright |
| Bundle size | Oui | Vite bundle analyzer, seuils |

Les tâches de conception ont pour critère d'acceptation la revue humaine avec accord explicite. Les tâches de code suivent le TDD standard.

---

## Plan d'implémentation

### T-01-A — Validation stack offline

**Objectif :** confirmer que la stack complète fonctionne offline dans la VM.

**Actions :**
- Créer `src/frontend/` avec `npm create vite` (template react-ts)
- Installer toutes les dépendances (React, Tailwind, shadcn/ui, ECharts, React Flow, Monaco, Playwright, Vitest)
- Héberger localement Inter + JetBrains Mono dans `src/assets/fonts/`
- Transférer `node_modules` dans la VM, valider `npm ci --offline` et `vite build`
- Produire `docs/architecture/frontend-stack.md` : comparaison, justification, décision finale

**Tests RED/GREEN :**
- RED : `npm ci --offline` sans node_modules → échec attendu
- GREEN : après transfert bundle → PASS
- `grep -r "cdn\|unpkg\|jsdelivr\|fonts.google" src/frontend/` → 0 résultat
- `vite build` depuis la VM (sans internet) → PASS, bundle produit

**Preuve :** `docs/preuves/T-01-A-<date>.txt`

---

### T-01-B — Design system documenté

**Objectif :** palette, typographie, espacement, icônes, composants, états, sévérités, accessibilité.

**Actions :**
- Rédiger `docs/design/design-system-v1.md`
- Produire `src/frontend/tailwind.config.ts` avec tous les tokens custom

**Tests :**
- Revue humaine du document (T-01-I)
- Contraste WCAG AA vérifié mécaniquement pour chaque paire texte/fond (outil : script ou axe-core)
- Zéro valeur hexadécimale directe dans le code JSX (toutes les couleurs via tokens Tailwind)

**Preuve :** `docs/preuves/T-01-B-<date>.txt`

---

### T-01-C — Navigation, écrans, inventaire composants

**Objectif :** liste officielle des 13 écrans V1, routes, états possibles, règles d'accès, inventaire composants.

**Actions :**
- Rédiger `docs/design/navigation-v1.md`
- Rédiger `docs/design/component-inventory.md`
- Créer toutes les routes stubées dans `src/frontend/src/routes/`

**Tests :**
- Playwright : toutes les routes V1 retournent 200 avec contenu placeholder
- Playwright : navigation clavier Tab sur toutes les pages → focus visible
- Revue humaine navigation-v1.md (T-01-I)

**Preuve :** `docs/preuves/T-01-C-<date>.txt`

---

### T-01-D — Wireframes textuels — 13 écrans

**Objectif :** wireframes précis en Markdown pour chaque écran : zones layout, composants, états, navigation sortante.

**Livrables :** `docs/design/wireframes/{dashboard,campaigns,investigation,benchmark,events,live-monitor,waf-engines,scenarios,rule-lab,learning,reports,adapters,settings}.md`

**Critère :** revue humaine (T-01-I). Chaque wireframe couvre : layout, composants nommés, données fictives identifiées, états vide/chargement/erreur/bloqué, navigation sortante.

**Preuve :** `docs/preuves/T-01-D-<date>.txt`

---

### T-01-E — Maquettes HTML statiques — 5 écrans prioritaires

**Objectif :** maquettes visuelles haute fidélité pour Dashboard, Investigation, Benchmark, Events, Learning.

**Format :** HTML statique dans `docs/design/mockups/`. Lisible en `file://`. Données fictives marquées `<!-- FICTIF -->`. Aucun script externe, aucun CDN.

**Critère :** revue humaine (T-01-I).

**Preuve :** `docs/preuves/T-01-E-<date>.txt`

---

### T-01-F — Skeleton frontend fonctionnel

**Objectif :** projet React opérationnel avec composants fondamentaux et toutes routes stubées.

**Composants à produire :**
- `SeverityBadge` — badge texte + couleur + pictogramme pour chaque niveau
- `IsolationStatus` — PASS / FAIL bloquant / INDÉTERMINÉ
- `MetricCard` — valeur, label, tendance, dénominateur
- `EmptyState` — icône, texte, action suggérée
- `LoadingState` — skeleton loaders
- `UnknownIndicator` — valeur inconnue jamais masquée
- `BlockingBanner` — bannière rouge bloquante isolation non-PASS

**Tests RED/GREEN :**
- RED : `SeverityBadge` sans prop `level` → erreur TypeScript
- GREEN : tous les niveaux rendus correctement
- Vitest : `IsolationStatus` FAIL affiche `BlockingBanner`
- Vitest : `UnknownIndicator` ne masque jamais la valeur
- Playwright : navigation complète toutes routes, 0 erreur console
- Playwright : navigation clavier focus visible sur toutes pages
- axe-core : 0 violation critique accessibilité
- Bundle size hors Monaco < 1 Mo

**Preuve :** `docs/preuves/T-01-F-<date>.txt`

---

### T-01-G — Prototype RequestJourney

**Objectif :** prototype React Flow du trajet animé runner → WAF → cible (UX-004), données fictives statiques.

**Tests :**
- Vitest : nœuds runner / WAF / cible présents dans le rendu
- Vitest : nœud avec état BLOQUÉ a la classe CSS sévérité correcte
- Playwright : composant visible et interactif (clic nœud → détail)
- Playwright : nœuds focusables au clavier
- Validation offline React Flow dans la VM

**Preuve :** `docs/preuves/T-01-G-<date>.txt`

---

### T-01-H — Parcours utilisateur formalisés

**Objectif :** transformer USER-JOURNEYS.md en spécifications formelles avec préconditions, étapes, postconditions, états.

**Livrable :** `docs/design/user-journeys-v1.md` — PU-01 à PU-04 formalisés + catalogue états globaux.

**Critère :** revue humaine (T-01-I).

**Preuve :** `docs/preuves/T-01-H-<date>.txt`

---

### T-01-I — Validation humaine

**Critère bloquant pour C-01.** Revue humaine de : design system, navigation, wireframes 13 écrans, maquettes 5 écrans, prototype RequestJourney, parcours utilisateur, décisions D-20 à D-25.

---

## Critère de sortie C-01

### Bloc A — Critères obligatoires

| Critère | Statut requis |
|---|---|
| `npm ci --offline` PASS dans la VM | PASS |
| `vite build` sans réseau PASS dans la VM | PASS |
| `grep cdn/unpkg/jsdelivr/fonts.google src/frontend/` | 0 résultat |
| `frontend-stack.md` produit et justifié | PASS |
| Design system documenté et accepté (T-01-B) | Accord utilisateur |
| Navigation et inventaire écrans (T-01-C) | Accord utilisateur |
| Playwright : toutes routes V1 → 200, 0 erreur console | PASS |
| Wireframes 13 écrans (T-01-D) | Accord utilisateur |
| Maquettes HTML 5 écrans prioritaires (T-01-E) | Accord utilisateur |
| Vitest composants fondamentaux | PASS |
| axe-core : 0 violation critique accessibilité | PASS |
| Bundle size hors Monaco < 1 Mo | PASS |
| Prototype RequestJourney (T-01-G) | Accord utilisateur |
| Parcours utilisateur formalisés (T-01-H) | Accord utilisateur |
| `grep -r "virtualbox\|vboxmanage" src/` | 0 résultat |
| Données fictives identifiées dans maquettes | PASS |
| **Accord humain explicite** | Obligatoire avant LOT-02 |

---

## Risques résiduels

| Risque | Probabilité | Mitigation |
|---|---|---|
| Monaco trop lourd pour profil Minimal | Faible | Lazy loading + mesure bundle en T-01-A |
| React Flow incompatible offline | Faible | Validation explicite en T-01-G |
| Maquettes HTML insuffisamment expressives | Faible | Session revue synchrone si nécessaire |
| Accessibilité WCAG AA non atteignable thème sombre | Faible | Contraste vérifié dès T-01-B sur palette |

## Prévisualisation interactive D5 — extension approuvée du prototype T-01-G

L’accord de reprise autorise un Studio React distinct, alimenté exclusivement par des fixtures locales. La route historique, la référence PNG et les prototypes HTML restent disponibles pour comparaison. La prévisualisation associe topologie SVG/HTML, graphe causal sous React Flow, chronologie, inspecteur et rejeu visuel. L’intégration réelle aux données et les opérations sur les campagnes restent dans les lots définis par la roadmap.

La qualification ajoute à T-01-G la matrice des quatre résolutions et états, les variantes de blocage, la provenance des faits, les contrôles clavier et axe, le français et l’anglais, et les mesures comparatives sur l’hôte. Le contrôle effectif H-3 reste indéterminé et fait l’objet d’un suivi séparé. La qualification de la VM, la validation artistique T-01-I et toute décision de bascule restent à consigner séparément. [Design de la prévisualisation](../../../../../docs/design/studio-d5.md) · [Qualification Codex](../../../../../docs/preuves/reprise-lot-01-d5-20261212/README.md) · [Anomalie H-3](../../../security/H3-QUALIFICATION.md)
