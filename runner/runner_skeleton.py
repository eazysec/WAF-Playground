"""
runner_skeleton.py — Squelette runner LOT-04 (T-04-A).

Rôle : maintenir le conteneur en vie et signaler l'état healthy via fichier.
L'implémentation réelle (polling backend /api, envoi trafic WAF/baseline) est en T-04-H.

Comportements garantis même dans le squelette :
- Aucun port ouvert (runner n'écoute rien).
- Aucune connexion sortante (pas de trafic réseau).
- Fichier /tmp/runner.healthy créé immédiatement (healthcheck Docker).
"""
import pathlib
import time
import sys

HEALTHY_FILE = pathlib.Path("/tmp/runner.healthy")

HEALTHY_FILE.touch(mode=0o600)
print("Runner squelette démarré (T-04-A). Implémentation réelle en T-04-H.", flush=True)

try:
    while True:
        time.sleep(60)
except KeyboardInterrupt:
    HEALTHY_FILE.unlink(missing_ok=True)
    sys.exit(0)
