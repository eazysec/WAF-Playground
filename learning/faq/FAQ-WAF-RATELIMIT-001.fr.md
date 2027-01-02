---
id: FAQ-WAF-RATELIMIT-001
title: "Ma règle ip.* ModSecurity ne bloque jamais, même après 6 tentatives"
lang: fr
audience: learner
domain: WAF
topics:
  - ModSecurity 3.x
  - rate limiting
  - collections ip.*
  - Rule Lab
status: DRAFT
summary: >
  Dans ModSecurity 3.x (libmodsecurity3) avec le connecteur nginx, la collection ip.* ne
  persiste pas entre les requêtes. setvar:ip.auth_fail=+1 incrémente le compteur pour la
  transaction courante, puis la mémoire est libérée. La règle qui vérifie @gt 5 lit donc
  toujours 1, jamais 6. C'est une limite de libmodsecurity3, pas une erreur de syntaxe.
---

# Ma règle ip.* ModSecurity ne bloque jamais, même après 6 tentatives

## Symptôme

Vous avez appliqué ce custom_fragment via le Rule Lab :

```
SecRule REQUEST_URI "@contains /lab/auth/login" "id:8002,phase:2,pass,nolog,chain"
  SecRule REQUEST_METHOD "@streq POST" "setvar:ip.auth_fail=+1,expirevar:ip.auth_fail=60"
SecRule ip.auth_fail "@gt 5" "id:8003,phase:1,deny,status:429,log,msg:'Brute force WAF'"
```

`in_sync=true` dans le Rule Lab. `z-93-custom.conf` est bien écrit sur le WAF. Mais toutes les
requêtes POST `/lab/auth/login` retournent HTTP 200, même après 10, 20, 30 tentatives. La règle
8003 ne se déclenche jamais.

## Cause

**Limite de libmodsecurity3 (ModSecurity 3.x) :** la collection `ip.*` ne persiste pas entre les
transactions dans le connecteur nginx. ModSecurity 2.x (Apache) stockait les collections dans la
mémoire APR partagée entre les processus, ce qui permettait aux compteurs de survivre d'une
requête à l'autre. Ce mécanisme n'est pas implémenté dans libmodsecurity3.

`setvar:ip.auth_fail=+1` écrit le compteur dans la mémoire de la transaction courante. Quand la
transaction se termine, cette mémoire est libérée. La transaction suivante repart d'un compteur
à zéro. La règle `@gt 5` lit donc toujours la valeur 1 (ou 0 selon la phase), jamais 6.

Ce comportement est confirmé expérimentalement dans ce lab. Il n'y a pas d'erreur de syntaxe :
`nginx -t` passe, les règles sont chargées, mais le compteur ne s'accumule pas.

## Ce que vous pouvez observer

Dans les logs WAF :

```bash
docker exec waf-waf cat /opt/owasp-crs/rules/z-93-custom.conf
# Les règles 8002 et 8003 sont bien présentes

docker logs waf-waf 2>&1 | grep "8003\|Brute force"
# Aucun résultat — la règle 8003 ne se déclenche jamais
```

## Alternatives fonctionnelles

**1. Nginx `limit_req_zone` (recommandé pour nginx) :**

```nginx
# Dans le bloc http{} nginx :
limit_req_zone $binary_remote_addr zone=auth:10m rate=5r/m;

# Dans location /lab/auth/login :
limit_req zone=auth burst=2 nodelay;
limit_req_status 429;
```

Cette approche stocke les compteurs en mémoire nginx partagée (persistante entre workers, pas
entre redémarrages). C'est le mécanisme standard pour le rate limiting sur nginx. Elle n'est
pas configurable via le Rule Lab (elle appartient au bloc `http{}`).

**2. ModSecurity 2.x avec Apache** : `setvar:ip.*` fonctionne car Apache utilise la mémoire
APR partagée pour les collections. La même règle serait opérationnelle sur Apache + ModSec 2.x.

**3. Solution externe : fail2ban, Redis, ou règle réseau dynamique** : pour un vrai rate limiting
en production multi-instances, il faut un stockage externe partagé.

## Note pédagogique

Cette limitation est l'enseignement central de l'atelier W-14. La règle syntaxiquement valide
qui ne produit aucun effet démontre que la vérification syntaxique (nginx -t) et l'effet
comportemental sont 2 choses distinctes. Voir l'atelier W-14 pour la discussion complète des
3 couches de protection.

## Voir aussi

- Atelier W-14 (Protection contre brute force) — étapes 2 et 3
- Rule Lab (`/rule-lab`) — custom_fragment, snapshot, rollback
- `docker exec waf-waf cat /opt/owasp-crs/rules/z-93-custom.conf` pour vérifier le fichier de règles
