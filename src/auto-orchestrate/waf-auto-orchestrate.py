#!/usr/bin/env python3
"""waf-auto-orchestrate — Orchestrateur automatique des expériences WAF Playground.

Déclenché toutes les 30 s par waf-auto-orchestrate.timer (Type=oneshot).
Détecte les campagnes RUNNING avec runs PENDING, lance la CLI pour chaque expérience.

Variables d'environnement requises (provisionnées dans l'environnement waf-user) :
  WAF_BACKEND_URL   — https://<VM_IP> (passerelle nginx, D-29-A)
  RUNNER_API_TOKEN  — Token Bearer runner
  WAF_PROJECT_DIR   — Chemin absolu vers le dépôt waf-playground sur la VM

Désactivation : systemctl disable --now waf-auto-orchestrate.timer
                rm /etc/waf-playground/orchestrator-auto
"""

import os
import sys
import json
import subprocess
import urllib.request
import urllib.error

BACKEND_URL = os.environ.get("WAF_BACKEND_URL", "https://192.168.56.101")
TOKEN = os.environ.get("RUNNER_API_TOKEN", "")
PROJECT_DIR = os.environ.get("WAF_PROJECT_DIR", os.path.expanduser("~/waf-playground"))
CLI_PATH = os.path.join(PROJECT_DIR, "src", "cli", "main.py")
PYTHON = sys.executable


def _headers() -> dict:
    return {"Authorization": f"Bearer {TOKEN}", "Accept": "application/json"}


def _get(path: str) -> dict | None:
    url = f"{BACKEND_URL}{path}"
    req = urllib.request.Request(url, headers=_headers())
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read())
    except (urllib.error.URLError, OSError, json.JSONDecodeError) as exc:
        print(f"[auto-orchestrate] GET {path} échoué : {exc}", file=sys.stderr)
        return None


def main() -> None:
    # Pré-vérification : aucun run RUNNING ou ADAPTER_READY actif (garde exclusion mutuelle)
    running_check = _get("/api/campaigns?status=RUNNING&limit=50")
    if running_check is None:
        print("[auto-orchestrate] Backend inaccessible. Abandon.", file=sys.stderr)
        return

    for campaign in running_check.get("items", []):
        # Vérifie si un run est déjà RUNNING ou ADAPTER_READY
        runs_resp = _get(f"/api/campaigns/{campaign['id']}/runs?limit=100")
        if runs_resp is None:
            continue
        active = [r for r in runs_resp.get("items", [])
                  if r.get("status") in {"RUNNING", "ADAPTER_READY"}]
        if active:
            print(f"[auto-orchestrate] Run actif détecté ({active[0]['id']}), attente.", file=sys.stderr)
            return

    # Cherche les campagnes RUNNING avec runs PENDING → au moins 1 expérience à démarrer
    campaigns_resp = _get("/api/campaigns?status=RUNNING&limit=200")
    if campaigns_resp is None:
        return

    experiment_ids_to_start: list[str] = []
    for campaign in campaigns_resp.get("items", []):
        runs_resp = _get(f"/api/campaigns/{campaign['id']}/runs?limit=100")
        if runs_resp is None:
            continue
        # Groupe les runs PENDING par experiment_id
        pending_by_exp: dict[str, str] = {}
        for run in runs_resp.get("items", []):
            if run.get("status") == "PENDING" and run.get("experimentId"):
                exp_id = run["experimentId"]
                if exp_id not in pending_by_exp:
                    pending_by_exp[exp_id] = exp_id
        experiment_ids_to_start.extend(pending_by_exp.keys())

    if not experiment_ids_to_start:
        return

    # Lance la CLI pour le premier experiment (oneshot : 1 par activation du timer)
    exp_id = experiment_ids_to_start[0]
    print(f"[auto-orchestrate] Démarrage expérience {exp_id}", file=sys.stderr)
    result = subprocess.run(
        [PYTHON, CLI_PATH, "experiment", "start", exp_id],
        env={**os.environ, "WAF_BACKEND_URL": BACKEND_URL, "RUNNER_API_TOKEN": TOKEN,
             "WAF_PROJECT_DIR": PROJECT_DIR},
        cwd=PROJECT_DIR,
    )
    if result.returncode != 0:
        print(f"[auto-orchestrate] CLI exit code {result.returncode} pour expérience {exp_id}", file=sys.stderr)


if __name__ == "__main__":
    main()
