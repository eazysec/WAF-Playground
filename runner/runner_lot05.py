"""
runner_lot05.py — Extension runner pour LOT-05.

Boucle d'exécution des runs LOT-05 :
  1. Poll GET /api/jobs (long-polling, 204 = pas de job)
  2. Heartbeat périodique
  3. Vérification annulation mid-run
  4. Pour chaque scénario : chemins A/B (WAF) + C (baseline)
  5. POST résultats partiels /api/jobs/{run_id}/results
  6. Marquer COMPLETED ou FAILED

Sécurité :
  - Destinations autorisées : waf, target-baseline, backend (liste immuable)
  - DNS : IP externe → refus
  - Proxy env vars : ignorées explicitement
  - TLS : verify=CA_BUNDLE strict, jamais verify=False
  - Auth : Bearer token sur chaque requête backend
"""
from __future__ import annotations

import hashlib
import ipaddress
import logging
import os
import socket
import time
import uuid
from typing import Any

try:
    import httpx
except ImportError:
    httpx = None  # type: ignore[assignment]

# ── Configuration ──────────────────────────────────────────────────────────────

BACKEND_URL = os.environ.get("BACKEND_URL", "https://backend:8000").rstrip("/")
WAF_URL = os.environ.get("WAF_URL", "https://waf:443").rstrip("/")
BASELINE_URL = os.environ.get("BASELINE_URL", "https://target-baseline:8001").rstrip("/")
TLS_CA = os.environ.get("TLS_CA", "/etc/waf-tls/ca/ca.crt")
RUNNER_API_TOKEN = os.environ.get("RUNNER_API_TOKEN", "")
POLL_INTERVAL = float(os.environ.get("RUNNER_POLL_INTERVAL", "5"))
JOB_TIMEOUT = float(os.environ.get("RUNNER_JOB_TIMEOUT", "15"))
# Le backend long-poll /api/jobs pendant 30 s max → timeout de poll > 30 s.
POLL_TIMEOUT = float(os.environ.get("RUNNER_POLL_TIMEOUT", "35"))
HEARTBEAT_INTERVAL = float(os.environ.get("RUNNER_HEARTBEAT_INTERVAL", "10"))
_TARGETS_FILE = os.environ.get("WAF_TARGETS_FILE", "/app/targets.yml")

# Baselines autorisées — dérivées depuis targets.yml (source de vérité) au démarrage (LOT-12 F38)
def _load_baseline_urls(path: str | None = None) -> frozenset[str]:
    """Lit les baseline_url des cibles activées depuis targets.yml.

    Seules les cibles avec enabled: true contribuent à la whitelist.
    BASELINE_URL (env var) est toujours inclus comme valeur de repli si targets.yml est absent.
    path : chemin vers targets.yml (défaut : _TARGETS_FILE), passé explicitement pour les tests.

    Parseur ligne à ligne : pas de dépendance pyyaml dans l'image runner.
    Format attendu : YAML simple tel que défini dans targets.yml (contrôlé par le projet).
    """
    urls: set[str] = {BASELINE_URL}
    target_path = path if path is not None else _TARGETS_FILE
    try:
        with open(target_path, encoding="utf-8") as f:
            lines = f.readlines()
    except OSError:
        return frozenset(urls)

    # Machine à états : une entrée target = bloc délimité par "- id:"
    current_enabled: bool | None = None
    current_baseline: str | None = None

    def _commit() -> None:
        if current_enabled and current_baseline:
            urls.add(current_baseline)

    for line in lines:
        s = line.strip()
        if s.startswith("- id:"):
            _commit()
            current_enabled = None
            current_baseline = None
        elif s.startswith("enabled:"):
            val = s.split(":", 1)[1].strip().lower()
            current_enabled = val == "true"
        elif s.startswith("baseline_url:"):
            val = s.split(":", 1)[1].strip().strip('"').strip("'")
            current_baseline = val if val.startswith("http") else None
    _commit()
    return frozenset(urls)

ALLOWED_BASELINE_URLS: frozenset[str] = _load_baseline_urls()

# Destinations autorisées — hôtes extraits de ALLOWED_BASELINE_URLS + hôtes explicites
def _build_allowed_hosts() -> frozenset[str]:
    base: set[str] = {
        os.environ.get("WAF_HOST", "waf"),
        os.environ.get("BASELINE_HOST", "target-baseline"),
        os.environ.get("BACKEND_HOST", "backend"),
    }
    for url in ALLOWED_BASELINE_URLS:
        if "://" in url:
            host = url.split("://", 1)[1].split("/")[0].split(":")[0]
            if host:
                base.add(host)
    return frozenset(base)

