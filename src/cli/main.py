"""WAF Playground CLI — LOT-02 stub."""
import typer
import sys
import os
import httpx
from typing import Optional

app = typer.Typer(name="waf", help="WAF Playground CLI")


def _backend_url() -> str:
    return os.getenv("WAF_BACKEND_URL", "http://127.0.0.1:8000")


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


if __name__ == "__main__":
    app()
