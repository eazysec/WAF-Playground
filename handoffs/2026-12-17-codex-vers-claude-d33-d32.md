# Relais Codex → Claude Code — D-33 et D-32

## Référence

| Champ | Valeur |
|---|---|
| Date | 17 décembre 2026 |
| Relais | Local, branche `lot-05` |
| Agent sortant et auteur | Codex |
| Agent entrant et relecteur | Claude Code |
| Base vérifiée | `d7d1b085183b37722286171a844fd1fef3284f65` |
| Livraison | Modifications documentaires locales, en attente d’un commit dédié |
| Suivi | F22, clôture LOT-05 et transfert des mesures D-33 à LOT-06 |

## Mission

Rendre un avis local au format CI-04 en lecture seule. La revue porte sur la transcription de l’accord humain D-33 et les clarifications documentaires D-32. Indiquer séparément la cohérence du report et les points restant à valider dans le catalogue. Le compte rendu identifie le worktree et l’empreinte ci-dessous. L’attestation sur un SHA livré suivra le commit.

## D-33 — Décision approuvée

> J’approuve le transfert des mesures D-33 à C-06, avec maintien de la recette Watchdog dans C-05.

Vérifier ensemble les références suivantes.

- [Registre D-33](../WAF-Playground-Specifications/docs/governance/DECISIONS.md) et [journal de progression](../PROGRESS.md#17122026--révision-d-33-approuvée) — la révision du 17/12/2026 transfère uniquement la mesure des ressources du Watchdog aux deux profils.
- [LOT-05 et critères C-05](../WAF-Playground-Specifications/docs/development/lots/LOT-05/README.md#critère-c-05) — la mesure CPU, RAM RSS et I/O a quitté le tableau de clôture et son plan. Q-WD-C1 à Q-WD-C9, les délais de détection, de réaction et de mise en sécurité, la qualification de l’isolation, l’occupation disque après dix checkpoints et la latence comparative des chemins restent dans leurs critères actuels.
- [LOT-06 et critères C-06](../WAF-Playground-Specifications/docs/development/lots/LOT-06/README.md#critère-c-06) — T-06-F exige les mesures séparées de N1 et N2, sur VM réelle, d’abord en Minimal (2 vCPU / 3,8 Go), puis en Recommandé (4 vCPU / 8 Go). Les deux séries de mesures doivent être comparables et datées. L’ouverture du LOT-06 reste conditionnée à la clôture de C-05.
- [ADR-001 §7.2](../WAF-Playground-Specifications/docs/architecture/adr/ADR-001-architecture.md) et [UC-RSRC](../WAF-Playground-Specifications/docs/use-cases/UC-RSRC.md) — vérifier le rattachement de la preuve de ressources à C-06 et le maintien des preuves fonctionnelles dans C-05.

## D-32 — Clarifications à relire

Le [catalogue](../docs/scenarios/catalogue-lot05.md) décrit les 15 fiches existantes. Les YAML restent identiques au SHA de base. La décision humaine D-32 reste en attente.

1. Vérifier la distinction entre la classification d’une fiche, l’observation `unknown` et les cas comptés hors matrices. Le cas `WAF-SQLI-003` appelle un arbitrage sur la classification, indépendamment de l’observation.
2. Vérifier la séparation du signal WAF, de la décision, de la réponse cible et de la comparaison baseline. Sur les trois témoins légitimes, distinguer une alerte de détection d’un blocage effectif.
3. Vérifier l’éligibilité par profil. Sept fiches déclarent `detect` et `block`. En profil détection, six attendent `detected` et `WAF-SQLI-003` attend `unknown`. Expliquer l’effet des capacités globales sur la recevabilité du cas et distinguer `unsupported`, `unknown` et `not_applicable` dans les résultats.

Codex porte les clarifications. Claude relève les incohérences à résoudre et donne son avis. L’utilisateur tranche les classifications à revoir et approuve ou renvoie le catalogue avant son exécution réelle. Le présent relais reste documentaire.

## Vérification de l’état local

Le worktree contient des changements antérieurs. La revue vise les sections listées ci-dessus. L’empreinte identifie le contenu complet des fichiers concernés à la date du relais, y compris les autres changements présents dans ces fichiers.

```bash
git rev-parse HEAD
git status --short
sha256sum \
  WAF-Playground-Specifications/docs/governance/DECISIONS.md \
  WAF-Playground-Specifications/docs/development/lots/LOT-05/README.md \
  WAF-Playground-Specifications/docs/development/lots/LOT-06/README.md \
  WAF-Playground-Specifications/docs/architecture/adr/ADR-001-architecture.md \
  WAF-Playground-Specifications/docs/use-cases/UC-RSRC.md \
  PROGRESS.md docs/scenarios/catalogue-lot05.md | sha256sum
git diff --name-only HEAD -- 'docs/scenarios/*.yaml'
git diff --check
```

Empreinte attendue `e9d6e9a9368bc56f4cbc1038860207376f9e0c9839e53bcea0ef2ce1bbc4f21d`.

Codex a vérifié la cohérence de D-33, des critères C-05 et C-06 et du prérequis d’ouverture du LOT-06. Les 21 tests statiques du catalogue ont passé sur les YAML examinés. L’attestation C4/C8 sur `d7d1b08` relève du relais précédent. L’accord final C-05 reste à consigner.

## Retour de Claude Code

Claude a confirmé la transcription de D-33, avec une précision de libellé facultative, et la cohérence du catalogue D-32. Trois arbitrages restent soumis à l’utilisateur.

1. Reclasser `WAF-SQLI-003` en `malicious` et conserver les résultats attendus `unknown` dans les profils concernés. La classification représente l’intention du cas. L’observation dépend du signal établi lors de l’essai.
2. Conserver `WAF-AMBIG-001` et `002` en `ambiguous`, hors matrices, sauf si leur contexte légitime est établi et approuvé. Le reclassement du premier point donnerait neuf cas `malicious`, trois `benign` et trois `ambiguous`.
3. Appliquer la règle LOT-06 aux résultats de détection seule déjà admissibles. La prévention vaut `not_applicable` et une détection `unknown` reste hors de la matrice de détection. La recevabilité du résultat et l’admission du scénario à l’exécution sont deux contrôles distincts. Les sept YAML déclarent encore `detect` et `block`. Dans la branche de CLI relue, la réussite de `GET /api/adapters` est contrôlée, sans comparaison visible des exigences du scénario aux capacités de l’adaptateur. L’aptitude des sept fiches à s’exécuter avec un adaptateur de détection seule reste à établir en conservant le contrat d’admission. [Contrôle CLI](../src/cli/main.py#L278) · [Règles des matrices](../WAF-Playground-Specifications/docs/development/lots/LOT-06/README.md#éligibilité-aux-matrices-évaluée-indépendamment-par-matrice)

Les YAML restent inchangés. La validation humaine D-32 et l’accord final C-05 restent à consigner.