ALLOWED_HOSTS: frozenset[str] = _build_allowed_hosts()

# Plages IP privées Docker (RFC 1918 uniquement — le loopback 127.0.0.0/8 est exclu)
_PRIVATE_NETWORKS = [
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
]

# Variables proxy : lues et ignorées explicitement
_PROXY_VARS = ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy")

log = logging.getLogger("runner_lot05")


# ── Sécurité réseau ───────────────────────────────────────────────────────────

def _is_private_ip(ip_str: str) -> bool:
    """Retourne True si l'adresse IP est dans une plage privée/loopback."""
    try:
        addr = ipaddress.ip_address(ip_str)
        return any(addr in net for net in _PRIVATE_NETWORKS)
    except ValueError:
        return False


def _validate_host(host: str) -> None:
    """Vérifie que l'hôte est dans ALLOWED_HOSTS et que son IP est privée.

    Lève RuntimeError si l'hôte est interdit ou si l'IP résolue est externe.
    Laisse propager socket.gaierror (OSError) si DNS échoue : hôte autorisé mais
    container non démarré. Cette erreur est traitée comme connection-error dans
    execute_run (except Exception), et non comme refus de sécurité.
    """
    if host not in ALLOWED_HOSTS:
        raise RuntimeError(
            f"Destination interdite : '{host}' n'est pas dans la liste des hôtes autorisés "
            f"({', '.join(sorted(ALLOWED_HOSTS))})"
        )
    # Résolution DNS : gaierror propagée telle quelle (OSError → connection-error dans execute_run)
    ip = socket.gethostbyname(host)
    if not _is_private_ip(ip):
        raise RuntimeError(
            f"Destination refusée : l'IP résolue pour '{host}' ({ip}) est externe (non RFC 1918)"
        )


def _extract_host_from_url(url: str) -> str:
    """Extrait le hostname d'une URL (sans port)."""
    # Supprime le schéma
    without_scheme = url.split("://", 1)[-1]
    # Supprime chemin + query
    host_port = without_scheme.split("/")[0]
    # Supprime port
    host = host_port.split(":")[0]
    return host


def _validate_url(url: str) -> None:
    """Vérifie qu'une URL cible est autorisée."""
    host = _extract_host_from_url(url)
    _validate_host(host)


def _strip_proxy_env() -> dict[str, str]:
    """Retourne un dict d'env sans les variables proxy.

    Ces variables sont lues et explicitement écartées, jamais transmises à httpx.
    """
    env = dict(os.environ)
    for var in _PROXY_VARS:
        env.pop(var, None)
    return env


# ── Client HTTP sécurisé ──────────────────────────────────────────────────────

def _make_secure_client(verify: str | bool = True) -> Any:
    """Construit un client httpx sans proxy, avec TLS strict."""
    if httpx is None:
        raise RuntimeError("httpx absent.")
    # Ignorer proxy explicitement : ne pas passer les vars d'env proxy à httpx
    return httpx.Client(
        verify=verify,
        timeout=JOB_TIMEOUT,
        follow_redirects=False,  # Redirections gérées manuellement
        proxy=None,  # Jamais de proxy
        trust_env=False,  # Désactive la lecture des vars proxy d'environnement (HTTP_PROXY, etc.)
    )


def _auth_headers() -> dict[str, str]:
    """Retourne le header Authorization Bearer si token configuré."""
    if RUNNER_API_TOKEN:
        return {"Authorization": f"Bearer {RUNNER_API_TOKEN}"}
    return {}


# ── Inférence décision WAF ────────────────────────────────────────────────────

def infer_waf_decision(status_code: int) -> str:
    """Infère la décision WAF depuis le code HTTP de réponse.

    403 ou 406 → 'blocked'
    2xx ou 3xx → 'allowed' (le WAF n'a pas bloqué ; réponse applicative ou redirection reçue)
    autre (1xx, 4xx hors bloc, 5xx) → 'unknown'
    """
    if status_code in (403, 406):
        return "blocked"
    if 200 <= status_code < 400:
        return "allowed"
    return "unknown"


# ── Exécution d'un scénario ───────────────────────────────────────────────────

def _validate_baseline_url(url: str, allowed: set[str]) -> None:
    """Refuse toute destination baseline non déclarée dans la whitelist."""
    if url not in allowed:
        raise ValueError(f"baseline_url non autorisée : {url!r}")


