"""WAF Playground CLI — LOT-02 + LOT-05."""
import fcntl
import subprocess
import typer
import sys
import os
import time
import httpx
from typing import Optional

ORCHESTRATE_LOCK = "/var/lock/waf-orchestrate.lock"

app = typer.Typer(name="waf", help="WAF Playground CLI")

# ── Sous-applications (groupes de commandes) ──────────────────────────────────

experiment_app = typer.Typer(help="Gestion des expériences.")
adapter_app = typer.Typer(help="Gestion des adaptateurs WAF.")
checkpoint_app = typer.Typer(help="Gestion des checkpoints.")
reset_app = typer.Typer(help="Réinitialisation de l'environnement.")

app.add_typer(experiment_app, name="experiment")
app.add_typer(adapter_app, name="adapter")
app.add_typer(checkpoint_app, name="checkpoint")
app.add_typer(reset_app, name="reset")


# ── Helpers ───────────────────────────────────────────────────────────────────

def _backend_url() -> str:
    return os.getenv("WAF_BACKEND_URL", "http://127.0.0.1:8000")


def _project_dir() -> str:
    return os.getenv("WAF_PROJECT_DIR", ".")


def _runner_token() -> str:
    return os.getenv("RUNNER_API_TOKEN", "")


def _auth_headers() -> dict:
    token = _runner_token()
    if token:
        return {"Authorization": f"Bearer {token}"}
    return {}


def _log(action: str, before: str = "", after: str = "", verdict: str = "") -> None:
    """Journalise une action avec timestamp ISO8601."""
    ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    parts = [f"[{ts}]", action]
    if before or after:
        parts.append(f"{before}→{after}")
    if verdict:
        parts.append(verdict)
    typer.echo(" ".join(parts))


def _adapter_env_path() -> str:
    """Retourne le chemin de .waf-adapter.env dans le répertoire projet."""
    return os.path.join(_project_dir(), ".waf-adapter.env")


def _write_adapter_env(adapter_type: str) -> None:
    """Écrit le fichier .waf-adapter.env."""
    path = _adapter_env_path()
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"WAF_ADAPTER_TYPE={adapter_type}\n")


# ── Commandes existantes LOT-02 ───────────────────────────────────────────────

@app.command()
def start():
    """Démarrer le backend WAF Playground."""
    typer.echo(
        "start: non disponible dans cette version — lancez uvicorn manuellement:", err=True
    )
    typer.echo("  uvicorn backend.main:app --host 127.0.0.1 --port 8000", err=True)
    raise typer.Exit(code=1)


@app.command()
def stop():
    """Arrêter le backend WAF Playground."""
    typer.echo("stop: non disponible dans cette version.", err=True)
    raise typer.Exit(code=1)


@app.command()
def status():
    """Vérifier l'état du backend."""
    url = _backend_url()
    try:
        resp = httpx.get(f"{url}/api/health", timeout=5.0)
        if resp.status_code == 200:
            data = resp.json()
            typer.echo(f"Backend en ligne — version {data.get('version', '?')}")
            raise typer.Exit(code=0)
        else:
            typer.echo(f"Backend répond avec HTTP {resp.status_code}", err=True)
            raise typer.Exit(code=1)
    except httpx.ConnectError:
        typer.echo(f"Backend inaccessible sur {url}", err=True)
        raise typer.Exit(code=1)


@app.command()
def backup(
    output: Optional[str] = typer.Option(None, "--output", "-o", help="Chemin de sortie")
):
    """Sauvegarder la base de données."""
    import importlib.util

    spec = importlib.util.find_spec("backend.config.settings")
    if spec is None:
        typer.echo("Erreur: configuration backend introuvable.", err=True)
        raise typer.Exit(code=2)
    from backend.config.settings import settings
    from core.services.backup_service import BackupService

    svc = BackupService(db_path=settings.database_path)
    result = svc.backup(output_path=output)
    typer.echo(f"Sauvegarde créée : {result['path']}")
    typer.echo(f"SHA-256 : {result['sha256']}")


