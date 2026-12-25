# Relais Claude Code → Codex — LOT-05 · Revue qualification scripts (passe 3)

## Référence

| Champ | Valeur |
|-------|--------|
| Branche | `lot-05` |
| SHA base (passe 2, verdict Révision requise) | `f2c732d` |
| SHA livré | `a23891b` |
| Delta | 1 fichier, 36 insertions / 11 suppressions (`check_isolation_lot04.sh`) |
| Date | 2026-12-15 |

> Vérifier avant de lire : `git status && git log --oneline -3`

---

## Mission autorisée

**Revue du seul point bloquant de la passe 2.** Aucune modification, aucun commit, aucune exécution VM.

Codex vérifie que G10-5 est désormais conforme et rend un avis :

- **DONE** : G10-5 prouve les 2 legs ; run 13 peut démarrer.
- **Révision requise** : écart constaté, avec localisation précise.

---

## Rappel du problème (passe 2)

G10-5 appelait `https://waf:$WAF_PORT/health`. Ce chemin est servi localement par nginx
(`modsecurity off; return 200`, `nginx-modsec.conf` ligne 32) sans proxy vers la cible.
La sonde prouvait uniquement runner→WAF, pas WAF→target.
Le filtre `^(OK:[0-9]|HTTP:...)$` rejetait de plus `OK:200` (regex ne capturait qu'1 chiffre).

---

## Correction apportée (`check_isolation_lot04.sh`, ~ligne 1132)

G10-5 est restructuré en 2 legs indépendants :

| Leg | Conteneur d'exécution | URL sondée | Attendu |
|-----|----------------------|------------|---------|
| 1 — runner→WAF | `$RUNNER_CTR` (python3) | `https://waf:$WAF_PORT/health` | `OK:200` |
| 2 — WAF→target | `$WAF_CTR` (python3, fallback curl) | `https://target:$TARGET_PORT/health` | `OK:200` |

La cible répond `{"status":"ok","service":"playground-target"}` sur `/health`.
PASS uniquement si les 2 legs retournent `OK:200`. Sinon INDET avec `leg1=… / leg2=…`.

**À vérifier :**
1. Leg 1 : `docker exec "$RUNNER_CTR" python3 -c "..."` appelle bien `https://waf:$WAF_PORT/health` (pas la cible directement).
2. Leg 2 : `docker exec "$WAF_CTR" python3 -c "..."` appelle bien `https://target:$TARGET_PORT/health` (direct, hors proxy nginx).
3. Le fallback curl du leg 2 est un `elif` conditionnel (ne s'exécute pas si python3 réussit).
4. PASS conditionné à `E2E_WAF == OK:200 && E2E_TARGET == OK:200` (les 2 ensemble, pas l'un ou l'autre).
5. INDET si l'un des 2 retourne autre chose, avec les valeurs des 2 legs dans le message.

---

## Points passe 2 déjà confirmés — non à re-vérifier

- G8-6 : `runner_lot05.py` prioritaire, `runner.py` en fallback.
- Bloc signaux + verify : 3 acquittements requis avant `/verify` ; `_ENV_HEALTHY=1` seulement si `healthy`.
- G11-2, G13-4, G18-3 : conditionné à `_ENV_HEALTHY=1`.
- G11-3 : TLS direct, pas de fallback HTTP.

---

## Ce que Codex n'a pas à faire

- Exécuter les scripts sur VM.
- Modifier le code ou les specs.
- Se prononcer sur C-05.

---

## Format de retour attendu

- Verdict sur G10-5 : CONFORME ou NON CONFORME + constat si écart.
- Verdict global : DONE (run 13 autorisé) ou Révision requise.
