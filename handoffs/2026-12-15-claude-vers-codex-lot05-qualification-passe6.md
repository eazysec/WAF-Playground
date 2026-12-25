# Relais Claude Code → Codex — LOT-05 · Revue qualification scripts (passe 6)

## Référence

| Champ | Valeur |
|-------|--------|
| Branche | `lot-05` |
| SHA base (passe 5, verdict DONE) | `139a895` |
| SHA livré | `5ee83b8` |
| Delta | 1 fichier, 21 insertions / 28 suppressions (`check_isolation_lot04.sh`) |
| Date | 2026-12-15 |

> Vérifier avant de lire : `git status && git log --oneline -3`

---

## Mission autorisée

**Revue du seul point modifié depuis la passe 5.** Aucune modification, aucun commit, aucune exécution VM.

Verdict attendu : **DONE** ou **Révision requise** (écart constaté, localisation précise).

---

## Contexte du changement

Run 13 (SHA `139a895`, 2026-12-15) : G8-6 retournait INDET avec le message
« runner.py introuvable — grep non exécutable ». Cause : le fichier runner est
embarqué dans l'image Docker à `/app/runner_lot05.py` (Dockerfile.lot05 ligne 37),
pas sur le système de fichiers hôte. La sonde cherchait un fichier hôte qui n'existe pas.

---

## Correction apportée (`check_isolation_lot04.sh`, ~ligne 936)

La sonde utilise désormais `docker exec "$RUNNER_CTR"` pour inspecter
`/app/runner_lot05.py` directement dans le conteneur runner déployé.
L'image (nom + id court sur 19 chars) est consignée dans le log via `docker inspect`.

**À vérifier :**
1. La sonde vérifie d'abord `docker exec "$RUNNER_CTR" test -f /app/runner_lot05.py` → INDET si absent.
2. Le grep s'exécute via `docker exec "$RUNNER_CTR" grep -nE "..."` sur `/app/runner_lot05.py`.
3. Le motif grep est identique à l'ancien : `--insecure|verify\s*=\s*[Ff]alse|ssl_verify\s*=\s*[Ff]alse|VERIFY\s*=\s*[Ff]alse`.
4. PASS si le grep ne trouve rien (aucune désactivation TLS) ; FAIL si une ligne correspond.
5. INDET si `$RUNNER_CTR` est vide ou si le fichier est absent, avec message distinct dans chaque cas.
6. L'image runner est consignée (deux appels `docker inspect`) sans conditionner le verdict.
7. Aucun accès au FS hôte pour localiser le fichier runner.

---

## Points des passes précédentes — non à re-vérifier

Toutes les corrections des passes 2 à 5 sont inchangées depuis `139a895`.

---

## Ce que Codex n'a pas à faire

- Exécuter les scripts sur VM.
- Modifier le code ou les specs.
- Se prononcer sur C-05.
