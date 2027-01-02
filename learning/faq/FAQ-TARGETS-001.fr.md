---
id: FAQ-TARGETS-001
title: "Targets : bind mounts, DNS, et targets actives"
lang: fr
audience: both
themes:
  - targets
  - bind-mount
  - DNS
  - PLAYGROUND_ACTIVE_TARGETS
  - start-v1.sh
status: QUALIFIED
qualified_ref: T-FAQ-qualification-20270102
summary: >
  Les targets (Juice Shop, DVWA) sont configurées via bind mounts, pas via
  la reconstruction de l'image. DNS des containers résolu tardivement :
  attendre quelques secondes après démarrage avant de lancer une campagne.
  PLAYGROUND_ACTIVE_TARGETS contrôle les targets visibles dans l'interface.
---

# Targets : bind mounts, DNS, et targets actives

## Comment fonctionnent les targets

Chaque target (ex. Juice Shop) est un container Docker. Sa configuration (ports, variables d'environnement) est définie dans un fichier compose spécifique chargé par `start-v1.sh`. Les fichiers de code applicatif des targets sont montés via **bind mounts** depuis `targets/` vers les containers, sans reconstruction d'image.

**Conséquence directe :** si vous modifiez un fichier dans `targets/`, le changement est visible immédiatement dans le container (sans rebuild). En revanche, si vous ajoutez ou supprimez un module Python/Node.js, il faut reconstruire l'image.

## Targets non visibles dans l'interface

**Symptôme :** la target démarrée n'apparaît pas dans le sélecteur Playground ou Campaigns.

**Cause :** `PLAYGROUND_ACTIVE_TARGETS` ne contient pas le nom de la target, ou la target n'est pas dans le réseau Docker du WAF.

**Vérification et correction :**

```bash
# Voir les targets actives déclarées
grep PLAYGROUND_ACTIVE_TARGETS /home/waf-user/WAF-Playground/exploitation/config.env

# Redémarrer avec les bonnes targets
bash start-v1.sh --targets juice-shop,dvwa
```

Le nom de chaque target dans `--targets` doit correspondre exactement aux clés déclarées dans `targets.yml`.

## Erreur DNS (résolution tardive)

**Symptôme :** la première requête vers une target échoue avec une erreur de connexion, puis fonctionne.

**Cause :** le DNS interne de Docker (résolveur à `127.0.0.11`) peut mettre quelques secondes à résoudre le nom d'un container fraîchement démarré.

**Procédure :** attendre 5 à 10 secondes après le démarrage avant de lancer une campagne ou un tir Playground. Si le problème persiste, vérifier que le container target est dans le bon réseau :

```bash
docker network inspect waf_waf-juice-shop-net | grep -A5 "Containers"
```

## Modifier la configuration d'une target

Les targets sont définies dans `targets.yml` à la racine du projet. Ce fichier est bind-monté en lecture seule dans le backend. Après une modification :

1. Vérifier la syntaxe YAML : `python3 -c "import yaml; yaml.safe_load(open('targets.yml'))"`
2. Redémarrer le backend pour recharger la configuration : `docker restart waf-backend`

## Reconstruire l'image d'une target

Si vous avez ajouté une dépendance Python ou Node.js dans le code de la target :

```bash
# Identifier le nom de l'image de la target
docker inspect waf-target | grep Image

# Reconstruire l'image (depuis la racine du projet)
docker build -t playground-target:latest ./targets/
```

Après reconstruction, redémarrer avec `start-v1.sh --targets <cible>`.
