# ADR-001 — Architecture du cœur applicatif et du système global

**Statut :** ACCEPTÉ — 13/12/2026
**Date :** 12/12/2026 — accepté 13/12/2026
**Lots concernés :** LOT-02 (état implémenté), LOT-03 à LOT-09 (impact)
**Auteur :** Claude Sonnet 4.6 — soumis à validation humaine
**Contre-expertise :** ChatGPT (12/12/2026) — Option 3 confirmée, corrections ciblées demandées.

---

## Contexte

Le LOT-02 a implémenté un cœur applicatif FastAPI + SQLAlchemy + SQLite + Typer.
Les lots suivants ajouteront des composants avec des contraintes différentes :
- Cible vulnérable (LOT-03) : isolation réseau nécessaire, conteneur indépendant.
- Adaptateurs WAF (LOT-04) : binaires tiers, processus séparés, contrat d'intégration versionné.
- Runner (LOT-05) : destinations contrôlées, isolation des flux.
- Frontend indépendant (LOT-04) : conteneur Nginx B2, proxy /api → backend (D-29-A validé).
- Développement frontend fonctionnel (LOT-07) : pages React réelles, build Vite.
- Collecteur, Reporting (LOT-06, LOT-08) : observabilité.

Contraintes invariantes : labo hors ligne, VM isolée.
Profils VM (D-13) : Minimal 2 vCPU/4 Go (VM actuelle), Recommandé 4 vCPU/8 Go (référence V1), Confort 8 vCPU/16 Go.
Mono-utilisateur V1.

---

## 1. Architecture interne du cœur métier

### 1.1 Structure hexagonale

```
core/domain/        ← entités (Campaign, Adapter, WafInstance, ...) + exceptions
core/ports/         ← interfaces abstraites (ports) — pas d'import SQLAlchemy, FastAPI, WAF
core/services/      ← services applicatifs (orchestration, sans état persistant)

backend/api/        ← routers FastAPI + schemas Pydantic + middlewares
backend/config/     ← Settings (pydantic-settings, lecture env)
backend/infrastructure/
  db/models.py      ← ORM SQLAlchemy (implémente les ports de persistance)
  db/session.py     ← SessionLocal, get_db
  db/migrations/    ← Alembic (autogenerate)
  repositories/     ← CampaignRepository, AdapterRepository, WafInstanceRepository,
                       ConfigurationSnapshotRepository

cli/                ← CLI Typer (start, stop, status, backup, restore)
frontend/           ← React/TypeScript, build Vite (servi via StaticFiles en LOT-02/03)
```

### 1.2 Règles d'import (invariantes, vérifiées par tests)