def _execute_scenario_request(
    client: Any,
    base_url: str,
    scenario: dict[str, Any],
    correlation_id: str | None = None,
    waf_vhost: str | None = None,
) -> tuple[Any, float]:
    """Envoie la requête du scénario et retourne (response, latency_ms).

    Vérifie la destination avant l'envoi.
    Suit les redirections uniquement si la destination reste autorisée.
    Si correlation_id est fourni, l'injecte dans X-Correlation-ID pour permettre
    la corrélation côté collecteur avec les événements natifs WAF.
    Si waf_vhost est fourni, le header Host est écrasé par cette valeur (F38 routing WAF).
    """
    _validate_url(base_url)
    method = scenario.get("method", "GET").upper()
    path = scenario.get("path", "/")
    headers = dict(scenario.get("headers", {}))

    # Injection/écrasement du Host header pour le chemin A (routing WAF multi-target).
    # Le header Host apprenant est retiré et remplacé par la valeur catalogue.
    # Si waf_vhost est None (legacy ou chemin C), le header Host apprenant est préservé.
    if waf_vhost is not None:
        headers = {k: v for k, v in headers.items() if k.lower() != "host"}
        headers["Host"] = waf_vhost

    if correlation_id:
        headers["X-Correlation-ID"] = correlation_id
    body = scenario.get("body", None)
    url = f"{base_url}{path}"

    start = time.monotonic()
    resp = client.request(
        method=method,
        url=url,
        headers=headers,
        content=body.encode("utf-8") if isinstance(body, str) else body,
    )
    latency_ms = round((time.monotonic() - start) * 1000, 1)

    # Les redirections (301/302/303/307/308) sont retournées telles quelles.
    # Un 3xx est une réponse HTTP réelle : le WAF l'a laissée passer (→ "allowed").
    # Suivre la redirection ajouterait une requête vers un hôte potentiellement
    # différent (risque SSRF) et masquerait le comportement effectif WAF/application.
    # La destination Location est capturée dans le résultat pour affichage.

    return resp, latency_ms


def _build_scenario_result(
    execution_id: str,
    scenario: dict[str, Any],
    waf_resp: Any,
    waf_latency_ms: float,
    baseline_resp: Any,
    baseline_latency_ms: float,
    sequence_number: int,
    target_id: str = "default",
    host_header_injected: bool = False,
) -> dict[str, Any]:
    """Construit le dict de résultat pour un scénario (5 champs T-05-C)."""
    return {
        "execution_id": execution_id,
        "scenario_id": scenario["id"],
        "scenario_classification": scenario.get("classification", "unknown"),
        "waf_decision_observed": infer_waf_decision(waf_resp.status_code),
        "target_behavior_observed": {
            "http_status": waf_resp.status_code,
            "latency_ms": waf_latency_ms,
            "body_hash": hashlib.sha256(waf_resp.content).hexdigest(),
            **({
                "redirect_location": waf_resp.headers.get("location"),
            } if waf_resp.status_code in (301, 302, 303, 307, 308) and waf_resp.headers.get("location") else {}),
        },
        "observation_provenance": "runner-inferred",
        "baseline_comparison": {
            "http_status": baseline_resp.status_code,
            "latency_ms": baseline_latency_ms,
            "body_hash": hashlib.sha256(baseline_resp.content).hexdigest(),
            **({
                "redirect_location": baseline_resp.headers.get("location"),
            } if baseline_resp.status_code in (301, 302, 303, 307, 308) and baseline_resp.headers.get("location") else {}),
        },
        "sequence_number": sequence_number,
        "target_id": target_id,
        "host_header_injected": host_header_injected,
    }


# ── Poll + heartbeat ──────────────────────────────────────────────────────────

def poll_job(client: Any) -> dict[str, Any] | None:
    """Poll GET /api/jobs. Retourne le run-job ou None si 204."""
    try:
        resp = client.get(
            f"{BACKEND_URL}/api/jobs",
            headers=_auth_headers(),
            timeout=POLL_TIMEOUT,
        )
        if resp.status_code == 204:
            return None
        if resp.status_code == 200:
            return resp.json()
        log.warning("Réponse inattendue /api/jobs : HTTP %d", resp.status_code)
        return None
    except Exception as exc:
        log.warning("Erreur polling /api/jobs : %s", exc)
        return None


