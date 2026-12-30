#!/usr/bin/env bash
# start-v1.sh — Démarrage de la pile WAF Playground V1 complète
#
# Ce script est l'interface de déploiement V1 principale pour un nouvel utilisateur.
# Il compose les fichiers Docker Compose par couches (infrastructure base, WAF, features), sélectionne
# le moteur WAF, les targets optionnelles et gère le cycle de vie du laboratoire.
#
# Prérequis :
#   - Docker Engine avec Docker Compose plugin (docker compose version ≥ 2.20).
#   - Images WAF Playground disponibles localement (docker load ou build local).
#   - Volumes et réseaux créés (lot-04 : docker compose -f docker-compose.lot-04.yml ... up --no-start).
#
# Usage :
#   ./start-v1.sh [--waf modsecurity|coraza] [--targets juice-shop|dvwa|webgoat] [--dev-frontend] [--action up|down|ps|logs|help] [--dry-run]
#
# Exemples :
#   ./start-v1.sh                                  # démarrage V1 avec ModSecurity (défaut)
#   ./start-v1.sh --waf coraza                     # démarrage V1 avec Coraza
#   ./start-v1.sh --targets juice-shop             # avec Juice Shop (target secondaire F38)
#   ./start-v1.sh --waf coraza --targets juice-shop  # Coraza + Juice Shop
#   ./start-v1.sh --dev-frontend                   # bind mount src/frontend/dist/ (itérations rapides)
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

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# ── Paramètres par défaut ────────────────────────────────────────────────────

WAF_ENGINE="modsecurity"
ACTION="up"
DRY_RUN=0
COMPOSE_PROJECT="${COMPOSE_PROJECT:-waf}"
TARGETS=""        # cible optionnelle : "juice-shop", "dvwa", "webgoat" (W-12)
DEV_FRONTEND=0    # bind mount src/frontend/dist/ — itérations rapides sans rebuild image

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
    --dev-frontend)
      DEV_FRONTEND=1; shift ;;
    --help|-h)
      ACTION="help"; shift ;;
    *)
      echo "Option inconnue : $1" >&2
      echo "Usage : $0 [--waf modsecurity|coraza] [--targets juice-shop] [--dev-frontend] [--action up|down|ps|logs|help] [--dry-run]" >&2
      exit 1 ;;
  esac
done

# ── Lecture PLAYGROUND_TARGETS (si --targets non passé) ──────────────────────
# Priorité : 1) variable d'environnement shell, 2) fichier .env (gitignored).
# Exemple .env : PLAYGROUND_TARGETS=juice-shop
# Plusieurs cibles : PLAYGROUND_TARGETS=juice-shop,dvwa
if [[ -z "$TARGETS" ]]; then
  if [[ -n "${PLAYGROUND_TARGETS:-}" ]]; then
    TARGETS="$PLAYGROUND_TARGETS"
  else
    _env_file="${SCRIPT_DIR}/.env"
    if [[ -f "$_env_file" ]]; then
      _pt=$(grep -E '^PLAYGROUND_TARGETS=' "$_env_file" | head -1 | cut -d= -f2- | tr -d '"'"'" || true)
      [[ -n "$_pt" ]] && TARGETS="$_pt"
      unset _pt
    fi
    unset _env_file
  fi
fi

# ── Synchronisation PLAYGROUND_TARGETS + PLAYGROUND_ACTIVE_TARGETS dans .env ─
# Docker Compose lit .env et injecte PLAYGROUND_ACTIVE_TARGETS dans le backend.
# PLAYGROUND_TARGETS est la source de vérité persistée entre sessions : sans elle,
# start-v1.sh lancé sans --targets ne peut pas restaurer TARGETS depuis .env et
# écrase PLAYGROUND_ACTIVE_TARGETS avec une valeur vide → sélecteur cible masqué.
# Les 2 variables sont toujours synchronisées ici. .env est créé s'il n'existe pas.
_env_file_w="${SCRIPT_DIR}/.env"
for _var in PLAYGROUND_TARGETS PLAYGROUND_ACTIVE_TARGETS; do
  if grep -q "^${_var}=" "$_env_file_w" 2>/dev/null; then
    sed -i "s|^${_var}=.*|${_var}=${TARGETS}|" "$_env_file_w"
  else
    printf '\n%s=%s\n' "$_var" "$TARGETS" >> "$_env_file_w"
  fi
