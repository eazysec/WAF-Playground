"""
tests/lot05/test_lot05_scripts.py — Vérification syntaxe des scripts shell LOT-05.

T-05-H : bash -n check_isolation_lot05.sh → code retour 0.
"""
from __future__ import annotations

import pathlib
import subprocess

_CHECKS_DIR = pathlib.Path(__file__).parent.parent.parent / "infra" / "checks"


def test_check_isolation_lot05_syntaxe():
    """bash -n check_isolation_lot05.sh → code retour 0 (syntaxe valide)."""
    script = _CHECKS_DIR / "check_isolation_lot05.sh"
    assert script.exists(), f"Script absent : {script}"
    result = subprocess.run(
        ["bash", "-n", str(script)],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, (
        f"Syntaxe invalide dans {script.name} :\n{result.stderr}"
    )


def test_check_isolation_lot05_executable():
    """check_isolation_lot05.sh doit être exécutable."""
    script = _CHECKS_DIR / "check_isolation_lot05.sh"
    assert script.exists(), f"Script absent : {script}"
    assert script.stat().st_mode & 0o111, (
        f"{script.name} n'est pas exécutable (chmod +x manquant)"
    )