@app.command()
def restore(
    path: str = typer.Argument(..., help="Chemin du fichier de sauvegarde"),
    force: bool = typer.Option(False, "--force", help="Pas de confirmation interactive"),
):
    """Restaurer la base de données depuis une sauvegarde."""
    from backend.config.settings import settings
    from core.services.backup_service import BackupService

    if not force:
        confirmed = typer.confirm(
            f"Restaurer depuis {path} ? La base actuelle sera écrasée."
        )
        if not confirmed:
            typer.echo("Restauration annulée.")
            raise typer.Exit(code=0)
    svc = BackupService(db_path=settings.database_path)
    try:
        svc.restore(source_path=path)
        typer.echo("Restauration réussie.")
    except Exception as e:
        typer.echo(f"Erreur de restauration : {e}", err=True)
        raise typer.Exit(code=1)


# ── Groupe experiment ─────────────────────────────────────────────────────────

@experiment_app.command("status")
def experiment_status(
    experiment_id: str = typer.Argument(..., help="Identifiant de l'expérience"),
):
    """Afficher l'état d'une expérience et de ses runs."""
    url = _backend_url()
    try:
        resp = httpx.get(
            f"{url}/api/experiments/{experiment_id}",
            headers=_auth_headers(),
            timeout=10.0,
        )
    except httpx.ConnectError:
        typer.echo(f"Backend inaccessible sur {url}", err=True)
        raise typer.Exit(code=1)

    if resp.status_code == 404:
        typer.echo(f"Expérience {experiment_id} introuvable.", err=True)
        raise typer.Exit(code=1)
    if not resp.is_success:
        typer.echo(f"Erreur backend HTTP {resp.status_code}", err=True)
        raise typer.Exit(code=1)

    data = resp.json()
    typer.echo(f"Expérience : {data.get('id')} — {data.get('name', '?')}")
    typer.echo(f"  État : {data.get('status')}")
    runs = data.get("runs", [])
    if runs:
        typer.echo(f"  Runs ({len(runs)}) :")
        for r in runs:
            typer.echo(
                f"    [{r.get('experiment_order', '?')}] {r.get('id')} "
                f"adapter={r.get('adapter_type')} status={r.get('status')}"
            )
    else:
        typer.echo("  Aucun run.")


def _wait_for_waf_healthcheck(timeout_s: float = 30.0) -> bool:
    """Attend que le WAF réponde sur son healthcheck. Retourne True si ok dans le délai."""
    waf_url = os.getenv("WAF_HEALTH_URL", "http://127.0.0.1:8080/healthz")
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            resp = httpx.get(waf_url, timeout=2.0)
            if resp.is_success:
                return True
        except Exception:
            pass
        time.sleep(1)
    return False


