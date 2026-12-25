# UC-EXT — Extensibilité et contribution

**Domaine :** Extensibilité du laboratoire et contribution externe
**Lots de référence :** LOT-09
**Acteurs :** Développeur, Admin
**Version du document :** 1.0

---

## UC-EXT-001 — Développer et intégrer un nouvel adaptateur WAF

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Développeur |
| Objectif | Implémenter un nouvel adaptateur WAF conforme au SDK, sans modifier le Core ni les scénarios |
| Exigences | D-02, D-14, ARC-01, ARC-02, FUN-011 |
| Lots | LOT-09 |
| Interfaces | CLI, API |
| Version cible | V2 |
| Criticité | Haute |
| Maturité | PRÉVU |
| Testable dès | LOT-09 |
| Bloquant pour | — |

**Critères d'acceptation :**
1. L'adaptateur implémente l'intégralité du contrat SDK Python défini en LOT-04.
2. Les capacités non supportées retournent `unsupported`, jamais `unknown`.
3. L'adaptateur passe les mêmes tests de compatibilité que ModSecurity et Coraza.
4. Le Core, l'UI et les scénarios ne sont pas modifiés.
5. Les différences de comportement sont documentées, non masquées (D-14).

**Tests associés :** T-04-D (compatibilité SDK)
**Qualification :** NON_APPLICABLE (LOT-09 non autorisé)

---

## UC-EXT-002 — Développer et intégrer une nouvelle cible

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Développeur |
| Objectif | Créer une cible alternative (Juice Shop ou autre) conforme aux interfaces de la target |
| Exigences | D-01, D-02, SEC-003, ARC-01 |
| Lots | LOT-09 |
| Interfaces | API |
| Version cible | V2 |
| Criticité | Normale |
| Maturité | PRÉVU |
| Testable dès | LOT-09 |
| Bloquant pour | — |

**Critères d'acceptation :**
1. La cible expose les mêmes endpoints d'instrumentation que la cible maison.
2. La cible n'est jamais exposée directement sur le réseau host-only (SEC-003, D-17).
3. La cible tourne dans le réseau Docker interne dédié (`waf-lab-backend`).
4. Le mode vulnérable nécessite `WAF_TARGET_VULNERABLE_AUTHORIZED=1` (SEC-003).

**Tests associés :** —
**Qualification :** NON_APPLICABLE (LOT-09 non autorisé)

---

## UC-EXT-003 — Contribuer des scénarios YAML au corpus

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Développeur, Chercheur |
| Objectif | Ajouter des scénarios au catalogue en respectant le format YAML et les contraintes de sécurité |
| Exigences | FUN-003, SEC-003, D-32 |
| Lots | LOT-09 |
| Interfaces | CLI |
| Version cible | V2 |
| Criticité | Normale |
| Maturité | PRÉVU |
| Testable dès | LOT-05 |
| Bloquant pour | — |

**Critères d'acceptation :**
1. Chaque scénario est validé par le schéma JSON avant enregistrement (UC-SCN-001).
2. Aucun scénario ne contient de destination libre non contrôlée (SEC-003, UC-SCN-005).
3. L'ID du scénario est stable et unique dans le catalogue.
4. L'ajout au corpus initial D-32 requiert une validation humaine explicite.

**Tests associés :** T-05-A (validation YAML)
**Qualification :** NON_APPLICABLE (LOT-09 non autorisé)

---

## UC-EXT-004 — Publier le projet en open source

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin |
| Objectif | Rendre le projet public sous licence Apache-2.0, avec toutes les précautions de sécurité |
| Exigences | D-07 |
| Lots | LOT-09 |
| Interfaces | — |
| Version cible | V2 |
| Criticité | Normale |
| Maturité | PRÉVU |
| Testable dès | LOT-09 |
| Bloquant pour | — |

**Critères d'acceptation :**
1. Accord humain explicite requis avant toute publication (D-07, GOV-04).
2. Aucun secret, token, clé privée ou donnée de qualification sensible dans le dépôt.
3. Licence Apache-2.0 présente à la racine.
4. Les procédures de contribution sont documentées.

**Tests associés :** —
**Qualification :** NON_APPLICABLE (LOT-09 non autorisé)
