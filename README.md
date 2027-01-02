# WAF Playground

Laboratoire pédagogique pour tester, comprendre et comparer des WAF (Web Application Firewalls). Envoie des requêtes HTTP via ModSecurity ou Coraza, observe les décisions en temps réel, compare les comportements.

## Prérequis

- VM Linux dédiée (Debian 12 recommandé, 2 vCPU, 4 Go RAM)
- Docker Engine avec le plugin Compose (version ≥ 2.20)
- Images WAF Playground chargées localement (`docker load` ou build local)

## Démarrage rapide

```bash
# ModSecurity (défaut)
./start-v1.sh

# Coraza
./start-v1.sh --waf coraza

# Avec Juice Shop (cible secondaire)
./start-v1.sh --targets juice-shop

# Vérifier l'état
./start-v1.sh --action ps

# Accès dashboard (depuis l'hôte)
# https://192.168.56.101

# Arrêt
./start-v1.sh --action down
```

## Architecture en bref

La pile est assemblée par `start-v1.sh` à partir de fichiers Docker Compose par couches (LOT-04 → LOT-14). Chaque lot surcharge uniquement ce qu'il modifie. Voir [COMPOSE-ORCHESTRATION.md](WAF-Playground-Specifications/docs/architecture/COMPOSE-ORCHESTRATION.md) pour le détail de la stratégie.

## Fonctions principales (V1)

