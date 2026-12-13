# Avis du pair Codex — Contrat d’interface, troisième revue

## Référence

- Issue · #8 / F17
- Branche · `transversal/agent-contract`
- SHA vérifié · `7cd28b3f93dd03a92e8e8610911d63dcb282d9d3`
- Avis précédent · [Deuxième revue CI-04](2026-12-13-codex-ci04-interface-contract-v2.md), commit `ddc0cd8`.

## Verdict

- [ ] DONE
- [x] Révision requise
- [ ] Contradiction bloquante — escalade après un échange

## Point à corriger

1. **CI-04, CI-05 et CI-07 — avis local et actions GitHub.** CI-03 conditionne la publication du relais à l’autorisation applicable. CI-04 et CI-07 demandent encore au pair de publier son avis en commentaire et de modifier les statuts GitHub. CI-05 exige aussi un commentaire en cas de désaccord bloquant. La deuxième revue demandait explicitement de consigner le verdict localement et de le reporter sur GitHub si l’action est autorisée. **Résolution** · Ajouter dans CI-04 une règle commune qui rend l’avis local sur le SHA suffisant pour poursuivre le relais. Conditionner la publication des avis et les changements de statut à l’autorisation GitHub applicable, puis faire renvoyer CI-05 et CI-07 à cette règle.

## Ce qui a été vérifié

- Le SHA ci-dessus correspond au `HEAD` initial de la branche et succède à `ddc0cd8`. Les fichiers du contrat et de la gouvernance correspondent aux objets Git revus.
- `In Progress` revient à l’auteur à la reprise. CI-06 et CI-07 renvoient à CI-04 pour la clôture ordinaire. #8 suit CI-08.
- CI-03 conditionne le push et le commentaire du relais publié à l’autorisation applicable. Les exemples CI-06 prennent la branche du brief. Le Markdown est le support commun et `/recap` est facultatif.
- CI-01 rattache DEV-001 au développement. CI-08 nomme les deux documents versionnés et inclut GOV-06. L’accord humain explicite sur le SHA et le pilote précèdent l’adoption de #8.

## Ce qui n’a pas été vérifié

- L’exécution du pilote complet avec SHA divergent et session interrompue, ainsi que l’accord humain d’adoption, relèvent des étapes distinctes de CI-08.
