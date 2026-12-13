#!/bin/bash
# infra/watchdog-guest/install.sh — Installation du Watchdog invité WAF Playground (T-04-J)
#
# Exécuter en root depuis la VM :
#   sudo bash infra/watchdog-guest/install.sh
#
# Pré-requis : Python 3.9+, Docker, /dev/ttyS0 configuré dans VirtualBox.

set -euo pipefail

INSTALL_DIR="/opt/waf-playground"
CONFIG_DIR="/etc/waf-watchdog-guest"
SERVICE_NAME="waf-watchdog-guest"
USER_NAME="waf-watchdog"

echo "[install] Installation Watchdog invité WAF Playground (T-04-J)..."

# Vérification Python.
if ! python3 --version &>/dev/null; then
    echo "[install] Erreur : python3 non trouvé." >&2
    exit 1
fi

# Création de l'utilisateur dédié (si absent).
if ! id "$USER_NAME" &>/dev/null; then
    useradd --system --no-create-home --shell /sbin/nologin \
            --groups docker,dialout "$USER_NAME"
    echo "[install] Utilisateur $USER_NAME créé."
fi

# Copie des fichiers.
mkdir -p "$INSTALL_DIR/infra/watchdog-guest"
cp watchdog_guest.py "$INSTALL_DIR/infra/watchdog-guest/"
chmod 755 "$INSTALL_DIR/infra/watchdog-guest/watchdog_guest.py"
chown root:root "$INSTALL_DIR/infra/watchdog-guest/watchdog_guest.py"

# Configuration (si absente).
mkdir -p "$CONFIG_DIR"
if [ ! -f "$CONFIG_DIR/config.toml" ]; then
    cp config.toml.example "$CONFIG_DIR/config.toml"
    echo "[install] Config créée : $CONFIG_DIR/config.toml"
fi
chmod 640 "$CONFIG_DIR/config.toml"
chown root:"$USER_NAME" "$CONFIG_DIR/config.toml"

# Vérification /dev/ttyS0 (canal série VirtualBox).
if [ ! -c /dev/ttyS0 ]; then
    echo "[install] AVERTISSEMENT : /dev/ttyS0 absent. Configurer le port série VirtualBox."
    echo "[install] Le Watchdog démarrera mais les heartbeats série ne seront pas émis."
fi

# Installation systemd.
cp waf-watchdog-guest.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable "$SERVICE_NAME"

echo "[install] Watchdog invité installé."
echo "[install] Lancer : sudo systemctl start $SERVICE_NAME"
echo "[install] Vérifier : sudo systemctl status $SERVICE_NAME"
echo "[install] État JSON : cat /var/run/waf-watchdog-guest/state.json"
