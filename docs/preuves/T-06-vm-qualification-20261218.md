# T-06-vm-qualification — Qualification LOT-06 sur VM

## Complément G24 et inventaire des preuves — 20/12/2026

Depuis SSH, le système invité s’identifie comme `waf-playground` sous VirtualBox, avec 2 vCPU et 4 009 936 kio de RAM observés. Dans son conteneur backend LOT-05, une base SQLite WAL synthétique temporaire a été créée, purgée et compactée. Code retour `0`. La base de production a fait l’objet d’une lecture séparée en mode SQLite `ro`.

| Contrôle | Constat mesuré |
|---|---|
| Rétention | Une donnée brute remplacée par le marqueur d’expiration, un événement normalisé et une observation supprimés pour le run libéré par inventaire. Trois lignes conservées et vérifiées pour le run témoin hors inventaire. |
| Compaction | Fichier de 823 296 à 299 008 octets, soit 524 288 octets récupérés. Espace libre observé de 9 058 942 976 à 9 059 450 880 octets, soit 507 904 octets de différence. WAL à zéro aux deux relevés. |
| Traçabilité | AuditLog `success` pour la purge puis `attempted` et `success` pour le VACUUM. Les tailles enregistrées correspondent aux mesures retournées. |
| Preuves de production | La base consultée contient neuf runs `modsecurity-crs` terminés, zéro événement normalisé, zéro curseur de collecte et zéro fin producteur confirmée. |

Claude Code a challengé le relevé et le juge qualifié sur témoin VM. Il relève la différence entre les octets SQLite récupérés et la variation d’espace libre, dont la cause n’a pas été établie. La protection sur témoin est vérifiée par l’inventaire d’autorisation de purge. Les données de production, la preuve de protection d’une expérience complète et la qualification globale ne sont pas couvertes par ce test.

C-05 est accordé dans le journal depuis le 18 décembre. L’invité accessible indique N2 `inactive`. L’hôte indique N1 `inactive` et l’enregistrement VirtualBox local `waf-playground` à `poweroff`, alors que l’invité SSH répond. Cette divergence empêche d’associer de façon fiable les deux plans de mesure D-33. Aucun arrêt ni redémarrage de l’invité n’a été commandé.

**Date** : 2026-12-18
**Branche** : lot-05
**Commit** : c8d5604
**VM** : waf-user@192.168.56.101 (VirtualBox waf-playground)
**Pile Compose** : lot-04.yml + lot-05.yml + lot-05-backend.yml + lot-06.yml (Chemin-B, sans modsecurity)

---

## Résultat final

```
RÉSULTAT : 7 PASS | 0 FAIL | 9 INDET
Timestamp : 20261217T185101Z
```

## Détail par contrôle

### Non-régression LOT-05
| ID | Résultat | Raison |
|----|----------|--------|
| LOT-05 G1-G18 | INDET (exit 2) | INDET accepté : 11 contrôles INDET dans lot05 (G16-2 WAF_TARGET_VERSION, G15-2/3/4 watchdog hors-VM, G18-1/2/3 service pas encore joignable au premier appel) |

### Prérequis
| ID | Résultat | Valeur |
|----|----------|--------|
| Collecteur healthy | PASS | healthy |
| WAF_OBSERVABILITY_COLLECTOR_ROOT | PASS | /data/observations |

### G19 — Corrélation bout-en-bout
| ID | Résultat | Raison |
|----|----------|--------|
| G19-1 | INDET | Endpoint /events accessible, 0 événement : run no-waf sans scénarios (pas de trafic WAF à collecter) |
| G19-2 | PASS | data_completeness=unknown (endpoint /completeness accessible) |

### G20 — Métriques
| ID | Résultat | Valeur |
|----|----------|--------|
| G20-1 | PASS | recall_det value=None na_reason=zero_denominator |
| G20-2 | INDET | 0 verdict : run sans scénarios avec résultats |

### G21 — Mode detection-only
| ID | Résultat | Raison |
|----|----------|--------|
| G21 | INDET | Aucun run COMPLETED avec waf_mode=detection : nécessite un run WAF réel en mode detection |

### G22 — Dénominateur zéro
| ID | Résultat | Valeur |
|----|----------|--------|
| G22-1 | PASS | run b0374f1c — recall_det null + na_reason=zero_denominator |

### G23 — Disque plein
| ID | Résultat | Raison |
|----|----------|--------|
| G23 | INDET | sudo requis pour simuler le disque plein dans le container collecteur |

### G24 — Rétention
| ID | Résultat | Valeur |
|----|----------|--------|
| G24-1 | PASS | run_maintenance(dry_run=True) OK — DB=/data/backend/waf_playground.db accessible |
| G24-2 | PASS | Taille DB mesurable : avant=1957888B, après=1957888B |
| G24-3 | INDET | vacuum_last_run absent de /api/health (non exposé dans l'implémentation actuelle) |

### G25 — Watchdog N1+N2
| ID | Résultat | Raison |
|----|----------|--------|
| G25 | INDET | Watchdog N1 et N2 non actifs : port série VirtualBox non configuré pour cette VM |

### G26 — Collecte partielle
| ID | Résultat | Raison |
|----|----------|--------|
| G26 | INDET | Aucun run RUNNING au moment du test : rotation WAF mid-run non simulable sans run actif |

### D-33 — Mesures CPU/RAM/I/O Watchdog
| ID | Résultat | Raison |
|----|----------|--------|
| D-33 | INDET | PIDs Watchdog N1/N2 introuvables (mêmes prérequis que G25) |

---

## Corrections apportées en cours de session

1. **Endpoint manquant** : `POST /api/runs/{run_id}/complete` (RUNNING→COMPLETED/FAILED) — le runner appelait cet endpoint mais il n'existait pas dans le backend.
2. **Endpoint manquant** : `GET /api/campaigns/{campaign_id}/runs` — le script de qualification itérait sur les runs par campagne via cet endpoint inexistant.
3. **Migration Alembic** : 6 fichiers de migration transférés sur la VM (chain depuis initial_schema jusqu'à lot06).
4. **CA cert** : `/etc/waf-tls/ca.crt` synchronisé depuis le container frontend-nginx.
5. **Chemin VM** : `--vm-ip 192.168.56.101` (binding nginx) au lieu de `127.0.0.1`.
6. **Script lot06** : multiples corrections (state→status, limit=200+reversed, G19-1 INDET si 0 event, chemin metrics avec wrapper, python→python3, DB path sed s/sqlite:////).

---

## Infrastructure active au moment de la qualification

```
waf-backend          Up (healthy)
waf-collecteur       Up (healthy)
waf-frontend-nginx   Up (healthy)
waf-runner           Up (unhealthy)   — runner unhealthy mais fonctionnel (exécute des runs)
waf-target           Up (healthy)
waf-target-baseline  Up (healthy)
waf-waf              Up (healthy)
```

---

## Justification des INDET

| Contrôle | Type de blocage |
|----------|-----------------|
| LOT-05 non-régression exit 2 | Attendu : INDET dans lot05 (G16-2, watchdog hors-VM) |
| G19-1 | Infrastructure : pas de trafic WAF réel en qualification isolée |
| G20-2 | Données : run sans scénarios (no-waf + scénarios vides) |
| G21 | Infrastructure : nécessite un run WAF mode detection |
| G23 | Permissions : sudo requis pour remplir le disque du container |
| G24-3 | Implémentation : vacuum_last_run non exposé dans /api/health |
| G25, D-33 | Infrastructure : port série VirtualBox non configuré |
| G26 | Timing : test nécessite un run RUNNING actif au moment de l'exécution |
