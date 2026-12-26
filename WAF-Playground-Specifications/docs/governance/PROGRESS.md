# État initial
Dernier lot validé : aucun. Développement : non commencé. Tests applicatifs et isolation : non exécutés, non vérifiés. Déploiement : aucun. Publication : aucune. Dossier documentaire à valider. Blocage : validation humaine et choix hyperviseur avant lot 00. Prochaine étape après accord : proposer plan du lot 00, sans coder avant autorisation spécifique. Consigner date, branche, commit, tests réels, preuves, risques et accord à chaque lot.

# État courant — 2026-12-26

**Dernier lot clos :** LOT-11 (C-11 accordé 26/12/2026, commit 5c71269, PR #13 mergée sur main 26/12/2026). T-11-E : 43 PASS / 0 FAIL. Preuves : `docs/preuves/T-11-E-vm-qualification-20261226.md`, `C-11-accord-20261226.md`.

**Fonctions ajoutées en LOT-11 :**
- Encoder/Decoder multi-étapes (7 transformations, frontend seul) — `EncoderDecoder.tsx`
- Librairie payloads annotée ≥50 payloads OWASP A01-A10 — `GET /api/playground/payloads`
- Fuzzer Sniper + Pitchfork — migration `fuzzer_jobs` + `Run.fuzzer_job_id`, 3 endpoints
- Comparaison Paranoia Level PL1→4 — D-49-A implémentée (`modsec-override-audit.conf`), 2 endpoints
- UI : Payload Library en colonne latérale sur Investigation — `PayloadLibrary variant=panel` (commit 2536f9c)

**Décision clé :** D-49-A accordée et implémentée (override PL par header `X-WF-PL`).

**Lot en cours :** LOT-12 (F38) — Targets multiples Playground (Juice Shop + catalogue). Branche `lot-12`, commit 8ff1061. Qualification VM T-12-E : **94/94 PASS** (47/47 ModSecurity + 47/47 Coraza, 2026-12-26). C-12 en attente d'accord. Preuves : `docs/preuves/T-12-E-vm-qualification-20261226.md`.

**Tests Juice Shop sur VM (2026-12-26) :** SQLi `' OR 1=1--` → WAF 403 / baseline 500. SQLi double-encodé → WAF 403 / baseline 404. XSS `<script>alert(1)</script>` → WAF 403 / baseline 200. ModSecurity normalise les encodages avant évaluation CRS.

**Bugs LOT-12 identifiés (2026-12-26) :**
- #14 : `WAF_ALLOWED_BASELINES` écrasé par `target-juice-shop.yml` (runner rejette shots target par défaut). Contournement : `docker-compose.juice-shop-baselines.yml` sur VM.
- #15 : vhosts nginx et réseau WAF non câblés automatiquement au démarrage Juice Shop (502). Contournement manuel appliqué sur VM.
