# UC-WD — Watchdog

**Domaine :** Watchdog
**Lots de référence :** LOT-00, LOT-04, LOT-05
**Acteurs :** Admin
**Version du document :** 1.0

---

## UC-WD-001 — Démarrer le watchdog

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Lancer la surveillance continue de l'isolation hôte avant tout démarrage de composant vulnérable |
| Exigences | SEC-006, D-30 |
| Lots | LOT-00, LOT-04 |
| Interfaces | Bash, PowerShell |
| Version cible | V1 |
| Criticité | Critique |
| Maturité | IMPLÉMENTÉ (check basique LOT-00) ; PRÉVU (service systemd LOT-04) |
| Testable dès | LOT-00 |
| Bloquant pour | Démarrage de composants vulnérables et de campagnes |

**Critères d'acceptation :**
1. `check_watchdog.sh` (Debian) ou `Start-Watchdog.ps1` (Windows) démarre sans erreur.
2. Le watchdog exécute `check_isolation_host --vm waf-playground` toutes les 30 secondes.
3. Le premier cycle est exécuté immédiatement au démarrage, sans attendre 30 secondes.
4. Le watchdog journalise chaque cycle avec timestamp ISO-8601.
5. LOT-04 : le service systemd `waf-watchdog-guest.service` démarre dans la VM et les contrôles GV-1 à GV-11 sont exécutés.
6. LOT-04 : une configuration invalide empêche le démarrage du service (Q-WD-13).

**Tests associés :** T-00-F
**Qualification :**
- Démarrage `check_watchdog.sh` (LOT-00) : PASS.
- Service systemd invité (LOT-04) : PRÉVU, non encore implémenté.
- Q-WD-13 (configuration invalide → démarrage refusé) : PRÉVU.

---

## UC-WD-002 — Vérifier l'état du watchdog

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Contrôler que le watchdog est actif, que son cycle de 30 secondes fonctionne et que le heartbeat est reçu |
| Exigences | SEC-006, D-30 |
| Lots | LOT-00, LOT-04 |
| Interfaces | Bash, PowerShell |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | IMPLÉMENTÉ (check basique LOT-00) ; PRÉVU (heartbeat canal série LOT-04) |
| Testable dès | LOT-00 |
| Bloquant pour | — |

**Critères d'acceptation :**
1. Le processus watchdog est visible dans la liste des processus.
2. Le log de watchdog affiche au moins 1 cycle exécuté dans les 30 dernières secondes.
3. LOT-04 : le heartbeat canal série est reçu côté hôte (trame 26 octets, format défini dans D-30).
4. LOT-04 : un heartbeat absent depuis plus de 1 cycle déclenche l'action fail-closed (Q-WD-2, Q-WD-7).
5. LOT-04 : le fichier d'état `state.json` est présent, non périmé (moins de 3 × l'intervalle), et cohérent (Q-WD-4, Q-WD-5, Q-WD-6).

**Tests associés :** T-00-F
**Qualification :**
- Présence processus (LOT-00) : PASS.
- Heartbeat canal série (LOT-04) : PRÉVU.
- Fichier d'état (LOT-04) : PRÉVU.

---

## UC-WD-003 — Détecter une rupture d'isolation

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Vérifier que le watchdog détecte correctement une modification de configuration réseau injectée via fixture et déclenche l'action fail-closed |
| Exigences | SEC-006, D-30 |
| Lots | LOT-00, LOT-04 |
| Interfaces | Bash |
| Version cible | V1 |
| Criticité | Critique |
| Maturité | IMPLÉMENTÉ (fixtures LOT-00) ; PRÉVU (Q-WD-1 à Q-WD-13 LOT-04) |
| Testable dès | LOT-00 |
| Bloquant pour | Qualification fail-closed watchdog (LOT-05) |

**Préconditions :**
- Watchdog actif.
- Au moins 1 conteneur labellisé `waf-vulnerable=true` en cours d'exécution.

**Parcours nominal (test via fixture) :**
1. Injecter la fixture `vminfo_with_nat.txt` dans le chemin lu par le watchdog.
2. Attendre au plus 1 cycle (30 secondes).
3. Vérifier que le watchdog détecte la rupture : `check_isolation_host` retourne non-0 sur la fixture.
4. Vérifier que l'action fail-closed est déclenchée (UC-WD-004).
5. Restaurer la fixture conforme et vérifier que le watchdog reprend sans arrêt supplémentaire.

**Cas d'erreur :**
- Watchdog tué (kill -9) pendant qu'un conteneur vulnérable tourne : le mécanisme de détection d'absence du watchdog arrête les conteneurs concernés (Q-WD-2).
- Watchdog bloqué (sleep infini) : même action fail-closed (Q-WD-3).
- Fichier d'état périmé (3 × l'intervalle) : traité comme FAILED (Q-WD-4).
- Fichier d'état falsifié (state=HEALTHY, contrôles=FAIL) : détecté comme incohérent (Q-WD-5).
- Fichier d'état corrompu (JSON invalide) : UNKNOWN → fail-closed (Q-WD-6).
- Canal série rompu (pipe absent) : N1 détecte l'absence de heartbeat (Q-WD-7).

