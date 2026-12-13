"""
T-05-G — Non-régression transversale LOT-04.

Vérifie que le socle LOT-04 reste intact après l'ajout du code LOT-05.
Référence : C-04 accordé — 250 PASS / 4 INDET (commit 5f88547, 2026-12-13).

La règle de gouvernance est : ne pas figer un nombre absolu mais vérifier
que la suite LOT-04 passe toujours entièrement. L'exécution de ce test
implique de lancer la suite tests/lot04/ ; si le compte diminue, c'est
une régression bloquante.
"""

import subprocess
import sys
from pathlib import Path

import pytest

# Résultats de référence C-04 (commit 5f88547, 2026-12-13).
# INDET = tests marqués xfail/skip dans le rapport C-04 ; ils ne sont pas
# comptabilisés comme PASS ni comme échecs.
C04_PASS_COUNT = 250
C04_INDET_COUNT = 4  # résultat non déterministe ou skip matériel

REPO_ROOT = Path(__file__).parent.parent.parent
LOT04_DIR = REPO_ROOT / "tests" / "lot04"
VENV_PYTEST = REPO_ROOT / "src" / ".venv" / "bin" / "pytest"


def _run_lot04_suite() -> dict:
    """Exécute la suite LOT-04 et retourne le résumé."""
    result = subprocess.run(
        [
            str(VENV_PYTEST),
            str(LOT04_DIR),
            "-q",
            "--tb=short",
            "--no-header",
        ],
        capture_output=True,
        text=True,
    )
    return {
        "returncode": result.returncode,
        "stdout": result.stdout,
        "stderr": result.stderr,
    }


def _parse_pass_count(output: str) -> int:
    """Extrait le nombre de tests passés depuis la dernière ligne de pytest."""
    for line in reversed(output.splitlines()):
        line = line.strip()
        if "passed" in line:
            # Format : "250 passed in 0.37s" ou "250 passed, 4 warnings in ..."
            parts = line.split()
            for i, part in enumerate(parts):
                if part == "passed" and i > 0:
                    try:
                        return int(parts[i - 1])
                    except ValueError:
                        pass
    return -1


# ---------------------------------------------------------------------------
# T-NR-1 — La suite LOT-04 s'exécute sans erreur
# ---------------------------------------------------------------------------


def test_lot04_suite_passes():
    """
    Lance tests/lot04/ et vérifie que le code retour est 0.

    Un code retour non nul indique un échec ou une erreur de collecte,
    ce qui est une régression bloquante par rapport à C-04.
    """
    report = _run_lot04_suite()
    assert report["returncode"] == 0, (
        f"Suite LOT-04 échouée (returncode={report['returncode']}).\n"
        f"Référence C-04 : {C04_PASS_COUNT} PASS / {C04_INDET_COUNT} INDET.\n"
        f"stdout:\n{report['stdout']}\n"
        f"stderr:\n{report['stderr']}"
    )


# ---------------------------------------------------------------------------
# T-NR-2 — Le nombre de PASS ne régresse pas par rapport à C-04
# ---------------------------------------------------------------------------


def test_lot04_pass_count_not_lower_than_c04():
    """
    Vérifie que le nombre de PASS LOT-04 est >= C04_PASS_COUNT.

    Une baisse indique qu'un test autrefois vert est cassé par le code LOT-05.
    """
    report = _run_lot04_suite()
    actual = _parse_pass_count(report["stdout"])
    assert actual != -1, (
        f"Impossible de parser le compte de PASS.\nstdout:\n{report['stdout']}"
    )
    assert actual >= C04_PASS_COUNT, (
        f"Régression LOT-04 détectée : {actual} PASS obtenus, "
        f"{C04_PASS_COUNT} attendus (baseline C-04).\n"
        f"stdout:\n{report['stdout']}"
    )


# ---------------------------------------------------------------------------
# T-NR-3 — Constantes de référence C-04 documentées et cohérentes
# ---------------------------------------------------------------------------


def test_c04_reference_constants_documented():
    """
    Vérifie que les constantes de référence sont positives et cohérentes.
    Ce test ne lance pas la suite ; il valide les constantes du module.
    """
    assert C04_PASS_COUNT > 0, "C04_PASS_COUNT doit être positif"
    assert C04_INDET_COUNT >= 0, "C04_INDET_COUNT doit être >= 0"
    # Le total ne dépasse pas 300 (taille réaliste de la suite LOT-04)
    assert C04_PASS_COUNT + C04_INDET_COUNT <= 300, (
        "Constantes C-04 incohérentes (total > 300)"
    )
