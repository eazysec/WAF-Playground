#!/usr/bin/env python3
"""waf-auto-orchestrate — Orchestrateur automatique des expériences WAF Playground.

Déclenché toutes les 30 s par waf-auto-orchestrate.timer (Type=oneshot).
Priorité d'exécution par tick :
  1. Bascule de moteur WAF ad-hoc (switch REQUESTED)
  2. Expériences PENDING (comportement existant)

Variables d'environnement requises (provisionnées dans l'environnement waf-user) :
  WAF_BACKEND_URL   — https://<VM_IP> (passerelle nginx, D-29-A)
  RUNNER_API_TOKEN  — Token Bearer runner
  WAF_PROJECT_DIR   — Chemin absolu vers le dépôt waf-playground sur la VM

Variables optionnelles :
  SWITCH_REQUEST_TTL_S — Délai d'expiration d'une demande de bascule (défaut : 600 s = 10 min)

Désactivation : systemctl disable --now waf-auto-orchestrate.timer
                rm /etc/waf-playground/orchestrator-auto
"""

import os
import ssl
import sys
import json
import subprocess
import time
import urllib.request
import urllib.error

BACKEND_URL = os.environ.get("WAF_BACKEND_URL", "https://192.168.56.101")
TOKEN = os.environ.get("RUNNER_API_TOKEN", "")
PROJECT_DIR = os.environ.get("WAF_PROJECT_DIR", os.path.expanduser("~/waf-playground"))
CLI_PATH = os.path.join(PROJECT_DIR, "src", "cli", "main.py")
PYTHON = sys.executable
SWITCH_REQUEST_TTL_S = int(os.environ.get("SWITCH_REQUEST_TTL_S", "600"))

# Certificat CA optionnel pour les backends avec certificat auto-signé (VM qualification).
_CA_FILE = os.environ.get("WAF_CA_FILE")
_SSL_CTX = ssl.create_default_context(cafile=_CA_FILE) if _CA_FILE else None


def _headers() -> dict:
    return {"Authorization": f"Bearer {TOKEN}", "Accept": "application/json"}


def _get(path: str) -> dict | None:
    url = f"{BACKEND_URL}{path}"
    req = urllib.request.Request(url, headers=_headers())
    try:
        with urllib.request.urlopen(req, timeout=10, context=_SSL_CTX) as r:
            return json.loads(r.read())
    except (urllib.error.URLError, OSError, json.JSONDecodeError) as exc:
        print(f"[auto-orchestrate] GET {path} échoué : {exc}", file=sys.stderr)
        return None


def _post(path: str, payload: dict) -> bool:
    url = f"{BACKEND_URL}{path}"
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url, data=data, headers={**_headers(), "Content-Type": "application/json"}, method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=10, context=_SSL_CTX) as r:
            return r.status < 300
    except (urllib.error.URLError, OSError) as exc:
        print(f"[auto-orchestrate] POST {path} échoué : {exc}", file=sys.stderr)
        return False


def _has_active_runs() -> bool:
    """Vérifie qu'aucun run RUNNING ou ADAPTER_READY n'est actif."""
    running_check = _get("/api/campaigns?status=RUNNING&limit=50")
    if running_check is None:
        return True  # backend inaccessible → prudence
    for campaign in running_check.get("items", []):
        runs_resp = _get(f"/api/campaigns/{campaign['id']}/runs?limit=100")
        if runs_resp is None:
            continue
        active = [r for r in runs_resp.get("items", [])
                  if r.get("status") in {"RUNNING", "ADAPTER_READY"}]
        if active:
            return True
    return False


def _handle_switch() -> bool:
    """Vérifie et traite une demande de bascule REQUESTED.

    Retourne True si une bascule a été traitée (ou expirée/annulée),
    False si aucune bascule n'était en attente.
    """
    pending = _get("/api/adapters/switch-pending")
    if pending is None or not pending.get("pending"):
        return False

    adapter_type = pending.get("adapterType")
    requested_at_str = pending.get("requestedAt")

    if not adapter_type:
        return False

    # Vérifier expiration
    if requested_at_str:
        try:
            # ISO 8601 avec timezone → parser simplement
            # Exemple : "2026-12-31T22:00:00.000000+00:00"
            from datetime import datetime, timezone
            # Supprimer la fraction de secondes et le décalage pour simplifier
            dt = datetime.fromisoformat(requested_at_str)
            age_s = (datetime.now(timezone.utc) - dt.astimezone(timezone.utc)).total_seconds()
            if age_s > SWITCH_REQUEST_TTL_S:
                print(
                    f"[auto-orchestrate] Demande de bascule vers {adapter_type} expirée "
                    f"({age_s:.0f}s > {SWITCH_REQUEST_TTL_S}s), annulation.",
                    file=sys.stderr,
                )
                _post("/api/adapters/switch-cancel", {"adapterType": adapter_type})
                return True
        except (ValueError, TypeError):
            pass

    # Vérifier qu'aucun run n'est actif avant d'engager
    if _has_active_runs():
        print(
            f"[auto-orchestrate] Bascule vers {adapter_type} différée : run actif.",
            file=sys.stderr,
        )
        return True  # Demande toujours en attente, on a géré le tick

    # Engager la bascule : REQUESTED → ENGAGING
    print(f"[auto-orchestrate] Engagement bascule vers {adapter_type}", file=sys.stderr)
    if not _post("/api/adapters/switch-engage", {"adapterType": adapter_type}):
        print(
            f"[auto-orchestrate] switch-engage refusé pour {adapter_type}",
            file=sys.stderr,
        )
        return True

    # Lancer la CLI adapter switch
    print(f"[auto-orchestrate] CLI adapter switch {adapter_type}", file=sys.stderr)
    result = subprocess.run(
        [PYTHON, CLI_PATH, "adapter", "switch", adapter_type],
        env={
            **os.environ,
            "WAF_BACKEND_URL": BACKEND_URL,
            "RUNNER_API_TOKEN": TOKEN,
            "WAF_PROJECT_DIR": PROJECT_DIR,
        },
        cwd=PROJECT_DIR,
        capture_output=True,
        text=True,
    )

    if result.returncode == 0:
        print(
            f"[auto-orchestrate] Bascule vers {adapter_type} réussie, confirmation activate.",
            file=sys.stderr,
        )
        _post("/api/adapters/activate", {"adapterType": adapter_type})
    else:
        error_msg = (result.stderr or f"CLI exit {result.returncode}")[:500]
        print(
            f"[auto-orchestrate] Bascule vers {adapter_type} échouée (rc={result.returncode}). "
            f"Erreur : {error_msg}",
            file=sys.stderr,
        )
        _post("/api/adapters/switch-failed", {"adapterType": adapter_type, "error": error_msg})

    return True


def main() -> None:
    # Pré-vérification : backend accessible
    running_check = _get("/api/campaigns?status=RUNNING&limit=50")
    if running_check is None:
        print("[auto-orchestrate] Backend inaccessible. Abandon.", file=sys.stderr)
        return

    # Priorité 1 : bascule de moteur WAF ad-hoc
    if _handle_switch():
        return

    # Vérification exclusion mutuelle pour les expériences
    for campaign in running_check.get("items", []):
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
