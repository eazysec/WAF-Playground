# État initial
Dernier lot validé : aucun. Développement : non commencé. Tests applicatifs et isolation : non exécutés, non vérifiés. Déploiement : aucun. Publication : aucune. Dossier documentaire à valider. Blocage : validation humaine et choix hyperviseur avant lot 00. Prochaine étape après accord : proposer plan du lot 00, sans coder avant autorisation spécifique. Consigner date, branche, commit, tests réels, preuves, risques et accord à chaque lot.

# État courant — 2026-12-29

**Dernier lot clos :** LOT-14 (lots 12–15 + chantiers F54–F60 intégrés). PR #30 mergée sur `main` le 2026-12-29 (merge commit `8ebc27ff`). Branche `lot-14`.

**Fonctions ajoutées / consolidées dans PR #30 :**
- **F57** : capacités fonctionnelles WAF — `waf_capabilities`, `WorkshopDialog`, `SimpleMarkdown`, remplacement de `min_lot`/`CURRENT_LOT` (commit 24bf0f3)
- **F58** : intégration WebGoat — healthcheck `bash /dev/tcp`, W-12 READY, 9/9 C-WG PASS (commits dcf4cda→acfa5da)
- **F59** : gestion targets actives — `PLAYGROUND_TARGETS` dans `.env`, filtre `PLAYGROUND_ACTIVE_TARGETS` backend/UI (commits 3b80ba1→af7cdb1)
- **F60** : UX cibles (4 niveaux : déclarée / activée / vérifiée / dernière observation) — probe on-demand TTL 30s, UUID anti-stale A→B→A, race condition config WAF couverte (`onApplied` → UUID rotation), 12/12 Playwright PASS, 10/10 G-CHECKs VM PASS ModSec + Coraza (commits 2f35041→f6106b1)
- **LOT-15** : watchdog profil économique par défaut (CPU -58 %, throttling -61 %), espaces Expérimentation/Administration dans `/learning` (commits f6f8e6e→5d0ac68)
- **F56** : SQLite busy_timeout 10s, PENDING stale cleanup, messages UI apprenant (commit 97fdb77)
- **LOT-13** : HTTPQL + annotations + Match & Replace, cycle de vie shots, redirections HTTP (commits bcc46e5→29f5035)

**Décisions clés confirmées :**
- Probe on-demand : dict replacement (jamais `.clear()`) pour cache invalidation thread-safe
- UUID par probe (`crypto.randomUUID()`) comparé à `probeIdRef.current` pour éviter résultats obsolètes A→B→A et race condition config WAF
- `PLAYGROUND_ACTIVE_TARGETS` = seul mécanisme de filtrage targets UI (plus de ping HTTP)
- Profil économique watchdog : délai borné `[8s, 40s]`, isolation recovery, non-intrusivité confirmée

**Lot en cours :** aucun. `main` à jour (commit `8ebc27ff`). VM synchronisée (frontend déployé via docker cp + nginx reload, backend sur commit lot-14).

**VM (waf-user@192.168.56.101) :** `default` + `juice-shop` + `dvwa` actifs (`PLAYGROUND_ACTIVE_TARGETS=juice-shop,dvwa`). WebGoat configuré mais non activé. Tous containers healthy.

**Tests :** 12/12 Playwright PASS (f60-target-check.spec.ts). 85/85 pytest PASS (lot12 + lot14/F60). Backend : 201 tests PASS.

---

# État courant — 2026-12-31

**Branche active :** `main`, HEAD `b91430a2` (merge PR #42, 2026-12-31).

**Fonctions clôturées depuis 2026-12-29 — PR #42 mergée main :**
- **F65** (P2/P3/P6/P9 pédagogie) : PR #38 mergée main (30ea965). 4 workshops QUALIFIED VM.
- **F70** à **F73** : corrections et fixes déployés VM (watchdog bind mount, pipeline audit, GV-10 SQLite, bug targets Playground).
- **F74** (glossaire bilingue Learning Center) : commits `f11e1dd`+`8cd78f8`+`1f72432`. 24/24 PASS VM. MERGED main.
- **F75** (Reporting — `/api/reports`, rapports expérience schéma 2.0, D-46 moteur commun) : commit `0608d81`. 214 pytest + 10/10 Playwright PASS VM. MERGED main.
- **F77** (Correction `data_completeness` — sémantique et restitution pédagogique) : commit `05b9b6d`. 276 pytest + 261 Vitest PASS. VM qualifiée 2026-12-31. `ba6a4639 → unknown`, `f357a039 → incomplete`. Libellés FR (`Indéterminée`, `Incomplète`). Preuve : `docs/preuves/T-F77-vm-qualification-20261231.md`. MERGED main.
- **F76** (Sélection moteur WAF depuis le dashboard) : commits `2c5b470`+`2eb5a16`. 17/17 pytest + 13/13 VM PASS. Migration Alembic `b3c4d5e6f7a8`, 5 endpoints switch, `activate_and_clear_switch` unifié, `WAF_CA_FILE` SSL. Bascule bidirectionnelle ModSec↔Coraza qualifiée. Preuve : `docs/preuves/T-F76-vm-qualification-20261231.md`. MERGED main.

- **F78** (Étude complétude collecte — sealed-cursor, source_done, limites actuelles) : étude clôturée 2026-12-31, **aucune modification fonctionnelle**. Conclusions capitalisées dans `docs/architecture/COLLECTION-COMPLETENESS.md`. Raison de non-implémentation : source_done=True ne peut être posé que par un producteur externe (attestation), pas inféré par le collecteur. État "complete" non atteignable avec l'architecture actuelle. Acquis F77 conservés.

**Lot en cours :** aucun. `main` à jour (commit `b91430a2`). VM synchronisée (frontend F76 déployé via docker cp, backend bind mounts F76 actifs).

---

# État courant — 2027-01-01

**Branche active :** `main`, HEAD `80985ae` (merge PR #48, 2027-01-01).

**Fonctions clôturées depuis 2026-12-31 :**
- **F79** (régression sélecteur cible — PLAYGROUND_TARGETS absent de .env) : PRs #43+#44 mergées main. start-v1.sh écrit les 2 variables ensemble, crée .env si absent. VM : 3 targets visibles.
- **F80** (500 POST /shots + GET /adapters — bind mounts F76 manquants) : PRs #45+#46 mergées main. `adapter_repository.py` + `core/domain/entities.py` ajoutés dans docker-compose.lot-14.yml.
- **F81** (smoke test nominal Playground) : PR #47 mergée main (44a79c6). `exploitation/vm-smoke-test.sh` : 5/5 PASS.
- **F76 tests** : `fix(f76): t07c — aligner tests sur la nouvelle UI switch moteur WAF` (e6fe045). 2 tests mis à jour suite au remplacement de `adapter-switch-cli-only` par l'UI switch réelle.
- **F48** (qualification VM Playground UX — default_path, historique chemins, persistence session) : PR #48 mergée main (80985ae). 5/5 Playwright PASS. Preuve : `docs/preuves/T-F48-vm-qualification-20270101.md`.
- **F78** (étude complétude — plan intermédiaire) : plan `/home/merlin/.claude/plans/synthetic-leaping-lollipop.md` marqué ABANDONNÉ. Document de référence faisant foi : `docs/architecture/COLLECTION-COMPLETENESS.md`.

**Lot en cours :** aucun. `main` à jour (commit `80985ae`). VM synchronisée (13 containers healthy, smoke test 5/5 PASS).
