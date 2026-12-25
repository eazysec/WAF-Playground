# Relais Claude Code → Codex — LOT-05 · Revue qualification scripts (passe 9)

## Référence

| Champ | Valeur |
|-------|--------|
| Branche | `lot-05` |
| SHA base (passe 8, révision requise) | `d0de92d` |
| SHA livré | `80121d3` |
| Delta | 1 fichier, 9 insertions / 1 suppression (`check_isolation_lot04.sh`) |
| Date | 2026-12-15 |

> Vérifier avant de lire : `git status && git log --oneline -3`

---

## Mission autorisée

**Revue du seul point modifié depuis la passe 8.** Aucune modification, aucun commit, aucune exécution VM.

Verdict attendu : **DONE** ou **Révision requise** (écart constaté, localisation précise).

---

## Contexte du changement

Passe 8 : la recherche `--insecure` sur tous les `ast.Constant(str)` incluait
les docstrings, qui sont des nœuds `Expr(Constant(str))` dans l'AST.
Une docstring comme `"""Ne jamais passer --insecure."""` produisait un faux FAIL.

---

## Correction apportée (`check_isolation_lot04.sh`, ~ligne 965)

Ajout d'un premier passage `ast.walk` qui collecte les IDs Python (`id(node)`)
des constantes de docstring, avant le passage principal.

**À vérifier :**

1. La collecte cible exactement les premiers fils `Expr(Constant(str))` de
   `Module`, `FunctionDef`, `AsyncFunctionDef` et `ClassDef` — les 4 contextes
   où Python reconnaît une docstring. Aucun autre nœud n'est collecté.
2. Le test `--insecure` ajoute `and id(node) not in docstring_ids` :
   une docstring mentionnant `--insecure` est ignorée ; une constante dans
   tout autre contexte (liste d'arguments, valeur d'affectation, f-string
   littérale) reste détectée.
3. Les tests `verify=False` (keyword/assign/annassign) ne sont pas affectés
   par `docstring_ids` : ils portent sur la valeur `False`, pas sur une
   constante string.
4. `id(node)` est l'identité Python de l'objet en mémoire pendant
   l'exécution du script d'analyse ; les deux boucles opèrent sur le même
   objet `tree` sans recréer les nœuds entre les deux passes.
5. Tests de régression exécutés sur VM (python3 hôte) :
   - `"""Ne jamais passer --insecure."""` → rc=1 PASS, sortie vide.
   - `subprocess.run(["curl", "--insecure", ...])` → rc=0 FAIL,
     `constante --insecure ligne 2`.
   - `httpx.get(url, verify=False)` → rc=0 FAIL,
     `keyword verify=False ligne 2`.

---

## Points des passes précédentes — non à re-vérifier

Toutes les corrections des passes 2 à 8 sont inchangées depuis `d0de92d`.

---

## Ce que Codex n'a pas à faire

- Exécuter les scripts sur VM.
- Modifier le code ou les specs.
- Se prononcer sur C-05.
