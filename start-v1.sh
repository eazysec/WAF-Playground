#!/usr/bin/env bash
# start-v1.sh — Démarrage de la pile WAF Playground V1 complète
#
# Ce script est l'interface de déploiement V1 principale pour un nouvel utilisateur.
# Il compose les fichiers Docker Compose par couches (LOT-04 → LOT-12), sélectionne
# le moteur WAF, les targets optionnelles et gère le cycle de vie du laboratoire.
#
# Prérequis :
#   - Docker Engine avec Docker Compose plugin (docker compose version ≥ 2.20).
#   - Images WAF Playground disponibles localement (docker load ou build local).
#   - Volumes et réseaux créés (lot-04 : docker compose -f docker-compose.lot-04.yml ... up --no-start).
#
# Usage :
#   ./start-v1.sh [--waf modsecurity|coraza] [--targets juice-shop] [--action up|down|ps|logs|help] [--dry-run]
#
# Exemples :
#   ./start-v1.sh                                  # démarrage V1 avec ModSecurity (défaut)
#   ./start-v1.sh --waf coraza                     # démarrage V1 avec Coraza
#   ./start-v1.sh --targets juice-shop             # avec Juice Shop (target secondaire F38)
#   ./start-v1.sh --waf coraza --targets juice-shop  # Coraza + Juice Shop
#   ./start-v1.sh --action down                    # arrêt de la pile
#   ./start-v1.sh --action ps                      # état des services
#   ./start-v1.sh --dry-run                        # affiche la commande sans l'exécuter
#
# Conformité :
#   - PKG-01 à PKG-05 : images immutables, volumes persistants, réseaux isolés.
#   - CMP-01 à CMP-06 : composition multi-fichiers, pas de duplication de config.
#   - D-02 : agnosticisme WAF (sélection moteur indépendante du reste de la pile).
#   - D-16 : qualification Windows — NON_EXÉCUTÉ (voir docs/preuves/).

set -euo pipefail

# ── Paramètres par défaut ────────────────────────────────────────────────────

WAF_ENGINE="modsecurity"
ACTION="up"
DRY_RUN=0
COMPOSE_PROJECT="${COMPOSE_PROJECT:-waf}"
TARGETS=""  # cible optionnelle : "juice-shop" (F38 LOT-12)

# ── Parsing arguments ────────────────────────────────────────────────────────

while [[ $# -gt 0 ]]; do
  case "$1" in
    --waf)
      WAF_ENGINE="$2"; shift 2 ;;
    --action)
      ACTION="$2"; shift 2 ;;
    --targets)
      TARGETS="$2"; shift 2 ;;
    --dry-run)
      DRY_RUN=1; shift ;;
    --help|-h)
      ACTION="help"; shift ;;
    *)
      echo "Option inconnue : $1" >&2
      echo "Usage : $0 [--waf modsecurity|coraza] [--targets juice-shop] [--action up|down|ps|logs|help] [--dry-run]" >&2
      exit 1 ;;
  esac
done

# ── Validation ───────────────────────────────────────────────────────────────

if [[ "$WAF_ENGINE" != "modsecurity" && "$WAF_ENGINE" != "coraza" ]]; then
  echo "Moteur WAF inconnu : $WAF_ENGINE (valeurs : modsecurity, coraza)" >&2
  exit 1
fi

# ── Aide ─────────────────────────────────────────────────────────────────────

if [[ "$ACTION" == "help" ]]; then
  cat <<'EOF'
WAF Playground V1 — Démarrage

USAGE
  ./start-v1.sh [OPTIONS]

OPTIONS
  --waf modsecurity|coraza   Moteur WAF (défaut : modsecurity)
  --targets juice-shop       Active la target secondaire Juice Shop (F38 LOT-12)
  --action up|down|ps|logs   Action Docker Compose (défaut : up)
  --dry-run                  Affiche la commande sans l'exécuter
  --help                     Affiche cette aide

MOTEURS WAF
  modsecurity  ModSecurity + OWASP CRS 4.9 (nginx). Moteur C. Référence V1.
  coraza       Coraza + OWASP CRS 4.9 (nginx+Go). Second moteur V1 (D-14).
               Différences : tx.paranoia_level (minuscule), coraza.score, sans SecAuditLog2.

DÉMARRAGE RAPIDE
  1. Vérifier les prérequis :
       docker info && docker compose version
  2. Charger les images (si VM offline) :
       docker load -i /chemin/vers/waf-playground-v1-images.tar
  3. Vérifier les images :
       docker images | grep waf-playground
  4. Démarrer :
       ./start-v1.sh
  5. Accéder au dashboard :
       https://192.168.56.101  (depuis l'hôte)
  6. Arrêter :
       ./start-v1.sh --action down

VÉRIFICATION
  ./start-v1.sh --action ps
  curl -sk https://192.168.56.101/api/health | jq .status

