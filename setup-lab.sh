#!/usr/bin/env bash
# setup-lab.sh — Déploiement complet du WAF Playground (VM Linux)
#
# Orchestre dans l'ordre les scripts existants ; aucune logique n'est dupliquée.
# À exécuter depuis la racine du dépôt, sur la VM (192.168.56.101).
#
# Prérequis hôte (VirtualBox, création VM, isolation réseau) :
#   infra/scripts/debian/setup.sh   — créer et isoler la VM
#   infra/scripts/debian/start.sh   — démarrer la VM et le watchdog
#
# Usage :
#   ./setup-lab.sh [OPTIONS]
#
# Options :
#   --waf modsecurity|coraza   Moteur WAF (défaut : modsecurity)
#   --targets juice-shop       Active Juice Shop (target secondaire F38)
#   --images-tar <chemin>      Charge les images depuis un .tar (mode offline)
#   --skip-tls                 Ignore la génération TLS (certificats déjà présents dans le volume)
#   --skip-iptables            Ignore l'application des règles iptables
#   --dry-run                  Affiche les actions sans les exécuter
#   --help                     Affiche cette aide
#
# Codes de sortie :
#   0  — déploiement réussi
#   1  — erreur bloquante (message explicite)
#   2  — précondition manquante (outil absent, permission insuffisante)

set -euo pipefail

# ── Répertoire racine ────────────────────────────────────────────────────────

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# ── Paramètres par défaut ────────────────────────────────────────────────────

WAF_ENGINE="modsecurity"
TARGETS=""
IMAGES_TAR=""
SKIP_TLS=0
SKIP_IPTABLES=0
DRY_RUN=0

# ── Parsing arguments ────────────────────────────────────────────────────────

while [[ $# -gt 0 ]]; do
  case "$1" in
    --waf)           WAF_ENGINE="$2"; shift 2 ;;
    --targets)       TARGETS="$2"; shift 2 ;;
    --images-tar)    IMAGES_TAR="$2"; shift 2 ;;
    --skip-tls)      SKIP_TLS=1; shift ;;
    --skip-iptables) SKIP_IPTABLES=1; shift ;;
    --dry-run)       DRY_RUN=1; shift ;;
    --help|-h)
      sed -n '/^# Usage/,/^# Codes/p' "$0" | head -n -2
      exit 0 ;;
    *)
      echo "Option inconnue : $1" >&2
      echo "Usage : $0 [--waf modsecurity|coraza] [--targets juice-shop] [--images-tar <chemin>] [--skip-tls] [--skip-iptables] [--dry-run]" >&2
      exit 2 ;;
  esac
done

# ── Helpers ──────────────────────────────────────────────────────────────────

# Affiche une bannière de phase et l'état attendu
phase() {
  echo ""
  echo "════════════════════════════════════════════════════════"
  echo "  $*"
  echo "════════════════════════════════════════════════════════"
}

# log <LEVEL> <message>
log() {
  local level="$1"; shift
  printf '[%s] %s\n' "$level" "$*"
}

# run_or_dryrun <description> <commande…>
run_or_dryrun() {
  local desc="$1"; shift
  if [[ "$DRY_RUN" -eq 1 ]]; then
    log "DRY-RUN" "$desc → $*"
    return 0
  fi
  log "RUN" "$desc"
  "$@"
}

# Vérifie qu'un exécutable est présent ; code 2 sinon
require_cmd() {
  local cmd="$1" hint="${2:-}"
  if ! command -v "$cmd" >/dev/null 2>&1; then
    log "ERREUR" "Commande requise introuvable : $cmd${hint:+ — $hint}"
    exit 2
  fi
}

# Vérifie qu'un fichier est exécutable
require_script() {
  local path="$1"
  if [[ ! -x "$path" ]]; then
    log "ERREUR" "Script introuvable ou non exécutable : $path"
    exit 2
  fi
}

# ── Validation des arguments ─────────────────────────────────────────────────

if [[ "$WAF_ENGINE" != "modsecurity" && "$WAF_ENGINE" != "coraza" ]]; then
  log "ERREUR" "Moteur WAF inconnu : $WAF_ENGINE (valeurs : modsecurity, coraza)"
  exit 2
fi

if [[ -n "$IMAGES_TAR" && ! -f "$IMAGES_TAR" ]]; then
  log "ERREUR" "Fichier tar d'images introuvable : $IMAGES_TAR"
  exit 2
fi

# ── Phase 0 — Préconditions ──────────────────────────────────────────────────

phase "Phase 0 — Préconditions"

