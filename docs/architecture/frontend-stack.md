# Frontend stack — WAF Playground V1

**Produit :** LOT-01 · T-01-A
**Date :** 12/12/2026
**Environnement mesuré :** hôte Debian 13 (Bookworm), i7-1065G7
**Référence lockfile :** `src/frontend/package-lock.json`

---

## Versions réelles (lockfile) vs. versions documentées (LOT-01 README)

| Outil | Version installée | Version documentée | Licence | Rôle |
|---|---|---|---|---|
| React | 19.3.1 | 18.x | MIT | Framework UI |
| TypeScript | 7.0.2 | 5.x | Apache 2.0 | Typage statique |
| Vite | 8.4.2 | 5.x | MIT | Build tool + dev server |
| Tailwind CSS | 4.3.5 | 3.x | MIT | Styles utilitaires |
| shadcn/ui | (composants copiés localement) | latest | MIT | Composants UI |
| Lucide React | 1.89.0 | latest | ISC | Icônes |
| ECharts | 6.1.0 | 5.x | Apache 2.0 | Graphiques |
| @xyflow/react (React Flow) | 13.1.0 | 11.x | MIT | Graphe causal Investigation Studio |
| React Router DOM | 7.18.7 | 6.x | MIT | Routing |
| Playwright | 1.66.0 | 1.x | Apache 2.0 | Tests E2E |
| Vitest | 4.1.12 | 1.x | MIT | Tests unitaires |
| Testing Library | 16.x | latest | MIT | Tests composants |
| oxlint | 1.97.0 | — (non documenté) | MIT | Linter (ajout d'implémentation) |
| Monaco Editor | **ABSENT** | latest (lazy-load) | MIT | Éditeur règles Rule Lab |

**Toutes les versions installées sont supérieures aux versions documentées.** Les licences sont inchangées. Les divergences de version majeure (React 18→19, Vite 5→8, Tailwind 3→4, React Flow 11→13, React Router 6→7) sont le résultat de l'évolution des dépendances entre la rédaction des spécifications et l'initialisation du projet. Aucun changement de licence ni d'API incompatible bloquant n'a été identifié pour le périmètre LOT-01.

Monaco Editor n'est **pas installé** dans le lockfile. Son import lazy est prévu pour LOT-08 (Rule Lab). Son absence en V1 est conforme à la note de LOT-01 : "Monaco fonctionnel Rule Lab (LOT-08)".

---

## Contrainte offline

| Vérification | Résultat | Commande / méthode |
|---|---|---|
| Aucun CDN, unpkg, jsdelivr, fonts.google dans `src/frontend/src/` | **PASS** | `grep -r "cdn\|unpkg\|jsdelivr\|fonts.google" src/frontend/src/` → 0 résultat (mesuré 12/12/2026) |
| Polices | **system-ui** (aucune police externe hébergée) | Lecture CSS — `src/frontend/src/index.css` et `InvestigationStudio.css` |
| Monaco absent du bundle de production | **PASS** | Monaco non installé → aucun chunk Monaco dans `dist/` |
| Toutes dépendances dans `node_modules/` | **PASS** (hôte) | `npm ci --offline` : **NON_EXÉCUTÉ dans la VM** |
| `vite build` sans réseau | **PASS** (hôte, 1,80 s) | **NON_EXÉCUTÉ dans la VM** |

**Essais VM :** les 2 vérifications en italique requièrent le transfert du bundle offline vers la VM et l'exécution des commandes depuis la VM isolée. Ces essais sont différés à post-V1 (accord utilisateur 11/12/2026).

---

## Bundle de production (hôte, build 12/12/2026)

| Chunk | Minifié | Gzip |
|---|---:|---:|
| `index-*.js` (commun) | 572 kB | 188 kB |
| `InvestigationStudio-*.js` (chunk Studio) | 58 kB | 17 kB |
| `index-*.css` | 30 kB | 6 kB |
| `InvestigationStudio-*.css` | 30 kB | 8 kB |
| **Total JS+CSS minifié** | **690 kB** | — |

Critère C-01 "bundle size hors Monaco < 1 Mo" : **PASS** — 690 kB < 1 024 kB.

L'avertissement Vite `chunk > 500 kB` porte sur le chunk commun (572 kB). Il n'est pas un critère de sortie LOT-01. La séparation du chunk Studio est déjà effective. Un découpage dynamique plus fin est à étudier en LOT-07 si les mesures dans la VM le justifient.

---

## Choix justifiés

**React Flow / @xyflow/react** : retenu pour le graphe causal Investigation Studio (D-23). Validé offline dans le build de production. La topologie Runner→WAF→Cible utilise SVG/HTML pur (plus adapté à une scène fixe) ; React Flow est cantonné au graphe causal qui nécessite zoom et déplacement.

**oxlint** : linter Rust, remplace ESLint pour la vélocité sur 45 fichiers (55 ms). Ajout d'implémentation non documenté dans les spécifications — conforme à l'esprit "outillage moderne" de LOT-01, ne modifie pas le périmètre fonctionnel.

**Monaco absent** : conforme à D-20 (LOT-01 = skeleton, Rule Lab fonctionnel en LOT-08). L'import lazy est prévu ; l'absence de Monaco en V1 évite un chunk de ~2 Mo qui dépasserait le budget bundle.

**shadcn/ui** : composants copiés localement dans le code source, sans dépendance npm directe. Conforme à la contrainte offline (pas de CDN, pas de résolution réseau à l'exécution).

---

## État des essais non réalisés

| Essai | Raison | Lot cible |
|---|---|---|
| `npm ci --offline` dans la VM | VM de référence non atteinte pendant LOT-01 | Post-V1 (accord 11/12/2026) |
| `vite build` depuis la VM (sans réseau) | Idem | Post-V1 |
| Mesures CPU / mémoire / fluidité dans la VM | Idem | Post-V1 |
| Monaco lazy-load dans la VM | Monaco non installé en LOT-01 | LOT-08 |