done
unset _env_file_w _var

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
  --targets juice-shop|dvwa|webgoat  Active une target secondaire (voir W-12)
  --dev-frontend             Bind mount src/frontend/dist/ sur frontend-nginx (mode dev)
                             Prérequis : scripts/deploy-frontend.sh --build pour construire dist/
                             Qualification : démarrer sans --dev-frontend (image autonome)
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
  -f docker-compose.lot-13.yml
  -f docker-compose.lot-14.yml
  -f docker-compose.f75-reporting.yml
)

# Ajout de l'override Coraza si sélectionné
if [[ "$WAF_ENGINE" == "coraza" ]]; then
  COMPOSE_FILES+=(-f docker-compose.lot-09.coraza.yml)
fi

# Ajout des targets secondaires si demandées (TARGETS peut être une valeur seule ou une liste séparée par virgules)
PROFILE_ARGS=()
if [[ "$TARGETS" == *"juice-shop"* ]]; then
  COMPOSE_FILES+=(-f docker-compose.target-juice-shop.yml)
  PROFILE_ARGS+=(--profile juice-shop)
fi
if [[ "$TARGETS" == *"dvwa"* ]]; then
  COMPOSE_FILES+=(-f docker-compose.target-dvwa.yml)
  PROFILE_ARGS+=(--profile dvwa)
fi
if [[ "$TARGETS" == *"webgoat"* ]]; then
  COMPOSE_FILES+=(-f docker-compose.target-webgoat.yml)
  PROFILE_ARGS+=(--profile webgoat)
fi  # [add-target:end] — marqueur utilisé par scripts/add-target.py, ne pas supprimer

# Ajout override dev-frontend si demandé (bind mount src/frontend/dist/ sur frontend-nginx)
if [[ "$DEV_FRONTEND" -eq 1 ]]; then
  COMPOSE_FILES+=(-f docker-compose.dev-frontend.yml)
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

# ── Vérification build frontend (mode --dev-frontend) ────────────────────────
# Le bind mount monte src/frontend/dist/ dans le conteneur. Si dist/ est absent
# ou ne contient pas index.html, nginx démarrera sur un répertoire vide ou manquant.

if [[ "$DEV_FRONTEND" -eq 1 && "$ACTION" == "up" && "$DRY_RUN" -eq 0 ]]; then
  DIST_PATH="${SCRIPT_DIR}/src/frontend/dist"
  if [[ ! -f "${DIST_PATH}/index.html" ]]; then
    echo "ERREUR : src/frontend/dist/index.html absent." >&2
    echo "         En mode --dev-frontend, le build doit exister avant le démarrage." >&2
    echo "         Exécuter d'abord : scripts/deploy-frontend.sh --build" >&2
    exit 1
  fi
  echo "[dev-frontend] Build présent ($(du -sh "${DIST_PATH}" | cut -f1)). Bind mount actif."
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

DEV_FRONTEND_LABEL="non"
[[ "$DEV_FRONTEND" -eq 1 ]] && DEV_FRONTEND_LABEL="oui (bind mount dist/)"
echo "WAF Playground V1 — moteur=$WAF_ENGINE targets=${TARGETS:-défaut} dev-frontend=${DEV_FRONTEND_LABEL} action=$ACTION"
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

# Helpers backend via docker exec — indépendants du binding réseau du frontend nginx.
# Le backend écoute sur https://localhost:8000 à l'intérieur du conteneur waf-backend.
# Ne pas utiliser https://localhost côté VM : le frontend nginx est lié à l'IP de la VM,
# pas à 127.0.0.1, donc localhost:443 est toujours refusé.

