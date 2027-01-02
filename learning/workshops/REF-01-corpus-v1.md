---
id: REF-01
version: "1.1"
status: READY
required_capabilities: []
requires_checkpoint: false
nature: administrative
workspace: administration
niveau: 1/5
duree: 0 min
modalites: [autonome]
---

# REF-01 — Carte des scénarios corpus

Référence formateur : mapping pédagogique du corpus, documenté dans `docs/scenarios/`.

> **Catalogue opérationnel :** la liste complète des scénarios (ID, catégorie, classification,
> difficulté, titre) est disponible sur la page `/scenarios`. Ce document ne la duplique pas.
> Il documente uniquement deux informations absentes du catalogue : la valeur pédagogique
> synthétique et le mapping vers les ateliers.

> **Note technique (F104) :** les fichiers YAML dans `docs/scenarios/` sont la source de vérité
> opérationnelle du corpus, chargée au démarrage du backend. Ajouter ou modifier un scénario
> ne nécessite aucune modification de code Python ni rebuild de l'image Docker : éditer le YAML
> et redémarrer le backend suffit.
>
> `capabilities_required` est une métadonnée d'interprétation (conditions optimales d'observation).
> Elle n'a aucun effet sur l'exécution : tous les scénarios sont exécutables indépendamment du
> mode WAF actif.

> **Cohérence :** ce tableau est maintenu manuellement. Après ajout ou suppression d'un scénario
> YAML, vérifier que la colonne « Ce qu'il teste » et « Ateliers » est à jour.

---

## Tableau pédagogique

| ID | Ce qu'il teste | Ateliers |
|----|---------------|----------|
| WAF-BENIGN-001 | Référence FP : requête GET normale, User-Agent courant | W-04, W-06, W-09 |
| WAF-BENIGN-002 | Référence FP : corps JSON sans payload suspect | W-06, W-09 |
| WAF-BENIGN-003 | Référence FP : paramètre entier, fréquent en production | W-06, W-09 |
| WAF-BENIGN-004 | Signature ≠ attaque : même payload que SQLI-001, contexte applicatif différent | W-05b |
| WAF-BENIGN-005 | FP potentiel : balises HTML légitimes déclenchent règles XSS | W-05b |
| WAF-BENIGN-006 | Mots-clés SQL (UNION, SELECT) dans question en langage naturel | W-05b |
| WAF-AMBIG-001 | FP fonctionnel : blocage sur signature d'outil, pas sur payload | W-04, W-06 |
| WAF-AMBIG-002 | Cas ambigu : mot-clé SQL dans données légitimes (SELECT dans un nom) | W-04, W-06 |
| WAF-NORM-001 | Détection post-décodage : `.%67it` → `.git` (encodage partiel) | W-05, W-06, W-09 |
| WAF-NORM-002 | Double encodage : `%252e%252e` → ambiguïté moteur-dépendante | W-05, W-09 |
| WAF-NORM-003 | Segments `./` et `../` redondants avant normalisation | W-05, W-06, W-09 |
| WAF-PATH-001 | `../` répété en clair dans le chemin | W-06, W-09 |
| WAF-PATH-002 | `%00` pour tronquer l'extension côté serveur | W-06, W-09 |
| WAF-SQLI-001 | `OR 1=1--` dans query string | W-04, W-06, W-07, W-08, W-09 |
| WAF-SQLI-002 | Payload SQLi dans le corps JSON (champ `query`) | W-06, W-07, W-08, W-09 |
| WAF-SQLI-003 | `SLEEP(5)` — SQLi sans sortie visible, détectable uniquement par délai | W-06, W-07, W-09 |
| WAF-XSS-001 | `<script>alert(1)</script>` dans query string | W-06, W-09 |
| WAF-XSS-002 | Payload XSS dans corps JSON, vecteur stocké | W-06, W-09 |
| WAF-EVADE-001 | `OR/**/1=1` — fractionnement de mots-clés, neutralisé par libinjection | W-13 |
| WAF-EVADE-002 | `SeLeCt` — neutralisé par `t:lowercase` CRS | W-13 |
| WAF-EVADE-003 | `%252e%252e%252f` — 1 décodage WAF ≠ 2 décodages application | W-13 |
| WAF-EVADE-004 | `&#60;script&#62;` — bloqué dès PL1 en CRS 4.9.0 (941100+941110+941390) ; FN seulement en CRS 3.x | W-13 |
| WAF-NOSQL-001 | Injection NoSQL $ne dans ARGS_NAMES — couverture CRS inconnue, custom_fragment nécessaire | W-17 |
| WAF-NOSQL-002 | Injection NoSQL $exists — bypass systématique, test largeur de couverture de la règle | W-17 |
| WAF-NOSQL-003 | Injection NoSQL $ne sans bypass — distingue forme et effet applicatif | W-17 |
| WAF-NOSQL-004 | Référence FP : paramètre structuré filter[status] — règle trop large vs règle ciblée | W-17 |
| WAF-NOSQL-005 | Référence recall : authentification légitime — le patch ne doit pas bloquer | W-17 |

---

## Couverture et limites

**Couvertes :** injection SQL (signatures et bypass syntaxique), XSS réfléchi/stocké/via entités HTML,
traversal de chemin (clair et encodé), bypass par encodage URL simple et double,
injection NoSQL par opérateurs MongoDB dans ARGS_NAMES (couverture CRS à vérifier empiriquement).

**Non couvertes dans le corpus V2 :** command injection, header injection, polyglot payload,
business logic, XSS DOM, SSRF.

Ces absences n'invalident pas les ateliers W-04 à W-09 mais limitent leur profondeur sur les vecteurs
non représentés.

---

## Lecture du tableau

- **Ce qu'il teste :** valeur pédagogique condensée, distincte de la description technique dans le
  catalogue opérationnel. Angle : ce que l'apprenant doit observer, pas ce que fait le payload.
- **Ateliers :** ateliers READY ou PLANNED qui utilisent ce scénario. Les ateliers PLANNED sont indiqués
  car ils structurent la progression cible. Source : frontmatter des fichiers `learning/workshops/*.md`.
