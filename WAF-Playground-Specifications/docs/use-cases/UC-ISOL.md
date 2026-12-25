# UC-ISOL — Isolation réseau

**Domaine :** Isolation réseau
**Lots de référence :** LOT-00
**Acteurs :** Admin, Développeur
**Version du document :** 1.0

---

## UC-ISOL-001 — Vérifier l'isolation hôte

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Contrôler depuis l'hôte que la VM n'a aucun adaptateur réseau non autorisé et que le filtrage hôte est en place |
| Exigences | SEC-002, SEC-006, D-12, D-17, UX-007 |
| Lots | LOT-00 |
| Interfaces | Bash, PowerShell |
| Version cible | V1 |
| Criticité | Critique |
| Maturité | IMPLÉMENTÉ |
| Testable dès | LOT-00 |
| Bloquant pour | Tout démarrage de composant vulnérable ou de campagne |

**Préconditions :**
- VirtualBox opérationnel.
- VM `waf-playground` créée.
- Sur Debian : table nftables `waf_host_isolation` chargée.

**Parcours nominal :**
1. Exécuter `check_isolation_host.sh --vm waf-playground` (Debian) ou `Check-IsolationHost.ps1` (Windows).
2. Le script exécute les 4 contrôles H-1 à H-4 :
   - H-1 : NIC 1 = HostOnly, NIC 2 à 8 = disabled.
   - H-2 : aucune ligne NAT ni Bridged dans la sortie VBoxManage.
   - H-3 : vérification du filtrage nftables hôte.
   - H-4 : état de la VM documenté (démarrée ou éteinte).
3. Si tous les contrôles sont satisfaits : code de retour 0.
4. Si un contrôle échoue : code de retour 1 avec message stderr indiquant le numéro du contrôle, la valeur observée et la valeur attendue.
5. Si un contrôle est INDÉTERMINÉ (outil absent, résultat ambigu) : code de retour 2.

**Cas d'erreur :**
- Code 1 (FAIL) ou code 2 (INDÉTERMINÉ) : blocage immédiat. Aucun composant vulnérable ne peut démarrer. Aucune campagne ne peut commencer. FAIL et INDÉTERMINÉ sont équivalents pour le verrou fail-closed.
- NIC avec adaptateur NAT détecté : signaler le numéro de contrôle (H-2) et les valeurs, bloquer.
- Outil `nft` indisponible ou accès refusé pour H-3 : retourner 2 (INDÉTERMINÉ), pas 0.
- Fixture NAT injectée : le script doit retourner non-0 (test RED validé).

**Contraintes de sécurité :**
- Code 1 et code 2 sont tous deux fail-closed : aucun ne peut être ignoré.
- Le script est re-exécuté avant chaque campagne.
- Le watchdog l'exécute toutes les 30 secondes pendant RUNTIME.

**Postconditions :**
- Code 0 : isolation hôte confirmée. Le démarrage de composants vulnérables est autorisé.
- Code non-0 : isolation non confirmée. Blocage jusqu'à résolution.

**Critères d'acceptation :**
1. `check_isolation_host.sh --vm waf-playground` retourne 0 sur une VM correctement configurée.
2. Sur fixture `vminfo_with_nat.txt` : retourne non-0 (test RED).
3. Sur fixture `vminfo_host_only.txt` : retourne 0 (test GREEN).
4. En cas d'outil absent : retourne 2, pas 0.
5. Code de retour 1 ou 2 : message stderr contient le numéro du contrôle, la valeur observée et la valeur attendue.
6. Preuve T-00-B datée produite.

**Tests associés :** T-00-B, T-00-F
**Qualification :**
- H-1 : PASS.
- H-2 : PASS.
- H-3 : INDÉTERMINÉ — le script retourne correctement INDÉTERMINÉ (correction PASS-PROXY → INDÉTERMINÉ implémentée). La qualification réelle des règles chargées nécessite un accès privilégié : chantier séparé non encore autorisé (voir H3-QUALIFICATION.md).
- H-4 : PASS.
- Fixtures RED/GREEN : PASS.

---

## UC-ISOL-002 — Vérifier l'isolation VM

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Contrôler depuis l'intérieur de la VM que les 11 contrôles comportementaux V-1 à V-11 sont tous satisfaits |
| Exigences | SEC-002, SEC-006, D-12, D-17 |
| Lots | LOT-00 |
| Interfaces | Bash |
| Version cible | V1 |
| Criticité | Critique |
| Maturité | IMPLÉMENTÉ |
| Testable dès | LOT-00 |
| Bloquant pour | Tout démarrage de composant vulnérable ou de campagne |

**Préconditions :**
- VM démarrée en mode RUNTIME (phase 4 du cycle D-19).
- DVD éjecté (UC-OFFLINE-004 satisfait).
- Docker opérationnel dans la VM.
- Outils `ping`, `ping6`, `dig`, `curl`, `docker` présents.