_backend_alive() {
  docker exec waf-backend python3 -c "
import urllib.request, ssl
ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE
urllib.request.urlopen('https://localhost:8000/api/health', context=ctx)
" 2>/dev/null
}

_backend_get() {
  local path="$1"
  docker exec waf-backend python3 -c "
import sys, urllib.request, ssl
ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE
r = urllib.request.urlopen('https://localhost:8000${path}', context=ctx)
sys.stdout.buffer.write(r.read())
" 2>/dev/null
}

_backend_post() {
  local path="$1" data="$2"
  docker exec waf-backend python3 -c "
import urllib.request, ssl
ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE
req = urllib.request.Request(
    'https://localhost:8000${path}',
    data=b'${data}',
    headers={'Content-Type': 'application/json'},
)
urllib.request.urlopen(req, context=ctx)
" 2>/dev/null
}

# [1/3] Disponibilité backend
echo "[1/3] Attente du backend..."
for i in $(seq 1 30); do
  if _backend_alive; then
    echo "[1/3] Backend disponible."
    break
  fi
  sleep 2
  if [[ "$i" -eq 30 ]]; then
    echo "WARN[1/3] Backend non joignable après 60 s — adaptateur non enregistré." >&2
    echo "         Le laboratoire démarre mais l'adaptateur devra être enregistré manuellement." >&2
    exit 0
  fi
done

# [1b/3] Rechargement du catalogue targets (uniquement si targets secondaires ajoutées)
# Le backend charge targets.yml au démarrage. Si la stack était déjà en cours et que
# targets.yml a été mis à jour (nouvelle cible), le backend doit être redémarré.
if [[ -n "$TARGETS" ]]; then
  echo "[1b/3] Rechargement du catalogue targets (restart backend)..."
  docker restart waf-backend >/dev/null 2>&1
  for i in $(seq 1 20); do
    sleep 2
    if _backend_alive; then
      echo "[1b/3] Catalogue rechargé."
      break
    fi
    if [[ "$i" -eq 20 ]]; then
      echo "WARN[1b/3] Backend non joignable après redémarrage — catalogue non rechargé." >&2
    fi
  done
fi

# [2/3] Enregistrement adaptateur (idempotent)
# Vérifie la présence de l'adaptateur du TYPE sélectionné, pas juste le total.
EXISTING=$(_backend_get /api/adapters 2>/dev/null | python3 -c "
import sys, json
try:
    data = json.load(sys.stdin)
    print('1' if any(a.get('adapterType') == '${ADAPTER_TYPE}' for a in data.get('items', [])) else '0')
except Exception:
    print('0')
" 2>/dev/null || echo "0")

ADAPTER_NAME="ModSecurity CRS"
[[ "$WAF_ENGINE" == "coraza" ]] && ADAPTER_NAME="Coraza CRS"

if [[ "${EXISTING:-0}" == "1" ]]; then
  echo "[2/3] Adaptateur ${ADAPTER_TYPE} déjà enregistré."
else
  if _backend_post /api/adapters \
       "{\"name\":\"${ADAPTER_NAME}\",\"adapterType\":\"${ADAPTER_TYPE}\",\"contractVersion\":\"1.0\"}"; then
    echo "[2/3] Adaptateur '${ADAPTER_NAME}' (${ADAPTER_TYPE}) enregistré."
  else
    echo "WARN[2/3] Enregistrement adaptateur échoué — continuer manuellement via /api/adapters." >&2
  fi
fi

# [2b/3] Activation de l'adaptateur sélectionné (is_active=true)
# Sans cette étape, _get_active_adapter_type() retourne toujours modsecurity-crs par défaut,
# ce qui mislabelle les runs et casse l'observabilité Coraza.
if _backend_post /api/adapters/activate \
     "{\"adapterType\":\"${ADAPTER_TYPE}\"}"; then
  echo "[2b/3] Adaptateur ${ADAPTER_TYPE} activé."
else
  echo "WARN[2b/3] Activation adaptateur échouée — les runs seront étiquetés modsecurity-crs." >&2
fi

# [3/3] Laboratoire opérationnel
echo "[3/3] Laboratoire opérationnel."
