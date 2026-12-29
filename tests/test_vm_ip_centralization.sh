#!/usr/bin/env bash
# tests/test_vm_ip_centralization.sh — Non-régression de la centralisation VM_IP
set -uo pipefail
REPO_ROOT="$(git rev-parse --show-toplevel)"
LIB="${REPO_ROOT}/exploitation/lib/vm-ip.sh"
PASS=0; FAIL=0

# Chargement de VM_IP depuis la source de vérité (aucune IP codée en dur dans ce fichier)
source "${REPO_ROOT}/exploitation/config.env"

check() {
  local name="$1" expected="$2"; shift 2
  local rc=0; "$@" 2>/dev/null; rc=$?
  if [[ "${rc}" -eq "${expected}" ]]; then echo "[PASS] ${name}"; ((PASS++))
  else echo "[FAIL] ${name} (rc=${rc}, attendu=${expected})"; ((FAIL++)); fi
}
# Lance vm_ip_validate dans un sous-shell isolé pour chaque cas
run_validate() { VM_IP="$1" bash -c "source '${LIB}'; vm_ip_validate"; }

# T1 — Positif : IP issue de config.env (aucune IP codée en dur dans ce fichier)
check "T1  IP valide"                   0  run_validate "${VM_IP}"

# T2–T3 — IP absente ou invalide
check "T2  IP absente"                  1  run_validate ""
check "T3  format invalide"             1  run_validate "not-an-ip"

# T4 — Octet hors plage 0-255
check "T4  octet > 255"                 1  run_validate "192.168.56.999"

# T5–T6 — Injections dangereuses
check "T5  injection ;"                 1  run_validate '192.168.56.1; rm -rf /'
check "T6  injection \$(id)"            1  run_validate '$(id)'

# T7 — Injection inoffensive (espace dans la valeur)
check "T7  injection inoffensive"       1  run_validate '192.168.56.1 echo hello'

# T8 — Caractère de contrôle (tab en tête)
check "T8  caractère de contrôle"       1  run_validate $'\t192.168.56.1'

# T9 — IP hors réseau host-only
check "T9  hors réseau host-only"       1  run_validate "10.0.0.1"
check "T9b 0.0.0.0 (interdit Docker)"  1  run_validate "0.0.0.0"

# T10 — Non-régression : aucune IP codée en dur dans les fichiers opérationnels.
# Exclusions explicites :
#   - test_vm_ip_centralization.sh : ce fichier lui-même (T1 utilise ${VM_IP})
#   - watchdog_guest.py : watchdog exécuté dans la VM, contexte de déploiement distinct
#   - update-waf.sh : echo de documentation uniquement, pas de connexion réseau
#   - add-target.py : print() de documentation (commandes curl d'exemple), pas de connexion réseau
# Avec pipefail actif, grep retourne 1 quand aucune correspondance → || count=0 est le bon pattern.
count=$(grep -rn "192\.168\.56\.101" \
  "${REPO_ROOT}/tools/" "${REPO_ROOT}/tests/" "${REPO_ROOT}/scripts/" \
  "${REPO_ROOT}/infra/" "${REPO_ROOT}/src/frontend/scripts/" \
  "${REPO_ROOT}/src/frontend/playwright.config.ts" \
  --include="*.sh" --include="*.mjs" --include="*.py" \
  --include="*.ts" --include="*.yml" --include="*.ps1" \
  --exclude="test_vm_ip_centralization.sh" \
  --exclude="watchdog_guest.py" \
  --exclude="update-waf.sh" \
  --exclude="add-target.py" \
  2>/dev/null | wc -l) || count=0
check "T10 aucune IP en dur"            0  bash -c "[[ ${count} -eq 0 ]]"

echo ""
echo "${PASS} PASS, ${FAIL} FAIL"
[[ "${FAIL}" -eq 0 ]] || exit 1
