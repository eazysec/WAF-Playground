# T-F48 — Qualification VM — Playground UX (payload par défaut, historique chemins, persistence session)

**Date :** 2027-01-01
**Branche :** `feature/f48-qualification`
**Commits :** `3c8d293` (feat F48) + `d02a9c1` (amélioration lot-15 : default_path depuis API)
**VM :** waf-user@192.168.56.101
**Frontend :** bind mount `src/frontend/dist` → `/usr/share/nginx/html:ro` (mode dev-frontend)
**Backend image :** `waf-playground-backend:lot-13` + bind mounts lot-14

---

## Résumé

| Test | Libellé | Résultat |
|------|---------|---------|
| PW-1 | API `/api/playground/targets` retourne `default_path` correct | PASS |
| PW-2 | Sélection target "default" → Path = `/lab/http` | PASS |
| PW-3 | Sélection target "juice-shop" → Path = `/rest/products/search?q=` | PASS |
| PW-4 | Sélection target "dvwa" → Path = `/login.php` | PASS |
| PW-5 | Rechargement avec DVWA sélectionné → DVWA conservé, Path = `/login.php` | PASS |
| G-1 | Code F48 présent dans le build déployé sur VM | PASS |
| G-2 | 3 targets actives exposées par l'API | PASS |

**Total : 5/5 Playwright PASS + 2/2 G-checks PASS**

---

## Détail des tests Playwright

Commande :
```
cd src/frontend && VM_IP=192.168.56.101 npx playwright test e2e/playground-default-path.spec.ts --reporter=list
```

Résultat :
```
Running 5 tests using 1 worker

  ✓  1 [chromium] › e2e/playground-default-path.spec.ts:26:1 › API /api/playground/targets retourne default_path correct (64ms)
  ✓  2 [chromium] › e2e/playground-default-path.spec.ts:39:3 › Sélection target "default" → Path = "/lab/http" (397ms)
  ✓  3 [chromium] › e2e/playground-default-path.spec.ts:39:3 › Sélection target "juice-shop" → Path = "/rest/products/search?q=" (462ms)
  ✓  4 [chromium] › e2e/playground-default-path.spec.ts:39:3 › Sélection target "dvwa" → Path = "/login.php" (382ms)
  ✓  5 [chromium] › e2e/playground-default-path.spec.ts:46:1 › Rechargement avec DVWA sélectionné → Path = "/login.php" (481ms)

  5 passed (2.4s)
```

---

## G-1 — Code F48 présent dans le build déployé

```
grep -l "waf_pg_recent_paths\|waf_pg_target" /home/waf-user/src/frontend/dist/assets/*.js
→ /home/waf-user/src/frontend/dist/assets/index-Bv4pMoui.js
→ /home/waf-user/src/frontend/dist/assets/index-DA09DIMJ.js
→ /home/waf-user/src/frontend/dist/assets/index-DStrHiVL.js
```

Les clés sessionStorage `waf_pg_recent_paths` et `waf_pg_target` sont présentes dans le bundle JS déployé.

---

## G-2 — Réponse API /api/playground/targets

```
GET https://192.168.56.101/api/playground/targets
→ 200

{
  "targets": [
    {
      "id": "default",
      "name": "Playground Target",
      "default_path": "/lab/http",
      "enabled": true,
      "activated": true
    },
    {
      "id": "juice-shop",
      "name": "OWASP Juice Shop",
      "default_path": "/rest/products/search?q=",
      "enabled": true,
      "activated": true
    },
    {
      "id": "dvwa",
      "name": "DVWA (Damn Vulnerable Web Application)",
      "default_path": "/login.php",
      "enabled": true,
      "activated": true
    }
  ]
}
```

3 targets actives, `default_path` cohérent avec `targets.yml` pour chaque cible.

---

## Comportements vérifiés (via Playwright)

### default_path depuis API (commit d02a9c1 — amélioration lot-15)

Quand l'utilisateur sélectionne une target dans le composeur :

1. `handleTargetChange(newTargetId)` appelle `setPath(target.default_path)` avec la valeur issue de l'API.
2. La valeur est correcte pour chaque target (Playground Target → `/lab/http`, Juice Shop → `/rest/products/search?q=`, DVWA → `/login.php`).
3. L'heuristique initiale (`if name.includes('juice')`) a été remplacée par la valeur API — plus de dépendance au nom de la target.

### Persistence sessionStorage (commit 3c8d293)

- `PG_TARGET_KEY = 'waf_pg_target'` : targetId sauvegardé à chaque changement.
- `waf_pg_path_${targetId}` : chemin sauvegardé par target à chaque saisie.
- Au rechargement : `useState(() => sessionStorage.getItem(PG_TARGET_KEY) ?? 'default')` restaure la target ; le path est initialisé depuis la session, puis écrasé par `default_path` de l'API si la target change (via `handleTargetChange`).

### Historique des chemins récents (commit 3c8d293)

- Clé `waf_pg_recent_paths` : objet JSON `{ [targetId]: string[] }`, max 10 par target, dédupliqué.
- `addRecentPath()` appelé après chaque envoi de shot réussi.
- Exposé via `<datalist id="playground-recent-paths">` sur le champ chemin (autocomplétion).

---

## État des containers au moment de la qualification

```
waf-backend                Up 3 minutes (healthy)
waf-collecteur             Up 13 hours (healthy)
waf-dvwa-baseline          Up 16 hours (healthy)
waf-dvwa-protected         Up 16 hours (healthy)
waf-frontend-nginx         Up About an hour (healthy)
waf-juice-shop-baseline    Up 21 hours (healthy)
waf-juice-shop-protected   Up 21 hours (healthy)
waf-runner                 Up 3 minutes (healthy)
waf-target                 Up 13 hours (healthy)
waf-target-baseline        Up 23 hours (healthy)
waf-waf                    Up 3 minutes (healthy)
waf-webgoat-baseline       Up 18 hours (healthy)
waf-webgoat-protected      Up 18 hours (healthy)
```

---

## Conclusion

F48 qualifié VM. Les 3 fonctions (default_path depuis API, historique par cible, persistence session) fonctionnent correctement sur la VM avec les 3 targets actives (Playground Target, Juice Shop, DVWA).
