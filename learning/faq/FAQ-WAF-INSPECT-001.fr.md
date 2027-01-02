---
id: FAQ-WAF-INSPECT-001
title: "Le WAF bloque mes requêtes vers /lab/encoding/ ou /lab/benign/ avant qu'elles atteignent la cible"
lang: fr
audience: learner
domain: WAF
topics:
  - WAF mode prévention
  - HTTP Playground
  - ateliers
  - analyse encodage
status: DRAFT
summary: >
  En mode prévention (blocking), le WAF inspecte et bloque les requêtes qui contiennent
  des patterns malveillants — même si ces requêtes servent à observer le comportement
  du labo. Deux solutions : passer en mode détection pour l'analyse, ou utiliser
  HTTP Playground (qui passe par le WAF) en sachant que certaines requêtes seront bloquées.
---

# Le WAF bloque mes requêtes vers /lab/encoding/ ou /lab/benign/ avant qu'elles atteignent la cible

## Symptôme

Vous suivez l'atelier W-13 (évasion WAF) et vos commandes curl retournent HTTP 403 au lieu de la
réponse JSON attendue de `/lab/encoding/`. Exemple :

```bash
curl -sk "https://$VM_IP/lab/encoding/?input=%2e%2e%2fetc%2fpasswd"
# Retourne : 403 Forbidden — au lieu de {"input_received": "..."}
```

Le même problème peut survenir avec `/lab/benign/` quand l'input contient des mots-clés SQL ou
des patterns XSS (ateliers W-05b, W-06).

## Cause

Le WAF est en mode prévention (`rule_engine=blocking`). Il inspecte tous les paramètres de la
requête avant de la transmettre à la cible. Si un paramètre contient un pattern reconnu comme
malveillant — comme `%2e%2e%2f` (path traversal encodé) ou `OR 1=1` (injection SQL) — le WAF
bloque la requête avec HTTP 403 ou 429.

La requête n'atteint jamais `/lab/encoding/` ou `/lab/benign/`. La cible ne retourne donc aucune
réponse JSON.

Ce comportement est **correct** : c'est exactement ce que le WAF est censé faire. Mais pour
analyser ce que la cible reçoit en entrée, il faut que la requête passe jusqu'à la cible.

## Solution — Passer en mode détection pour l'analyse

Basculer temporairement en mode détection avant de lancer les requêtes d'analyse :

```bash
export VM_IP=192.168.56.101

# Passer en mode détection
curl -sk -X POST https://$VM_IP/api/waf/config \
  -H "Content-Type: application/json" \
  -d '{"params": {"rule_engine": "detection"}}'

# Vérifier
curl -sk https://$VM_IP/api/waf/config | python3 -c \
  "import sys,json; print('rule_engine:', json.load(sys.stdin).get('rule_engine'))"
# Attendu : detection

# Lancer maintenant vos requêtes d'analyse
curl -sk "https://$VM_IP/lab/encoding/?input=%2e%2e%2fetc%2fpasswd" | python3 -m json.tool

# Revenir en mode prévention après l'analyse
curl -sk -X POST https://$VM_IP/api/waf/config \
  -H "Content-Type: application/json" \
  -d '{"params": {"rule_engine": "blocking"}}'
```

En mode détection, le WAF logue les alertes mais laisse passer les requêtes. La cible reçoit
l'input et retourne sa réponse JSON.

## Note pédagogique

Le fait que le WAF bloque ces requêtes en mode prévention EST l'observation attendue : cela
démontre que le WAF inspecte et bloque les patterns malveillants, même quand ils sont dans un
contexte d'analyse.

Pour observer le résultat **applicatif** (ce que la cible reçoit), il faut lever le blocage WAF.
Pour observer le **comportement WAF** (blocage ou non), rester en mode prévention et noter les
HTTP 403 retournés.

## Voir aussi

- Atelier W-13 (Techniques d'évasion de WAF) — étape 1b
- Atelier W-05b (Signature WAF vs attaque réelle) — étapes 1 et 3
- `GET /api/waf/config` pour vérifier le mode actif
