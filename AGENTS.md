# Instructions de gouvernance — WAF Playground (racine projet)

Ce fichier est le point d'entrée pour les agents (Claude Code, Codex, futurs agents)
démarrant depuis la racine du projet `/home/merlin/Bureau/Merlin/demo/WAF-Playground/`.

## Source de vérité normative

La gouvernance complète se trouve dans le référentiel documentaire des spécifications :

```
WAF-Playground-Specifications/
├── AGENTS.md                           ← règles communes obligatoires
├── docs/architecture/
│   ├── AGENT-GOVERNANCE.md             ← GOV-01 à GOV-05 (autonomie, arbitrage, traçabilité)
│   ├── ARCHITECTURE-PRINCIPLES.md      ← ARC-01 à ARC-05 (SOLID pragmatique, frontières)
│   ├── CONTAINER-PACKAGING.md          ← PKG-01 à PKG-05 (packaging, offline, sécurité)
│   ├── COMPOSE-ORCHESTRATION.md        ← CMP-01 à CMP-06 (Compose, réseaux, profils)
│   ├── COMPONENT-INTEGRATION.md        ← INT-01 à INT-06 (WAF, cibles, corrélation)
│   └── ARCHITECTURE-QUALIFICATION.md   ← QUA-01 à QUA-05 (recette, preuves, blocages)
├── docs/governance/DECISIONS.md        ← registre des décisions D-01 à D-28+
├── docs/governance/PROGRESS.md         ← état officiel validé
├── docs/security/SECURITY.md           ← exigences sécurité SEC-001 à SEC-006
└── docs/INDEX.md                       ← index complet
```

## Lecture initiale obligatoire

Lire dans cet ordre avant tout travail :
1. `WAF-Playground-Specifications/AGENTS.md` — règles de gouvernance
2. `WAF-Playground-Specifications/docs/architecture/AGENT-GOVERNANCE.md` — GOV-01 à GOV-05
3. `PROGRESS.md` (racine projet) — état opérationnel courant
4. `WAF-Playground-Specifications/docs/governance/DECISIONS.md` — décisions validées
5. `WAF-Playground-Specifications/docs/INDEX.md` — index documentaire complet

## État du projet (au 12/12/2026)

- **LOT-00** : terminé, accord humain 11/12/2026. Anomalie H-3 nftables INDÉTERMINÉE (F4).
- **LOT-01** : clôturé, C-01 accordé 12/12/2026. 16/16 PASS ou accordés.
- **LOT-02** : implémenté 56/56 PASS. **C-02 en attente d'accord humain explicite** (bloquant LOT-03).
- **LOT-03** : plan révisé soumis, en attente d'accord humain avant implémentation.

## Exigences non négociables

- Isolation stricte : VM sans LAN/Internet, fail-closed, host-only uniquement après validation.
- Mono-agent V1/V2. TDD RED/GREEN/REFACTOR. Validation humaine avant et après chaque lot.
- Aucun secret en git. Aucune publication sans accord explicite.
- Campagnes interdites tant que l'isolation applicable n'est pas qualifiée (H-3 bloquant).

## Mission LOT-06 — exécution autonome jusqu’à la soumission de C-06

- À chaque reprise, lire le dernier état de `PROGRESS.md` et reprendre la première action autorisée qui fait avancer un critère C-06. L’autorisation d’exécuter la mission a déjà été donnée. Les décisions courantes et réversibles se prennent sans confirmation intermédiaire.
- Enchaîner implémentation, TDD, intégration, qualification, non-régression et collecte des preuves. Après chaque résultat intermédiaire, exécuter la prochaine action possible. Si un contrôle est bloqué, traiter les autres en parallèle de la résolution du blocage, sans enfreindre DEV-001. Le journal doit permettre de reprendre avec les commandes, les résultats et les obstacles exacts.
- Confier la revue indépendante à Claude Code en lui demandant explicitement de challenger les hypothèses, les verdicts et la portée des preuves. Appliquer et tester les corrections qui en découlent, puis relancer la revue sans demander à l’utilisateur de faire le relais à chaque itération.
- Avant de rendre la main, relire la liste des critères C-06. La mission réussit uniquement quand le dossier de qualification complet est prêt et **C-06 est soumis à l’accord humain final**. Un PASS local, un verdict partiel, une image construite ou un bilan ne sont que des étapes.
- Si aucune action autorisée ne permet d’avancer, consigner le blocage, les tentatives et les critères qu’il empêche de vérifier. Solliciter l’utilisateur seulement pour une décision structurante, une modification de périmètre ou de protections, une action non autorisée ou une intervention humaine indispensable. Le lot reste ouvert dans ce cas. Les protections et les critères de recette restent applicables à toutes les étapes.

## Structure du projet

```
WAF-Playground/
├── AGENTS.md                           ← ce fichier
├── CLAUDE.md                           ← instructions Claude Code (délègue à AGENTS.md)
├── PROGRESS.md                         ← journal opérationnel (source de reprise)
├── CONTEXT.md                          ← contexte de session courant
├── src/                                ← code applicatif LOT-01/02 (Python, React)
├── tests/                              ← tests Python
├── docs/                               ← documentation opérationnelle (preuves, guides)
├── infra/                              ← scripts d'infrastructure (LOT-00)
├── offline/                            ← bundles offline
├── handoffs/                           ← fichiers de reprise de session
└── WAF-Playground-Specifications/      ← référentiel documentaire normatif
```
