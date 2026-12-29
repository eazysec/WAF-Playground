# T-WG — Qualification WebGoat sur VM (2026-12-29)

**Date :** 2026-12-29
**Branche :** lot-14
**VM :** waf-playground (192.168.56.101), VirtualBox
**Image :** webgoat/webgoat:latest (ID local 404ee0be3de1)
**Stack :** `bash start-v1.sh --targets webgoat` (moteur modsecurity-crs)

---

## Résultats des contrôles

| ID | Contrôle | Résultat | Valeur mesurée |
|----|----------|----------|----------------|
| C-WG-1 | Routage chemin A — requête légitime via WAF (Host: webgoat) | PASS | HTTP 200 |
| C-WG-2 | Blocage SQLi par ModSecurity (chemin A) | PASS | HTTP 403 |
| C-WG-2b | Blocage UNION SELECT (chemin A) | PASS | HTTP 403 |
| C-WG-3 | WebGoat dans `/api/playground/targets` (après restart backend) | PASS | id=webgoat présent |
| C-WG-4 | Consommation mémoire JVM | PASS | 505 MiB protected / 476 MiB baseline (VM 3.8 GiB RAM) |
| C-WG-5 | Isolation réseau — webgoat-protected sur waf-lab-backend-webgoat seulement | PASS | 1 réseau : waf_waf-lab-backend-webgoat |
| C-WG-6 | Isolation réseau — webgoat-baseline sur waf-lab-baseline-webgoat seulement | PASS | 1 réseau : waf_waf-lab-baseline-webgoat |
| C-WG-7 | Baseline non joignable depuis WAF | PASS | nc: bad address 'webgoat-baseline' (DNS absent dans le réseau WAF) |
| C-WG-8 | Healthcheck conteneur (port 8080 dans /proc/net/tcp6) | PASS | waf-webgoat-protected (healthy), waf-webgoat-baseline (healthy) |

**Total : 9 PASS / 0 FAIL**

---

## Commandes exécutées

```bash
# C-WG-1 / C-WG-2 — depuis le container WAF (architecture : port WAF non exposé hôte)
docker exec waf-waf curl -sk -H "Host: webgoat" "https://127.0.0.1/WebGoat/login" \
  -o /dev/null -w "HTTP:%{http_code}\n"
# → HTTP:200

docker exec waf-waf curl -sk -H "Host: webgoat" \
  "https://127.0.0.1/WebGoat/login?q=1'%20OR%20'1'='1" \
  -o /dev/null -w "HTTP:%{http_code}\n"
# → HTTP:403

# C-WG-3
curl -sk https://192.168.56.101/api/playground/targets | python3 -m json.tool
# → [..., {"id": "webgoat", "name": "OWASP WebGoat", "default_path": "/WebGoat/login"}, ...]

# C-WG-4
docker stats --no-stream --format "{{.Name}}\tCPU={{.CPUPerc}}\tRAM={{.MemUsage}}" \
  waf-webgoat-protected waf-webgoat-baseline
# → waf-webgoat-protected  CPU=0.15%  RAM=505.5MiB / 3.824GiB
# → waf-webgoat-baseline   CPU=0.19%  RAM=475.9MiB / 3.824GiB

# C-WG-5/6
docker inspect waf-webgoat-protected \
  --format '{{range $k,$v := .NetworkSettings.Networks}}{{$k}}{{"\n"}}{{end}}'
# → waf_waf-lab-backend-webgoat

docker inspect waf-webgoat-baseline \
  --format '{{range $k,$v := .NetworkSettings.Networks}}{{$k}}{{"\n"}}{{end}}'
# → waf_waf-lab-baseline-webgoat

# C-WG-7
docker exec waf-waf nc -z -w2 webgoat-baseline 8080
# → nc: bad address 'webgoat-baseline' (DNS non résolu = isolation OK)
```

---

## Points notables

### Architecture WAF — pas de port exposé hôte

Le container WAF (`waf-waf`) n'a aucun port lié à l'adresse hôte. Les tests de chemin A
passent par `docker exec waf-waf curl https://127.0.0.1/...` depuis la VM (loopback du container
WAF), ce qui déclenche bien l'inspection ModSecurity avant la transmission à la cible.

La commande `curl -H "Host: webgoat" https://192.168.56.101/` atteint le frontend nginx (React SPA),
pas le WAF. Cette distinction est documentée dans W-02 étape 3.

### Healthcheck — curl absent de l'image WebGoat

L'image `webgoat/webgoat:latest` ne contient pas `curl`. Le healthcheck initial
(`curl -sf http://127.0.0.1:8080/WebGoat/login`) retournait `exit 127`.
Corrigé par : `grep -q '1F90' /proc/net/tcp6` (port 8080 = 0x1F90 dans la table TCP du kernel).

### Catalogue targets — restart backend requis

Le backend charge `targets.yml` au démarrage. Lorsqu'une target est ajoutée via
`start-v1.sh --targets webgoat` alors que le backend est déjà en cours, un redémarrage du backend
est nécessaire pour que la nouvelle cible apparaisse dans `/api/playground/targets`.
Corrigé dans `start-v1.sh` : ajout d'un restart backend automatique (étape [1b/3]) quand
`TARGETS` est non vide.

### Déploiement hors ligne

L'image a été transférée par `docker save | gzip | scp | docker load` (image offline, 288 MiB compressés).
Aucun accès Internet n'est requis sur la VM pour démarrer la stack WebGoat.

---

## État de la qualification atelier W-12

W-12 (Integration d'une nouvelle cible — WebGoat) : statut READY.
- Fichiers de référence (`docker-compose.target-webgoat.yml`, `targets.yml`, vhosts WAF) présents.
- Section "Avant de commencer — départ de zéro" oblige l'apprenant à supprimer les fichiers de
  référence avant de suivre les étapes, garantissant que l'atelier apprend réellement l'intégration.
- Chemin pédagogique W-12 vérifié : `git show HEAD:docker-compose.target-webgoat.yml` disponible
  comme référence de correction.
