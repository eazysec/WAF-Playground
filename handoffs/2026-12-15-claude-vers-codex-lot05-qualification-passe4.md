# Relais Claude Code → Codex — LOT-05 · Revue qualification scripts (passe 4)

## Référence

| Champ | Valeur |
|-------|--------|
| Branche | `lot-05` |
| SHA base (passe 3, verdict Révision requise) | `a23891b` |
| SHA livré | `61ef144` |
| Delta | 1 fichier, 22 insertions / 37 suppressions (`check_isolation_lot04.sh`) |
| Date | 2026-12-15 |

> Vérifier avant de lire : `git status && git log --oneline -3`

---

## Mission autorisée

**Revue du seul point bloquant de la passe 3.** Aucune modification, aucun commit, aucune exécution VM.

Verdict attendu : **DONE** (G10-5 conforme, run 13 autorisé) ou **Révision requise** (écart constaté, localisation précise).

---

## Rappel des problèmes (passe 3)

1. L'approche 2 legs ne prouvait pas le flux de bout en bout (2 connexions indépendantes, non une requête relayée).
2. Le fallback curl concaténait le corps de réponse au marqueur `OK:200` : si le JSON n'avait pas de saut de ligne final, `OK:200` était collé au corps et le filtre `^OK:200$` le rejetait.

---

## Correction apportée (`check_isolation_lot04.sh`, ~ligne 1132)

G10-5 utilise désormais **une seule requête** `GET /lab/benign/` envoyée depuis le runner, relayée par nginx (`location /`), reçue par la cible.

**Chemin choisi :** `/lab/benign/`
- Nginx : `location /health` intercepte uniquement le préfixe `/health` ; `/lab/benign/` tombe dans `location /` → proxié vers la cible.
- Cible : stub router (`stubs.py`), répond HTTP 501 + JSON `{"status":501,"endpoint":"benign","capabilities":["baseline-request","normal-traffic-simulation"]}`.
- ModSecurity : requête GET sans corps ni paramètres suspects → score CRS attendu nul.

**Identification de la réponse cible :** présence de `"endpoint"` ET `"benign"` dans le corps. Ce couple ne peut provenir ni du stub nginx (`/health` local retourne `{"status":"healthy","adapter":"modsecurity-nginx-crs",...}`) ni de ModSecurity (HTTP 403 HTML).

**Cas d'INDET distincts :**
- `HTTP:502:` ou `HTTP:504:` → WAF ne joignait pas la cible.
- `HTTP:403:` → ModSecurity a bloqué le chemin.
- Tout autre cas → réponse inattendue.

**À vérifier :**
1. La requête part bien de `$RUNNER_CTR` (python3), pas d'un autre conteneur.
2. L'URL appelée est `https://waf:$WAF_PORT/lab/benign/` (chemin proxié, pas `/health`).
3. Le corps lu couvre 512 octets (suffisant pour le JSON stub).
4. PASS conditionné à `"endpoint"` ET `"benign"` présents dans la sortie (double grep).
5. Les 3 branches INDET produisent chacune un message distinct avec `${E2E:0:120}`.
6. Aucun curl, aucun exec sur `$WAF_CTR` dans ce bloc.

---

## Points des passes 2 et 3 déjà confirmés — non à re-vérifier

- G8-6 : `runner_lot05.py` prioritaire, `runner.py` en fallback.
- Bloc signaux + verify : 3 acquittements requis avant `/verify` ; `_ENV_HEALTHY=1` seulement si `healthy`.
- G11-2, G13-4, G18-3 : conditionné à `_ENV_HEALTHY=1`.
- G11-3 : TLS direct, pas de fallback HTTP.

---

## Ce que Codex n'a pas à faire

- Exécuter les scripts sur VM.
- Modifier le code ou les specs.
- Se prononcer sur C-05.
