---
id: FAQ-CHECKPOINTS-001
title: "Checkpoints : état désynchronisé et CLI waf inopérable sur VM"
lang: fr
audience: admin
domain: WAF
topics:
  - checkpoints
  - CLI waf
  - synchronisation de config
status: QUALIFIED
qualified_ref: T-FAQ-qualification-20270102
summary: >
  2 problèmes distincts sur les checkpoints : l'API GET /api/waf/config peut
  retourner une config obsolète après un redémarrage du WAF ; le CLI waf
  peut être inopérable sur la VM si le venv Python ne correspond pas à
  l'interpréteur système (3.12 vs 3.13).
---

# Checkpoints : état désynchronisé et CLI waf inopérable sur VM

## Problème 1 : GET /api/waf/config retourne une configuration obsolète

**Symptôme :** après un redémarrage du lab, `GET /api/waf/config` retourne l'ancienne valeur du moteur WAF ou des règles, alors que le WAF a été reconfiguré.

**Cause :** la configuration active est lue depuis le volume Docker `/var/waf-config/`. Si le volume a été recréé ou si le fichier de config a été modifié manuellement en dehors de l'API, le backend peut lire une valeur périmée lors de son démarrage.

**Vérification :**

```bash
# Contenu réel du fichier de config WAF
docker exec waf-waf cat /var/waf-config/active-engine

# Valeur retournée par l'API
curl -sk https://192.168.56.101/api/waf/config | python3 -m json.tool | grep engine
```

Si les 2 valeurs ne correspondent pas, forcer la resynchronisation :

```bash
# Redémarrer le backend pour recharger la config depuis le volume
docker restart waf-backend
sleep 5
curl -sk https://192.168.56.101/api/waf/config | python3 -m json.tool | grep engine
```

## Problème 2 : CLI waf inopérable sur la VM

**Symptôme :** la commande `waf` dans le terminal de la VM retourne une erreur Python (ex. `ModuleNotFoundError`, `SyntaxError`, ou `No module named pip`).

**Cause fréquente :** le venv Python du CLI utilise Python 3.12, mais l'interpréteur système de la VM est Python 3.13 (ou inversement). Le venv est lié à une version d'interpréteur spécifique et n'est pas portable entre versions mineures.

**Diagnostic :**

```bash
# Version de l'interpréteur système
python3 --version

# Version utilisée par le venv du CLI
/home/waf-user/.venv/bin/python --version 2>/dev/null || echo "venv absent"

# Chemin réel de waf
which waf
cat $(which waf) | head -5
```

**Correction :** recréer le venv avec l'interpréteur système actuel.

```bash
cd /home/waf-user/WAF-Playground

# Supprimer l'ancien venv
rm -rf /home/waf-user/.venv

# Recréer avec l'interpréteur courant
python3 -m venv /home/waf-user/.venv

# Installer les dépendances CLI
/home/waf-user/.venv/bin/pip install -e ./src/waf_sdk/

# Vérifier
waf --version
```

## Vérifier l'état d'un checkpoint

```bash
# Lister les checkpoints enregistrés
curl -sk https://192.168.56.101/api/checkpoints | python3 -m json.tool | grep -E "id|name|created"
```

Un checkpoint capture l'état complet du lab (moteur actif, règles, scénarios). Si l'état affiché dans l'interface ne correspond pas à la réalité, appliquer les procédures ci-dessus avant de créer un nouveau checkpoint.
