# UC-LIFECYCLE — Cycle de vie des composants

**Domaine :** Cycle de vie des composants Docker et services
**Lots de référence :** LOT-00, LOT-04, LOT-05
**Acteurs :** Admin
**Version du document :** 1.0

---

## UC-LIFECYCLE-001 — Démarrer les services

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Démarrer l'ensemble des services Docker du laboratoire dans l'état attendu |
| Exigences | D-19, D-38, SEC-004, ARC-04 |
| Lots | LOT-00, LOT-04 |
| Interfaces | Bash |
| Version cible | V1 |
| Criticité | Critique |
| Maturité | IMPLÉMENTÉ |
| Testable dès | LOT-00 |
| Bloquant pour | Toutes les fonctionnalités du laboratoire |

**Préconditions :**
- VM démarrée en phase RUNTIME (D-19)
- Bundle offline installé
- Qualification d'isolation réussie (UC-ISOL-001)

**Parcours nominal :**
1. Vérifier que l'isolation est qualifiée (`check_isolation_vm.sh` retourne 0).
2. Lancer `docker compose -f docker-compose.lot-XX.yml up -d --pull never --no-build`.
3. Attendre que tous les healthchecks Docker retournent `healthy`.
4. Vérifier l'absence de connexions sortantes depuis la VM (SEC-004).

**Critères d'acceptation :**
1. `--pull never` et `--no-build` sont obligatoires en VM offline (D-38) : aucun `docker pull` implicite.
2. Tous les conteneurs atteignent l'état `healthy` selon leurs healthchecks respectifs.
3. Aucun service n'est publié sur `0.0.0.0` (D-17 : wildcard interdit).
4. Le backend répond sur le port interne 8000 uniquement depuis le réseau Docker.

**Cas d'erreur :**
- Un conteneur reste en état `starting` après le délai de healthcheck : vérifier les logs, diagnostiquer avant tout redémarrage.
- Un service tente un `docker pull` : arrêter immédiatement, vérifier la configuration Compose.

**Contraintes de sécurité :**
- `pull_policy: never` recommandé dans docker-compose.yml (D-38).
- Ne jamais démarrer en mode `--build` depuis la VM offline.
- Qualification d'isolation obligatoire avant tout démarrage de composants vulnérables (SEC-006).

**Postconditions :**
- Tous les services actifs, healthchecks PASS.

**Tests associés :** T-00-G, T-04-C (healthchecks LOT-04)
**Qualification :** NON_QUALIFIÉ (VM réelle) · NON_EXÉCUTÉ (stack LOT-04+ non implémentée)

---

## UC-LIFECYCLE-002 — Arrêter proprement les services

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Arrêter tous les services Docker sans perdre les données persistées |
| Exigences | D-19, ARC-04 |
| Lots | LOT-00 |
| Interfaces | Bash |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | IMPLÉMENTÉ |
| Testable dès | LOT-00 |
| Bloquant pour | — |

**Critères d'acceptation :**
1. `docker compose down` s'exécute sans erreur.
2. Les volumes de données (SQLite, preuves) sont préservés après l'arrêt.
3. Les données de session en cours sont sauvegardées avant la fermeture des conteneurs.

**Tests associés :** T-00-G (arrêt des services — même séquence start/stop que le démarrage)
**Qualification :** BLOQUÉ(VM réelle)

---

## UC-LIFECYCLE-003 — Redémarrer un service après erreur

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Relancer un service Docker individuel après une défaillance sans perturber les autres |
| Exigences | D-19, ARC-04 |
| Lots | LOT-00, LOT-04 |
| Interfaces | Bash |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | IMPLÉMENTÉ |
| Testable dès | LOT-00 |
| Bloquant pour | — |

**Critères d'acceptation :**
1. `docker compose restart <service>` relance le service sans affecter les autres.
2. Le service atteint à nouveau l'état `healthy` selon son healthcheck.
3. Aucune donnée persistée n'est perdue lors du redémarrage.
4. `--pull never --no-build` s'appliquent au redémarrage en VM offline (D-38).

