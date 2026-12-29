#!/usr/bin/env bash
# tools/vm-start.sh — Démarrage complet de la VM waf-playground
#
# Enchaîne : déchargement KVM → démarrage VM → correction state.json → pile WAF.
# Idempotent : chaque étape vérifie l'état avant d'agir.
#
# Usage :
#   ./tools/vm-start.sh [--vm NOM] [--ip ADRESSE] [--user USER] [--pass MOT_DE_PASSE]
#
# Dépendances hôte : VBoxManage, sshpass, ssh

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/../exploitation/lib/vm-ip.sh"

# ── Paramètres ────────────────────────────────────────────────────────────────

VM_NAME="waf-playground"
VM_IP="${VM_IP:-}"
VM_USER="waf-user"
VM_PASS="changeme"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --vm)   VM_NAME="$2";  shift 2 ;;
    --ip)   VM_IP="$2";    shift 2 ;;
    --user) VM_USER="$2";  shift 2 ;;
    --pass) VM_PASS="$2";  shift 2 ;;
    *) echo "Option inconnue : $1" >&2; exit 1 ;;
  esac
done
vm_ip_load
vm_ip_validate

SSH_OPTS="-o StrictHostKeyChecking=no -o ConnectTimeout=5 -o BatchMode=no"
SSH="sshpass -p ${VM_PASS} ssh ${SSH_OPTS} ${VM_USER}@${VM_IP}"

# ── Fonctions utilitaires ─────────────────────────────────────────────────────

log()  { echo "[$(date '+%H:%M:%S')] $*"; }
ok()   { echo "[$(date '+%H:%M:%S')] OK  $*"; }
err()  { echo "[$(date '+%H:%M:%S')] ERR $*" >&2; }

vm_state() {
  VBoxManage showvminfo "$VM_NAME" --machinereadable 2>/dev/null \
    | grep '^VMState=' | cut -d= -f2 | tr -d '"'
}

wait_ssh() {
  local retries=30
  log "Attente SSH ${VM_IP}..."
  while [[ $retries -gt 0 ]]; do
    if sshpass -p "${VM_PASS}" ssh ${SSH_OPTS} "${VM_USER}@${VM_IP}" "exit 0" 2>/dev/null; then
      ok "SSH disponible"
      return 0
    fi
    sleep 2
    (( retries-- ))
  done
  err "SSH inaccessible après 60 s — abandon."
  exit 1
}

# ── Étape 1 : conflit KVM/VirtualBox ─────────────────────────────────────────

if lsmod 2>/dev/null | grep -q '^kvm '; then
  log "KVM chargé — déchargement pour libérer VT-x..."
  if lsmod | grep -q '^kvm_intel'; then
    sudo modprobe -r kvm_intel
  elif lsmod | grep -q '^kvm_amd'; then
    sudo modprobe -r kvm_amd
  fi
  sudo modprobe -r kvm
  ok "KVM déchargé"
else
  ok "KVM absent — pas de conflit VT-x"
fi

# ── Étape 2 : démarrage VM ────────────────────────────────────────────────────

STATE=$(vm_state)
log "État VM '${VM_NAME}' : ${STATE}"

if [[ "$STATE" == "running" ]]; then
  ok "VM déjà démarrée"
else
  log "Démarrage VM '${VM_NAME}'..."
  VBoxManage startvm "$VM_NAME" --type headless
  # Laisser le temps au boot
  sleep 5
  wait_ssh
fi

wait_ssh

# ── Étape 3 : corriger state.json si c'est un répertoire ─────────────────────

log "Vérification /var/run/waf-watchdog-guest/state.json..."

STATE_TYPE=$(${SSH} "
  path=/var/run/waf-watchdog-guest/state.json
  if [ -d \"\$path\" ]; then
    echo dir
  elif [ -f \"\$path\" ]; then
    echo file
  else
    echo absent
  fi
" 2>/dev/null || echo absent)

case "$STATE_TYPE" in
  dir)
    log "state.json est un répertoire — suppression..."
    ${SSH} "sudo rm -rf /var/run/waf-watchdog-guest/state.json"
    ok "Répertoire supprimé"
    ;;
  file)
    ok "state.json est déjà un fichier"
    ;;
  absent)
    log "state.json absent — le watchdog le créera au démarrage"
    ;;
esac

# ── Étape 4 : démarrer / redémarrer le watchdog ───────────────────────────────

log "Vérification service waf-watchdog-guest..."

WD_ACTIVE=$(${SSH} "systemctl is-active waf-watchdog-guest 2>/dev/null || echo inactive")

if [[ "$WD_ACTIVE" == "active" ]] && [[ "$STATE_TYPE" == "file" ]]; then
  ok "Watchdog actif, state.json présent — pas de redémarrage nécessaire"
else
  log "Démarrage waf-watchdog-guest..."
  ${SSH} "sudo systemctl restart waf-watchdog-guest"
  sleep 3
fi

# Attente que state.json soit bien un fichier
log "Attente création state.json par le watchdog..."
retries=15
while [[ $retries -gt 0 ]]; do
  STYPE=$(${SSH} "[ -f /var/run/waf-watchdog-guest/state.json ] && echo file || echo wait" 2>/dev/null || echo wait)
  if [[ "$STYPE" == "file" ]]; then
    ok "state.json créé"
    break
  fi
  sleep 2
  (( retries-- ))
done

if [[ $retries -eq 0 ]]; then
  err "state.json toujours absent après 30 s. Vérifier : sudo journalctl -u waf-watchdog-guest -n 20"
  exit 1
fi

# ── Étape 5 : démarrage de la pile WAF ───────────────────────────────────────

log "Démarrage de la pile WAF..."
${SSH} "cd ~ && ./start-v1.sh" 2>&1 | sed 's/^/  /'

# ── Étape 6 : vérification des conteneurs ────────────────────────────────────

log "État des conteneurs :"
${SSH} "docker compose -p waf ps --format 'table {{.Name}}\t{{.Status}}'" 2>/dev/null \
  | sed 's/^/  /'

FAILED=$(${SSH} "docker compose -p waf ps --format '{{.Name}} {{.Status}}' 2>/dev/null \
  | grep -v 'Up\|healthy\|running' | grep -v '^NAME' || true")

if [[ -n "$FAILED" ]]; then
  err "Conteneurs en erreur :"
  echo "$FAILED" | sed 's/^/  /' >&2
  exit 1
fi

ok "Pile WAF opérationnelle — http://${VM_IP}"