| Couche | Peut importer | Ne peut pas importer |
|--------|--------------|---------------------|
| `core/domain` | stdlib | sqlalchemy, fastapi, modsecurity, coraza |
| `core/ports` | core/domain, stdlib | sqlalchemy, fastapi |
| `core/services` | core/domain, core/ports | sqlalchemy, fastapi, infrastructure |
| `backend/api` | core/*, backend/config, backend/infrastructure | core/domain directement (passe par ports) |
| `backend/infrastructure` | core/ports, sqlalchemy | core/services |

Ces règles sont vérifiées par `tests/architecture/test_boundaries.py` (3 tests PASS LOT-02).

### 1.3 Schéma de données (LOT-02)

17 tables SQLite + migrations Alembic. Voir `C-02-recette-20261212.md` pour le détail complet.
Conventions : UUID v4 TEXT(36), timestamps TEXT ISO 8601 UTC, Float (pas Real), FK enforced, WAL.

---

## 2. Architecture globale du WAF Playground

### 2.1 Décision proposée — Architecture hybride (Option 3)

**Principe :** le cœur reste un monolithe modulaire (Option 2 pour son périmètre).
Les composants nécessitant une isolation réseau, un cycle de vie indépendant ou un binaire tiers
sont des services séparés (conteneurs Docker distincts).

```
┌──────────────────────────────────────────────────────────────┐
│ Conteneur core (backend)                                      │
│   FastAPI + domaine + services + repositories + SQLite       │
│   CLI Typer (admin sans accès socket Docker)                 │
│   Port interne : 8000 (D-29 — configurable)                  │
│   StaticFiles frontend (LOT-02/03 — transitoire, D-29-B)    │
└──────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────┐
│ Conteneur frontend (LOT-04 — B2 validé, D-29-A, PKG-06)     │
│   Nginx + build Vite (assets statiques, multi-stage)         │
│   Proxy /api → backend:8000 (interne Docker, réseau mgmt)   │
│   Port publié : 192.168.56.101:443 (TLS, D-15)             │
│   Mode demo autonome disponible (D-29-C, VITE_DATA_MODE)    │
└──────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────┐
│ Conteneur target-playground (LOT-03)                         │
│   FastAPI cible maison, isolée réseau                        │
│   Port interne : 9000 — NON publié sur host-only            │
│   Joignable uniquement via WAF (LOT-04) ou Runner baseline   │
└──────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────┐
│ Conteneur target-juice-shop (LOT-03+, D-01 complément V1)   │
│   Image officielle, import offline (D-18)                    │
└──────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────┐
│ Conteneur waf-modsecurity (LOT-04)                           │
│   Nginx + ModSecurity + OWASP CRS                           │
│   Contrat d'intégration versionné avec core                  │
└──────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────┐
│ Conteneur waf-coraza (LOT-04)                                │
│   Caddy + Coraza + OWASP CRS                                │
│   Même contrat d'intégration que waf-modsecurity             │
└──────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────┐
│ Conteneur runner (LOT-05)                                    │
│   Flux expérimental : Runner → WAF → Target protégée        │
│   Flux baseline : Runner → Target-baseline (direct, isolé)  │
│   Isolation réseau des destinations contrôlées               │
└──────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────┐
│ Conteneur target-baseline (LOT-05)                           │
│   Instance cible dédiée au flux de référence (sans WAF)     │
│   Réseau waf-lab-baseline — isolé de target protégée        │
└──────────────────────────────────────────────────────────────┘
```

### 2.2 Alternatives étudiées

#### Option 1 — Monolithe intégral

Tous les composants dans un seul processus et un seul conteneur.

**Verdict :** incompatible avec SEC-002 (isolation réseau cible) et l'agnosticisme WAF (D-02).
Les binaires tiers (ModSecurity C/Apache, Coraza Go) ne peuvent pas s'exécuter dans le même
processus Python. Éliminée.

#### Option 2 — Monolithe modulaire pur

Le cœur comme monolithe, tous les autres en modules internes du même processus.

**Verdict :** applicable au cœur uniquement. Impossible pour l'isolation réseau de la cible
et les binaires WAF tiers. Retenue pour le cœur, pas pour le système global.

#### Option 3 — Architecture hybride (recommandée)

Monolithe modulaire pour le cœur + conteneurs indépendants pour les composants qui en ont besoin.

**Points d'attention contre-expertise (ChatGPT 12/12/2026) :**
1. Transit inter-réseaux (service multi-réseaux = bypass WAF possible) → mitigé par NETWORK-TOPOLOGY-V1.md, 5 réseaux distincts, analyse bypass par service.
2. Surcharge mémoire profil Minimal → mesures progressives par lot, activation sélective (Compose profiles).
3. Complexité Compose sous-estimée → Compose modulaire (fragments par composant), qualification par lot.

**Verdict :** recommandée. Équilibre isolation sécurité, agnosticisme WAF, contraintes de ressources.

#### Option 4 — Architecture microservices

Chaque fonctionnalité dans son service dédié.

**Verdict :** rejetée pour V1. En l'absence de mesures comparatives réelles, le rejet tient aux
objectifs pédagogiques de V1 (simplicité, profil Minimal estimé) et non à des chiffres définitifs.
Hors périmètre V1/V2 — réévaluation possible en V3 sur données mesurées.

---

## 3. Unités de packaging

| Composant | Packaging | Lot | Notes |
|-----------|-----------|-----|-------|
| Core backend (FastAPI + SQLite + CLI) | 1 image Python | LOT-03 | Dockerfile à créer |
| Frontend (Nginx + build Vite) | 1 image Nginx (multi-stage, PKG-06) | LOT-04 | B2 validé (D-29-A). envsubst nginx.conf au démarrage |
| Cible maison | 1 image Python | LOT-03 | `targets/playground-target/` |
| Juice Shop | Image officielle | LOT-03+ | Import offline (D-18) : export .tar sur hôte connecté, vérification SHA256, import VM isolée |
| WAF ModSecurity | 1 image Nginx+ModSec | LOT-04 | Dockerfile par moteur |
| WAF Coraza | 1 image Caddy+Coraza | LOT-04 | Dockerfile par moteur |
| Runner | 1 image Python | LOT-05 | Isolation destinations |
| Collecteur | Module interne core (LOT-06) | — | Extraction si justifiée |
| Watchdog hôte | Script bash/systemd — PAS de conteneur | LOT-00 | Surveille VirtualBox, interfaces hôte, nftables hôte |
| Watchdog invité | Service systemd léger dans la VM | LOT-04 | Non-root si possible. Surveille routage VM, iptables, réseaux Docker, ports exposés. Résultat dans fichier d'état local, sans exposition réseau. Absent ou en échec → INDÉTERMINÉ |

**CLI Typer :** exécutée dans le conteneur core (ou par l'opérateur dans son environnement).
Elle administre les composants via l'API interne (HTTP 8000) et les fichiers de configuration,
sans requérir l'accès au socket Docker. Les opérations sur les conteneurs sont déléguées à
docker compose via un wrapper shell documenté, pas appelées depuis le code Python.

Toutes les images : multi-stage lorsque utile, utilisateur non-root, images minimales,
pas de mode privilégié ni socket Docker (sauf justification documentée et approuvée).

---

## 4. Unités de déploiement

### 4.1 Profils Compose

| Profil | Conteneurs actifs | Usage |
|--------|------------------|-------|
| `minimal` | core | Développement backend seul |
| `dev` | core + frontend Nginx B2 | Intégration frontend/backend (LOT-04+) |
| `demo` | frontend Nginx B2 (VITE_DATA_MODE=simulated) | Démo autonome sans backend (D-29-C) |
| `lot-03` | core + target-playground | Développement LOT-03 |
| `lot-04` | core + frontend + waf-modsecurity + target | Test WAF |
| `full` | Tous les composants stables | Exploitation complète |

Note : le profil `dev` utilise le frontend Nginx B2 (pas Vite direct) dès LOT-04.
Le développement frontend local avec Vite + HMR (port 5173, D-24) reste une possibilité préservée, hors Compose, indépendante du packaging Nginx B2 destiné à l'exploitation.

Principe CMP-03 : les profils ne sont pas une frontière de sécurité.

### 4.2 Activation sélective

La cible vulnérable et le runner ne démarrent que sur profil explicite.
Un profil ne déclenche jamais de campagne réelle automatiquement.

---

## 5. Frontières de confiance

### 5.1 Frontière cœur / adaptateurs WAF

Le cœur (`core/`) n'importe aucun binaire ni bibliothèque WAF.
La communication passe par un **contrat d'intégration versionné** (LOT-04).
Le mécanisme technique (HTTP REST, gRPC ou autre) est défini par l'implémentation de chaque
adaptateur, pas imposé a priori. Chaque adaptateur respecte le même contrat de haut niveau
(requête → décision → journalisation) sans contraindre le protocole de transport.
Les binaires WAF sont dans leurs conteneurs respectifs.

### 5.2 Frontière cœur / cibles

**Flux expérimental (LOT-05)** : Runner → WAF → Target protégée.
Le Runner envoie les requêtes au WAF ; le WAF les filtre et les transmet à la Target.
L'accès direct Runner → Target protégée est interdit par défaut (réseaux Docker distincts,
Target non présente sur le réseau du Runner).

**Flux de référence baseline (LOT-05)** : Runner → Target-baseline (direct, sans WAF).
La Target-baseline est une instance séparée de la Target protégée (même image, conteneur distinct).
Elle est accessible directement depuis le Runner sur le réseau `waf-lab-baseline`, isolé du
réseau `waf-lab-backend`. Le flux direct ne concerne que la baseline, jamais la Target protégée.

**Accès core / cibles** : le cœur ne communique pas directement avec les cibles.
Il pilote les campagnes via le Runner. Les cibles ne publient aucun port sur l'interface
host-only (D-12, D-17).

### 5.3 Frontière frontend / backend

LOT-02/03 (transitoire) : StaticFiles sur FastAPI, même processus, même port 8000 (D-29-B).
LOT-04+ (cible) : frontend conteneur Nginx B2 séparé, proxy `/api` → backend interne port 8000.
Le backend n'est pas exposé directement sur host-only en mode production (D-29-A B2).
Configuration sans rebuild via envsubst (PKG-06).

### 5.4 Frontière VM / hôte

Isolation gérée par nftables hôte : table inet waf_host_isolation.
**H-3 PASS** — 2 preuves :
- Configuration active : `sudo nft list table inet waf_host_isolation` (13/12/2026), table chargée, règles effectives conformes. Preuve : `docs/preuves/T-00-H3-verification-sudo-20261213.txt`.
- Qualification comportementale : correction PASS-PROXY → INDÉTERMINÉ, 7/7 tests GREEN, 3/3 non-régressions, 5/5 consommateurs corrigés automatiquement. Preuve : `docs/preuves/T-00-H3-correction-20261212.txt`.
Le cœur et les conteneurs ne modifient pas les règles réseau hôte.

---

## 6. Packaging indépendant du dashboard

**Décisions validées 12/12/2026 :**
- **D-29-A B2 :** frontend conteneur Nginx indépendant, distribue les assets statiques ET
  proxy `/api` → backend:8000 (interne Docker). Backend non exposé directement sur host-only.
- **D-29-B :** StaticFiles FastAPI maintenu en LOT-03 (transitoire, sans nouveau couplage ni build
  dans le backend). Suppression en LOT-04 conditionnée à Dockerfile multi-stage qualifié.
- **D-29-C :** mode démo autonome (VITE_DATA_MODE=simulated|real, injecté au build). Pas de
  fallback silencieux. Données simulées identifiées par `"_simulated":true`. LOT-04.
- **PKG-06 :** Dockerfile multi-stage (Node:22-alpine builder → nginx:1.27-alpine exploit).
  Configuration sans rebuild : envsubst sur nginx.conf template au démarrage.

**Répartition des travaux :**
- LOT-04 : conteneur frontend B2, intégration Nginx + proxy, D-29-C demo, suppression StaticFiles.
- LOT-07 : développement frontend fonctionnel (pages React réelles), qualification offline complète.
  Migration vers B1 (Gateway séparée) : optionnelle, conditionnée à un bénéfice démontré.

---

## 7. Conséquences sur les ressources

### 7.1 Profil Minimal (2 vCPU / 4 Go RAM — VM actuelle)

Mesures LOT-00 (infra seule, Docker au repos) :
- RAM : 502 Mo / 3915 Mo (13 %)
- Disque / : 6,9 Go / 19 Go
- Load : 0,07

Estimation par composant (non mesurée, à affiner par lot) :
| Composant | RAM estimée |
|-----------|------------|
| Core backend FastAPI | ~100-200 Mo |
| Frontend Nginx | ~20-50 Mo |
| Target playground | ~80-150 Mo |
| WAF ModSecurity | ~100-300 Mo |
| Runner | ~80-150 Mo |
| Total stack LOT-05 complète | ~500-1000 Mo estimé |

**Risque :** le profil Minimal (3,9 Go disponibles) peut saturer avec la stack complète LOT-05+.
Mitigation : activation sélective (Compose profiles), mesures réelles par lot.
Ces chiffres sont des estimations ; seules les mesures par lot font foi.

### 7.2 Profil Recommandé (4 vCPU / 8 Go RAM — référence D-13)

Mesures non effectuées sur ce profil (VM actuelle = Minimal).
Les mesures CPU, RAM RSS et I/O du Watchdog sur ce profil et sur le profil Minimal relèvent de T-06-F et sont requises pour C-06 (révision D-33 validée le 17/12/2026). Elles servent à confirmer les recommandations de dimensionnement V1.

### 7.3 Profil Confort (8 vCPU / 16 Go RAM)

Profil indicatif pour environnements avec ressources disponibles. Aucune mesure effectuée.
Utile pour des sessions d'investigation longues avec plusieurs cibles simultanées.

---

## 8. Conséquences par lot

| Lot | Action requise |
|-----|---------------|
| LOT-03 | Dockerfile + Compose pour core + target-playground. Topologie réseau LOT-03 validée (NETWORK-TOPOLOGY-V1.md). |
| LOT-04 | Dockerfile par moteur WAF. Contrat d'intégration versionné (protocole à définir). Frontend B2 (D-29-A, PKG-06). D-29-C demo mode. Suppression StaticFiles. TLS CA locale (D-15). Watchdog invité (D-30 : conception LOT-03, impl+qual LOT-04). |
| LOT-05 | Runner comme service indépendant. Flux expérimental Runner → WAF → Target. Flux baseline Runner → Target-baseline. Qualification isolation LOT-05 (niveaux hôte + invité). |
| LOT-07 | Build Vite production dans image Nginx. Développement frontend fonctionnel. Qualification offline frontend. |
| LOT-09 | Qualification V1 architecture complète (QUA-01 à QUA-05). |

---

## 9. Risques

| Risque | Impact | Mitigation |
|--------|--------|-----------|
| Transit réseau via service multi-réseaux | Élevé | NETWORK-TOPOLOGY-V1.md, 5 réseaux distincts, tests comportementaux planifiés |
| Accès direct Runner → Target (bypass WAF) | Élevé | Réseaux Docker distincts (waf-lab-ingress vs waf-lab-backend), tests V-LOT04-4/5 |
| Surcharge mémoire profil Minimal | Moyen | Compose profiles, mesures réelles par lot |
| Complexité Compose sous-estimée | Moyen | Fragments modulaires, qualification par lot |
| Couplage accidentel cœur/services | Faible | Tests d'architecture automatisés |
| Frontend/backend désynchronisés (versions) | Faible | Versionnement explicite (TAG) |

---

## 10. Conditions de réévaluation

- Si le profil Minimal ne peut pas accueillir la stack LOT-05 → activation sélective ou reconfigurer VM.
- Si le contrat d'intégration WAF impose des contraintes incompatibles avec un adaptateur → réévaluer le périmètre ou adapter le contrat.
- Si le frontend indépendant B2 (Option B) pose des problèmes bloquants → revenir à StaticFiles et documenter les impacts CORS/TLS.
- Si V3 introduit du multi-agent → ADR dédié.

---

## 11. Stratégie d'évolution

V1 → V2 : packs/gamification comme modules internes du cœur ou extensions légères.
V2 → V3 : étude multi-agent si besoin démontré. Extraction de services uniquement si frontière de confiance, cycle de vie ou ressources le justifient.

---

**Ce document est ACCEPTÉ (13/12/2026). Il fait autorité pour les lots LOT-03 à LOT-09.**