**Tests associés :** T-00-G (redémarrage service dans séquence lifecycle), T-04-C (vérification healthcheck post-restart)
**Qualification :** BLOQUÉ(VM réelle)

---

## UC-LIFECYCLE-004 — Vérifier la santé des services

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Contrôler que tous les services actifs sont dans l'état attendu via leurs healthchecks Docker |
| Exigences | D-19, ARC-04 |
| Lots | LOT-00, LOT-04 |
| Interfaces | Bash, API |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | IMPLÉMENTÉ |
| Testable dès | LOT-00 |
| Bloquant pour | Lancement de campagnes (SEC-006) |

**Critères d'acceptation :**
1. `docker compose ps` affiche tous les services attendus en état `healthy`.
2. L'endpoint `/health` du backend retourne HTTP 200.
3. L'endpoint `/health` de chaque adaptateur WAF retourne HTTP 200 (LOT-04+).
4. Un service en état `unhealthy` ou absent est signalé et bloque tout lancement de campagne.

**Tests associés :** T-04-C
**Qualification :** NON_QUALIFIÉ (stack LOT-04 non implémentée)

---

## UC-LIFECYCLE-005 — Basculer vers un autre adaptateur WAF

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Changer l'adaptateur WAF actif entre 2 runs d'une expérience, sans interruption des autres services |
| Exigences | D-14, D-36, SEC-006 |
| Lots | LOT-04, LOT-05 |
| Interfaces | CLI |
| Version cible | V1 |
| Criticité | Critique |
| Maturité | PRÉVU |
| Testable dès | LOT-05 |
| Bloquant pour | UC-CAMP-003, UC-WAF-008 |

**Préconditions :**
- Aucun run en cours (D-36 : changement interdit pendant un run actif).
- CLI Typer installée sur la VM (accès Docker natif).

**Parcours nominal :**
1. La CLI poll `/api/jobs` pour vérifier qu'aucun run n'est actif.
2. La CLI écrit le fichier `.waf-adapter.env` avec le nouvel adaptateur.
3. La CLI exécute `docker compose up -d --no-pull waf` pour recréer le service WAF.
4. La CLI vérifie le healthcheck du nouveau service WAF.
5. La CLI vérifie les capacités via `adapter.capabilities()`.
6. La CLI signale `adapter-ready` au backend via `/api/adapters/ready`.

**Cas d'erreur :**
- Run actif détecté : arrêt immédiat, l'adaptateur ne bascule pas.
- Healthcheck du nouveau WAF échoue : revenir à l'adaptateur précédent, signaler l'erreur.
- Aucun fallback automatique vers no-WAF (D-36).

**Contraintes de sécurité :**
- Aucun accès au socket Docker pour le runner ni le backend.
- Aucun changement d'adaptateur simultané à un run actif.

**Postconditions :**
- Nouvel adaptateur actif, healthcheck PASS, capacités déclarées.

**Tests associés :** T-05-B (orchestration adaptateur), T-04-E (basculement)
**Qualification :** NON_QUALIFIÉ (LOT-04 non implémenté)

---

## UC-LIFECYCLE-006 — Vérifier qu'aucun composant ne tente une connexion externe au démarrage

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Confirmer que le démarrage en VM isolée n'initie aucune connexion vers l'extérieur |
| Exigences | SEC-004, D-19, ARC-05 |
| Lots | LOT-00 |
| Interfaces | Bash |
| Version cible | V1 |
| Criticité | Critique |
| Maturité | IMPLÉMENTÉ |
| Testable dès | LOT-00 |
| Bloquant pour | Qualification isolation V1 |

**Critères d'acceptation :**
1. Aucune connexion sortante observée pendant le démarrage (`ss -tnp` ou équivalent).
2. Les réseaux Docker sont tous `internal: true` en RUNTIME.
3. Aucun CDN, API externe ni outil de télémétrie contacté (ARC-05).

**Tests associés :** T-00-F (offline boot), T-01-A (stack frontend offline)
**Qualification :** NON_QUALIFIÉ (VM réelle)
