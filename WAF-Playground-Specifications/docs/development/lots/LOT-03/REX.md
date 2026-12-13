# REX LOT-03 — Cible maison, check_isolation_lot03.sh, réseau internal:true

## Limites des check scripts

- Réseau `internal: true` sans passerelle IPv4 : `ip route show default` renvoie vide, ce qui rend le check "target → Internet bloqué via gateway" impossible structurellement (INDET permanent, pas un défaut du test).

## Anomalies rencontrées et résolues

- T-03-E INDÉTERMINÉ → D-39 : le check comportemental VM était prévu en même temps que l'accord C-03, mais il nécessite l'accès VM réel ; différé à LOT-09. Leçon : réserver du temps VM dès le début de chaque lot.
- Le flag `WAF_TARGET_VULNERABLE_AUTHORIZED=1` manquant ne déclenche pas d'erreur claire au démarrage sur certains environnements : un healthcheck explicite doit être ajouté à partir de LOT-05.

## Points de vigilance pour les lots suivants

- Le cas "réseau sans gateway" est structurel dans cette architecture ; les check scripts de LOT-04 doivent l'anticiper explicitement plutôt que retourner FAIL.
