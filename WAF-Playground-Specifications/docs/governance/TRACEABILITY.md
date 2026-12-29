# Matrice de traçabilité
Chaque clause du prompt est conservée dans son document normatif. Les tests sont des familles à détailler avant validation de chaque lot. La colonne **UC** renvoie aux cas d'utilisation du catalogue [docs/use-cases/INDEX.md](../use-cases/INDEX.md) — F26.
Chaîne complète : Exigence → UC → Critère d'acceptation → Test → Résultat → Preuve → Recette.
Pour les exigences non fonctionnelles ou de sécurité, un UC intermédiaire n'est pas toujours pertinent : la traçabilité directe vers les contrôles techniques est conservée.

| Exigence | Source | Document | UC | Lot / critère / test |
|---|---|---|---|---|
| VISION-001 | [Prompt §2](SOURCE.md) | [VISION.md](../features/VISION.md#vision-001) | — | [LOT-09](../development/lots/LOT-09/README.md) / C-09 / T-09 |
| VISION-002 | [Prompt §2](SOURCE.md) | [VISION.md](../features/VISION.md#vision-002) | UC-CAMP, UC-TUN, UC-PED | [LOT-09](../development/lots/LOT-09/README.md) / C-09 / T-09 |
| VISION-003 | [Prompt §2](SOURCE.md) | [VISION.md](../features/VISION.md#vision-003) | — | [LOT-09](../development/lots/LOT-09/README.md) / C-09 / T-09 |
| VISION-004 | [Prompt §2](SOURCE.md) | [VISION.md](../features/VISION.md#vision-004) | UC-EXT | [LOT-09](../development/lots/LOT-09/README.md) / C-09 / T-09 |
| VISION-005 | [Prompt §2](SOURCE.md) | [VISION.md](../features/VISION.md#vision-005) | — | [LOT-09](../development/lots/LOT-09/README.md) / C-09 / T-09 |
| FUN-001 | [Prompt §3](SOURCE.md) | [SPECIFICATIONS.md](../features/SPECIFICATIONS.md#fun-001) | UC-WAF | [LOT-04](../development/lots/LOT-04/README.md) / C-04 / T-04 |
| FUN-002 | [Prompt §3](SOURCE.md) | [SPECIFICATIONS.md](../features/SPECIFICATIONS.md#fun-002) | UC-TGT | [LOT-03](../development/lots/LOT-03/README.md) / C-03 / T-03 |
| FUN-003 | [Prompt §3](SOURCE.md) | [SPECIFICATIONS.md](../features/SPECIFICATIONS.md#fun-003) | UC-SCN, UC-CAMP | [LOT-05](../development/lots/LOT-05/README.md) / C-05 / T-05 |
| FUN-004 | [Prompt §3](SOURCE.md) | [SPECIFICATIONS.md](../features/SPECIFICATIONS.md#fun-004) | UC-CAMP | [LOT-05](../development/lots/LOT-05/README.md) / C-05 / T-05 |
| FUN-005 | [Prompt §3](SOURCE.md) | [SPECIFICATIONS.md](../features/SPECIFICATIONS.md#fun-005) | UC-CAMP, UC-CKPT | [LOT-05](../development/lots/LOT-05/README.md) / C-05 / T-05 |
| FUN-006 | [Prompt §3](SOURCE.md) | [SPECIFICATIONS.md](../features/SPECIFICATIONS.md#fun-006) | UC-OBS, UC-MET | [LOT-06](../development/lots/LOT-06/README.md) / C-06 / T-06 |
| FUN-007 | [Prompt §3](SOURCE.md) | [SPECIFICATIONS.md](../features/SPECIFICATIONS.md#fun-007) | UC-TUN | [LOT-08](../development/lots/LOT-08/README.md) / C-08 / T-08 |
| FUN-008 | [Prompt §3](SOURCE.md) | [SPECIFICATIONS.md](../features/SPECIFICATIONS.md#fun-008) | UC-D5, UC-PED | [LOT-07](../development/lots/LOT-07/README.md) / C-07 / T-07 |
| FUN-009 | [Prompt §3](SOURCE.md) | [SPECIFICATIONS.md](../features/SPECIFICATIONS.md#fun-009) | UC-PED | [LOT-08](../development/lots/LOT-08/README.md) / C-08 / T-08 |
| FUN-010 | [Prompt §3](SOURCE.md) | [SPECIFICATIONS.md](../features/SPECIFICATIONS.md#fun-010) | UC-MET, UC-DATA | [LOT-08](../development/lots/LOT-08/README.md) / C-08 / T-08 |
| FUN-011 | [Prompt §3](SOURCE.md) | [SPECIFICATIONS.md](../features/SPECIFICATIONS.md#fun-011) | UC-EXT | [LOT-09](../development/lots/LOT-09/README.md) / C-09 / T-09 |
| SEC-001 | [Prompt §4](SOURCE.md) | [SECURITY.md](../security/SECURITY.md#sec-001) | UC-INST, UC-ISOL | [LOT-00](../development/lots/LOT-00/README.md) / C-00 / T-00 |
| SEC-002 | [Prompt §4](SOURCE.md) | [SECURITY.md](../security/SECURITY.md#sec-002) | UC-ISOL, UC-TLS | [LOT-00](../development/lots/LOT-00/README.md) / C-00 / T-00 |
| SEC-003 | [Prompt §4](SOURCE.md) | [SECURITY.md](../security/SECURITY.md#sec-003) | UC-TGT, UC-SCN | [LOT-00](../development/lots/LOT-00/README.md) / C-00 / T-00 |
| SEC-004 | [Prompt §4](SOURCE.md) | [SECURITY.md](../security/SECURITY.md#sec-004) | UC-OFFLINE, UC-LIFECYCLE | [LOT-00](../development/lots/LOT-00/README.md) / C-00 / T-00 |
| SEC-005 | [Prompt §4](SOURCE.md) | [SECURITY.md](../security/SECURITY.md#sec-005) | UC-INST, UC-OFFLINE | [LOT-00](../development/lots/LOT-00/README.md) / C-00 / T-00 |
| SEC-006 | [Prompt §4](SOURCE.md) | [SECURITY.md](../security/SECURITY.md#sec-006) | UC-WD, UC-ISOL, UC-CKPT | [LOT-00](../development/lots/LOT-00/README.md) / C-00 / T-00 |
| UX-001 | [Prompt §5](SOURCE.md) | [UI-UX.md](../design/UI-UX.md#ux-001) | UC-DEMO | [LOT-01](../development/lots/LOT-01/README.md) / C-01 / T-01 |
| UX-002 | [Prompt §5](SOURCE.md) | [UI-UX.md](../design/UI-UX.md#ux-002) | UC-CAMP, UC-MET | [LOT-01](../development/lots/LOT-01/README.md) / C-01 / T-01 |
| UX-003 | [Prompt §5](SOURCE.md) | [UI-UX.md](../design/UI-UX.md#ux-003) | UC-D5 | [LOT-01](../development/lots/LOT-01/README.md) / C-01 / T-01 |
| UX-004 | [Prompt §5](SOURCE.md) | [UI-UX.md](../design/UI-UX.md#ux-004) | UC-D5 | [LOT-01](../development/lots/LOT-01/README.md) / C-01 / T-01 |
| UX-005 | [Prompt §5](SOURCE.md) | [UI-UX.md](../design/UI-UX.md#ux-005) | UC-PED | [LOT-01](../development/lots/LOT-01/README.md) / C-01 / T-01 |
| UX-006 | [Prompt §5](SOURCE.md) | [UI-UX.md](../design/UI-UX.md#ux-006) | UC-CKPT, UC-WAF | [LOT-01](../development/lots/LOT-01/README.md) / C-01 / T-01 |
| UX-007 | [Prompt §5](SOURCE.md) | [UI-UX.md](../design/UI-UX.md#ux-007) | UC-ISOL | [LOT-01](../development/lots/LOT-01/README.md) / C-01 / T-01 |
| UX-008 | [Prompt §5](SOURCE.md) | [UI-UX.md](../design/UI-UX.md#ux-008) | UC-MET | [LOT-01](../development/lots/LOT-01/README.md) / C-01 / T-01 |
| DEV-001 | [Prompt §6](SOURCE.md) | [DEVELOPMENT.md](../development/DEVELOPMENT.md#dev-001) | — | [LOT-00](../development/lots/LOT-00/README.md) / C-00 / T-00 |
| DEV-002 | [Prompt §6](SOURCE.md) | [DEVELOPMENT.md](../development/DEVELOPMENT.md#dev-002) | — | [LOT-00](../development/lots/LOT-00/README.md) / C-00 / T-00 |
| DEV-003 | [Prompt §6](SOURCE.md) | [DEVELOPMENT.md](../development/DEVELOPMENT.md#dev-003) | — | [LOT-00](../development/lots/LOT-00/README.md) / C-00 / T-00 |
| DEV-004 | [Prompt §6](SOURCE.md) | [DEVELOPMENT.md](../development/DEVELOPMENT.md#dev-004) | — | [LOT-00](../development/lots/LOT-00/README.md) / C-00 / T-00 |
| DEV-005 | [Prompt §6](SOURCE.md) | [DEVELOPMENT.md](../development/DEVELOPMENT.md#dev-005) | — | [LOT-00](../development/lots/LOT-00/README.md) / C-00 / T-00 |