QUALIFICATION ISOLATION
  infra/checks/check_isolation_host.sh   (depuis l'hôte Debian)
  infra/checks/check_isolation_vm.sh     (depuis la VM — avec --lan-ip et --host-ip)

QUALIFICATION WINDOWS (D-16 — NON_EXÉCUTÉ)
  Voir : docs/qualification-windows/  (préparé en T-09-H, à exécuter sur hôte Windows réel)
EOF
  exit 0
fi

# ── Construction de la commande Compose ──────────────────────────────────────

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

COMPOSE_FILES=(
  -f docker-compose.lot-04.yml
  -f docker-compose.lot-04.modsecurity.yml
  -f docker-compose.lot-05.yml
  -f docker-compose.lot-06.yml
  -f docker-compose.lot-07.yml
  -f docker-compose.lot-08.yml
  -f docker-compose.lot-09.yml
  -f docker-compose.lot-12.yml
)

# Ajout de l'override Coraza si sélectionné
if [[ "$WAF_ENGINE" == "coraza" ]]; then
  COMPOSE_FILES+=(-f docker-compose.lot-09.coraza.yml)
fi

# Ajout Juice Shop (target secondaire F38 LOT-12) si demandé
PROFILE_ARGS=()
if [[ "$TARGETS" == "juice-shop" ]]; then
  COMPOSE_FILES+=(-f docker-compose.target-juice-shop.yml)
  PROFILE_ARGS+=(--profile juice-shop)
fi

# Génération automatique des vhosts WAF quand des targets sont configurées.
# Prérequis : python3 + pyyaml (pip install pyyaml).
if [[ -n "$TARGETS" && "$ACTION" == "up" && "$DRY_RUN" -eq 0 ]]; then
  echo "Génération des vhosts WAF (targets=${TARGETS})..."
  if ! python3 "${SCRIPT_DIR}/scripts/generate-waf-configs.py" \
       --targets "${SCRIPT_DIR}/targets.yml" \
       --out "${SCRIPT_DIR}/waf/conf.d/vhosts"; then
    echo "ERREUR : génération des vhosts échouée (vérifier pyyaml : pip install pyyaml)." >&2
    exit 1
  fi
fi

# ── Vérification Docker ───────────────────────────────────────────────────────

if [[ "$DRY_RUN" -eq 0 && "$ACTION" == "up" ]]; then
  if ! docker info >/dev/null 2>&1; then
    echo "ERREUR : Docker n'est pas accessible. Vérifier que Docker Engine est démarré." >&2
    exit 1
  fi
fi

# ── Construction et affichage de la commande ─────────────────────────────────

COMPOSE_CMD=(
  docker compose
  -p "$COMPOSE_PROJECT"
  "${COMPOSE_FILES[@]}"
  "${PROFILE_ARGS[@]}"
)

case "$ACTION" in
  up)
    COMPOSE_CMD+=(up -d --pull never --no-build) ;;
  down)
    COMPOSE_CMD+=(down) ;;
  ps)
    COMPOSE_CMD+=(ps) ;;
  logs)
    COMPOSE_CMD+=(logs --tail=50 --follow) ;;
  *)
    echo "Action inconnue : $ACTION (valeurs : up, down, ps, logs)" >&2
    exit 1 ;;
esac

echo "WAF Playground V1 — moteur=$WAF_ENGINE targets=${TARGETS:-défaut} action=$ACTION"
echo "Commande : ${COMPOSE_CMD[*]}"

if [[ "$DRY_RUN" -eq 1 ]]; then
  echo "(dry-run : commande non exécutée)"
  exit 0
fi

# ── Exécution ─────────────────────────────────────────────────────────────────

# Pour l'action "up" : on ne fait pas exec (qui remplacerait le shell) afin de
# pouvoir enregistrer l'adapter en base après que le backend soit prêt.
if [[ "$ACTION" != "up" ]]; then
  exec "${COMPOSE_CMD[@]}"
fi

"${COMPOSE_CMD[@]}"

# ── Enregistrement automatique de l'adapter ───────────────────────────────────
# Idempotent : ne crée rien si un adapter existe déjà.
# L'adapter lie le backend à l'engine WAF actif (modsecurity-crs ou coraza-crs).

case "$WAF_ENGINE" in
  modsecurity) ADAPTER_TYPE="modsecurity-crs" ;;
  coraza)      ADAPTER_TYPE="coraza-crs" ;;
  *)           echo "Moteur inconnu pour enregistrement adapter : $WAF_ENGINE" >&2; exit 0 ;;
esac

BACKEND_URL="https://localhost/api"

echo "Attente du backend..."
for i in $(seq 1 30); do
  if wget -qO- --no-check-certificate "${BACKEND_URL}/health" >/dev/null 2>&1; then
    break
  fi
  sleep 2
  if [[ "$i" -eq 30 ]]; then
    echo "WARN : backend non joignable après 60 s — adapter non enregistré." >&2
    exit 0
  fi
done

EXISTING=$(wget -qO- --no-check-certificate "${BACKEND_URL}/adapters" 2>/dev/null \
           | grep -o '"total":[0-9]*' | grep -o '[0-9]*' || echo "0")

if [[ "${EXISTING:-0}" -gt 0 ]]; then
  echo "Adapter déjà enregistré (total=${EXISTING}) — aucune action."
  exit 0
fi

ADAPTER_NAME="ModSecurity CRS"
[[ "$WAF_ENGINE" == "coraza" ]] && ADAPTER_NAME="Coraza CRS"

wget -qO- --no-check-certificate \
  --post-data "{\"name\":\"${ADAPTER_NAME}\",\"adapterType\":\"${ADAPTER_TYPE}\",\"contractVersion\":\"1.0\"}" \
  --header "Content-Type: application/json" \
  "${BACKEND_URL}/adapters" >/dev/null 2>&1 \
  && echo "Adapter '${ADAPTER_NAME}' (${ADAPTER_TYPE}) enregistré." \
  || echo "WARN : enregistrement adapter échoué — vous pouvez continuer, la pile est démarrée." >&2