@experiment_app.command("start")
def experiment_start(
    experiment_id: str = typer.Argument(..., help="Identifiant de l'expérience"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Afficher sans exécuter"),
    waf_healthcheck_timeout: float = typer.Option(
        30.0, "--waf-timeout", help="Timeout healthcheck WAF en secondes"
    ),
):
    """Boucle d'orchestration bloquante : exécuter tous les runs PENDING d'une expérience."""
    url = _backend_url()
    _log("experiment.start", verdict=f"id={experiment_id} dry_run={dry_run}")

    if dry_run:
        typer.echo(f"[dry-run] GET {url}/api/experiments/{experiment_id}")

    # 1. Lire l'état de l'expérience
    try:
        resp = httpx.get(
            f"{url}/api/experiments/{experiment_id}",
            headers=_auth_headers(),
            timeout=10.0,
        )
    except httpx.ConnectError:
        typer.echo(f"Backend inaccessible sur {url}", err=True)
        raise typer.Exit(code=1)

    if not resp.is_success:
        typer.echo(f"Impossible de lire l'expérience {experiment_id} : HTTP {resp.status_code}", err=True)
        raise typer.Exit(code=1)

    data = resp.json()
    runs = [r for r in data.get("runs", []) if r.get("status") == "PENDING"]
    _log("experiment.runs_pending", verdict=f"count={len(runs)}")

    # Exclusion mutuelle : toute la boucle multi-runs sous flock exclusif (réserve 3)
    lock_fd = open(ORCHESTRATE_LOCK, 'w')
    try:
        fcntl.flock(lock_fd, fcntl.LOCK_EX)

        for run in runs:
            run_id = run["id"]
            adapter_type = run.get("adapter_type", "")
            is_path_c = (adapter_type == "none")

            if is_path_c:
                # Chemin C (baseline directe) : pas de WAF à démarrer
                _log("path.c.skip_waf", verdict=f"run={run_id} adapter=none")
            else:
                # a. Écrire .waf-adapter.env
                _log("adapter.switch", before=adapter_type, after=adapter_type)
                if dry_run:
                    typer.echo(f"[dry-run] écriture {_adapter_env_path()} WAF_ADAPTER_TYPE={adapter_type}")
                else:
                    _write_adapter_env(adapter_type)

                # b. docker compose up -d
                _log("docker.compose.up", before="stopped", after="running")
                if dry_run:
                    typer.echo("[dry-run] docker compose up -d --pull never --no-build waf")
                else:
                    result = subprocess.run(
                        ["docker", "compose", "up", "-d", "--pull", "never", "--no-build", "waf"],
                        cwd=_project_dir(),
                        capture_output=True,
                        text=True,
                    )
                    if result.returncode != 0:
                        typer.echo(f"Erreur docker compose up : {result.stderr}", err=True)
                        raise typer.Exit(code=1)

                # c. Attendre healthcheck WAF
                _log("waf.healthcheck", before="unknown", after="?")
                if dry_run:
                    typer.echo(f"[dry-run] attente healthcheck WAF (timeout={waf_healthcheck_timeout}s)")
                else:
                    ok = _wait_for_waf_healthcheck(timeout_s=waf_healthcheck_timeout)
                    if not ok:
                        typer.echo("Healthcheck WAF timeout. Arrêt.", err=True)
                        raise typer.Exit(code=1)
                    _log("waf.healthcheck", before="unknown", after="healthy", verdict="OK")

                # d. Vérifier capacités adaptateur
                _log("adapter.capabilities.check", verdict=f"adapter={adapter_type}")
                if dry_run:
                    typer.echo(f"[dry-run] GET {url}/api/adapters → vérification capacités")
                else:
                    try:
                        adp_resp = httpx.get(
                            f"{url}/api/adapters",
                            headers=_auth_headers(),
                            timeout=10.0,
                        )
                    except httpx.ConnectError:
                        typer.echo("Backend inaccessible pour vérification capacités.", err=True)
                        raise typer.Exit(code=1)

                    if not adp_resp.is_success:
                        typer.echo(
                            f"Impossible de vérifier les capacités adaptateur : HTTP {adp_resp.status_code}. "
                            "Ne pas appeler adapter-ready.",
                            err=True,
                        )
                        raise typer.Exit(code=1)

                    try:
                        catalog = adp_resp.json()
                    except ValueError:
                        catalog = None
                    items = catalog.get("items") if isinstance(catalog, dict) else None
                    candidates = [entry for entry in items if isinstance(entry, dict)
                                  and entry.get("adapterType") == adapter_type
                                  and entry.get("isActive") is True] if isinstance(items, list) else []
                    required = run.get("capabilitiesRequired")
                    available = candidates[0].get("capabilities") if len(candidates) == 1 else None
                    if (not isinstance(required, list) or not isinstance(available, list)
                            or not all(isinstance(name, str) and name for name in required + available)
                            or not set(required).issubset(available)):
                        typer.echo("Capacités requises non vérifiées. adapter-ready bloqué.", err=True)
                        raise typer.Exit(code=1)

            # e. POST adapter-ready
            _log("run.adapter_ready", before="PENDING", after="ADAPTER_READY", verdict=f"run_id={run_id}")
            if dry_run:
                typer.echo(f"[dry-run] POST {url}/api/runs/{run_id}/adapter-ready")
            else:
                try:
                    ar_resp = httpx.post(
                        f"{url}/api/runs/{run_id}/adapter-ready",
                        headers=_auth_headers(),
                        timeout=10.0,
                    )
                except httpx.ConnectError:
                    typer.echo("Backend inaccessible pour adapter-ready.", err=True)
                    raise typer.Exit(code=1)

                if not ar_resp.is_success:
                    typer.echo(
                        f"adapter-ready refusé : HTTP {ar_resp.status_code}", err=True
                    )
                    raise typer.Exit(code=1)

            # f. Poll jusqu'à COMPLETED/FAILED/CANCELLED/INTERRUPTED
            _log("run.poll", before="ADAPTER_READY", after="?", verdict=f"run_id={run_id}")
            if dry_run:
                typer.echo(f"[dry-run] poll GET {url}/api/experiments/{experiment_id} jusqu'à fin run {run_id}")
                continue

            terminal_states = {"COMPLETED", "FAILED", "CANCELLED", "INTERRUPTED"}
            while True:
                time.sleep(5)
                try:
                    poll_resp = httpx.get(
                        f"{url}/api/experiments/{experiment_id}",
                        headers=_auth_headers(),
                        timeout=10.0,
                    )
                except httpx.ConnectError:
                    typer.echo("Backend inaccessible pendant poll run.", err=True)
                    raise typer.Exit(code=1)

                if not poll_resp.is_success:
                    typer.echo(f"Poll échoué HTTP {poll_resp.status_code}", err=True)
                    raise typer.Exit(code=1)

                poll_data = poll_resp.json()
                current_runs = {r["id"]: r for r in poll_data.get("runs", [])}
                current_run = current_runs.get(run_id, {})
                current_status = current_run.get("status", "UNKNOWN")
                if current_status in terminal_states:
                    _log("run.done", before="RUNNING", after=current_status, verdict=f"run_id={run_id}")
                    break

    finally:
        fcntl.flock(lock_fd, fcntl.LOCK_UN)
        lock_fd.close()

    _log("experiment.done", verdict=f"id={experiment_id}")


# ── Groupe adapter ────────────────────────────────────────────────────────────

@adapter_app.command("switch")
def adapter_switch(
    adapter_type: str = typer.Argument(..., help="Type d'adaptateur (ex: modsecurity-crs)"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Afficher les actions sans les exécuter."),
):
    """Configurer l'adaptateur WAF et recréer le conteneur (D-36 : compose up --pull never --no-build waf)."""
    path = _adapter_env_path()
    project_dir = _project_dir()
    _log("adapter.switch", before="?", after=adapter_type)

    if dry_run:
        typer.echo(f"[dry-run] écrire {path} WAF_ADAPTER_TYPE={adapter_type}")
        typer.echo("[dry-run] docker compose up -d --pull never --no-build waf")
        return

    # Pré-condition : vérifier que l'environnement est stable (aucun run actif).
    backend_url = _backend_url()
    try:
        status_resp = httpx.get(f"{backend_url}/api/resets/status", timeout=5.0)
        if not status_resp.is_success:
            typer.echo(
                f"Bascule refusée : vérification état backend échouée (HTTP {status_resp.status_code}).",
                err=True,
            )
            raise typer.Exit(code=1)
        env_st = status_resp.json().get("status", "unknown")
        if env_st != "healthy":
            typer.echo(
                f"Bascule refusée : environnement en état '{env_st}'. "
                "Résoudre les PV avant de changer d'adaptateur.",
                err=True,
            )
            raise typer.Exit(code=1)
        active_runs = status_resp.json().get("activeRuns")
        if active_runs is None:
            typer.echo(
                "Bascule refusée : compteur de runs actifs absent de la réponse backend.",
                err=True,
            )
            raise typer.Exit(code=1)
        if active_runs > 0:
            typer.echo(
                f"Bascule refusée : {active_runs} run(s) actif(s) (RUNNING ou ADAPTER_READY). "
                "Attendre la fin des runs avant de changer d'adaptateur.",
                err=True,
            )
            raise typer.Exit(code=1)
    except (httpx.ConnectError, httpx.TimeoutException) as exc:
        typer.echo(
            f"Bascule refusée : impossible de vérifier l'état backend ({exc}). "
            "Préconditions indéterminées.",
            err=True,
        )
        raise typer.Exit(code=1)

    _write_adapter_env(adapter_type)
    typer.echo(f"Adaptateur configuré : {adapter_type} ({path})")

    # Recréer le conteneur WAF (D-36 — jamais docker compose restart).
    # La liste cmd est composée de littéraux uniquement : adapter_type n'est
    # jamais injecté dans la commande Docker (S6).
    cmd = ["docker", "compose", "up", "-d", "--pull", "never", "--no-build", "waf"]
    _log("adapter.compose_up", before="?", after="RUNNING", verdict=f"adapter={adapter_type}")
    try:
        result = subprocess.run(
            cmd,
            cwd=project_dir,
            capture_output=True,
            text=True,
            timeout=60,
        )
    except FileNotFoundError:
        typer.echo("Erreur : docker introuvable.", err=True)
        raise typer.Exit(code=1)
    except subprocess.TimeoutExpired:
        typer.echo("Erreur : docker compose up timeout (60s).", err=True)
        raise typer.Exit(code=1)

    if result.returncode != 0:
        typer.echo(f"Erreur docker compose up (rc={result.returncode}) : {result.stderr[:300]}", err=True)
        raise typer.Exit(code=1)

    typer.echo(f"Conteneur WAF redémarré avec l'adaptateur {adapter_type}.")

    # Vérification santé WAF après compose up.
    try:
        health_resp = httpx.get(f"{backend_url}/api/waf/health", timeout=10.0)
        if not health_resp.is_success:
            typer.echo(
                f"Erreur : WAF inaccessible après redémarrage (HTTP {health_resp.status_code}).",
                err=True,
            )
            raise typer.Exit(code=1)
        # Vérifier que l'adaptateur actif correspond à ce qui a été demandé.
        # Rejeter si l'identité est absente (backend ne connaît pas le type actif).
        waf_active_adapter = health_resp.json().get("adapter_type", "")
        if not waf_active_adapter:
            typer.echo(
                "Erreur : identité de l'adaptateur absente dans la réponse /api/waf/health. "
                "Vérifier WAF_ADAPTER_TYPE côté backend.",
                err=True,
            )
            raise typer.Exit(code=1)
        if waf_active_adapter != adapter_type:
            typer.echo(
                f"Erreur : adaptateur actif '{waf_active_adapter}' ≠ demandé '{adapter_type}'.",
                err=True,
            )
            raise typer.Exit(code=1)
        typer.echo(f"WAF opérationnel avec l'adaptateur {adapter_type}.")
    except (httpx.ConnectError, httpx.TimeoutException) as exc:
        typer.echo(
            f"Erreur : WAF inaccessible après redémarrage ({exc}).",
            err=True,
        )
        raise typer.Exit(code=1)


@adapter_app.command("verify")
def adapter_verify():
    """Afficher les capacités de l'adaptateur actif via GET /api/adapters."""
    url = _backend_url()
    try:
        resp = httpx.get(
            f"{url}/api/adapters",
            headers=_auth_headers(),
            timeout=10.0,
        )
    except httpx.ConnectError:
        typer.echo(f"Backend inaccessible sur {url}", err=True)
        raise typer.Exit(code=1)

    if not resp.is_success:
        typer.echo(f"Erreur HTTP {resp.status_code}", err=True)
        raise typer.Exit(code=1)

    data = resp.json()
    items = data.get("items", data) if isinstance(data, dict) else data
    if not items:
        typer.echo("Aucun adaptateur enregistré.")
        return

    for adp in (items if isinstance(items, list) else [items]):
        typer.echo(
            f"  {adp.get('name', '?')} "
            f"type={adp.get('adapter_type', '?')} "
            f"version={adp.get('version', '?')}"
        )


# ── Groupe checkpoint ─────────────────────────────────────────────────────────

@checkpoint_app.command("save")
def checkpoint_save(
    name: str = typer.Argument(..., help="Nom du checkpoint"),
    role: str = typer.Option("user", "--role", help="Rôle : instructor ou user"),
    description: str = typer.Option("", "--description", help="Description"),
):
    """Créer un checkpoint."""
    url = _backend_url()
    payload = {
        "name": name,
        "role": role,
        "target_mode": os.getenv("TARGET_MODE", "observe"),
        "target_config_snapshot": os.getenv("WAF_CONFIG_SNAPSHOT", "{}"),
        "target_image_digest": os.getenv("TARGET_IMAGE_DIGEST", ""),
        "waf_image_digest": os.getenv("WAF_IMAGE_DIGEST", ""),
        "scenario_corpus_hash": os.getenv("SCENARIO_CORPUS_HASH", ""),
    }
    if description:
        payload["description"] = description

    _log("checkpoint.save", verdict=f"name={name} role={role}")
    try:
        resp = httpx.post(
            f"{url}/api/checkpoints",
            json=payload,
            headers=_auth_headers(),
            timeout=10.0,
        )
    except httpx.ConnectError:
        typer.echo(f"Backend inaccessible sur {url}", err=True)
        raise typer.Exit(code=1)

    if resp.status_code == 201:
        data = resp.json()
        typer.echo(f"Checkpoint créé : {data.get('id')} — {name}")
    else:
        typer.echo(f"Erreur création checkpoint : HTTP {resp.status_code} — {resp.text}", err=True)
        raise typer.Exit(code=1)


@checkpoint_app.command("list")
def checkpoint_list():
    """Lister les checkpoints disponibles."""
    url = _backend_url()
    try:
        resp = httpx.get(
            f"{url}/api/checkpoints",
            headers=_auth_headers(),
            timeout=10.0,
        )
    except httpx.ConnectError:
        typer.echo(f"Backend inaccessible sur {url}", err=True)
        raise typer.Exit(code=1)

    if not resp.is_success:
        typer.echo(f"Erreur HTTP {resp.status_code}", err=True)
        raise typer.Exit(code=1)

    data = resp.json()
    items = data if isinstance(data, list) else data.get("items", [])
    if not items:
        typer.echo("Aucun checkpoint.")
        return
    for cp in items:
        typer.echo(
            f"  {cp.get('id')} — {cp.get('name')} "
            f"role={cp.get('role')} protected={cp.get('protected')}"
        )


@checkpoint_app.command("restore")
def checkpoint_restore(
    id_or_name: str = typer.Argument(..., help="ID ou nom du checkpoint"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Afficher sans exécuter"),
):
    """Restaurer un checkpoint."""
    url = _backend_url()
    _log("checkpoint.restore", verdict=f"id_or_name={id_or_name} dry_run={dry_run}")

    if dry_run:
        typer.echo(f"[dry-run] POST {url}/api/checkpoints/{id_or_name}/restore")
        return

    try:
        resp = httpx.post(
            f"{url}/api/checkpoints/{id_or_name}/restore",
            headers=_auth_headers(),
            timeout=30.0,
        )
    except httpx.ConnectError:
        typer.echo(f"Backend inaccessible sur {url}", err=True)
        raise typer.Exit(code=1)

    if resp.is_success:
        typer.echo(f"Checkpoint {id_or_name} restauré.")
    else:
        typer.echo(f"Erreur restauration : HTTP {resp.status_code} — {resp.text}", err=True)
        raise typer.Exit(code=1)


# ── Groupe reset ──────────────────────────────────────────────────────────────

@reset_app.command("target")
def reset_target(
    dry_run: bool = typer.Option(False, "--dry-run", help="Afficher sans exécuter"),
):
    """Réinitialiser la cible (target)."""
    url = _backend_url()
    _log("reset.target", verdict=f"dry_run={dry_run}")

    if dry_run:
        typer.echo(f"[dry-run] POST {url}/api/resets/target")
        return

    try:
        resp = httpx.post(
            f"{url}/api/resets/target",
            headers=_auth_headers(),
            timeout=30.0,
        )
    except httpx.ConnectError:
        typer.echo(f"Backend inaccessible sur {url}", err=True)
        raise typer.Exit(code=1)

    if resp.is_success:
        typer.echo("Cible réinitialisée.")
    else:
        typer.echo(f"Erreur reset target : HTTP {resp.status_code}", err=True)
        raise typer.Exit(code=1)


@reset_app.command("waf")
def reset_waf(
    from_checkpoint: Optional[str] = typer.Option(None, "--from", help="ID ou nom de checkpoint"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Afficher sans exécuter"),
):
    """Réinitialiser le WAF."""
    url = _backend_url()
    _log("reset.waf", verdict=f"from={from_checkpoint} dry_run={dry_run}")

    if dry_run:
        typer.echo(f"[dry-run] POST {url}/api/resets/waf")
        return

    payload = {}
    if from_checkpoint:
        payload["checkpoint_id"] = from_checkpoint

    try:
        resp = httpx.post(
            f"{url}/api/resets/waf",
            json=payload,
            headers=_auth_headers(),
            timeout=30.0,
        )
    except httpx.ConnectError:
        typer.echo(f"Backend inaccessible sur {url}", err=True)
        raise typer.Exit(code=1)

    if resp.is_success:
        typer.echo("WAF réinitialisé.")
    else:
        typer.echo(f"Erreur reset WAF : HTTP {resp.status_code}", err=True)
        raise typer.Exit(code=1)


@reset_app.command("lab")
def reset_lab(
    from_checkpoint: Optional[str] = typer.Option(None, "--from", help="ID ou nom de checkpoint"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Afficher sans exécuter"),
):
    """Réinitialiser le lab complet."""
    url = _backend_url()
    _log("reset.lab", verdict=f"from={from_checkpoint} dry_run={dry_run}")

    if dry_run:
        typer.echo(f"[dry-run] POST {url}/api/resets/lab")
        return

    payload = {}
    if from_checkpoint:
        payload["checkpoint_id"] = from_checkpoint

    try:
        resp = httpx.post(
            f"{url}/api/resets/lab",
            json=payload,
            headers=_auth_headers(),
            timeout=60.0,
        )
    except httpx.ConnectError:
        typer.echo(f"Backend inaccessible sur {url}", err=True)
        raise typer.Exit(code=1)

    if resp.is_success:
        typer.echo("Lab réinitialisé.")
    else:
        typer.echo(f"Erreur reset lab : HTTP {resp.status_code}", err=True)
        raise typer.Exit(code=1)


@reset_app.command("status")
def env_status():
    """Afficher le statut de l'environnement (healthy / needs-verification)."""
    url = _backend_url()
    try:
        resp = httpx.get(
            f"{url}/api/resets/status",
            headers=_auth_headers(),
            timeout=10.0,
        )
    except httpx.ConnectError:
        typer.echo(f"Backend inaccessible sur {url}", err=True)
        raise typer.Exit(code=1)

    if not resp.is_success:
        typer.echo(f"Erreur HTTP {resp.status_code}", err=True)
        raise typer.Exit(code=1)

    data = resp.json()
    env_st = data.get("status", "unknown")
    typer.echo(f"Environnement : {env_st}")


# Alias top-level pour `waf env status`
@app.command("env")
def env_cmd(
    subcommand: str = typer.Argument("status", help="Sous-commande (status)"),
):
    """Commandes d'environnement (alias pour `waf reset status`)."""
    if subcommand == "status":
        env_status()
    else:
        typer.echo(f"Sous-commande inconnue : {subcommand}", err=True)
        raise typer.Exit(code=1)


if __name__ == "__main__":
    app()
