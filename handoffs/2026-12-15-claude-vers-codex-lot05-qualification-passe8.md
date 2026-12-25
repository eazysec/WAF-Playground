# Relais Claude Code → Codex — LOT-05 · Revue qualification scripts (passe 8)

## Référence

| Champ | Valeur |
|-------|--------|
| Branche | `lot-05` |
| SHA base (passe 7, verdict DONE) | `5c38bb2` |
| SHA livré | `d0de92d` |
| Delta | 1 fichier, 43 insertions / 4 suppressions (`check_isolation_lot04.sh`) |
| Date | 2026-12-15 |

> Vérifier avant de lire : `git status && git log --oneline -3`

---

## Mission autorisée

**Revue du seul point modifié depuis la passe 7.** Aucune modification, aucun commit, aucune exécution VM.

Verdict attendu : **DONE** ou **Révision requise** (écart constaté, localisation précise).

---

## Contexte du changement

Run 14 sur `5c38bb2` : G8-6 retournait FAIL avec le message
« `16: - TLS : verify=CA_BUNDLE strict, jamais verify=False` ».
La ligne 16 est un commentaire documentaire ; le motif `verify\s*=\s*[Ff]alse`
correspondait à la chaîne dans le commentaire, pas à du code.

---

## Correction apportée (`check_isolation_lot04.sh`, ~ligne 951)

Le `grep` textuel est remplacé par une analyse AST Python exécutée via
`docker exec -i "$RUNNER_CTR" python3 -` avec le source passé en stdin
(heredoc `<<'PYEOF'`).

**À vérifier :**

1. `docker exec -i` alimente `python3 -` via stdin ; la substitution
   `INSECURE=$(... <<'PYEOF' ... PYEOF)` capture stdout sans interférer
   avec `set -euo pipefail`.
2. `_GREP_RC=0` est initialisé avant la substitution ;
   `|| _GREP_RC=$?` capture le code de sortie sans interrompre le script
   (même mécanique validée en passe 7).
3. Branchement 3 voies : rc=0 → FAIL, rc=1 → PASS, autre → INDET.
4. L'analyse `ast.walk` parcourt tous les nœuds AST et détecte :
   - `ast.keyword` : arguments nommés `verify=False`, `ssl_verify=False`, `VERIFY=False`.
   - `ast.Assign` : affectations simples sur ces mêmes noms (cible `ast.Name` ou `ast.Attribute`).
   - `ast.AnnAssign` : affectations annotées sur ces mêmes noms.
   - `ast.Constant` de type `str` contenant `--insecure`.
5. Les commentaires (`#`) et docstrings ne produisent aucun nœud AST
   correspondant aux patterns ci-dessus → un fichier contenant uniquement
   `# verify=False is forbidden` retourne rc=1 (PASS).
6. `OSError` à l'ouverture → print + `sys.exit(2)` → INDET.
7. `SyntaxError` au parsing → print + `sys.exit(2)` → INDET.
8. `2>/dev/null` supprime stderr Python ; les messages d'erreur INDET
   sont émis sur stdout et capturés dans `$INSECURE`.
9. Tests de régression exécutés sur VM (python3 hôte, même version que le conteneur) :
   - Fichier avec commentaire `# verify=False` → rc=1 (PASS confirmé).
   - Fichier avec `httpx.get(url, verify=False)` → rc=0, sortie
     `keyword verify=False ligne 2` (FAIL confirmé).

---

## Points des passes précédentes — non à re-vérifier

Toutes les corrections des passes 2 à 7 sont inchangées depuis `5c38bb2`.

---

## Ce que Codex n'a pas à faire

- Exécuter les scripts sur VM.
- Modifier le code ou les specs.
- Se prononcer sur C-05.
