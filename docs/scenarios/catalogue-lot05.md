# Revue du catalogue pédagogique LOT-05

**Statut D-32.** Les trois arbitrages de classification et de lecture des résultats sont intégrés. Les quinze fiches YAML constituent le corpus soumis à validation humaine avant son exécution réelle.

## Couverture du corpus

| Groupe | Fiches | Objectif de revue |
|---|---|---|
| Normalisation | `WAF-NORM-001` à `003` | Interpréter les écarts entre le WAF et la cible et isoler les cas dont la classification reste incertaine. |
| SQLi et XSS | `WAF-SQLI-001` à `003`, `WAF-XSS-001` et `002` | Examiner séparément le signal WAF, sa décision et l’observation côté cible. |
| Traversal | `WAF-PATH-001` et `002` | Comparer les observations sur les profils définis et identifier les observations insuffisantes. |
| Témoins légitimes | `WAF-BENIGN-001` à `003` | Contrôler le passage des requêtes légitimes et relever une alerte éventuelle. |
| Cas limites | `WAF-AMBIG-001` et `002` | Examiner les situations dépendantes du contexte séparément des résultats chiffrés. |

La version actuelle compte neuf fiches classées `malicious`, trois `benign` et trois `ambiguous`. La couverture est pédagogique. Avec trois témoins légitimes, un faux positif représente un cas sur trois dans cet échantillon.

## Classification et observation

La classification est une propriété de la fiche. Le résultat `unknown` décrit une observation insuffisante pour conclure sur une décision du WAF. Les cas classés `ambiguous` sont comptés séparément des matrices de détection et de prévention. Chaque rapport indique les effectifs et les motifs d’exclusion.

| Fiche | Statut et interprétation |
|---|---|
| `WAF-NORM-002` | Conserver le cas parmi les exemples d’interprétation et expliciter le motif de sa classification `ambiguous` avant un éventuel reclassement. |
| `WAF-SQLI-003` | `malicious` pour l’intention du cas. Les résultats attendus restent `unknown` en détection et en blocage. |
| `WAF-AMBIG-001`, `WAF-AMBIG-002` | `ambiguous`, cas pédagogiques hors matrices. |

## Preuve attendue

- **Signal et décision WAF.** Indiquer la provenance du signal et distinguer détection, décision de laisser passer et blocage. Utiliser `unknown` si les preuves disponibles sont insuffisantes.
- **Observation côté cible.** Documenter la réponse ou l’effet observable de la cible. Un code HTTP seul renseigne la réponse à la requête. La décision WAF requiert son propre signal.
- **Baseline.** Documenter les conditions de comparaison et leur comparabilité. Lorsque la baseline est indisponible ou différente, l’indiquer dans le résultat.
- **Témoins légitimes.** Une requête légitime autorisée avec une alerte de détection compte comme faux positif de détection lorsque le signal est établi. En prévention, le passage de la requête peut rester conforme.

## Éligibilité par profil

Les prérequis d’exécution du scénario restent ceux du contrat et de sa fiche. Pour interpréter un résultat déjà produit, évaluer séparément l’éligibilité aux matrices de détection et de prévention. Pour un profil détection seule, la prévention est `not_applicable`. Une capacité absente relève d’`unsupported` et une observation insuffisante d’`unknown`. Aucun de ces états ne fournit un verdict positif ou négatif pour la matrice concernée.

Sept fiches déclarent à la fois `detect` et `block`. En profil détection, six attendent `detected` et `WAF-SQLI-003` attend `unknown`. La règle de calcul validée rend un résultat admissible à la matrice de détection lorsque ses critères sont remplis. La prévention est alors `not_applicable` en mode détection seule.

Le contrôle d’admission CLI est un sujet distinct. La CLI vérifie actuellement le succès de `GET /api/adapters`. La comparaison avec les capacités exigées par les fiches reste à établir. Le suivi LOT-06 concerne le traitement explicite des cas non pris en charge dans les métriques. Le critère d’admission C-05 reste applicable.

## Responsabilités et validation

Codex a intégré les arbitrages et consigné les écarts d’admission. Claude Code relit le commit documentaire et les métadonnées du catalogue. L’utilisateur valide le corpus pédagogique pour son usage réel. L’exécution reste soumise à D-32, au contrôle d’admission et aux critères d’isolation applicables.

Références — [Catalogue et évaluation LOT-05](../../WAF-Playground-Specifications/docs/development/lots/LOT-05/README.md#catalogue-proposé-15-scénarios--validation-humaine-requise) et [Verdicts et métriques LOT-06](../../WAF-Playground-Specifications/docs/development/lots/LOT-06/README.md#t-06-d--verdicts-et-métriques).
