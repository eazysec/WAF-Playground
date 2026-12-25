# Relais Claude Code → Codex — LOT-05 · Revue qualification scripts (passe 5)

## Référence

| Champ | Valeur |
|-------|--------|
| Branche | `lot-05` |
| SHA base (passe 4, verdict Révision requise) | `61ef144` |
| SHA livré | `139a895` |
| Delta | 1 fichier, 14 insertions / 9 suppressions (`check_isolation_lot04.sh`) |
| Date | 2026-12-15 |

> Vérifier avant de lire : `git status && git log --oneline -3`

---

## Mission autorisée

**Revue du seul point bloquant de la passe 4.** Aucune modification, aucun commit, aucune exécution VM.

Verdict attendu : **DONE** (G10-5 conforme, run 13 autorisé) ou **Révision requise** (écart constaté).

---

## Rappel du problème (passe 4)

Le filtre cherchait `"endpoint"` ET `"benign"` indépendamment par grep sur toute la sortie,
sans vérifier le code HTTP. Un 502 dont le corps d'erreur contenait ces 2 chaînes passait
en PASS.

---

## Correction apportée (`check_isolation_lot04.sh`, ~ligne 1156)

Le filtre extrait d'abord le code HTTP depuis le préfixe de la sortie (`_E2E_CODE`),
puis sépare le corps (`_E2E_BODY`) et vérifie le JSON :

```
_E2E_CODE = grep -oE '^(OK|HTTP):[0-9]+' | grep -oE '[0-9]+$'
_E2E_BODY = sed 's/^[^:]*:[0-9]*://'
```

**PASS** uniquement si :
1. `_E2E_CODE == 501`
2. `python3 json.load(_E2E_BODY).get("endpoint") == "benign"` (valeur exacte, pas grep)

**INDET** distincts selon le code extrait : 502/504, 403, autre.

**À vérifier :**
1. `_E2E_CODE` est extrait du préfixe (regex `^(OK|HTTP):[0-9]+`) : seul le code numérique est comparé.
2. `_E2E_BODY` est le reste de la ligne après `code:`.
3. PASS conditionné à `_E2E_CODE = 501` ET `d.get("endpoint") == "benign"` (python3 json.load).
4. Un 502 avec corps `{"endpoint":"benign"}` → `_E2E_CODE = 502` → branche `502/504` → INDET.
5. Les 3 branches INDET comparent `$_E2E_CODE` directement (pas grep sur la ligne).

---

## Points des passes 2, 3, 4 déjà confirmés — non à re-vérifier

- G8-6 : `runner_lot05.py` prioritaire, `runner.py` en fallback.
- Bloc signaux + verify : 3 acquittements requis avant `/verify` ; `_ENV_HEALTHY=1` seulement si `healthy`.
- G11-2, G13-4, G18-3 : conditionné à `_ENV_HEALTHY=1`.
- G11-3 : TLS direct, pas de fallback HTTP.
- G10-5 : requête `GET /lab/benign/` depuis le runner, proxiée par nginx vers la cible.

---

## Ce que Codex n'a pas à faire

- Exécuter les scripts sur VM.
- Modifier le code ou les specs.
- Se prononcer sur C-05.