def send_heartbeat(client: Any, run_id: str) -> None:
    """POST /api/jobs/{run_id}/heartbeat."""
    try:
        client.post(
            f"{BACKEND_URL}/api/jobs/{run_id}/heartbeat",
            headers=_auth_headers(),
        )
    except Exception as exc:
        log.warning("Heartbeat raté pour run %s : %s", run_id, exc)


def check_run_cancelled(client: Any, run_id: str) -> bool:
    """Retourne True si le run est CANCELLED côté backend."""
    try:
        # Utilise GET /api/jobs (il n'y a pas de GET /api/runs/{id} dédié ici,
        # on utilise l'endpoint experiment si disponible ; sinon on présume non-annulé)
        resp = client.get(
            f"{BACKEND_URL}/api/runs/{run_id}",
            headers=_auth_headers(),
        )
        if resp.status_code == 200:
            data = resp.json()
            return data.get("status") == "CANCELLED"
        return False
    except Exception:
        return False


def post_partial_result(client: Any, run_id: str, result: dict[str, Any]) -> bool:
    """POST résultat partiel /api/jobs/{run_id}/results."""
    try:
        resp = client.post(
            f"{BACKEND_URL}/api/jobs/{run_id}/results",
            json=result,
            headers={**_auth_headers(), "Content-Type": "application/json"},
        )
        return resp.is_success
    except Exception as exc:
        log.error("Erreur envoi résultat partiel run %s : %s", run_id, exc)
        return False


def mark_run_completed(client: Any, run_id: str, failed: bool = False) -> None:
    """Marque le run COMPLETED ou FAILED."""
    status = "FAILED" if failed else "COMPLETED"
    try:
        client.post(
            f"{BACKEND_URL}/api/runs/{run_id}/complete",
            json={"status": status},
            headers=_auth_headers(),
        )
    except Exception as exc:
        log.warning("Impossible de marquer run %s %s : %s", run_id, status, exc)


# ── Exécution d'un run complet ────────────────────────────────────────────────

def execute_run(
    backend_client: Any,
    waf_client: Any,
    baseline_client: Any,
    job: dict[str, Any],
) -> list[dict[str, Any]]:
    """Exécute tous les scénarios d'un run, retourne les résultats partiels.

    Arrêt propre si CANCELLED détecté mid-run.
    Les résultats partiels déjà envoyés sont conservés.
    Supporte les targets multiples via le snapshot (F38).
    """
    run_id = job.get("run_id") or job.get("id", "unknown")
    execution_id = job.get("execution_id") or str(uuid.uuid4())
    snapshot = job.get("snapshot", {})
    scenarios = snapshot.get("scenarios", [])
    execution_path = job.get("execution_path", "A")

    # Target depuis le job (F38) ou fallback env var (legacy)
    job_waf_vhost = snapshot.get("waf_vhost")        # str ou None
    job_baseline_url = snapshot.get("baseline_url")  # str ou None

    if job_waf_vhost is not None and job_baseline_url is not None:
        # F38 : target explicite depuis le catalogue
        effective_waf_vhost = job_waf_vhost
        effective_baseline_url = job_baseline_url.rstrip("/")
        # Validation : la baseline_url doit être dans la whitelist dérivée de targets.yml
        try:
            _validate_baseline_url(effective_baseline_url, ALLOWED_BASELINE_URLS)
        except ValueError as exc:
            log.error("baseline_url non autorisée dans le job %s : %s", run_id, exc)
            mark_run_completed(backend_client, run_id, failed=True)
            return []
    else:
        # Legacy job (sans target explicite) : fallback env vars
        effective_waf_vhost = None      # pas de Host override
        effective_baseline_url = BASELINE_URL

    partial_results: list[dict[str, Any]] = []
    last_heartbeat = time.monotonic()

    for seq, scenario in enumerate(scenarios):
        # Heartbeat périodique
        if time.monotonic() - last_heartbeat >= HEARTBEAT_INTERVAL:
            send_heartbeat(backend_client, run_id)
            last_heartbeat = time.monotonic()

        # Vérification annulation mid-run
        if check_run_cancelled(backend_client, run_id):
            log.info("Run %s annulé mid-run après %d scénarios.", run_id, seq)
            return partial_results

        # Identifiant de corrélation par scénario (même logique que le backend)
        scenario_id = scenario.get("id", f"unknown-{seq}")
        _corr_id = f"{execution_id}_{scenario_id}" if execution_id and scenario_id else None
        _failed_url: str = WAF_URL

        try:
            # Chemin A : vers WAF (avec X-Correlation-ID, Host header injecté si F38)
            waf_resp, waf_lat = _execute_scenario_request(
                waf_client, WAF_URL, scenario,
                correlation_id=_corr_id,
                waf_vhost=effective_waf_vhost,
            )
            # Chemin C : vers target-baseline (sans waf_vhost, headers apprenant préservés)
            _failed_url = effective_baseline_url
            baseline_resp, baseline_lat = _execute_scenario_request(
                baseline_client, effective_baseline_url, scenario
            )
        except (RuntimeError, ValueError) as exc:
            log.error("Scénario %s refusé (sécurité réseau) : %s", scenario_id, exc)
            mark_run_completed(backend_client, run_id, failed=True)
            raise
        except Exception as exc:
            # Erreur réseau : container non démarré, timeout, hôte inconnu, etc.
            # Poster un résultat d'erreur avant FAILED pour que l'UI affiche un diagnostic.
            log.error("Scénario %s : erreur connexion (%s) : %s", scenario_id, _failed_url, exc)
            _err_result = {
                "execution_id": execution_id,
                "scenario_id": scenario_id,
                "scenario_classification": scenario.get("classification", "playground"),
                "waf_decision_observed": "unknown",
                "observation_provenance": "connection-error",
                "target_behavior_observed": {
                    "error": type(exc).__name__,
                    "detail": str(exc)[:300],
                    "failed_url": _failed_url,
                    "target_id": snapshot.get("target_id", ""),
                },
                "baseline_comparison": None,
                "sequence_number": seq,
            }
            post_partial_result(backend_client, run_id, _err_result)
            mark_run_completed(backend_client, run_id, failed=True)
            return partial_results

        result = _build_scenario_result(
            execution_id=execution_id,
            scenario=scenario,
            waf_resp=waf_resp,
            waf_latency_ms=waf_lat,
            baseline_resp=baseline_resp,
            baseline_latency_ms=baseline_lat,
            sequence_number=seq,
            target_id=effective_waf_vhost or "default",
            host_header_injected=effective_waf_vhost is not None,
        )
        post_partial_result(backend_client, run_id, result)
        partial_results.append(result)

    return partial_results