require_cmd docker   "installer Docker Engine"
require_cmd openssl  "installer openssl"
require_cmd python3  "installer python3"

# Docker Compose plugin (docker compose, pas docker-compose)
if ! docker compose version >/dev/null 2>&1; then
  log "ERREUR" "Plugin docker compose absent (version ≥ 2.20 requise)"
  exit 2
fi
log "OK" "docker compose : $(docker compose version --short 2>/dev/null || echo 'présent')"

# pyyaml requis pour generate-waf-configs.py (uniquement si --targets)
if [[ -n "$TARGETS" ]]; then
  if ! python3 -c "import yaml" 2>/dev/null; then
    log "ERREUR" "Module Python pyyaml absent : pip install pyyaml"
    exit 2
  fi
  log "OK" "pyyaml présent"
fi

# Docker accessible sans sudo
if ! docker info >/dev/null 2>&1; then
  log "ERREUR" "Docker inaccessible. Vérifier que Docker Engine est démarré et que l'utilisateur est dans le groupe docker."
  exit 2
fi
log "OK" "Docker accessible"

# Scripts existants requis
# gen-ca-and-certs.sh et start-v1.sh sont appelés directement → doivent être exécutables.
# iptables-lot05.sh est appelé via "sudo bash …" → seule la lisibilité est requise.
require_script "${SCRIPT_DIR}/infra/scripts/tls/gen-ca-and-certs.sh"
require_script "${SCRIPT_DIR}/start-v1.sh"
if [[ ! -f "${SCRIPT_DIR}/infra/iptables/iptables-lot05.sh" ]]; then
  log "ERREUR" "Script introuvable : infra/iptables/iptables-lot05.sh"
  exit 2
fi

log "OK" "Préconditions validées — moteur=${WAF_ENGINE} targets=${TARGETS:-défaut} dry-run=${DRY_RUN}"

# ── Phase 1 — Certificats TLS ────────────────────────────────────────────────

phase "Phase 1 — Certificats TLS (D-15)"

CERTS_DIR="${SCRIPT_DIR}/certs/lot04"
TLS_VOLUME="waf-playground_waf-tls-lot04"

if [[ "$SKIP_TLS" -eq 1 ]]; then
  log "INFO" "--skip-tls : génération et injection ignorées"
else
  # 1a. Génération (idempotente : gen-ca-and-certs.sh conserve la CA existante)
  run_or_dryrun "Génération CA et certificats" \
    bash "${SCRIPT_DIR}/infra/scripts/tls/gen-ca-and-certs.sh" \
         --out-dir "${CERTS_DIR}"

  if [[ "$DRY_RUN" -eq 0 && ! -f "${CERTS_DIR}/ca/ca.crt" ]]; then
    log "ERREUR" "ca.crt absent après génération — vérifier gen-ca-and-certs.sh"
    exit 1
  fi

  # 1b. Création du volume TLS (idempotent)
  if [[ "$DRY_RUN" -eq 0 ]]; then
    if ! docker volume inspect "$TLS_VOLUME" >/dev/null 2>&1; then
      run_or_dryrun "Création volume TLS" docker volume create --name "$TLS_VOLUME"
    else
      log "INFO" "Volume $TLS_VOLUME déjà présent"
    fi
  else
    log "DRY-RUN" "Création volume $TLS_VOLUME si absent"
  fi

  # 1c. Injection des certificats dans le volume
  run_or_dryrun "Injection certificats → volume TLS" \
    docker run --rm \
      -v "${TLS_VOLUME}:/out" \
      -v "${CERTS_DIR}:/src:ro" \
      alpine sh -c 'cp -r /src/. /out/'

  # 1d. Import CA dans le trust store système de la VM (ne bloque pas si absent)
  CA_CRT="${CERTS_DIR}/ca/ca.crt"
  CA_DEST="/usr/local/share/ca-certificates/waf-playground-ca.crt"
  if [[ "$DRY_RUN" -eq 0 ]]; then
    if [[ -f "$CA_CRT" ]]; then
      if sudo -n true 2>/dev/null; then
        if [[ ! -f "$CA_DEST" ]] || ! diff -q "$CA_CRT" "$CA_DEST" >/dev/null 2>&1; then
          sudo cp "$CA_CRT" "$CA_DEST"
          sudo update-ca-certificates
          log "OK" "CA importée dans le trust store"
        else
          log "INFO" "CA déjà présente dans le trust store"
        fi
      else
        log "WARN" "sudo non disponible sans mot de passe — import CA ignoré"
        log "WARN" "Pour l'importer manuellement : sudo cp ${CA_CRT} ${CA_DEST} && sudo update-ca-certificates"
      fi
    fi
  else
    log "DRY-RUN" "Import CA dans trust store → sudo cp ${CA_CRT} ${CA_DEST} && sudo update-ca-certificates"
  fi

  log "OK" "Phase 1 terminée"
