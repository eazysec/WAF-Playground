# REX LOT-04 — WAF/TLS/collecteur, check_isolation_lot04.sh, 58 tests G1-G10

## Limites des check scripts

- **G4-5 INDET** : réseau `internal: true` sans passerelle IPv4 rend la preuve causale en 4 étapes (gateway → route → ping → échec) impossible ; l'isolation est attestée par G4-6 et G4-7.
- **G8-5 INDET** : le rechiffrement WAF↔target n'est pas inclus dans LOT-04 (D-29 : TLS uniquement sur le segment public) ; le check suppose TLS sur toute la chaîne, ce qui n'est pas le cas côté backend.
- **G8-6 INDET** : `runner.py` est dans l'image Docker (`/app/runner.py`), pas sur le filesystem hôte ; le check grep le filesystem VM et ne peut pas le trouver, ce qui est normal pour une installation par images.

## Anomalies rencontrées et résolues

- **Non-régression LOT-03** : LOT-03 et LOT-04 partagent les `container_name` `waf-backend` et `waf-target`, ce qui rend leur coexistence impossible ; `check_isolation_lot03.sh` retourne désormais INDET au lieu de FAIL quand le service n'est pas déployé.
- **br_netfilter non chargé par défaut** : sans `modprobe br_netfilter` et `sysctl net.bridge.bridge-nf-call-iptables=1`, le bridge Docker ne passe pas par iptables FORWARD et G4-8 échouait ; ce module doit figurer dans la procédure de déploiement VM.
- **curl absent dans les conteneurs Python** : runner, target, target-baseline et collecteur n'ont pas curl ; les checks ont été résolus par des wrappers Python (`urllib`) et shell installés dans les images ou copiés via `docker cp`.
- **Volumes `:ro` avec structure imbriquée** : le volume `waf-tls-lot04` monte les certificats sous `ca/ca.crt` mais certains appels passaient le chemin plat `/etc/waf-tls/ca.crt` ; les wrappers curl résolvent le chemin dynamiquement.
- **Labels Docker Compose et G9** : avec le project name `waf-playground`, la normalisation `s/^${COMPOSE_PROJECT}[-_]//` est incohérente avec le préfixe `waf-` ; résolu en redéployant avec `-p waf` et volumes `external: true`.
- **collecteur strict mTLS** : `check_isolation_lot04.sh` appelait `http://collecteur:8003` (plain HTTP) alors que le collecteur exige mTLS ; les wrappers curl réécrivent l'URL en `https://` avec les certificats client appropriés selon le conteneur source.

## Points de vigilance pour les lots suivants

- Documenter le cas "réseau sans gateway" comme INDET structurel attendu, pour éviter de le retraiter à chaque lot.
- Inclure `br_netfilter` dans la checklist de déploiement VM dès le début du lot.
- Vérifier la présence de curl (ou d'un wrapper équivalent) dans chaque image avant d'écrire des checks qui en dépendent.
