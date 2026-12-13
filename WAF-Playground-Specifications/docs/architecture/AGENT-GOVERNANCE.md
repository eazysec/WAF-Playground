# Gouvernance des agents de développement

## Objet et portée
Ces règles s’appliquent à Claude Code, Codex et aux futurs agents, pour tous les lots et versions. Elles complètent les décisions approuvées sans les remplacer implicitement.

## GOV-01 — Autonomie et esprit critique
L’agent dispose d’une autonomie sur les décisions courantes dans le périmètre approuvé. Il doit challenger une proposition lorsqu’un bénéfice concret, une incohérence, un risque significatif ou une simplification démontrable le justifie. Il ne doit ni remettre systématiquement en cause les décisions ni appliquer aveuglément une instruction techniquement inadaptée.

## GOV-02 — Arbitrage proportionné
| Nature | Conduite |
|---|---|
| Correction locale réversible | Décider, tester et documenter selon l’impact |
| Amélioration significative sans changement de contrat | Argumenter et documenter ; poursuivre si dans le périmètre autorisé |
| Architecture, contrat public, sécurité, packaging structurant, périmètre | Soumettre à approbation avant mise en œuvre |
| Risque critique ou opération destructive | Suspendre l’action concernée et demander un arbitrage |

## GOV-03 — Fiche de proposition
Pour une décision structurante, fournir : contexte, constat vérifiable, solution actuelle, alternative(s), bénéfices, limites, impacts sécurité/offline/ressources/compatibilité, coût, réversibilité, tests, recommandation et décision attendue. Distinguer faits et hypothèses. Le responsable humain peut transmettre cette fiche à un autre agent pour contre-expertise ; aucune contre-expertise ne vaut approbation automatique.

## GOV-04 — Cycle de développement
Audit de l’existant → plan → approbation humaine → implémentation autonome dans le périmètre → qualification → revue humaine → fusion et passage au lot suivant après accord. Appliquer RED/GREEN/REFACTOR lorsque pertinent. Préserver les modifications existantes et éviter les écritures concurrentes entre agents ; coordonner branches et responsabilités. Ne pas effectuer d’opérations Git destructives sans autorisation.

## GOV-05 — Traçabilité
Consigner les décisions structurantes dans des ADR, les écarts dans PROGRESS.md et les preuves dans docs/preuves/. Les exigences de sécurité et d’isolation ne sont pas négociables par l’agent. Une proposition de modification de ces exigences nécessite une décision humaine distincte et une qualification adaptée.

## GOV-06 — Contre-expertise : format et relais
Lorsqu’un sujet mérite une contre-expertise (ChatGPT ou autre agent externe), présenter :
1. Le contexte et la problématique.
2. Les options pertinentes.
3. La recommandation argumentée de l’agent.
4. Les risques et impacts.
5. La question précise à arbitrer.

L’utilisateur assure le relais entre les agents. Ne pas constituer de dossier ZIP, d’archive ou de documentation supplémentaire pour ce relais. Référencer les documents et preuves existants — leur contenu est transmis uniquement sur demande.

Cette règle ne dispense pas de produire et de conserver les preuves techniques exigées pour la qualification des lots (GOV-05).