fi

# ── Phase 2 — Volumes Docker externes ────────────────────────────────────────

phase "Phase 2 — Volumes Docker externes"

# Volumes déclarés external:true dans les fichiers Compose LOT-04 à LOT-14.
# Compose ne les crée pas automatiquement ; ils doivent exister avant `up`.
EXTERNAL_VOLUMES=(
  "waf-playground_waf-backend-data-lot04"
  "waf-playground_waf-target-data-lot04"
  "waf-playground_waf-target-baseline-data-lot04"
  "waf-playground_waf-tls-lot04"
  "waf-playground_waf-observations-lot04"
  "waf-playground_waf-logs-lot04"
)

for vol in "${EXTERNAL_VOLUMES[@]}"; do
  if [[ "$DRY_RUN" -eq 1 ]]; then
    log "DRY-RUN" "Création volume (si absent) : $vol"
  elif docker volume inspect "$vol" >/dev/null 2>&1; then
    log "INFO" "Volume déjà présent : $vol"
  else
    docker volume create --name "$vol" >/dev/null
    log "OK" "Volume créé : $vol"
  fi
done

log "OK" "Phase 2 terminée"

# ── Phase 3 — Images Docker ───────────────────────────────────────────────────

phase "Phase 3 — Images Docker"

# Images requises pour le moteur sélectionné
REQUIRED_IMAGES=(
  "waf-playground-frontend-nginx:lot-13"
  "waf-playground-backend:lot-13"
  "waf-playground-runner:lot-04"
  "waf-playground/runner-lot05:latest"
  "waf-playground-target:lot-04"
  "waf-playground-collecteur:lot-04"
  "waf-playground-waf:lot-04"
)

if [[ "$WAF_ENGINE" == "modsecurity" ]]; then
  REQUIRED_IMAGES+=("waf-playground-modsecurity:lot-14")
else
  REQUIRED_IMAGES+=("waf-playground-coraza:lot-09")
fi

if [[ -n "$TARGETS" && "$TARGETS" == "juice-shop" ]]; then
  REQUIRED_IMAGES+=("bkimminich/juice-shop:v17.1.1")
fi

if [[ -n "$IMAGES_TAR" ]]; then
  # Mode offline : chargement depuis le tar fourni
  run_or_dryrun "Chargement images depuis ${IMAGES_TAR}" \
    docker load -i "$IMAGES_TAR"
  log "OK" "Images chargées depuis le tar"