# ── Boucle principale ─────────────────────────────────────────────────────────

def main_loop() -> None:
    """Boucle principale LOT-05 : poll → exécute → marque COMPLETED/FAILED."""
    import pathlib

    log.info(
        "Runner LOT-05 démarré. backend=%s waf=%s baseline=%s",
        BACKEND_URL, WAF_URL, BASELINE_URL,
    )

    if httpx is None:
        raise RuntimeError("httpx absent. Le runner LOT-05 ne peut pas fonctionner.")

    # Ignorer les variables proxy explicitement
    for var in _PROXY_VARS:
        if var in os.environ:
            log.info("Variable proxy ignorée : %s", var)

    # TLS : utiliser le bundle CA si disponible
    ca_path = pathlib.Path(TLS_CA)
    tls_verify: str | bool = str(TLS_CA) if ca_path.exists() else True

    backend_client = _make_secure_client(verify=tls_verify)  # TLS si CA disponible (E4)
    waf_client = _make_secure_client(verify=tls_verify)
    baseline_client = _make_secure_client(verify=tls_verify)

    # Fichier de santé pour le healthcheck Docker (test -f /tmp/runner.healthy).
    pathlib.Path("/tmp/runner.healthy").touch(mode=0o600)
    log.info("Runner prêt (/tmp/runner.healthy créé).")

    try:
        while True:
            job = poll_job(backend_client)
            if job is None:
                time.sleep(POLL_INTERVAL)
                continue

            run_id = job.get("run_id") or job.get("id", "unknown")
            log.info("Job reçu : run_id=%s", run_id)
            failed = False
            try:
                execute_run(backend_client, waf_client, baseline_client, job)
            except Exception as exc:
                log.error("Erreur run %s : %s", run_id, exc)
                failed = True
            mark_run_completed(backend_client, run_id, failed=failed)
    except KeyboardInterrupt:
        log.info("Runner LOT-05 arrêté (KeyboardInterrupt).")
    finally:
        backend_client.close()
        waf_client.close()
        baseline_client.close()


if __name__ == "__main__":
    import logging as _logging
    _logging.basicConfig(
        level=_logging.INFO,
        format="%(asctime)s [runner_lot05] %(levelname)s %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )
    main_loop()
