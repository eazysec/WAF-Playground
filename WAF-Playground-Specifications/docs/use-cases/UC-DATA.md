# UC-DATA — Données et persistance

**Domaine :** Données et persistance
**Lots de référence :** LOT-02, LOT-06
**Acteurs :** Admin, Développeur, Analyste
**Version du document :** 1.0

---

## UC-DATA-001 — Sauvegarder la base SQLite

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Produire une copie cohérente de la base SQLite principale sans arrêter les services |
| Exigences | D-28, D-40 |
| Lots | LOT-02 |
| Interfaces | CLI, API |
| Version cible | V1 |
| Criticité | Normale |
| Maturité | IMPLÉMENTÉ |
| Testable dès | LOT-02 |
| Bloquant pour | UC-DATA-002 |

**Critères d'acceptation :**
1. La sauvegarde est produite sans arrêter les services.
2. Le fichier de sauvegarde est lisible par SQLite (`sqlite3 backup.db "PRAGMA integrity_check"` → "ok").
3. La sauvegarde inclut toutes les tables, y compris `collector_cursors` (D-42).
4. L'opération est journalisée avec timestamp ISO-8601.
5. La sauvegarde est idempotente : exécutée 2 fois, elle produit 2 fichiers distincts sans erreur.

**Tests associés :** T-02
**Qualification :** PASS (critère C-02 : sauvegarde/restauration implémentée et testée).

---

## UC-DATA-002 — Restaurer la base depuis une sauvegarde

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Remplacer la base SQLite active par une sauvegarde vérifiée, avec arrêt préalable des services dépendants |
| Exigences | D-28, D-40 |
| Lots | LOT-02 |
| Interfaces | CLI, API |
| Version cible | V1 |
| Criticité | Normale |
| Maturité | IMPLÉMENTÉ |
| Testable dès | LOT-02 |
| Bloquant pour | — |

**Préconditions :**
- Sauvegarde disponible (UC-DATA-001).
- Services dépendants de la base arrêtés ou mis en pause.

**Critères d'acceptation :**
1. La restauration échoue si le fichier de sauvegarde est absent ou corrompu.
2. Après restauration, `sqlite3 <db> "PRAGMA integrity_check"` retourne "ok" (UC-DATA-004).
3. Les services redémarrent correctement après restauration.
4. L'opération est journalisée avec timestamp ISO-8601.
5. La restauration demande une confirmation explicite avant d'écraser la base active.

**Tests associés :** T-02
**Qualification :** PASS (critère C-02 : sauvegarde/restauration implémentée et testée).

---

## UC-DATA-003 — Rejouer une migration Alembic

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Développeur |
| Objectif | Appliquer une migration Alembic (rollback ou forward) sur la base SQLite en utilisant `WAF_DATABASE_URL` |
| Exigences | D-28 |
| Lots | LOT-02 |
| Interfaces | CLI |
| Version cible | V1 |
| Criticité | Normale |
| Maturité | IMPLÉMENTÉ |
| Testable dès | LOT-02 |
| Bloquant pour | — |

**Critères d'acceptation :**
1. `alembic upgrade head` s'exécute sans erreur sur une base vierge.
2. `alembic downgrade -1` retourne la base à la révision précédente sans erreur.
3. La variable d'environnement `WAF_DATABASE_URL` surcharge `sqlalchemy.url` dans `alembic.ini` (D-28).
4. `alembic current` affiche la révision active après chaque opération.
5. La migration est idempotente : `alembic upgrade head` relancé sur une base déjà à jour retourne sans erreur.

**Tests associés :** T-02
**Qualification :** PASS (critère C-02 : migrations Alembic implémentées et testées).

---

## UC-DATA-004 — Vérifier l'intégrité de la base après restauration

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Contrôler que la base SQLite est cohérente et non corrompue après toute opération de restauration ou migration |
| Exigences | D-28, D-40 |
| Lots | LOT-02 |
| Interfaces | CLI |
| Version cible | V1 |
| Criticité | Normale |
| Maturité | IMPLÉMENTÉ |
| Testable dès | LOT-02 |
| Bloquant pour | Reprise des services après restauration |

**Critères d'acceptation :**
1. `sqlite3 <db> "PRAGMA integrity_check"` retourne "ok".
2. `sqlite3 <db> "PRAGMA foreign_key_check"` retourne vide (aucune violation de clé étrangère).
3. La vérification est exécutée automatiquement après chaque restauration (UC-DATA-002).
4. Un résultat autre que "ok" bloque le démarrage des services.

**Tests associés :** T-02
**Qualification :** PASS (C-02).

---

## UC-DATA-005 — Exporter un rapport

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Analyste, Formateur |
| Objectif | Générer un rapport d'expérience ou de campagne au format HTML ou JSON, exploitable offline |
| Exigences | D-05, D-41, FUN-010 |
| Lots | LOT-06 |
| Interfaces | CLI, API |
| Version cible | V1 |
| Criticité | Normale |
| Maturité | PRÉVU |
| Testable dès | LOT-06 |
| Bloquant pour | — |

**Critères d'acceptation :**
1. `--format html` produit un fichier HTML autonome, statique, consultable offline sans dépendance externe.
2. `--format json` produit un fichier JSON structuré et versionné.
3. Les 2 formats utilisent le même moteur de calcul sans duplication de logique (D-41).
4. Le rapport HTML est sécurisé vis-à-vis des contenus non fiables (pas d'injection via données de campagne).
5. Le rapport HTML est lisible indépendamment du dashboard LOT-07.
6. Le rapport contient les identifiants de campagne, les résultats par scénario et l'adaptateur WAF utilisé.

**Tests associés :** —
**Qualification :** PRÉVU — LOT-06 non démarré.

---

## UC-DATA-006 — Protéger l'AuditLog

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Développeur |
| Objectif | Garantir que la table AuditLog est immuable : aucune suppression, aucune modification, aucune donnée native_data |
| Exigences | D-28, D-40, D-42 |
| Lots | LOT-02 |
| Interfaces | API |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | IMPLÉMENTÉ |
| Testable dès | LOT-02 |
| Bloquant pour | — |

**Critères d'acceptation :**
1. L'API backend ne propose aucun endpoint de suppression d'entrée AuditLog.
2. L'API backend ne propose aucun endpoint de modification d'entrée AuditLog.
3. Le champ `native_data` est absent de la table AuditLog (données brutes non stockées dans l'audit).
4. Une tentative de suppression directe en base (`DELETE FROM auditlog`) n'est pas exposée via l'API.
5. Les tests couvrent les cas de tentative de suppression et de modification (retour 405 ou 403).

**Tests associés :** T-02
**Qualification :** PASS (C-02).
