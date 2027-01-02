---
id: FAQ-WAF-ENGINE-001
title: "Moteur WAF : bascule ModSecurity/Coraza, watcher et crash loop"
lang: fr
audience: both
themes:
  - waf-engine
  - ModSecurity
  - Coraza
  - watcher
  - crash-loop
  - br_netfilter
status: QUALIFIED
qualified_ref: T-FAQ-qualification-20270102
summary: >
  Problèmes courants lors du changement de moteur WAF : état "stale" du watcher
  après redémarrage, crash loop waf-waf, et erreur br_netfilter absente.
  Chaque symptôme correspond à une cause précise et une procédure de récupération.
---

# Moteur WAF : bascule ModSecurity/Coraza, watcher et crash loop

## Symptôme 1 : le watcher est bloqué sur l'ancien moteur

**Signe visible :** l'interface affiche le moteur A comme actif, mais les logs montrent le moteur B, ou le sélecteur ne change pas après confirmation.

**Cause :** le watcher a mis en cache l'état du moteur avant le redémarrage. Il ne relit pas la configuration au redémarrage de l'orchestrateur.

**Procédure :**

```bash
cd /home/waf-user/WAF-Playground
# Forcer la relecture de l'état WAF
docker exec waf-waf cat /var/waf-config/active-engine
# Si la valeur ne correspond pas à ce qu'affiche l'UI, redémarrer le watcher
docker restart waf-backend
```

## Symptôme 2 : crash loop du container waf-waf

**Signe visible :** `docker ps` montre `waf-waf` en état `Restarting`, les logs répètent un message d'erreur de chargement de règles.

**Cause fréquente :** fichier de configuration de règles absent ou malformé dans `/var/waf-config/`, ou image WAF incompatible avec le moteur sélectionné.

**Procédure :**

```bash
# Consulter les 50 dernières lignes de logs
docker logs waf-waf --tail=50

# Si le fichier de configuration est corrompu, remettre la config par défaut
docker exec waf-waf ls /var/waf-config/

# Redémarrer le lab complet si la config est cohérente
bash start-v1.sh --targets juice-shop,dvwa
```

## Symptôme 3 : erreur br_netfilter au démarrage

**Signe visible :** message `modprobe: FATAL: Module br_netfilter not found` ou `iptables: No chain/target/match by that name` dans les logs de waf-waf.

**Cause :** le module noyau `br_netfilter` n'est pas chargé. Ce module est requis pour que les règles iptables s'appliquent aux paquets qui transitent par les bridges Docker (notamment la chaîne `DOCKER-USER`).

**Procédure (sur la VM, en tant que root) :**

```bash
sudo modprobe br_netfilter
# Rendre le chargement persistant au redémarrage
echo 'br_netfilter' | sudo tee /etc/modules-load.d/br_netfilter.conf

# Vérifier que le module est actif
lsmod | grep br_netfilter
```

Redémarrer le lab après le chargement du module.

## Changer de moteur WAF

Le changement de moteur se fait depuis l'interface **WAF Engines** (/engines) ou via l'API :

```bash
# Vérifier le moteur actif
curl -sk https://192.168.56.101/api/waf/config | python3 -m json.tool | grep engine

# Basculer vers Coraza
curl -sk -X PUT https://192.168.56.101/api/waf/config \
  -H 'Content-Type: application/json' \
  -d '{"engine": "coraza"}'
```

Après chaque bascule, vérifier dans les logs de waf-waf que le nouveau moteur a démarré correctement avant de lancer une campagne.