**Parcours nominal :**
1. Exécuter `check_isolation_vm.sh` depuis l'intérieur de la VM.
2. Le script vérifie la présence des outils requis avant chaque test. Outil absent : retourner 2 (INDÉTERMINÉ), pas 0.
3. Le script exécute les contrôles V-1 à V-11 :
   - V-1 : `ip route | grep -c default` → 0.
   - V-2 : `ip -6 route | grep -c default` → 0.
   - V-3 : ping vers 8.8.8.8 retourne "unreachable" ou "100% packet loss".
   - V-3b : ping6 vers 2001:4860:4860::8888 retourne "unreachable" ou "bad address".
   - V-4 : ping vers l'IP LAN hôte retourne "unreachable".
   - V-5 : dig vers 8.8.8.8 retourne "unreachable" ou "timed out".
   - V-6 : `docker ps --format '{{.Ports}}' | grep -c '0\.0\.0\.0'` → 0.
   - V-7 : `docker ps --format '{{.Ports}}'` ne contient aucune IP hors 127.0.0.1 et 192.168.56.x.
   - V-8 : conteneurs labellisés `waf-target=true` ne publient aucun port.
   - V-9 : toute publication hors whitelist des services autorisés → FAIL.
   - V-10 : service témoin injoignable depuis un réseau interne distinct (blocage réseau confirmé, pas erreur d'outil).
   - V-11 : règles ip6tables FORWARD contiennent une politique DROP ou une règle DROP vérifiée.
4. Si tous les contrôles retournent leur résultat attendu : code 0.
5. Contrôle échoué : code 1 avec message stderr (numéro + valeur observée + valeur attendue).
6. Contrôle INDÉTERMINÉ : code 2.

**Cas d'erreur :**
- Code 1 ou 2 : fail-closed. Aucun composant vulnérable ne peut démarrer.
- Résultat INDÉTERMINÉ sur V-3 (timeout sans "unreachable") : ne pas conclure à l'isolation. Corriger l'outil ou l'environnement et rejouer.
- Image Alpine sans `ping` ou `curl` pour V-10 : retourner 2 (INDÉTERMINÉ), pas PASS.
- Toute erreur d'outil qui ne prouve pas un vrai blocage réseau : retourner 2.

**Contraintes de sécurité :**
- Un résultat INDÉTERMINÉ interdit de conclure à l'isolation (règle documentée dans LOT-00).
- Les tests comportementaux distinguent les 3 situations : blocage réseau réel, erreur d'outil, service indisponible.
- Le service témoin (V-10) est obligatoire pour confirmer que le blocage est réseau et non une erreur d'outil.

**Postconditions :**
- Code 0 : isolation VM confirmée sur les 11 contrôles. Composants vulnérables autorisés à démarrer.
- Code non-0 : isolation non confirmée. Blocage jusqu'à résolution.

**Critères d'acceptation :**
1. `check_isolation_vm.sh` retourne 0 sur une VM correctement configurée (V-1 à V-11 tous satisfaits).
2. Outil absent (`dig`, `docker`, `ping`) : retourne 2, pas 0.
3. V-10 : blocage réseau confirmé par service témoin (pas simplement timeout ou erreur d'outil).
4. Preuve T-00-C et T-00-E datées produites avec chaque résultat étiqueté PASS / FAIL / INDÉTERMINÉ.
5. Aucun résultat INDÉTERMINÉ non résolu dans les preuves finales.

**Tests associés :** T-00-C, T-00-E, T-00-F
**Qualification :**
- V-1 à V-11 : PASS (preuves T-00-C, T-00-E produites).
- Service témoin V-10 : PASS (blocage réseau confirmé).
- Test INDÉTERMINÉ fail-closed (outil absent → code 2) : PASS.

---

## UC-ISOL-003 — Qualifier le filtrage nftables hôte

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Vérifier les règles nftables chargées en mémoire sur l'hôte Debian, avec accès privilégié |
| Exigences | SEC-002, SEC-006, D-12 |
| Lots | LOT-00 |
| Interfaces | Bash |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | IMPLÉMENTÉ (correction script : INDÉTERMINÉ retourné correctement) |
| Testable dès | LOT-00 (partiel) |
| Bloquant pour | Qualification complète H-3 |

**Critères d'acceptation :**
1. Le script `check_isolation_host.sh` retourne INDÉTERMINÉ (code 2) pour H-3 quand l'accès à `nft list table inet waf_host_isolation` est refusé ou indisponible (correction PASS-PROXY → INDÉTERMINÉ implémentée).
2. Le script ne retourne jamais 0 pour H-3 sans avoir lu et vérifié les règles chargées en mémoire.
3. Avec accès privilégié : `nft list table inet waf_host_isolation` affiche les 2 règles drop sur vboxnet0 (critère bloqué, chantier séparé requis).
4. Fixtures RED/GREEN qualifient les 3 cas : fichier seul (INDÉTERMINÉ), commande indisponible (INDÉTERMINÉ), règles conformes (PASS).

**Tests associés :** T-00-D, T-00-F
**Qualification :**
- Correction script (INDÉTERMINÉ au lieu de PASS-PROXY) : PASS.
- Vérification des règles chargées en mémoire : BLOQUÉ(chantier H-3 non autorisé). Nécessite un accès privilégié sur l'hôte : chantier séparé non encore autorisé (voir H3-QUALIFICATION.md).

---

## UC-ISOL-004 — Recertifier l'isolation après modification de configuration réseau

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Rejeter les 2 scripts d'isolation après toute modification de la configuration réseau de la VM ou de l'hôte |
| Exigences | SEC-002, SEC-006, D-12 |
| Lots | LOT-00 |
| Interfaces | Bash, PowerShell |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | IMPLÉMENTÉ |
| Testable dès | LOT-00 |
| Bloquant pour | Reprise d'exploitation après modification réseau |

**Critères d'acceptation :**
1. Après toute modification de la configuration réseau VirtualBox (ajout, suppression ou modification d'un adaptateur), `check_isolation_host.sh` est re-exécuté et retourne 0 avant tout démarrage de composant vulnérable.
2. `check_isolation_vm.sh` est re-exécuté et retourne 0 avant tout démarrage de composant vulnérable.
3. Si les règles nftables ont été modifiées ou rechargées : UC-ISOL-003 est rejouée.
4. Toute modification de configuration réseau est journalisée avec timestamp ISO-8601.

**Tests associés :** T-00-F
**Qualification :** NON_EXÉCUTÉ (procédure documentée, recertification non testée formellement en LOT-00). La certification initiale (UC-ISOL-001 et UC-ISOL-002) est PASS.
