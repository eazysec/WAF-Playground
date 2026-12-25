# T-09-J — Handoff Claude → Codex : requalification VM après refonte UX

## SHA de référence

```
e47c439  feat(lot-09): T-09-J — refonte UX complète 14 routes, responsive 390px (248 PASS)
```

Branche : `lot-09`. Partir de ce commit pour la requalification.

## Ce qui a été livré depuis T-09-H

### T-09-I — Corrections audit UX V1 (commit 91697e1)
Résolution des 11 anomalies signalées dans l'audit Codex (handoff 2026-12-23-codex-vers-claude-audit-interface.md) :
- Sidebar : noms accessibles permanents sur tous les 13 liens, label du bouton repli dynamique (`aria-label`), `aria-current="page"` sur le lien actif
- Titre d'onglet : synchronisation `document.title` sur toutes les routes via `useTitleSync()`
- Page 404 avec lien retour tableau de bord
- Adapters : `isActive` correct pour l'adaptateur actif, message liste vide
- Campaigns : libellé complétude localisé (clé `campaigns.completeness_complete/partial`)
- Reports : doublon "Complétude / complétude partielle" supprimé
- Learning : note simulation avant le bouton Démarrer (état erreur attendu visible)
- Investigation : étiquette "Prototype T-01-G" retirée, remplacée par badge "Données simulées"
- Settings : sélecteur FR/EN fonctionnel avec persistance localStorage (D-43)
- Scenarios : page de catalogue avec tableau, notice V2
- Events : page de redirection vers Surveillance et Investigation, notice V2

### T-09-J — Refonte UX complète 14 routes (commit e47c439)
Alignement de toutes les routes sur le Studio comme référence visuelle :

**Composants partagés créés :**
- `src/frontend/src/components/app/PageHeader.tsx` — zone titre + sous-titre + slot action, gradient, bordure
- `src/frontend/src/components/app/Panel.tsx` — carte dégradée avec titre optionnel
- `src/frontend/src/components/app/GridLayout.tsx` — grilles responsive (asymLeft, asymRight, equal, three)

**Routes refondues (14) :** Dashboard, WafEngines, Scenarios, Campaigns, LiveMonitor, Events, Investigation, Benchmark, RuleLab, Learning, Reports, Adapters, Settings, Checkpoints

**Palette :** unification bleu marine (`#06111e` / `#0d1f30` / `#132840` / `#1f3a56`) dans `index.css`

**Responsive :** `overflow-x: hidden` sur `html, body` — 28/28 captures OK à 390 px

## Résultats locaux

| Contrôle | Résultat |
|---------|---------|
| Vitest | 248 PASS / 0 FAIL (19 fichiers) |
| Vite build | OK (826 ms, 0 erreur) |
| Captures responsive 390 px | 28/28 OK — 0 débordement |
| Captures responsive 1440 px | 28/28 OK |

Preuves locales : `docs/preuves/T-09-J-ux-refonte-20261223.md` + `captures/`

## Requalification VM demandée

Rejouer **les mêmes contrôles que T-09-G** (12 PASS / 0 FAIL / 7 INDET lors du premier passage) sur la VM `waf-user@192.168.56.101`, depuis le commit `e47c439`.

Les 7 INDET de T-09-G étaient structurels (responsive/visuels en VM) — vérifier s'ils passent maintenant avec la refonte UX.

### Protocole

```bash
# 1. Depuis la VM ou depuis l'hôte via SSH
ssh waf-user@192.168.56.101

# 2. Mettre à jour le dépôt sur la VM (branch lot-09, commit e47c439)
cd /chemin/du/repo
git fetch origin lot-09
git checkout lot-09
git reset --hard e47c439

# 3. Démarrer l'environnement lot-09
docker compose -f docker-compose.lot-09.yml up -d
# ou Coraza :
docker compose -f docker-compose.lot-09.coraza.yml up -d

# 4. Rejouer les contrôles T-09 (pytest ou script dédié)
# Se référer à la procédure de T-09-G
```

### Contrôles prioritaires à rejouer

- G27-wd (watchdog heartbeat) — INDET T-09-G
- G28 (isolation réseau réelle) — INDET T-09-G
- G30-G34 (responsive VM headless) — INDET T-09-G, maintenant fixé côté code
- G37-start (démarrage atelier Learning) — INDET T-09-G
- G35 (clavier + focus Sidebar) — passage attendu avec les corrections T-09-I
- G39 (sélecteur langue FR/EN) — passage attendu avec Settings refondu

### Critères de livraison

- Résultats par contrôle (PASS / FAIL / INDET + cause)
- Captures avant/après pour les INDET qui basculent en PASS
- Vitest sur VM : 248 PASS / 0 FAIL attendus
- Si nouveaux FAIL : corriger et retester avant de livrer

## Points en attente d'accord humain (ne pas implémenter)

- **F30 — Learning Center maquettes UX-006** : restructuration type TryHackMe/PortSwigger demandée. Maquettes soumises à validation humaine séparément. Ne pas modifier Learning.tsx avant accord.
- **C-09** : accord humain requis après qualification VM — ne pas merger vers main.

## Références

- Handoff entrant : `handoffs/2026-12-23-codex-vers-claude-audit-interface.md`
- Preuve T-09-I : `docs/preuves/T-09-I-audit-ux-20261223.md`
- Preuve T-09-J : `docs/preuves/T-09-J-ux-refonte-20261223.md`
- Premier passage VM : `docs/preuves/T-09-vm-qualification-20261222/`
