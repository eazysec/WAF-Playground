"""Configuration pytest globale — WAF Playground LOT-02."""
import sys
import os
import pytest

# Ajoute src/ au PYTHONPATH pour tous les tests (résout backend.*, core.*, etc.)
_SRC = os.path.join(os.path.dirname(__file__), "..", "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)


@pytest.fixture(scope="session", autouse=True)
def _init_scenario_registry():
    """Initialise le registre déclaratif du corpus depuis docs/scenarios/ (F104).

    Autouse session-scoped : tous les tests bénéficient du registre sans setup manuel.
    Les tests qui monkeypatchent SCENARIO_CORPUS_HASH continuent de fonctionner car
    get_corpus_hash() vérifie l'env var en priorité.
    """
    _scenarios_dir = os.path.join(os.path.dirname(__file__), "..", "docs", "scenarios")
    from backend.lib.scenario_registry import _init_registry
    _init_registry(_scenarios_dir)
