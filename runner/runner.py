"""
runner.py — Runner d'orchestration WAF (T-04-H).

Rôle :
    1. Polling du backend (/api/jobs/next) pour obtenir les jobs de campagne.
    2. Pour chaque job : exécution du scénario sur le WAF (HTTPS) et sur la baseline (HTTPS).
    3. Corrélation des résultats (même correlation_id) et envoi au backend.

Réseaux utilisés (aucun port en écoute) :
    waf-lab-management  → backend:8000  (HTTP, polling + résultats)
    waf-lab-ingress     → waf:443       (HTTPS, trafic WAF à filtrer)
    waf-lab-baseline    → target-baseline:8001  (HTTPS, baseline sans WAF)

TLS (T-04-B) :
    Session runner → WAF             : HTTPS, cert validé par CA locale
    Session runner → target-baseline : HTTPS, cert validé par CA locale
    Session runner → backend         : HTTP (management interne, pas de TLS)

Configuration (env vars Compose) :
    BACKEND_URL          URL backend     (défaut http://backend:8000)
    WAF_URL              URL WAF         (défaut https://waf:443)
    BASELINE_URL         URL baseline    (défaut https://target-baseline:8001)
    TLS_CA               Bundle CA       (défaut /etc/waf-tls/ca/ca.crt)
    TLS_CERT             Cert client runner (optionnel, si mTLS runner→WAF)
    TLS_KEY              Clé client runner  (optionnel)
    RUNNER_POLL_INTERVAL Secondes entre 2 polls si aucun job (défaut 5)
    RUNNER_JOB_TIMEOUT   Timeout par requête scénario en secondes (défaut 15)
"""
from __future__ import annotations

import json
import logging
import os
import pathlib
import sys
import time
import uuid
from typing import Any

try:
    import httpx
except ImportError:
    # En cas d'absence d'httpx, utiliser urllib (stdlib) pour le polling de base.
    httpx = None  # type: ignore[assignment]

# ── Configuration ─────────────────────────────────────────────────────────────

BACKEND_URL = os.environ.get("BACKEND_URL", "http://backend:8000").rstrip("/")
WAF_URL = os.environ.get("WAF_URL", "https://waf:443").rstrip("/")
BASELINE_URL = os.environ.get("BASELINE_URL", "https://target-baseline:8001").rstrip("/")
TLS_CA = os.environ.get("TLS_CA", "/etc/waf-tls/ca/ca.crt")
TLS_CERT = os.environ.get("TLS_CERT", "")
TLS_KEY = os.environ.get("TLS_KEY", "")
POLL_INTERVAL = float(os.environ.get("RUNNER_POLL_INTERVAL", "5"))
JOB_TIMEOUT = float(os.environ.get("RUNNER_JOB_TIMEOUT", "15"))

HEALTHY_FILE = pathlib.Path("/tmp/runner.healthy")

# ── Logging ──────────────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [runner] %(levelname)s %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
)
log = logging.getLogger("runner")


# ── Client HTTP ───────────────────────────────────────────────────────────────

def _make_client(verify: str | bool = True, cert: tuple | None = None) -> Any:
    """Construit un client httpx avec TLS et timeout configurés."""
    if httpx is None:
        raise RuntimeError("httpx absent. Installer via le bundle offline.")
    kwargs: dict[str, Any] = {
        "verify": verify,
        "timeout": JOB_TIMEOUT,
        "follow_redirects": False,
    }
    if cert:
        kwargs["cert"] = cert
    return httpx.Client(**kwargs)


def _tls_cert_pair() -> tuple[str, str] | None:
    if TLS_CERT and TLS_KEY:
        return (TLS_CERT, TLS_KEY)
    return None


# ── Polling backend ───────────────────────────────────────────────────────────

def _poll_next_job(client: Any) -> dict[str, Any] | None:
    """Demande au backend le prochain job à exécuter.

    Retourne le job (dict) ou None si aucun job disponible.
    Le backend répond 200 avec le job ou 204 si aucun job en attente.
    """
    try:
        resp = client.get(f"{BACKEND_URL}/api/runner/jobs/next")
        if resp.status_code == 204:
            return None
        if resp.status_code == 200:
            return resp.json()
        log.warning("Réponse inattendue /api/runner/jobs/next : HTTP %d", resp.status_code)
        return None
    except Exception as exc:
        log.warning("Erreur polling backend : %s", exc)
        return None


def _post_result(client: Any, job_id: str, result: dict[str, Any]) -> bool:
    """Envoie le résultat d'un job au backend.

    Retourne True si le backend a accepté (HTTP 2xx).
    """
    try:
        resp = client.post(
            f"{BACKEND_URL}/api/runner/jobs/{job_id}/result",
            json=result,
            headers={"Content-Type": "application/json"},
        )
        if resp.is_success:
            return True
        log.error(
            "Backend a refusé le résultat du job %s : HTTP %d — %s",
            job_id, resp.status_code, resp.text[:200],
        )
        return False
    except Exception as exc:
        log.error("Erreur envoi résultat job %s : %s", job_id, exc)
        return False


