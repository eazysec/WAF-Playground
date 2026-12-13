# Procédure hors ligne F6 — `npm ci --offline` + `vite build` dans la VM

**Date de rédaction :** 12/12/2026
**Statut :** NON_EXÉCUTÉ — gel VM en vigueur. À exécuter quand le gel est levé.
**Critère :** bloquant pour C-01 (LOT-01)

---

## Pré-requis

| Élément | Valeur attendue | Vérification |
|---|---|---|
| npm sur l'hôte | 11.x | `npm --version` |
| Node sur l'hôte | 20.x | `node --version` |
| Répertoire frontend | `WAF-Playground/src/frontend/` | `package-lock.json` lockfileVersion 3 présent |
| Cache npm hôte | `/home/merlin/.npm/_cacache/` peuplé | `du -sh /home/merlin/.npm` → ~441 Mo |
| VM de référence | Ubuntu Server LTS, profil Recommandé (D-13) | Isolée, host-only, 0 route vers Internet |
| Node dans la VM | même majeure que l'hôte (20.x) | `node --version` dans la VM |

---

## Étape 1 — Préparer les archives sur l'hôte (connecté)

```bash
cd /home/merlin/Bureau/Merlin/demo/WAF-Playground/src/frontend &&
echo "npm cache : $(npm config get cache)" &&
echo "lockfileVersion : $(python3 -c "import json; print(json.load(open('package-lock.json'))['lockfileVersion'])")"
# Attendu : cache = /home/merlin/.npm, lockfileVersion = 3
```

```bash
# Archive 1 : cache npm (contient tous les paquets déjà téléchargés)
tar -czf /tmp/waf-npm-cache-20261212.tar.gz -C /home/merlin/.npm _cacache &&
echo "Cache archivé : $(du -sh /tmp/waf-npm-cache-20261212.tar.gz | cut -f1)"
# Attendu : ~150-200 Mo compressé
```

```bash
# Archive 2 : sources frontend (sans node_modules ni dist)
tar -czf /tmp/waf-frontend-src-20261212.tar.gz \
  --exclude=node_modules \
  --exclude=dist \
  --exclude=.vite \
  -C /home/merlin/Bureau/Merlin/demo/WAF-Playground/src/frontend . &&
echo "Sources archivées : $(du -sh /tmp/waf-frontend-src-20261212.tar.gz | cut -f1)"
# Attendu : < 5 Mo
```

```bash
# Vérification : lister les 2 archives
ls -lh /tmp/waf-npm-cache-20261212.tar.gz /tmp/waf-frontend-src-20261212.tar.gz
```

---

## Étape 2 — Transférer les archives dans la VM

Utiliser le dossier partagé VirtualBox (host-only, configuré selon D-11) ou une clé USB.

```bash
# Depuis l'hôte : copier dans le dossier partagé
# (adapter le chemin selon la configuration VirtualBox)
cp /tmp/waf-npm-cache-20261212.tar.gz /tmp/waf-frontend-src-20261212.tar.gz \
   /chemin/vers/dossier-partage/
```

Depuis la VM, monter le dossier partagé si ce n'est pas automatique :
```bash
sudo mount -t vboxsf nom-du-partage /mnt/partage
```

---

## Étape 3 — Test négatif (réseau coupé dans la VM)

Avant tout essai, vérifier que la VM n'a pas accès à Internet :

```bash
# Dans la VM — test négatif obligatoire
curl -s --max-time 5 https://registry.npmjs.org/ 2>&1 | head -3
# Résultat attendu : "curl: (6) Could not resolve host" ou "Connection timed out"
# Si curl retourne du JSON : arrêter — le réseau est actif, ne pas continuer
```

```bash
ping -c 2 -W 3 8.8.8.8 2>&1 | tail -3
# Attendu : 100% packet loss ou "Network is unreachable"
```

---

## Étape 4 — `npm ci --offline` dans la VM

```bash
# Dans la VM
mkdir -p /opt/waf-test &&
cd /opt/waf-test &&
echo "Répertoire de travail : $(pwd)"
```

```bash
# Restaurer le cache npm
mkdir -p /home/$USER/.npm &&
tar -xzf /mnt/partage/waf-npm-cache-20261212.tar.gz -C /home/$USER/.npm &&
echo "Cache restauré : $(du -sh /home/$USER/.npm | cut -f1)"
```

```bash
# Restaurer les sources
tar -xzf /mnt/partage/waf-frontend-src-20261212.tar.gz -C /opt/waf-test &&
echo "Sources extraites : $(ls /opt/waf-test)"
```

```bash
# Configurer npm pour utiliser le cache local
npm config set cache /home/$USER/.npm &&
echo "Cache npm configuré : $(npm config get cache)"
```

```bash
# Lancer npm ci --offline et enregistrer le résultat
cd /opt/waf-test &&
npm ci --offline 2>&1 | tee /tmp/f6-npm-ci.log
echo "Code retour npm ci : $?"
# Attendu : code 0, dernière ligne "added N packages in Xs"
# Si code ≠ 0 : lire /tmp/f6-npm-ci.log pour identifier le paquet manquant
```

---

## Étape 5 — `vite build` sans réseau dans la VM

```bash
# Vérifier que node_modules est présent
ls /opt/waf-test/node_modules/.bin/vite &&
echo "vite disponible : OK"
```

```bash
cd /opt/waf-test &&
npx vite build 2>&1 | tee /tmp/f6-vite-build.log
echo "Code retour vite build : $?"
# Attendu : code 0, ligne "✓ built in X.XXs" ou équivalent
```

```bash
# Vérifier le bundle produit
ls -lh /opt/waf-test/dist/assets/*.js /opt/waf-test/dist/assets/*.css 2>/dev/null &&
du -sh /opt/waf-test/dist/
# Attendu : bundle JS+CSS < 1 024 Ko, structure dist/assets/ présente
```

---

## Étape 6 — Preuves à conserver

Pour chaque essai, copier les fichiers suivants avant de quitter la VM :

| Fichier | Contenu |
|---|---|
| `/tmp/f6-npm-ci.log` | Sortie complète `npm ci --offline` |
| `/tmp/f6-vite-build.log` | Sortie complète `vite build` |
| Codes retour | Notés dans le fichier de preuve |

Dépôt des preuves : `docs/preuves/F6-vm-offline-AAAAMMJJ/` avec un `README.md` sur le même modèle que T-01-G.

---

## Critères de succès (C-01)

| Critère | Attendu |
|---|---|
| `npm ci --offline` code retour | 0 |
| `npm ci --offline` : aucun paquet téléchargé | 0 requête réseau (confirmée par test négatif étape 3) |
| `vite build` code retour | 0 |
| Bundle produit | présent dans `dist/`, taille < 1 024 Ko |

Si l'un des 2 codes retour est ≠ 0 : F6 reste BLOQUANT, C-01 ne peut pas être clôturée.

---

## Nettoyage après l'essai

```bash
# Dans la VM — supprimer le répertoire de test
rm -rf /opt/waf-test &&
echo "Nettoyage OK : $(ls /opt/waf-test 2>&1)"
# Attendu : "ls: cannot access '/opt/waf-test': No such file or directory"
```
