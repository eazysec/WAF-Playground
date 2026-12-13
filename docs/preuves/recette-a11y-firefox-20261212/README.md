# Recette accessibilité — Firefox · Studio D5

12 décembre 2026 · LOT-01 · Firefox 162.0 (Playwright 1.66.0) · axe-core 4.10.3
Périmètre : violations WCAG AA, navigation clavier, zoom 200 %, langue. Rendu non modifié. Bascule non lancée.
Recette relancée le 12/12/2026 (session suivante) : 12/12 PASS, résultats identiques.

---

## Résultat global

**0 violation axe dans Firefox** — cohérent avec le résultat Chromium de la qualification Codex.
12 vérifications réussies. Script de recette : [`recette-firefox.mjs`](recette-firefox.mjs). Données brutes : [`firefox.json`](firefox.json).

---

## Vérifications automatisées (axe-core, Firefox 162)

| État / Vue | Violations | Incomplets (vérification manuelle) |
|---|---|---|
| Bloqué | 0 | color-contrast : 94 paires |
| Détecté | 0 | color-contrast : 100 paires |
| Autorisé | 0 | color-contrast : 90 paires |
| Inconnu | 0 | color-contrast : 69 paires |
| Graphe causal | 0 | color-contrast : 46 paires (aria-prohibited-attr : absent après correction Codex) |
| Chronologie | 0 | color-contrast : 54 paires |
| Preuves | 0 | color-contrast : 35 paires |

---

## Navigation clavier — Firefox

| Vérification | Résultat |
|---|---|
| Skip link premier tabbable | PASS |
| Skip link mène à `#d5-main` | PASS |
| ArrowRight avance d'une étape (pied de page) | PASS |
| Home revient à l'étape 1 | PASS |
| End va à la dernière étape | PASS |
| Entrée sur équipement WAF active l'onglet WAF | PASS |
| Reflow à 640 px (équivalent zoom 200 %) sans débordement | PASS |
| Passage FR → EN : `lang` et région inspecteur cohérents | PASS |
| 0 erreur JS / console | PASS |
| 0 requête sortante | PASS |

---

## Détail des items de vérification manuelle

### color-contrast (toutes vues)

Cause unique dans toutes les vues : axe ne peut pas calculer la couleur de fond effective quand l'arrière-plan est un dégradé CSS (`Element's background color could not be determined due to a background gradient`).

Les éléments concernés sont les textes et boutons de l'en-tête et de la navigation : `<strong>WAF Playground</strong>`, `<small>Cyber Investigation Studio</small>`, boutons de navigation, sélecteur FR/EN.

**Vérification manuelle requise.** Les tokens D5 définissent `--d5-text #f0f5ff` sur un fond dégradé entre `--d5-bg #05111e` et `--d5-panel #0a192a`. Ces 2 valeurs sont très sombres ; le ratio de contraste entre `#f0f5ff` et `#05111e` est estimé à environ 15,3:1 (seuil AA : 4,5:1 pour le texte normal, 3:1 pour le grand texte). La vérification doit porter sur les points les plus clairs du dégradé et sur l'élément `<small>` (corps ≤ 14 px, seuil 4,5:1). Un outil tel que les DevTools navigateur (compte-gouttes sur fond réel) ou un inspecteur de contraste peut mesurer la paire effective.

### aria-prohibited-attr (Graphe causal)

**Élément :** `.react-flow__panel .react-flow__controls` — `<div aria-label="Commandes du graphe">` (généré par React Flow).

**Statut axe :** `incomplete` (ni violation confirmée, ni conformité confirmée). axe ne peut pas déterminer le rôle calculé de ce `div`. Si le rôle effectif est `none` ou `presentation`, `aria-label` est interdit. Si le rôle est `toolbar` ou `group` (ou un rôle qui accepte `aria-label`), il est conforme.

**Vérification manuelle.** Inspecter dans les DevTools le rôle accessible de `.react-flow__controls` : outil Accessibilité de Firefox → propriété `role`. Si le rôle retourné est `toolbar` ou `group`, l'attribut est conforme et l'item peut être classé PASS. Si le rôle est `generic` ou `presentation`, l'`aria-label` n'est pas utile et la correction appartient à React Flow ou à un wrapper explicite.

---

## Ce qui reste NON_EXÉCUTÉ

| Point | Raison |
|---|---|
| Recette Orca (lecteur d'écran) | Requiert une session graphique interactive (GUI) |
| Parcours Tab complet (ordre de focus sur toute la page) | Test manuel séquentiel — non scriptable de façon fiable |
| Contrastes sur fond dégradé (paires exactes) | Mesure à faire dans les DevTools sur rendu réel |
| Rôle calculé de `.react-flow__controls` | Inspection DevTools Accessibilité |

---

## Comparaison Chromium / Firefox

Résultats identiques sur les points automatisés. Aucun écart de violation ni de navigation clavier détecté entre les 2 familles de navigateurs dans les parcours exercés.

## Vérification ciblée complémentaire

Firefox 162, 1366 × 768. Les couleurs de texte calculées ont été comparées au pixel de fond le plus lumineux de chaque zone, relevé sur une capture avec le texte rendu transparent. Titre **16,11:1**, sous-titre **12,04:1**, sélecteur FR/EN **14,19:1**. Les trois dépassent 4,5:1 dans cet état. Styles visuels préservés.

Le conteneur des commandes React Flow n’avait aucun rôle de groupe exposé. Le libellé du conteneur est désormais vide pour neutraliser le défaut de la bibliothèque. Firefox expose toujours trois boutons nommés. Le contrôle axe ciblé donne zéro violation et zéro résultat incomplet après correction. [Mesures et instantanés accessibles](verification-ciblee.json)
