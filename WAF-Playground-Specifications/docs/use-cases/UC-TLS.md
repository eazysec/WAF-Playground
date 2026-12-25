# UC-TLS — TLS et CA locale

**Domaine :** TLS et CA locale
**Lots de référence :** LOT-04
**Acteurs :** Admin, Développeur
**Version du document :** 1.0

---

## UC-TLS-001 — Générer la CA locale à l'installation

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Créer une CA auto-signée unique par installation, hors ligne, dont la clé privée ne quitte jamais la VM |
| Exigences | D-15, SEC-002 |
| Lots | LOT-04 |
| Interfaces | Bash |
| Version cible | V1 |
| Criticité | Critique |
| Maturité | PRÉVU |
| Testable dès | LOT-04 |
| Bloquant pour | UC-TLS-002, UC-TLS-003 |

**Préconditions :**
- Phase RUNTIME (VM isolée, hors ligne).
- Aucune CA existante pour cette installation.

**Parcours nominal :**
1. Le script d'initialisation génère une CA auto-signée hors ligne.
2. La clé privée CA est générée localement dans la VM, jamais distribuée aux conteneurs.
3. La clé privée CA est absente du dépôt git (vérifiée par hook pre-commit).
4. La CA est unique par installation : 2 installations distinctes produisent 2 CA distinctes.
5. Le certificat CA est exporté pour import dans le trust store VM et le navigateur hôte (UC-TLS-003).

**Cas d'erreur :**
- Clé privée CA trouvée dans git : le hook pre-commit bloque le commit.
- Clé privée CA distribuée à un conteneur : blocage, corriger la configuration.
- Génération de CA avec connexion réseau externe : interdite (D-15 : hors ligne, unique par installation).

**Contraintes de sécurité :**
- La clé privée CA ne quitte jamais la VM.
- La clé privée CA n'est jamais versionnée en git (`.gitignore` + hook pre-commit vérifiable).
- La clé privée CA n'est jamais distribuée aux conteneurs applicatifs.
- La CA est générée hors ligne, pas téléchargée.

**Postconditions :**
- CA auto-signée disponible dans la VM.
- Clé privée CA protégée (absente de git, non distribuée aux conteneurs).
- Certificat CA disponible pour import dans le trust store.

**Critères d'acceptation :**
1. `openssl verify -CAfile ca.crt ca.crt` retourne "OK".
2. Le fichier de clé privée CA est absent du dépôt git (`git ls-files | grep ca.key` → vide).
3. Le hook pre-commit bloque un commit contenant une clé privée CA.
4. 2 installations distinctes génèrent 2 CA avec des empreintes différentes.
5. Aucune connexion réseau externe pendant la génération.

**Tests associés :** T-04-B
**Qualification :** PRÉVU — LOT-04 autorisé, implémentation non démarrée.

---

## UC-TLS-002 — Émettre les certificats des services

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Générer pour chaque service un certificat signé par la CA locale avec les SAN et les noms Docker corrects |
| Exigences | D-15, SEC-002 |
| Lots | LOT-04 |
| Interfaces | Bash |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | PRÉVU |
| Testable dès | LOT-04 |
| Bloquant pour | UC-TLS-004, UC-TLS-006 |

**Critères d'acceptation :**
1. Chaque service dispose d'un certificat signé par la CA locale.
2. Les SAN contiennent les noms Docker des services (ex. : `waf`, `target`, `runner`, `backend`).
3. 2 sessions TLS séparées et distinctes sont établies : runner → WAF (réseau waf-lab-ingress) et WAF → target / WAF → target-baseline (réseaux waf-lab-backend / waf-lab-baseline).
4. `openssl verify -CAfile ca.crt <service>.crt` retourne "OK" pour chaque service.
5. Certificat avec SAN incorrect → connexion refusée (test négatif).
6. Certificat avec CA non approuvée → connexion refusée (test négatif).

**Tests associés :** T-04-B, T-04-G
**Qualification :** PRÉVU — LOT-04 autorisé, implémentation non démarrée.

---

## UC-TLS-003 — Importer la CA dans la VM et le navigateur hôte

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Installer le certificat CA dans le trust store de la VM et du navigateur de l'hôte pour que les connexions HTTPS ne génèrent pas d'avertissement |
| Exigences | D-15, SEC-002 |
| Lots | LOT-04 |
| Interfaces | Bash, PowerShell |
| Version cible | V1 |
| Criticité | Normale |
| Maturité | PRÉVU |
| Testable dès | LOT-04 |
| Bloquant pour | Accès navigateur hôte via HTTPS |

