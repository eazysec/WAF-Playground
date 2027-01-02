---
id: FAQ-WATCHDOG-001
title: "Watchdog : état DEGRADED, permissions SQLite et isolation UNKNOWN"
lang: fr
audience: admin
domain: Observabilité
topics:
  - watchdog
  - état de santé
  - isolation réseau
status: QUALIFIED
qualified_ref: T-FAQ-qualification-20270102
summary: >
  Le watchdog surveille la santé des containers WAF. Trois problèmes fréquents :
  état DEGRADED sans explication visible, erreur de permissions sur la base SQLite
  (GV-10, correction chmod 600), et isolation UNKNOWN après redéploiement.
---

# Watchdog : état DEGRADED, permissions SQLite et isolation UNKNOWN

## Le watchdog et son rôle

Le watchdog est un processus qui tourne dans le container backend. Il vérifie périodiquement que :

- Le container WAF répond sur son port de santé.
- Les containers targets sont joignables depuis le réseau WAF.
- La base SQLite des observations est accessible en lecture/écriture.

Son état est visible dans le tableau de bord (`/`) et dans les indicateurs de santé.

## État DEGRADED

**Symptôme :** le watchdog affiche `DEGRADED` dans le tableau de bord, souvent sans message d'erreur explicite.

**Causes possibles :**

1. **Permissions SQLite (GV-10) :** la base d'observations a des permissions incorrectes (ex. 644 au lieu de 600). Le watchdog ne peut pas écrire.
2. **Container WAF injoignable :** `waf-waf` est en cours de redémarrage ou sur un réseau différent.
3. **Timeout de santé :** le check a dépassé son délai parce que le WAF était occupé (pic de charge).

**Diagnostic :**

```bash
# Consulter les logs watchdog dans le backend
docker logs waf-backend --tail=100 | grep -i watchdog

# Vérifier les permissions de la base SQLite
docker exec waf-backend ls -la /data/backend/*.db
```

## Correction des permissions SQLite (GV-10)

Si les permissions sont incorrectes (résultat `rw-r--r--` ou `rw-rw-r--`) :

```bash
docker exec waf-backend chmod 600 /data/backend/observations.db
# Ou, si le fichier a un nom différent
docker exec waf-backend ls /data/backend/
docker exec waf-backend chmod 600 /data/backend/<nom>.db
```

Redémarrer le backend après la correction :

```bash
docker restart waf-backend
```

## Isolation UNKNOWN après déploiement

**Symptôme :** après un redéploiement ou un redémarrage du lab, l'indicateur d'isolation du WAF affiche `UNKNOWN` pendant plusieurs minutes.

**Cause :** le watchdog a besoin d'un cycle de mesure complet (quelques minutes) pour établir l'état d'isolation. Ce n'est pas une erreur, c'est un état transitoire normal.

**Procédure :** attendre 2 à 5 minutes. Si l'état reste `UNKNOWN` après 5 minutes :

```bash
# Vérifier que les containers nécessaires au test d'isolation sont joignables
docker exec waf-backend ping -c 1 waf-waf
docker exec waf-backend ping -c 1 waf-juice-shop-baseline
```

Si un des containers ne répond pas, le redémarrer avec `start-v1.sh`.

## Redémarrer le watchdog seul

Le watchdog est intégré au processus backend. Il n'existe pas de commande pour le redémarrer indépendamment. Pour forcer un nouveau cycle :

```bash
docker restart waf-backend
```

Après redémarrage, le premier état watchdog est disponible dans les 30 à 60 secondes.
