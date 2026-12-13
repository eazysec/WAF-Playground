# Registre des sujets structurants ouverts

Sujets nécessitant une décision humaine explicite avant d'avancer.
Chaque sujet bloque un ou plusieurs lots en aval.
Ce registre est mis à jour à chaque décision prise ou nouveau sujet identifié.

---

| ID | Sujet | Statut | Bloquant | Document de référence | Prochaine action |
|----|-------|--------|----------|-----------------------|-----------------|
| ST-01 | Placement du Watchdog (Option 3 — 2 niveaux) | DIRECTION VALIDÉE — planning agent invité non décidé | LOT-04/LOT-05 | [WATCHDOG-STUDY.md](../security/WATCHDOG-STUDY.md) | Valider planning : LOT-03 conception, LOT-04 impl+qualification, LOT-05 qual globale |
| ST-02 | Topologie réseau — nombre de réseaux Docker et frontières de confiance | PRODUIT 12/12/2026 — validation humaine requise avant LOT-04 | LOT-04 (WAF) | [NETWORK-TOPOLOGY-V1.md](../security/NETWORK-TOPOLOGY-V1.md) | Valider diagramme LOT-04 (5 réseaux, B2 frontend, baseline, analyse bypass) |
| ST-03 | Qualification H-3 (nftables INDÉTERMINÉ) + correctif PASS-PROXY | TERMINÉ 13/12/2026 — H-3 PASS confirmé kernel, correctif 7/7 GREEN implémenté | LOT-05 (campagnes) | [H3-CORRECTION-PLAN.md](../security/H3-CORRECTION-PLAN.md), preuves `docs/preuves/T-00-H3-*` | — |
| ST-04 | Architecture hybride (ADR-001) | ACCEPTÉ 13/12/2026 | — | [ADR-001-architecture.md](../architecture/adr/ADR-001-architecture.md) | — |
| ST-05 | Harmonisation profil VM (D-13 Recommandé vs LOT-00 réel Minimal) | EN ATTENTE accord | Documentation | Voir ci-dessous | Confirmer que qualifier sur Minimal jusqu'à LOT-05 est acceptable |
| ST-06 | Packaging frontend indépendant (D-29) | DIRECTION VALIDÉE (Option B Nginx) — variante B1/B2 non décidée | LOT-04 | [FRONTEND-PACKAGING-STUDY.md](../architecture/FRONTEND-PACKAGING-STUDY.md) | Valider variante B2 pour LOT-04 et lot pour D-29-C (mode demo) |

---

## Détail ST-01 — Placement du Watchdog

**Arbitrage 12/12/2026 :** Option 3 (2 niveaux) retenue comme direction architecturale.

**Niveau hôte (existant à étendre) :**
- Surveille : VirtualBox, interfaces réseau VM, nftables hôte.
- Scripts existants : `check_isolation_host.sh`, `check_watchdog.sh`.
- Pas de conteneur.

**Niveau invité (à créer) :**
- Surveille : routage IPv4/IPv6 VM, iptables/nftables effectives, réseaux Docker, ports exposés.
- Mécanisme : service systemd léger dans la VM (non-root si possible, root pour iptables).
- Résultat exposé localement (fichier d'état, PID file) — pas d'exposition réseau externe.
- Si service absent ou en échec : état INDÉTERMINÉ → campagnes interdites.

**Coordination :** le script de démarrage de campagne (LOT-05 Runner) vérifie les 2 niveaux.
Fail-closed si l'un des 2 niveaux est FAIL ou INDÉTERMINÉ.

**Planning proposé 12/12/2026 (arbitrage en attente) :**
- LOT-03 : conception de l'agent invité (architecture, interface, format du fichier d'état).
- LOT-04 : implémentation + qualification de l'agent invité (service systemd, contrôles V-1 à V-11, interconteneurs, nftables VM).
- LOT-05 : qualification globale (niveaux hôte + invité ensemble, campagnes réelles).