**Contraintes de sécurité :**
- Les tests de rupture d'isolation utilisent exclusivement des fixtures. Aucun adaptateur NAT n'est jamais activé sur la VM réelle.
- Délai de détection maximal : 30 secondes (1 cycle). Ce risque résiduel est documenté.
- FAIL et INDÉTERMINÉ sont équivalents pour le verrou : tous 2 déclenchent l'arrêt.
- Aucune reprise automatique après FAILED : N2 reste FAILED jusqu'à intervention manuelle (Q-WD-12).

**Postconditions :**
- Conteneurs `waf-vulnerable=true` arrêtés.
- Log horodaté de la rupture détectée.
- Utilisateur notifié.

**Critères d'acceptation :**
1. Fixture NAT injectée : conteneurs `waf-vulnerable=true` arrêtés en moins de 30 secondes.
2. Fixture conforme restaurée : watchdog reprend sans arrêt supplémentaire.
3. Watchdog tué : conteneurs arrêtés par le mécanisme de détection d'absence (Q-WD-2 — PRÉVU LOT-04).
4. Chaque déclenchement est journalisé avec timestamp ISO-8601.
5. Aucune reprise automatique après FAILED (Q-WD-12 — PRÉVU LOT-04).

**Tests associés :** T-00-F
**Qualification :**
- Fixture NAT → arrêt conteneurs (LOT-00) : PASS.
- Q-WD-1 à Q-WD-13 (LOT-04/LOT-05) : PRÉVU.

---

## UC-WD-004 — Mettre le laboratoire en sécurité

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Arrêter tous les conteneurs vulnérables et journaliser l'événement dès qu'une rupture d'isolation est détectée par le watchdog |
| Exigences | SEC-006, D-30 |
| Lots | LOT-00, LOT-04 |
| Interfaces | Bash |
| Version cible | V1 |
| Criticité | Critique |
| Maturité | IMPLÉMENTÉ (LOT-00) ; PRÉVU (escalade N1, LOT-04) |
| Testable dès | LOT-00 |
| Bloquant pour | — |

**Préconditions :**
- Watchdog actif.
- Rupture d'isolation détectée (code 1 ou 2 de `check_isolation_host` ou heartbeat absent).

**Parcours nominal :**
1. Le watchdog détecte le code non-0 de `check_isolation_host` ou l'absence de heartbeat.
2. Arrêt immédiat de tous les conteneurs labellisés `waf-vulnerable=true` : `docker stop $(docker ps -q --filter "label=waf-vulnerable=true")`.
3. Journalisation horodatée de la rupture : cause, valeur observée, liste des conteneurs arrêtés.
4. Notification à l'utilisateur.
5. LOT-04 : si `docker stop` retourne une erreur, journaliser et escalader vers N1 (Q-WD-9).
6. LOT-04 : si l'escalade N1 est requise et que la VM ne peut pas être contactée, arrêt de la VM via VBoxManage.

**Cas d'erreur :**
- `docker stop` échoue : journaliser l'erreur et escalader (Q-WD-9 — PRÉVU LOT-04).
- Canal série rompu : N1 passe en fail-closed et arrête la VM via VBoxManage (D-30 — PRÉVU LOT-04).
- Redémarrage inattendu d'un conteneur expérimental après arrêt : détecté au cycle suivant (Q-WD-10 — PRÉVU LOT-04).

**Contraintes de sécurité :**
- Fail-closed strict : code 1 (FAIL) et code 2 (INDÉTERMINÉ) déclenchent tous 2 l'arrêt.
- Aucun composant vulnérable ne peut rester actif si le watchdog n'est pas en état HEALTHY.
- Aucune reprise automatique : l'état FAILED est terminal jusqu'à intervention manuelle.
- L'arrêt doit être exécuté même si le watchdog lui-même est en train de s'arrêter.

**Postconditions :**
- Tous les conteneurs `waf-vulnerable=true` sont stoppés.
- Log horodaté produit avec la cause et la liste des conteneurs arrêtés.

**Critères d'acceptation :**
1. Après détection d'une rupture : `docker ps --filter "label=waf-vulnerable=true"` retourne vide.
2. L'arrêt a eu lieu en moins de 30 secondes après la rupture.
3. Le log contient : timestamp ISO-8601, cause de la rupture, liste des conteneurs arrêtés.
4. `docker stop` en erreur déclenche l'escalade (Q-WD-9 — PRÉVU LOT-04).
5. Aucun redémarrage automatique des conteneurs arrêtés.

**Tests associés :** T-00-F
**Qualification :**
- Arrêt conteneurs sur fixture NAT (LOT-00) : PASS.
- Escalade N1 et Q-WD-9 (LOT-04/LOT-05) : PRÉVU.
- Qualification globale hôte + invité, coordination, fail-closed end-to-end (LOT-05) : PRÉVU.
