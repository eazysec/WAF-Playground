---
id: FAQ-DEPLOY-001
title: "Démarrage du lab : start-v1.sh et variables d'environnement"
lang: fr
audience: both
themes:
  - deploy
  - start-v1.sh
  - config.env
  - VM_IP
  - PLAYGROUND_ACTIVE_TARGETS
status: QUALIFIED
qualified_ref: T-FAQ-qualification-20270102
summary: >
  start-v1.sh est le seul point d'entrée autorisé pour démarrer le lab.
  Il attend obligatoirement --targets et lit config.env pour injecter
  les variables d'environnement (VM_IP, PLAYGROUND_ACTIVE_TARGETS, etc.).
  Un appel direct à docker compose sans passer par start-v1.sh laisse
  les targets déconnectées des réseaux WAF et provoque des erreurs 502.
---

# Démarrage du lab : start-v1.sh et variables d'environnement

## Symptômes fréquents

- Erreur **502 Bad Gateway** sur les targets (Juice Shop, DVWA).
- Cible absente du sélecteur dans l'interface Playground ou Campaigns.
- Le WAF ne reçoit aucun trafic alors que les containers sont démarrés.
- Variable `VM_IP` non reconnue dans les logs du backend.

## Cause racine

`docker compose up` démarré directement (sans `start-v1.sh`) ne charge ni `config.env`, ni les fichiers compose des targets. Les targets ne rejoignent pas les réseaux Docker du WAF, ce qui rend leurs adresses inaccessibles depuis le container WAF.

## Procédure correcte

```bash
# 1. Vérifier que config.env est présent et contient VM_IP
cat /home/waf-user/WAF-Playground/exploitation/config.env

# 2. Démarrer le lab via le script officiel
cd /home/waf-user/WAF-Playground
bash start-v1.sh --targets juice-shop,dvwa
```

Le paramètre `--targets` est **obligatoire**. Sans lui, le script s'arrête avec une erreur explicite.

## Variables d'environnement indispensables

| Variable | Source | Rôle |
|---|---|---|
| `VM_IP` | `config.env` | Adresse IP de la VM, injectée dans le frontend et le backend |
| `PLAYGROUND_ACTIVE_TARGETS` | `config.env` ou `.env` | Liste des targets visibles dans l'interface |
| `WAF_COMPOSE_PROJECT` | `config.env` | Nom du projet Docker Compose (défaut : `waf`) |

Si `config.env` est absent ou ne contient pas `VM_IP`, créer ou compléter le fichier :

```bash
cat /home/waf-user/WAF-Playground/exploitation/config.env.example \
  > /home/waf-user/WAF-Playground/exploitation/config.env
# Remplacer 0.0.0.0 par l'IP réelle de la VM
sed -i 's/VM_IP=0.0.0.0/VM_IP=192.168.56.101/' \
  /home/waf-user/WAF-Playground/exploitation/config.env
```

## Vérification

```bash
# Les targets doivent apparaître dans les réseaux Docker du WAF
docker network inspect waf_waf-juice-shop-net | grep -E "Name|IPv4"
```

Si une target n'est pas dans le réseau, la redémarrer avec `start-v1.sh --targets <cible>`.

## Points d'attention

- `start-v1.sh` exige que le fichier `.env` existe à la racine du projet. Ce fichier est généré automatiquement par le script à chaque appel. Ne pas l'éditer manuellement.
- Sur la VM, travailler toujours dans `/home/waf-user/WAF-Playground/`, jamais dans une copie locale.
