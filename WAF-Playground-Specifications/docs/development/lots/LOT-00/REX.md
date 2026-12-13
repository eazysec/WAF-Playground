# REX LOT-00 — Infra, isolation, VM, check scripts

## Limites des check scripts

- `check_isolation_vm.sh` : sans `sudo`, les tables nftables sont invisibles et le check retourne INDET à tort ; toujours exécuter ce check en sudo.
- Certains checks réseau supposent une route par défaut, absente sur un réseau host-only sans gateway ; ce cas doit être anticipé dans les check scripts des lots suivants (LOT-03, LOT-04).

## Décisions révisées en cours de lot

- Le cycle de vie VM en 4 phases (BUILD / HARDEN / DEPLOY / RUNTIME) a été défini après avoir constaté que l'ordre d'installation hors ligne impacte la reproductibilité.

## Points de vigilance pour les lots suivants

- Toujours vérifier la présence d'une gateway par défaut avant d'écrire un check réseau qui en dépend.
