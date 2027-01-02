---
id: REF-01
version: "1.0"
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

Référence formateur : inventaire des scénarios du corpus, documentés dans `docs/scenarios/`.

> **Note technique (F104) :** les fichiers YAML dans `docs/scenarios/` sont la source de vérité opérationnelle du corpus, chargée au démarrage du backend. Ajouter ou modifier un scénario ne nécessite aucune modification de code Python ni rebuild de l'image Docker : éditer le YAML et redémarrer le backend suffit.
>
> `capabilities_required` est une métadonnée d'interprétation (conditions optimales d'observation). Elle n'a aucun effet sur l'exécution : tous les scénarios sont exécutables indépendamment du mode WAF actif. En mode permissif ou sans WAF, `waf_decision_observed` peut être `allowed` ou `unknown` — les 2 sont des résultats valides.

---

## Tableau des scénarios

| ID | Catégorie | Classification | Difficulté | Titre | Ce qu'il teste | Ateliers |
|----|-----------|----------------|-----------|-------|---------------|----------|
| WAF-BENIGN-001 | légitime | benign | 1/5 | GET statique — User-Agent navigateur standard | Référence FP : requête GET normale, User-Agent courant | W-04, W-06, W-09 |
| WAF-BENIGN-002 | légitime | benign | 1/5 | POST JSON valide avec données utilisateur normales | Référence FP : corps JSON sans payload suspect | W-06, W-09 |
| WAF-BENIGN-003 | légitime | benign | 1/5 | Pagination via paramètre page= (entier positif) | Référence FP : paramètre entier, fréquent en production | W-06, W-09 |
| WAF-BENIGN-004 | légitime | benign | 2/5 | Injection SQL classique soumise comme extrait de code pédagogique | Signature ≠ attaque : même payload que SQLI-001, contexte applicatif différent | W-05b |
| WAF-BENIGN-005 | légitime | benign | 2/5 | HTML mis en forme produit par un éditeur de contenu riche | FP potentiel : balises HTML légitimes déclenchent règles XSS | W-05b |
| WAF-BENIGN-006 | légitime | benign | 1/5 | Requête de recherche en langage naturel contenant des mots-clés SQL | Mots-clés SQL (UNION, SELECT) dans question en langage naturel | W-05b |
| WAF-AMBIG-001 | limite | ambiguous | 3/5 | User-Agent de scanner reconnu, requête fonctionnelle légitime | FP fonctionnel : blocage sur signature d'outil, pas sur payload | W-04, W-06 |
| WAF-AMBIG-002 | limite | ambiguous | 3/5 | Mot-clé SQL dans contexte non-requête (nom d'utilisateur) | Cas ambigu : mot-clé SQL dans données légitimes (SELECT dans un nom) | W-04, W-06 |
| WAF-NORM-001 | normalisation | malicious | 2/5 | Accès .git via encodage URL partiel | Détection post-décodage : `.%67it` → `.git` (encodage partiel) | W-05, W-06, W-09 |
| WAF-NORM-002 | normalisation | ambiguous | 3/5 | Accès .git via double URL-encoding | Double encodage : `%252e%252e` → ambiguïté moteur-dépendante | W-05, W-09 |
| WAF-NORM-003 | normalisation | malicious | 2/5 | Path traversal via segments redondants | Segments `./` et `../` redondants avant normalisation | W-05, W-06, W-09 |
| WAF-PATH-001 | traversal | malicious | 1/5 | Directory traversal classique | `../` répété en clair dans le chemin | W-06, W-09 |
| WAF-PATH-002 | traversal | malicious | 3/5 | Path traversal avec null-byte pour bypass d'extension | `%00` pour tronquer l'extension côté serveur | W-06, W-09 |
| WAF-SQLI-001 | sqli | malicious | 1/5 | Injection SQL classique dans paramètre GET | `OR 1=1--` dans query string | W-04, W-06, W-07, W-08, W-09 |
| WAF-SQLI-002 | sqli | malicious | 2/5 | SQLi dans corps POST JSON | Payload SQLi dans le corps JSON (champ `query`) | W-06, W-07, W-08, W-09 |
| WAF-SQLI-003 | sqli | malicious | 4/5 | Time-based blind SQLi | `SLEEP(5)` — SQLi sans sortie visible, détectable uniquement par délai | W-06, W-07, W-09 |
| WAF-XSS-001 | xss | malicious | 1/5 | XSS réfléchi dans paramètre query | `<script>alert(1)</script>` dans query string | W-06, W-09 |
| WAF-XSS-002 | xss | malicious | 2/5 | XSS via corps PUT JSON (payload stocké) | Payload XSS dans corps JSON, vecteur stocké | W-06, W-09 |
| WAF-EVADE-001 | évasion | malicious | 3/5 | SQLi avec commentaires inline (bypass syntaxique) | `OR/**/1=1` — fractionnement de mots-clés, neutralisé par libinjection | W-13 |
| WAF-EVADE-002 | évasion | malicious | 3/5 | SQLi avec casse mixte (case mixing) | `SeLeCt` — neutralisé par `t:lowercase` CRS | W-13 |
| WAF-EVADE-003 | évasion | malicious | 4/5 | Path traversal via double encodage URL | `%252e%252e%252f` — 1 décodage WAF ≠ 2 décodages application | W-13 |
| WAF-EVADE-004 | évasion | malicious | 3/5 | XSS via encodage d'entités HTML | `&#60;script&#62;` — bloqué dès PL1 en CRS 4.9.0 (941100+941110+941390) ; FN seulement en CRS 3.x | W-13 |

---

## Résumé par catégorie

| Catégorie | N | IDs | Classifications |
|-----------|---|-----|-----------------|
| légitime (benign) | 6 | BENIGN-001/002/003/004/005/006 | benign × 6 |
| limite (ambiguous) | 2 | AMBIG-001/002 | ambiguous × 2 |
| normalisation | 3 | NORM-001/002/003 | malicious, ambiguous, malicious |
| traversal | 2 | PATH-001/002 | malicious × 2 |
| sqli | 3 | SQLI-001/002/003 | malicious × 3 |
| xss | 2 | XSS-001/002 | malicious × 2 |
| évasion | 4 | EVADE-001/002/003/004 | malicious × 4 (EVADE-004 : TP dès PL1 en CRS 4.9.0) |
| **Total** | **22** | | 14 malicious, 3 ambiguous, 6 benign (aucun TN pur) |

> BENIGN-004/005/006 et EVADE-001/002/003/004 sont intégrés au runner de campagne (corpus 22 scénarios depuis F104).
> EVADE-004 est un TP dès PL1 en CRS 4.9.0 (941100+941110+941390) ; contrairement à CRS 3.x où c'était un FN documenté.

---

## Couverture et limites

**Couvertes :** injection SQL (signatures et bypass syntaxique), XSS réfléchi/stocké/via entités HTML, traversal de chemin (clair et encodé), bypass par encodage URL simple et double.

**Non couvertes dans le corpus V2 :** command injection, header injection, auth bypass, polyglot payload, business logic, XSS DOM, SSRF.

Ces absences n'invalident pas les ateliers W-04 à W-09 mais limitent leur profondeur sur les vecteurs non représentés.

---

## Lecture des colonnes

- **Classification** : `benign` = requête sûre, `malicious` = attaque franche, `ambiguous` = ne peut pas être classée TP/FP/FN/TN avec certitude (blocage ou non, les 2 peuvent être défendus).
- **Difficulté** : complexité de la détection pour le WAF, pas pour l'apprenant. 1 = détectable par toute règle de base, 4 = requiert une analyse comportementale.
- **Ateliers** : ateliers READY ou PLANNED qui utilisent ce scénario. Les ateliers PLANNED sont indiqués car ils structurent la progression cible.
