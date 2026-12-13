# Preuve F6 — `npm ci --offline` + `vite build` dans la VM

12 décembre 2026 · LOT-01 · VM waf-playground · Ubuntu Server 24.04.5 LTS · 192.168.56.101

**Périmètre :** vérification que l'installation des dépendances frontend et le build de production s'exécutent sans accès réseau dans la VM de référence.

---

## Résultat

**2/2 PASS · 0 échec**

| Critère | Résultat |
|---|---|
| Test négatif réseau avant essais | PASS — `Network is unreachable`, aucune route par défaut |
| `npm ci --offline` code retour | PASS — code 0 |
| `npm ci --offline` : aucun téléchargement réseau | PASS — réseau coupé confirmé, 0 requête possible |
| `vite build` code retour | PASS — code 0 |
| Bundle produit présent | PASS — `dist/assets/` créé |
| Bundle JS+CSS < 1 024 Ko | PASS — 690 Ko (572 + 58 + 30 + 30) |

---

## Environnement

| Élément | Valeur |
|---|---|
| VM | waf-playground — Ubuntu Server 24.04.5 LTS |
| IP | 192.168.56.101 (host-only vboxnet0, isolée) |
| Node.js | v20.20.0 (installé hors ligne, voir section Préparation) |
| npm | 10.8.2 (bundlé avec Node 20.20.0) |
| Cache npm restauré | 439 Mo (`/home/waf-user/.npm/_cacache`) |
| Sources | `waf-frontend-src-20261212.tar.gz` (116 Ko, sans `node_modules` ni `dist`) |

---

## Préparation (sur hôte connecté)

1. Cache npm archivé depuis `/home/merlin/.npm` → `/tmp/waf-npm-cache-20261212.tar.gz` (125 Mo compressé)
2. Sources archivées depuis `src/frontend/` sans `node_modules` ni `dist` → 116 Ko
3. Node.js 20.20.0 téléchargé via `apt-get download nodejs=20.20.0-1nodesource1` → `nodejs_20.20.0-1nodesource1_amd64.deb` (31 Mo)
   - SHA256 : `f4eaaf98ac864a4294b1366c3ea6cef7b030447b1e1e26a501bb059af0cf1622`
   - Ajouté à `/home/merlin/offline-bundle/` (manifeste à mettre à jour — voir section Suites)
4. Transfert vers la VM par scp sur interface host-only (192.168.56.0/24)

**Note :** Node.js n'était pas dans le bundle offline T-00-J initial. L'ajout du `.deb` dans `offline-bundle/` complète le bundle pour le périmètre LOT-01 (build frontend).

---

## Test négatif réseau (avant essais)

```
$ curl -s --max-time 3 https://registry.npmjs.org/ 2>&1
(aucune sortie — connexion refusée)
$ ping -c 1 -W 2 8.8.8.8 2>&1 | tail -1
ping: connect: Network is unreachable
```

Réseau coupé confirmé avant les 2 essais.

---

## Essai 1 — `npm ci --offline`

```
$ npm config set cache /home/waf-user/.npm
$ cd /home/waf-user/waf-test
$ time npm ci --offline

added 236 packages, and audited 243 packages in 5s
39 packages are looking for funding
found 0 vulnerabilities

real    0m4,642s
Code retour : 0
node_modules : 320 Mo
```

---

## Essai 2 — `vite build`

```
$ time npx vite build

vite v8.4.2 building client environment for production...
✓ 2267 modules transformed.
dist/index.html                                 0.45 kB │ gzip:   0.29 kB
dist/assets/index-B96Aji9h.css                 29.69 kB │ gzip:   6.37 kB
dist/assets/InvestigationStudio-BsCRxFN0.css   29.72 kB │ gzip:   7.64 kB
dist/assets/InvestigationStudio-Oce-7vN1.js    58.24 kB │ gzip:  17.25 kB
dist/assets/index-DQvv4B_G.js                 572.31 kB │ gzip: 187.72 kB

[!] Some chunks are larger than 500 kB after minification.
✓ built in 566ms
real    0m1,454s
Code retour : 0
dist/ total : 716 Ko
```

Avertissement chunk > 500 kB : connu, non bloquant, enregistré en F11 (amélioration différée).

---

## Nettoyage

Répertoire `/home/waf-user/waf-test` supprimé. Archives `/tmp/waf-*` et `/tmp/nodejs_*` supprimées. Contrôle indépendant : `No such file or directory` pour chacun.

---

## Suites

- Ajouter `nodejs_20.20.0-1nodesource1_amd64.deb` au manifeste `offline/manifest.sha256` (hôte).
- Mettre à jour la procédure `docs/architecture/F6-procedure-offline.md` pour inclure l'étape d'installation Node.