| Fonction | Lot |
|----------|-----|
| Infrastructure WAF (ModSecurity + Coraza + TLS) | LOT-04/LOT-09 |
| Runner HTTP + chemins A/C | LOT-05/LOT-06 |
| Campagnes et scénarios | LOT-07/LOT-08 |
| Observabilité (télémétrie, scores, règles) | LOT-09 |
| HTTP Playground (shots ad hoc, historique, comparaison) | LOT-10 |
| Fuzzer, Encoder/Decoder, Librairie payloads, Comparaison PL | LOT-11 |
| Targets multiples (Juice Shop) | LOT-12 |
| HTTPQL, Annotations, Match & Replace | LOT-13 |
| Configuration WAF (rule_engine, seuil d'anomalie) | LOT-14 |
| Reporting (métriques, distributions, export PDF) | F75 / LOT-15 |
| Sélection moteur WAF (switch ModSecurity ↔ Coraza, auto-orchestration) | F76 / LOT-15 |
| Indicateur de complétude de collecte | F77 / LOT-15 |
| Configuration WAF avancée (custom_fragment, audit_engine, exclusions live) | F85 / LOT-15 |
| Benchmark autonome (comparaison 2 runs, graphes, export) | F86 / LOT-15 |
| Rule Lab (création/test de règles, qualification W-08, 2 moteurs) | F95 / LOT-15 |
| Ateliers guidés (Benign Lab W-05b, custom rules W-13/W-14, Rule Lab W-08) | F94 / LOT-15 |

## Ajouter une application cible

Pour intégrer une nouvelle application vulnérable (DVWA, WebGoat, Metasploitable, etc.) :

```bash
python3 scripts/add-target.py \
  --id dvwa \
  --name "DVWA (Damn Vulnerable Web Application)" \
  --image vulnerables/web-dvwa \
  --port 80
```

Le script réalise les 4 opérations automatiquement : entrée dans `targets.yml`, fichier Docker Compose, bloc `elif` dans `start-v1.sh`, vhosts nginx générés. Utiliser `--dry-run` pour prévisualiser sans modifier de fichier.

Voir le guide complet : [docs/guides/integration-nouvelle-cible.md](docs/guides/integration-nouvelle-cible.md)

## Annotations sur les shots

Chaque shot dans la grille du Playground porte 3 annotations manuelles : un signet (étoile), une note texte libre, et un **tag coloré** (pastille). Le tag cycle entre 4 états au clic : aucun, rouge, jaune, vert. La signification des couleurs est libre : par exemple "faux positif", "à investiguer", "confirmé". Les annotations sont persistées en base.

## Mettre à jour un moteur WAF

Quand une nouvelle version de ModSecurity, Coraza ou des règles CRS sort, utiliser `scripts/update-waf.sh`. Le script patche les Dockerfiles et les constantes SDK, rebuild les images, valide la config nginx, puis affiche les commandes de retag et de commit.

```bash
# CRS 4.10.0 sur les 2 moteurs (cas le plus courant)
scripts/update-waf.sh \
  --crs-version 4.10.0 \
  --modsec-tag 4.10.0-nginx-alpine-202501010000 \
  --coraza-version 2.0.1

# ModSecurity seul (nouvelle image upstream + nouvelle libmodsecurity3)
scripts/update-waf.sh \
  --engine modsecurity \
  --modsec-tag 4.9.1-nginx-alpine-202501150000 \
  --modsec-engine-version 3.0.13 \
  --crs-version 4.9.1

# Aperçu des changements sans modifier de fichier
scripts/update-waf.sh --dry-run \
  --crs-version 4.10.0 \
  --modsec-tag 4.10.0-nginx-alpine-202501010000
```

**Paramètres**

| Paramètre | Rôle |
|-----------|------|
| `--engine modsecurity\|coraza\|all` | Moteur(s) à mettre à jour (défaut : `all`) |
| `--modsec-tag <tag>` | Tag complet de l'image `owasp/modsecurity-crs` (ex. `4.10.0-nginx-alpine-202501010000`) |
| `--modsec-engine-version <version>` | Version de `libmodsecurity3` pour la constante SDK (différente du tag CRS) |
| `--coraza-version <version>` | Version Coraza compilée depuis les sources |
| `--nginx-version <version>` | Version nginx dans `Dockerfile.coraza` (rebuild module Go requis) |
| `--crs-version <version>` | Version des règles OWASP CRS, appliquée aux 2 moteurs |
| `--dry-run` | Affiche ce qui serait modifié sans toucher aucun fichier |
| `--skip-build` | Ignore le rebuild Docker (patch fichiers seulement) |
| `--skip-checks` | Ignore les instructions de qualification isolation |

**Fichiers modifiés par le script**

- `waf/Dockerfile.modsecurity` — ligne `FROM owasp/modsecurity-crs:<tag>`
- `waf/Dockerfile.coraza` — ARG `CORAZA_VERSION`, `CRS_VERSION`, `NGINX_VERSION`
- `src/waf_sdk/adapters/modsecurity.py` — `PRODUCT_VERSION`, `CRS_VERSION`
- `src/waf_sdk/adapters/coraza.py` — `PRODUCT_VERSION`, `CRS_VERSION`

**Fichiers à inspecter manuellement** après chaque mise à jour majeure (changement de version CRS mineure excepté) :

- `waf/modsec-watcher.sh` / `waf/coraza-watcher.sh` — directives ModSecurity/nginx sensibles à la version
- `waf/nginx-modsec.conf` / `waf/nginx-coraza.conf` — `load_module`, `coraza_rules_file`
- `waf/coraza.conf` — format des règles (peut évoluer entre versions majeures de CRS)

**Après le build, valider** :

```bash
# Retagger pour le Compose actif (commandes affichées par le script)
docker tag waf-playground-modsecurity:updated waf-playground-modsecurity:lot-14

# Démarrer et vérifier
./start-v1.sh --waf modsecurity
curl -sk https://192.168.56.101/api/waf/config | python3 -m json.tool

# Checks d'isolation (nécessite la pile démarrée)
bash infra/checks/check_isolation_lot04.sh
```

## Documentation

- [Spécifications et architecture](WAF-Playground-Specifications/docs/INDEX.md)
- [Lots de développement](WAF-Playground-Specifications/docs/development/lots/)
- [Roadmap](WAF-Playground-Specifications/docs/development/ROADMAP.md)
- [Modèle de sécurité](WAF-Playground-Specifications/docs/security/SECURITY.md)
- [Qualification isolation](infra/checks/)
