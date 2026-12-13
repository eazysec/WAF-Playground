# Index documentaire — WAF Playground (projet)

Index de la documentation opérationnelle du projet (preuves, guides, architecture produite).
Pour le référentiel normatif des spécifications, voir `WAF-Playground-Specifications/docs/INDEX.md`.

## Documents racine

- [AGENTS.md](../AGENTS.md) — instructions de gouvernance (entrée agents)
- [CLAUDE.md](../CLAUDE.md) — instructions Claude Code
- [PROGRESS.md](../PROGRESS.md) — journal opérationnel (reprise de session)
- [CONTEXT.md](../CONTEXT.md) — contexte session courant

## Architecture produite

- [docs/architecture/frontend-stack.md](architecture/frontend-stack.md) — stack frontend réelle vs specs (LOT-01)
- [docs/architecture/F6-procedure-offline.md](architecture/F6-procedure-offline.md) — procédure offline npm/vite (LOT-01)

## Guides

- [docs/guides/installation-manuelle.md](guides/installation-manuelle.md) — installation VM pas à pas (LOT-00)

## Preuves d'exécution

- [docs/preuves/](preuves/) — preuves datées par lot et tâche
  - T-00-A à T-00-J (LOT-00)
  - T-01 : audit D5, recette accessibilité Firefox, T-01-G vérification RequestJourney
  - T-02 : tests API, migrations, backup/restore, CLI (LOT-02)
  - F6-vm-offline-20261212 : npm ci + vite build dans la VM (LOT-01)

## Conception

- [docs/design/studio-d5.md](design/studio-d5.md) — spécification D5 Cyber Investigation Studio
- [docs/design/wireframes/](design/wireframes/) — maquettes HTML statiques (LOT-01)

## Handoffs

- [handoffs/](../handoffs/) — fichiers de reprise de session entre agents
