# UC-DEMO — Mode démonstration

**Domaine :** Mode démonstration
**Lots de référence :** LOT-04
**Acteurs :** Formateur, Apprenant, Admin
**Version du document :** 1.0

---

## UC-DEMO-001 — Démarrer en mode démonstration

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Admin, Formateur |
| Objectif | Démarrer le frontend avec des données simulées via `VITE_DATA_MODE=simulated` |
| Exigences | D-29-C, ARC-03, UX-001 |
| Lots | LOT-04 |
| Interfaces | CLI, UI |
| Version cible | V1 |
| Criticité | Normale |
| Maturité | PRÉVU |
| Testable dès | LOT-04 |
| Bloquant pour | — |

**Critères d'acceptation :**
1. La variable `VITE_DATA_MODE=simulated` est injectée au build frontend via Vite (pas au runtime).
2. Le frontend démarre et affiche le dashboard, le Cyber Investigation Studio (D5), RequestJourney, les 4 états de décision WAF, la topologie statique, le graphe causal, la chronologie, le replay et les observations simulées.
3. Aucune connexion au backend n'est effectuée en mode `simulated` : le fournisseur de données simulées est actif à la place.
4. Il n'y a pas de fallback silencieux : si `VITE_DATA_MODE` est absent ou invalide, le mode actif est affiché explicitement.
5. Les composants UI sont identiques entre le mode démo et le mode exploitation réelle.

**Tests associés :** T-04-K
**Qualification :** NON_EXÉCUTÉ

---

## UC-DEMO-002 — Identifier explicitement toutes les données simulées

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Formateur, Apprenant |
| Objectif | Vérifier que chaque donnée simulée est identifiable par `"_simulated": true` dans le JSON |
| Exigences | D-29-C |
| Lots | LOT-04 |
| Interfaces | UI, API |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | PRÉVU |
| Testable dès | LOT-04 |
| Bloquant pour | — |

**Critères d'acceptation :**
1. Chaque objet de données simulées expose un champ `"_simulated": true` dans sa représentation JSON.
2. L'UI affiche un indicateur visuel cohérent pour distinguer les données simulées des données réelles.
3. Aucune donnée simulée n'est présentée à l'utilisateur sans cet indicateur.
4. Le champ `_simulated` est présent sur toutes les entités retournées par le fournisseur simulé : observations, runs, résultats, décisions WAF.

**Tests associés :** T-04-K
**Qualification :** NON_EXÉCUTÉ

---

## UC-DEMO-003 — Vérifier que les opérations d'administration sont désactivées en mode démo

| Champ | Valeur |
|---|---|
| Version | 1.0 |
| Acteur | Formateur, Apprenant |
| Objectif | Confirmer qu'aucune opération de campagne, de configuration WAF ni d'administration n'est exécutable en mode démonstration |
| Exigences | D-29-C, ARC-03 |
| Lots | LOT-04 |
| Interfaces | UI, API |
| Version cible | V1 |
| Criticité | Haute |
| Maturité | PRÉVU |
| Testable dès | LOT-04 |
| Bloquant pour | — |

**Critères d'acceptation :**
1. Les actions déclenchant une modification réelle (lancer une campagne, modifier la configuration WAF, créer un checkpoint, lancer un reset) sont désactivées dans l'UI en mode `simulated`.
2. Toute tentative d'appel à ces opérations via l'API en mode `simulated` retourne une erreur explicite (non un résultat simulé).
3. La désactivation est appliquée côté UI sans dépendre uniquement du backend : les boutons et formulaires concernés sont non actifs ou absents.
4. Un utilisateur ne peut pas confondre une action démo avec une action réelle.

**Tests associés :** T-04-K
**Qualification :** NON_EXÉCUTÉ