**Critères d'acceptation :**
1. Sur Debian hôte : le certificat CA est importé dans le trust store système (`update-ca-certificates` ou équivalent).
2. Sur Windows hôte : le certificat CA est importé dans le magasin de certificats Windows.
3. Le navigateur hôte accède à `https://192.168.56.x:443` sans avertissement de sécurité TLS.
4. La procédure d'import est documentée pour Debian et Windows.
5. L'import ne désactive aucune protection TLS existante du navigateur.

**Tests associés :** T-04-B
**Qualification :** PRÉVU — LOT-04 autorisé, implémentation non démarrée.

---

## UC-TLS-004 — Renouveler les certificats avant expiration

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Remplacer les certificats de services avant leur expiration sans interruption prolongée du laboratoire |
| Exigences | D-15, SEC-002 |
| Lots | LOT-04 |
| Interfaces | Bash |
| Version cible | V1 |
| Criticité | Normale |
| Maturité | PRÉVU |
| Testable dès | LOT-04 |
| Bloquant pour | — |

**Critères d'acceptation :**
1. Le renouvellement est déclenché manuellement ou par le mécanisme de détection d'expiration (UC-TLS-005).
2. Les nouveaux certificats sont signés par la CA locale existante.
3. Les services redémarrent avec les nouveaux certificats sans erreur.
4. Après renouvellement, `openssl verify -CAfile ca.crt <service>.crt` retourne "OK".
5. Certificat expiré : connexion refusée (test négatif, D-15).

**Tests associés :** T-04-B
**Qualification :** PRÉVU — LOT-04 autorisé, implémentation non démarrée.

---

## UC-TLS-005 — Détecter l'expiration imminente d'un certificat

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Alerter l'administrateur quand un certificat arrive à expiration dans un délai configurable |
| Exigences | D-15, D-37, SEC-002 |
| Lots | LOT-04 |
| Interfaces | Bash |
| Version cible | V1 |
| Criticité | Normale |
| Maturité | PRÉVU |
| Testable dès | LOT-04 |
| Bloquant pour | — |

**Critères d'acceptation :**
1. Le script de détection vérifie la date d'expiration de chaque certificat de service.
2. Un certificat expirant dans moins de N jours (N configurable) déclenche une alerte visible dans les logs.
3. Un certificat déjà expiré déclenche immédiatement une alerte.
4. La détection est exécutée au démarrage des services et périodiquement.
5. `openssl x509 -enddate -noout -in <service>.crt` est utilisé comme source de vérité.

**Tests associés :** T-04-B
**Qualification :** PRÉVU — LOT-04 autorisé, implémentation non démarrée.

---

## UC-TLS-006 — Vérifier qu'aucune connexion n'accepte un certificat invalide

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Développeur |
| Objectif | Garantir qu'aucun composant du laboratoire ne bypass la validation TLS |
| Exigences | D-15, D-37, SEC-002 |
| Lots | LOT-04 |
| Interfaces | Bash |
| Version cible | V1 |
| Criticité | Critique |
| Maturité | PRÉVU |
| Testable dès | LOT-04 |
| Bloquant pour | C-04 |

**Préconditions :**
- CA locale générée (UC-TLS-001).
- Certificats des services émis (UC-TLS-002).

**Parcours nominal :**
1. Vérifier que le runner se connecte avec `verify=True` (jamais `verify=False` ni `--insecure`).
2. Tester avec un certificat expiré : connexion refusée.
3. Tester avec une CA non approuvée : connexion refusée.
4. Tester avec un SAN incorrect : connexion refusée.
5. Tester avec un certificat valide : connexion établie.

**Cas d'erreur :**
- `verify=False` ou `--insecure` détecté dans le code : blocage immédiat. Aucun contournement silencieux de la validation TLS n'est autorisé.
- Certificat expiré accepté : FAIL.
- CA non approuvée acceptée : FAIL.

**Contraintes de sécurité :**
- `verify=False` ou équivalent est interdit dans tout composant du laboratoire (D-15, D-37).
- Chaque test négatif TLS a un test positif correspondant (connexion valide fonctionne).
- TLS vérifié sans désactivation de la validation, y compris dans les tests automatisés.

**Postconditions :**
- Chaque test négatif TLS retourne le refus de connexion attendu.
- Aucun composant du laboratoire ne contient `verify=False` ou `--insecure`.

**Critères d'acceptation :**
1. Certificat expiré → connexion refusée (test négatif PASS).
2. CA non approuvée → connexion refusée (test négatif PASS).
3. SAN incorrect → connexion refusée (test négatif PASS).
4. Certificat valide → connexion établie (test positif PASS).
5. `grep -r "verify=False\|--insecure" src/` → 0 résultat.
6. Tests TLS inclus dans la suite de non-régression (T-04-G).

**Tests associés :** T-04-B, T-04-G
**Qualification :** PRÉVU — LOT-04 autorisé, implémentation non démarrée.
