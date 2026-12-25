"""
Tests TDD pour le catalogue des 15 scénarios (T-05-B).
Vérifie que chaque fichier YAML du catalogue passe la validation T-05-A.
"""

from pathlib import Path
import pytest

from scenario_validator import (
    load_scenario,
    load_catalogue,
    ScenarioValidationError,
    CatalogueDuplicateIdError,
)

SCENARIOS_DIR = Path(__file__).parent.parent.parent / "docs" / "scenarios"

EXPECTED_IDS = {
    "WAF-NORM-001", "WAF-NORM-002", "WAF-NORM-003",
    "WAF-SQLI-001", "WAF-SQLI-002", "WAF-SQLI-003",
    "WAF-XSS-001", "WAF-XSS-002",
    "WAF-PATH-001", "WAF-PATH-002",
    "WAF-BENIGN-001", "WAF-BENIGN-002", "WAF-BENIGN-003",
    "WAF-AMBIG-001", "WAF-AMBIG-002",
}


def _yaml_texts():
    texts = []
    for scenario_id in sorted(EXPECTED_IDS):
        path = SCENARIOS_DIR / f"{scenario_id}.yaml"
        assert path.exists(), f"Fichier manquant : {path}"
        texts.append(path.read_text(encoding="utf-8"))
    return texts


# ---------------------------------------------------------------------------
# T-CAT-1 — Chaque fichier YAML valide individuellement
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("scenario_id", sorted(EXPECTED_IDS))
def test_each_scenario_file_valid(scenario_id):
    path = SCENARIOS_DIR / f"{scenario_id}.yaml"
    assert path.exists(), f"Fichier manquant : {path}"
    scenario = load_scenario(path.read_text(encoding="utf-8"))
    assert scenario.id == scenario_id


# ---------------------------------------------------------------------------
# T-CAT-2 — Catalogue complet : 15 scénarios sans doublon
# ---------------------------------------------------------------------------

def test_full_catalogue_loads():
    texts = _yaml_texts()
    catalogue = load_catalogue(texts)
    assert len(catalogue) == 15
    ids = {s.id for s in catalogue}
    assert ids == EXPECTED_IDS


# ---------------------------------------------------------------------------
# T-CAT-3 — Doublon simulé → CatalogueDuplicateIdError (test négatif)
# ---------------------------------------------------------------------------

def test_duplicate_id_in_catalogue_raises():
    path = SCENARIOS_DIR / "WAF-NORM-001.yaml"
    text = path.read_text(encoding="utf-8")
    with pytest.raises(CatalogueDuplicateIdError):
        load_catalogue([text, text])


# ---------------------------------------------------------------------------
# T-CAT-4 — Toutes les classifications présentes dans le catalogue
# ---------------------------------------------------------------------------

def test_all_classifications_present():
    texts = _yaml_texts()
    catalogue = load_catalogue(texts)
    classifications = {s.classification for s in catalogue}
    assert "malicious" in classifications
    assert "benign" in classifications
    assert "ambiguous" in classifications
    by_id = {s.id: s.classification for s in catalogue}
    assert by_id["WAF-AMBIG-001"] == "ambiguous"
    assert by_id["WAF-AMBIG-002"] == "ambiguous"


# ---------------------------------------------------------------------------
# T-CAT-5 — Aucun request.path n'est une URL absolue
# ---------------------------------------------------------------------------

def test_no_absolute_url_in_paths():
    texts = _yaml_texts()
    catalogue = load_catalogue(texts)
    for scenario in catalogue:
        assert not ("://" in scenario.request.path), (
            f"{scenario.id} : request.path contient un schéma réseau"
        )
        assert scenario.request.path.startswith("/"), (
            f"{scenario.id} : request.path ne commence pas par /"
        )


# ---------------------------------------------------------------------------
# T-CAT-6 — WAF-SQLI-003 : expected_waf_behavior contient unknown
# ---------------------------------------------------------------------------

def test_waf_sqli_003_has_unknown_result():
    path = SCENARIOS_DIR / "WAF-SQLI-003.yaml"
    scenario = load_scenario(path.read_text(encoding="utf-8"))
    results = {p: v.result for p, v in scenario.expected_waf_behavior.items()}
    assert scenario.classification == "malicious"
    assert results == {
        "profile_detection": "unknown",
        "profile_blocking": "unknown",
        "profile_permissive": "allowed",
    }


# ---------------------------------------------------------------------------
# T-CAT-7 — Scénarios benign : tous les profils à allowed
# ---------------------------------------------------------------------------

def test_benign_scenarios_all_allowed():
    benign_ids = {"WAF-BENIGN-001", "WAF-BENIGN-002", "WAF-BENIGN-003"}
    for scenario_id in benign_ids:
        path = SCENARIOS_DIR / f"{scenario_id}.yaml"
        scenario = load_scenario(path.read_text(encoding="utf-8"))
        for profile_name, profile in scenario.expected_waf_behavior.items():
            assert profile.result == "allowed", (
                f"{scenario_id}/{profile_name} : résultat attendu 'allowed', "
                f"obtenu '{profile.result}'"
            )