else
  # Mode online : vérifier la présence de chaque image, construire si absente
  MISSING=()
  for img in "${REQUIRED_IMAGES[@]}"; do
    if [[ "$DRY_RUN" -eq 1 ]]; then
      log "DRY-RUN" "Vérification image : $img"
    elif ! docker image inspect "$img" >/dev/null 2>&1; then
      MISSING+=("$img")
    else
      log "OK" "Image présente : $img"
    fi
  done

  if [[ ${#MISSING[@]} -gt 0 ]]; then
    log "INFO" "Images absentes, lancement du build (docker compose build --pull never) :"
    for img in "${MISSING[@]}"; do
      log "INFO" "  $img"
    done
    # start-v1.sh passe --no-build : il faut builder avant
    # Construction via le compose de base lot-04 (services communs)
    run_or_dryrun "Build images manquantes" \
      docker compose -p waf \
        -f docker-compose.lot-04.yml \
        -f docker-compose.lot-04.modsecurity.yml \
        build --no-cache
    log "OK" "Build terminé"
  fi
fi

log "OK" "Phase 3 terminée"

# ── Phase 4 — Règles iptables ────────────────────────────────────────────────

phase "Phase 4 — Règles iptables (isolation conteneurs)"

if [[ "$SKIP_IPTABLES" -eq 1 ]]; then
  log "INFO" "--skip-iptables : règles ignorées"
else
  # Les conteneurs doivent être démarrés pour que iptables-lot05.sh détecte
  # les IPs et bridges. Cette phase s'exécutera à nouveau après le démarrage
  # (voir Phase 6). Ici on applique les règles FORWARD/INPUT existantes.
  if [[ "$DRY_RUN" -eq 1 ]]; then
    log "DRY-RUN" "sudo bash ${SCRIPT_DIR}/infra/iptables/iptables-lot05.sh"
  elif sudo -n true 2>/dev/null; then
    sudo bash "${SCRIPT_DIR}/infra/iptables/iptables-lot05.sh"
    log "OK" "Règles iptables appliquées"
  else
    log "WARN" "sudo non disponible sans mot de passe — règles iptables non appliquées"
    log "WARN" "Appliquer manuellement : sudo bash infra/iptables/iptables-lot05.sh"
  fi
fi

log "OK" "Phase 4 terminée"

# ── Phase 5 — Démarrage de la pile ───────────────────────────────────────────

phase "Phase 5 — Démarrage de la pile (start-v1.sh)"

START_ARGS=(--waf "$WAF_ENGINE")
[[ -n "$TARGETS" ]] && START_ARGS+=(--targets "$TARGETS")
[[ "$DRY_RUN" -eq 1 ]] && START_ARGS+=(--dry-run)

run_or_dryrun "Démarrage pile WAF Playground" \
  bash "${SCRIPT_DIR}/start-v1.sh" "${START_ARGS[@]}"

log "OK" "Phase 5 terminée"

# ── Phase 6 — Règles iptables post-démarrage ─────────────────────────────────

phase "Phase 6 — Règles iptables post-démarrage (IPs containers)"

# iptables-lot05.sh doit être réappliqué une fois les conteneurs démarrés
# pour que la règle DOCKER-USER target→waf (G4-8) reçoive les bonnes IPs.
if [[ "$SKIP_IPTABLES" -eq 1 ]]; then
  log "INFO" "--skip-iptables : règles post-démarrage ignorées"
elif [[ "$DRY_RUN" -eq 0 ]]; then
  if sudo -n true 2>/dev/null; then
    sudo bash "${SCRIPT_DIR}/infra/iptables/iptables-lot05.sh"
    log "OK" "Règles iptables post-démarrage appliquées"
  else
    log "WARN" "Appliquer manuellement une fois les conteneurs démarrés :"
    log "WARN" "  sudo bash infra/iptables/iptables-lot05.sh"
  fi
else
  log "DRY-RUN" "sudo bash infra/iptables/iptables-lot05.sh (post-démarrage)"
fi

# ── Phase 7 — Vérification de santé ─────────────────────────────────────────

phase "Phase 7 — Vérification de santé"

VM_IP="${WAF_VM_IP:-192.168.56.101}"

if [[ "$DRY_RUN" -eq 1 ]]; then
  log "DRY-RUN" "curl -sk https://${VM_IP}/api/health | python3 -c \"...\""
  log "DRY-RUN" "docker compose -p waf ps"
  log "OK" "(dry-run) Vérifications ignorées"
else
  # Attente que le frontend soit joignable (60 s max)
  log "INFO" "Attente du frontend TLS (https://${VM_IP})..."
  READY=0
  for i in $(seq 1 30); do
    if curl -sk --max-time 3 "https://${VM_IP}/api/health" >/dev/null 2>&1; then
      READY=1
      break
    fi
    sleep 2
  done

  if [[ "$READY" -eq 0 ]]; then
    log "WARN" "Frontend non joignable après 60 s — vérifier les logs :"
    log "WARN" "  ./start-v1.sh --action logs"
    log "WARN" "  docker compose -p waf ps"
    exit 1
  fi

  # Vérification API health
  HEALTH=$(curl -sk --max-time 5 "https://${VM_IP}/api/health" \
    | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('status','?'))" 2>/dev/null \
    || echo "erreur")

  if [[ "$HEALTH" != "ok" ]]; then
    log "WARN" "API health retourne '${HEALTH}' (attendu : 'ok')"
    log "WARN" "  Diagnostic : curl -sk https://${VM_IP}/api/health"
  else
    log "OK" "API health : ok"
  fi

  # État des services
  echo ""
  log "INFO" "État des services :"
  bash "${SCRIPT_DIR}/start-v1.sh" --action ps --waf "$WAF_ENGINE"
fi

# ── Résumé ───────────────────────────────────────────────────────────────────

echo ""
echo "════════════════════════════════════════════════════════"
echo "  WAF Playground — déploiement terminé"
echo "  moteur     : ${WAF_ENGINE}"
echo "  targets    : ${TARGETS:-défaut}"
echo "  dashboard  : https://${WAF_VM_IP:-192.168.56.101}"
echo "  arrêt      : ./start-v1.sh --action down"
echo "  logs       : ./start-v1.sh --action logs"
echo "════════════════════════════════════════════════════════"
