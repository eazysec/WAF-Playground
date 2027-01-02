# Preuve de qualification — F-FAQ : Page Aide et dépannage

**Date :** 2027-01-02
**Branche :** transversal/f-faq-help-troubleshooting
**Commits :** 4e81dd2 (Phase 1+2), ba22473 (fix YAML + spec)
**VM :** 192.168.56.101

---

## Phase 1 — Infrastructure

### Tests backend (local)

```
11 passed, 2 warnings in 0.88s
```

11/11 PASS : liste vide, 1 article FR, FR+EN, fallback FR quand EN absent,
parsing erreur isolé, ETag 304, lang inconnu fallback, article content_md,
404 ID inconnu, FAQ sans impact workshops, zéro import inverse (AST).

### TypeScript + build frontend

- `tsc --noEmit` : 0 erreur
- `npm run build` : ✓ built in 1.56s

---

## 5 contrôles invariant de cycle de vie (VM)

### C1 — Ajout fichier → GET retourne l'entrée

Créé `FAQ-TEST-01.fr.md` dans `/home/waf-user/WAF-Playground/learning/faq/`.
Sans redémarrage backend :

```
IDs: ['FAQ-CHECKPOINTS-001', 'FAQ-DEPLOY-001', 'FAQ-TARGETS-001', 'FAQ-TEST-01', 'FAQ-WAF-ENGINE-001', 'FAQ-WATCHDOG-001']
C1 PASS
```

### C2 — Modification → contenu mis à jour

Modifié le title de FAQ-TEST-01 (`sed -i '...MODIFIÉ...'`).
Sans redémarrage :

```
Title : Article de test cycle de vie — MODIFIÉ
Contenu mis à jour : PASS
```

ETag présent dans les headers (`etag: "0bfd7305f16de9495c74c25f9652d7b0"` confirmé par `curl -D -`).

### C3 — Suppression → article absent du GET

Supprimé `FAQ-TEST-01.fr.md`. Sans redémarrage :

```
Articles FAQ-TEST-01 dans GET : 0
C3 PASS
```

### C4 — Frontmatter invalide → autres retournés, erreur loguée

Créé `FAQ-TEST-BROKEN.fr.md` avec YAML cassé (`[broken: yaml: invalid`).

```
Articles valides : 5 (attendu : 5)
Article cassé dans GET : 0 (attendu : 0)
C4 PASS
Lignes de log erreur FAQ : 2
```

### C5 — Suppression de tout learning/faq/ → liste vide, reste non affecté

Supprimé tous les `.md` du répertoire. Sans redémarrage :

```
Status GET /api/learning/faq : 200 (attendu : 200)
Nombre d'articles : 0 (attendu : 0)
Workshops non affectés : 18 (attendu : > 0)
C5 PASS
```

---

## Tests Playwright G-FAQ (VM)

Commande : `VM_IP=192.168.56.101 npx playwright test e2e/f-faq-help-page.spec.ts`

| Test | Résultat | Note |
|---|---|---|
| G-FAQ-01 — lien /help présent sidebar | PASS | |
| G-FAQ-01b — section séparée border-t présente | PASS | |
| G-FAQ-01c — clic navigue vers /help | PASS | |
| G-FAQ-02 — liste vide gracieuse | SKIP | Skip attendu : des articles sont présents |
| G-FAQ-03 — article affiché au clic | PASS | |
| G-FAQ-03b — FAQ-DEPLOY-001 contenu Markdown | PASS | |
| G-FAQ-04 — recherche filtre la liste | PASS | |
| G-FAQ-04b — vider recherche restaure la liste | PASS | |

**Résultat : 7 PASS / 1 SKIP / 0 FAIL**

---

## Anomalies découvertes et corrigées

### ANO-FAQ-01 : _parse_frontmatter incompatible YAML bloc

**Découverte lors du déploiement VM.**
`_parse_frontmatter()` ignorait les lignes indentées (listes `- item`) et
ne gérait pas les scalaires `>`. L'API retournait `summary: ">"` et
`audience: []` / `themes: []`.

**Correction (commit ba22473) :** `_build_faq_article` utilise désormais
`yaml.safe_load()` sur le frontmatter extrait. Accepte aussi `audience: str`
en plus de `audience: list[str]`.

### ANO-FAQ-02 : sélecteur Playwright trop large

**Découverte à l'exécution Playwright.**
`[data-testid^="help-article-"]` capturait `help-article-view`,
`help-article-loading`, `help-article-error` du panneau droit en plus
des items de liste.

**Correction (commit ba22473) :** sélecteur scoped :
`[data-testid="help-article-list"] [data-testid^="help-article-"]`.

---

## État final

- Backend : 11/11 pytest PASS
- Frontend : 0 erreur TypeScript, build propre
- VM : 5/5 contrôles invariant PASS, 7/8 Playwright PASS (1 skip attendu)
- 10 articles batch 1 présents sur VM, `validate_faq.py` 0 erreur
- Status articles : DRAFT (passage à QUALIFIED après cette preuve)