**Question encore ouverte :** accord utilisateur sur ce planning (LOT-03 conception / LOT-04 impl+qual / LOT-05 qual globale).

---

## Détail ST-02 — Topologie réseau

**Arbitrage 12/12/2026 :** le principe de séparation est validé :
- Accès utilisateur (navigateur hôte → frontend).
- Plan de contrôle (backend ↔ cibles, backend ↔ runner).
- Trafic expérimental (runner → WAF → cible).
- Ingestion des observations (collecteur ← WAF + cible).

**Non validé :** un nombre exact de réseaux Docker. Le nombre découle des frontières de confiance
et des besoins de communication réels — pas d'un chiffre fixé a priori.

**Produit 12/12/2026 (NETWORK-TOPOLOGY-V1.md mis à jour) :**
1. Diagramme LOT-03 complet (backend:8000 publié, target non publiée, StaticFiles transitoire).
2. Diagramme LOT-04 complet : 5 réseaux Docker (management, ingress, backend, baseline, observation), frontend B2 Nginx, WAF, target, target-baseline, collecteur. Ports publiés uniquement 192.168.56.101:443.
3. Tableau services multi-réseaux avec analyse de bypass pour chaque cas.
4. Filtrage IPv4 et IPv6 : contrôles requis identifiés par frontière.
5. 7 tests comportementaux LOT-03 + 11 tests LOT-04 planifiés.
6. Option A vs Option B pour backend ↔ collecteur : décision en LOT-04.