# ── Exécution du scénario ─────────────────────────────────────────────────────

def _execute_request(
    client: Any,
    base_url: str,
    scenario: dict[str, Any],
    correlation_id: str,
) -> dict[str, Any]:
    """Envoie une requête HTTP selon le scénario et retourne un résultat structuré.

    Résultat :
    {
        "url": str,
        "method": str,
        "status_code": int | null,
        "latency_ms": float | null,
        "headers": dict,
        "error": str | null,
        "correlation_id": str,
    }
    """
    method = scenario.get("method", "GET").upper()
    path = scenario.get("path", "/")
    headers = dict(scenario.get("headers", {}))
    body = scenario.get("body", None)
    headers["X-Correlation-ID"] = correlation_id

    url = f"{base_url}{path}"
    start = time.monotonic()
    try:
        resp = client.request(
            method=method,
            url=url,
            headers=headers,
            content=body.encode("utf-8") if isinstance(body, str) else body,
        )
        latency_ms = round((time.monotonic() - start) * 1000, 1)
        return {
            "url": url,
            "method": method,
            "status_code": resp.status_code,
            "latency_ms": latency_ms,
            "headers": dict(resp.headers),
            "error": None,
            "correlation_id": correlation_id,
        }
    except Exception as exc:
        latency_ms = round((time.monotonic() - start) * 1000, 1)
        return {
            "url": url,
            "method": method,
            "status_code": None,
            "latency_ms": latency_ms,
            "headers": {},
            "error": str(exc),
            "correlation_id": correlation_id,
        }


def _run_job(
    backend_client: Any,
    waf_client: Any,
    baseline_client: Any,
    job: dict[str, Any],
) -> None:
    """Exécute un job de campagne : WAF + baseline, puis envoie les résultats."""
    job_id = job.get("job_id", "unknown")
    scenario = job.get("scenario", {})
    correlation_id = str(uuid.uuid4())

    log.info("Exécution job %s (scenario=%s, correlation=%s).", job_id, scenario.get("id"), correlation_id)

    # Exécution parallèle WAF + baseline (séquentiel ici, suffisant pour LOT-04).
    waf_result = _execute_request(waf_client, WAF_URL, scenario, correlation_id)
    baseline_result = _execute_request(baseline_client, BASELINE_URL, scenario, correlation_id)

    result = {
        "job_id": job_id,
        "correlation_id": correlation_id,
        "scenario_id": scenario.get("id"),
        "waf": waf_result,
        "baseline": baseline_result,
        "completed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }

    success = _post_result(backend_client, job_id, result)
    if success:
        log.info(
            "Job %s terminé : WAF=%s baseline=%s.",
            job_id,
            waf_result.get("status_code"),
            baseline_result.get("status_code"),
        )
    else:
        log.error("Job %s : résultat non accepté par le backend.", job_id)


# ── Boucle principale ─────────────────────────────────────────────────────────

def main() -> None:
    log.info(
        "Runner démarré. backend=%s waf=%s baseline=%s ca=%s poll=%.0fs timeout=%.0fs",
        BACKEND_URL, WAF_URL, BASELINE_URL, TLS_CA, POLL_INTERVAL, JOB_TIMEOUT,
    )

    if httpx is None:
        log.error("httpx absent. Le runner ne peut pas fonctionner sans ce client HTTP.")
        sys.exit(1)

    # Vérification CA (non bloquante — la CA est créée en T-04-B).
    if not pathlib.Path(TLS_CA).exists():
        log.warning("CA introuvable : %s. TLS non validé vers WAF/baseline.", TLS_CA)
        tls_verify: str | bool = False
    else:
        tls_verify = TLS_CA

    cert_pair = _tls_cert_pair()

    # 3 clients distincts :
    #   backend_client : HTTP sans TLS (management réseau interne)
    #   waf_client     : HTTPS avec CA validation (ingress)
    #   baseline_client: HTTPS avec CA validation (baseline)
    backend_client = _make_client(verify=False)  # HTTP management, pas de TLS
    waf_client = _make_client(verify=tls_verify, cert=cert_pair)
    baseline_client = _make_client(verify=tls_verify)

    # Fichier de santé pour le healthcheck Docker.
    HEALTHY_FILE.touch(mode=0o600)
    log.info("Runner prêt (%s créé).", HEALTHY_FILE)

    try:
        while True:
            job = _poll_next_job(backend_client)
            if job is None:
                time.sleep(POLL_INTERVAL)
                continue
            try:
                _run_job(backend_client, waf_client, baseline_client, job)
            except Exception as exc:
                log.error("Erreur inattendue dans le job %s : %s", job.get("job_id"), exc)
            # Pas de sleep après un job réussi : chaîner immédiatement le suivant.
    except KeyboardInterrupt:
        log.info("Runner arrêté (KeyboardInterrupt).")
    finally:
        HEALTHY_FILE.unlink(missing_ok=True)
        backend_client.close()
        waf_client.close()
        baseline_client.close()


if __name__ == "__main__":
    main()