**À valider avant LOT-04 :**
- 5 réseaux Docker proposés (management / ingress / backend / baseline / observation).
- Option A (backend sur observation) ou Option B (volume partagé).
- Ports WAF et target (à définir avec l'implémentation des adaptateurs).

---

## Détail ST-03 — Qualification H-3

**Diagnostic exécuté 12/12/2026 (lecture seule) :**

Cause racine identifiée : lorsque `nft list table inet waf_host_isolation` échoue avec
"Operation not permitted" (non-root), la branche de secours retourne `[PASS-PROXY]` sans
modifier `$FAIL`. Exit code 0 retourné. Les consommateurs vérifiant seulement exit 0 ne
distinguent pas PASS de PASS-PROXY.

Fichier config sur disque (`/etc/nftables-waf-playground.conf`, lisible sans sudo) :
```
table inet waf_host_isolation {
  chain forward_vboxnet {
    type filter hook forward priority filter + 10;
    iifname "vboxnet0" oifname != "vboxnet0" drop
    iifname != "vboxnet0" oifname "vboxnet0" drop
  }
}
```

**Vérification kernel exécutée 13/12/2026 (sudo) :**
```
sudo /usr/sbin/nft list table inet waf_host_isolation
```
Résultat : table présente, règles effectives identiques au fichier config (policy accept = défaut, comments non bloquants).
Verdict : **H-3 PASS**. Preuve : `docs/preuves/T-00-H3-verification-sudo-20261213.txt`.

**Plan de correction produit 12/12/2026 :** `docs/security/H3-CORRECTION-PLAN.md`.
- Correction proposée : branche PASS-PROXY → exit 2 (INDÉTERMINÉ) + `FAIL=2`.
- Audit consommateurs : 5 scripts confirmés (check_watchdog.sh, start.sh, setup.sh, start.ps1, Start-Watchdog.ps1). Tous corrigés automatiquement par le changement d'exit code, sans modification.
- Windows Check-IsolationHost.ps1 : mécanisme différent (IP forwarding VirtualBox), pas de bug équivalent.
- 7 cas de test RED/GREEN documentés.

**Questions encore ouvertes :**
1. Accord utilisateur sur le plan de correction (autoriser l'implémentation).
2. Vérification du ruleset kernel effectif par l'utilisateur (sudo requis).
3. Vérification comportementale IPv6 (accès VM requis).

---

## Détail ST-04 — Architecture hybride (ADR-001)

**Contre-expertise 12/12/2026 (ChatGPT) :** Option 3 (hybride) confirmée.
3 points d'attention : transit inter-réseaux (mitigé), ressources Minimal (mesures par lot),
complexité Compose (modulaire + qualification par lot).

**Contenu intégral disponible dans ADR-001-architecture.md :**
- Architecture interne cœur (hexagonale, 3 couches, règles d'import)
- Architecture globale (hybride, 4 options, verdicts)
- Unités de packaging (8 composants)
- Unités de déploiement (Compose profiles)
- Frontières de confiance (4 frontières)
- Conséquences ressources (Minimal vs Recommandé)
- Frontend packaging (ST-06 — section dédiée)

**Accepté 13/12/2026.** Les 3 conditions de validation ont été vérifiées : migration B1 optionnelle et conditionnée à un bénéfice démontré, Vite HMR préservé hors Compose, H-3 PASS étayé par 2 preuves (config active + qualification comportementale).

---

## Détail ST-05 — Harmonisation profil VM

**D-13 :** profil Recommandé (4 vCPU / 8 Go / 60 Go) = référence V1.
**Réalité LOT-00 :** VM créée en Minimal (2 vCPU / 4096 Mo / 40 Go).
**Mesures disponibles :** toutes sur profil Minimal.

**Règle 12/12/2026 :** D-13 est conservé (Recommandé = référence documentaire V1).
Les 3 profils sont formalisés :
- Minimal : 2 vCPU, 4 Go RAM, 40 Go disque.
- Recommandé : 4 vCPU, 8 Go RAM, 60 Go disque (référence D-13).
- Confort : 8 vCPU, 16 Go RAM, 100 Go disque.

**VM actuelle :** profil Minimal — mesures de consommation disponibles sur ce profil uniquement.
Ne pas extrapoler ces mesures au profil Recommandé.

**Qualification progressive :**
- LOT-03 : mesures stack core + target sur profil Minimal.
- Avant LOT-05 : mesures sur profil Recommandé (ou documenter l'écart si VM non recréée).
- Activation sélective (Compose profiles) pour maîtriser la consommation sur Minimal.

**Ne pas modifier automatiquement les ressources de la VM actuelle.**

**Question encore ouverte :** confirmer que qualifier uniquement sur Minimal jusqu'à LOT-05 est acceptable.

---

## Détail ST-06 — Packaging frontend indépendant

**Contexte :** StaticFiles FastAPI (LOT-02, transitoire) vs conteneur Nginx indépendant (LOT-04+).
**Étude complète :** [FRONTEND-PACKAGING-STUDY.md](../architecture/FRONTEND-PACKAGING-STUDY.md).

3 modes : développement (Vite 5173), démonstration autonome (Nginx + mock), production (Nginx + API).
Option B validée comme direction 12/12/2026 : Nginx point d'entrée unique, backend non publié, proxy `/api` interne.

**Arbitrages effectués 12/12/2026 :**
- D-29-A : Option B validée comme direction. Variante B1 (Gateway séparée) ou B2 (Frontend+Routing) : non décidée.
- D-29-B : StaticFiles maintenu en LOT-03 (transitoire, sans nouveau couplage).

**Questions encore à arbitrer :**
- D-29-B2 : variante B2 (Frontend Nginx gère routing + statique) validée pour LOT-04 ? Migration B1 planifiable en LOT-07 ?
- D-29-C : mode demo autonome en LOT-04 ou LOT-07 ?
- PKG-06 : valider Dockerfile multi-stage + envsubst nginx template pour image réutilisable sans rebuild.

**Périmètre demo validé 12/12/2026 (D-29-C) :**
Dashboard, Studio D5, RequestJourney, 4 états décision WAF, topologie, graphe causal, chronologie, replay, observations.
Fournisseur de données interchangeable (simulated/real). Pas de fallback silencieux. Opérations admin désactivées.

---

**Ce registre est mis à jour à chaque décision. Validation humaine requise pour chaque item.**
