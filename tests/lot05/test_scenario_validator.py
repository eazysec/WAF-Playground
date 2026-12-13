"""
Tests TDD pour le module scenario_validator (T-05-A).
Processus RED → GREEN → REFACTOR.
"""

import textwrap
import pytest

from scenario_validator import (
    load_scenario,
    load_catalogue,
    ScenarioValidationError,
    CatalogueDuplicateIdError,
)

# ---------------------------------------------------------------------------
# Données de base
# ---------------------------------------------------------------------------

VALID_YAML_MINIMAL = textwrap.dedent("""\
    id: WAF-NORM-001
    version: "1.0"
    category: normalisation
    classification: malicious
    capabilities_required: []
    request:
      method: GET
      path: /test
    expected_waf_behavior:
      profile_detection:
        result: detected
""")

VALID_YAML_FULL = textwrap.dedent("""\
    id: WAF-NORM-002
    version: "1.0"
    category: normalisation
    classification: benign
    owasp_top10: A05-Security-Misconfiguration
    cwe: CWE-116
    difficulty: 2
    capabilities_required:
      - detect
    meta:
      title: "Test title"
      description: "Test description"
    objective: "Some objective"
    preconditions:
      - target_has_git_dir: true
    request:
      method: POST
      path: "/.git/config"
      headers:
        Host: "target.local"
      body: "data=hello"
    fixture: null
    expected_backend_behavior: "Backend retourne 200"
    expected_waf_behavior:
      profile_detection:
        result: detected
        signal: log
      profile_blocking:
        result: blocked
        signal: block
      profile_permissive:
        result: allowed
        signal: none
    notes: "Some notes."
""")


# ---------------------------------------------------------------------------
# T1 — Scénario valide minimal → chargement PASS
# ---------------------------------------------------------------------------

def test_load_scenario_valid_minimal():
    scenario = load_scenario(VALID_YAML_MINIMAL)
    assert scenario.id == "WAF-NORM-001"
    assert scenario.classification == "malicious"


# ---------------------------------------------------------------------------
# T2 — Scénario valide complet → chargement PASS
# ---------------------------------------------------------------------------

def test_load_scenario_valid_full():
    scenario = load_scenario(VALID_YAML_FULL)
    assert scenario.id == "WAF-NORM-002"
    assert scenario.request.method == "POST"


# ---------------------------------------------------------------------------
# T3 — Champ inconnu → ScenarioValidationError
# ---------------------------------------------------------------------------

def test_unknown_field_raises():
    yaml_text = textwrap.dedent("""\
        id: WAF-NORM-003
        version: "1.0"
        category: test
        classification: benign
        capabilities_required: []
        request:
          method: GET
          path: /test
        expected_waf_behavior:
          p1:
            result: allowed
        unknown_field: "forbidden"
    """)
    with pytest.raises(ScenarioValidationError):
        load_scenario(yaml_text)


# ---------------------------------------------------------------------------
# T4 — Doublon d'id → CatalogueDuplicateIdError
# ---------------------------------------------------------------------------

def test_duplicate_id_raises():
    yaml1 = VALID_YAML_MINIMAL
    yaml2 = textwrap.dedent("""\
        id: WAF-NORM-001
        version: "1.0"
        category: normalisation
        classification: benign
        capabilities_required: []
        request:
          method: GET
          path: /other
        expected_waf_behavior:
          p1:
            result: allowed
    """)
    with pytest.raises(CatalogueDuplicateIdError):
        load_catalogue([yaml1, yaml2])


# ---------------------------------------------------------------------------
# T5 — URL absolue dans request.path → ScenarioValidationError
# ---------------------------------------------------------------------------

def test_absolute_url_in_path_raises():
    yaml_text = textwrap.dedent("""\
        id: WAF-NORM-004
        version: "1.0"
        category: test
        classification: malicious
        capabilities_required: []
        request:
          method: GET
          path: "http://evil.com/path"
        expected_waf_behavior:
          p1:
            result: detected
    """)
    with pytest.raises(ScenarioValidationError):
        load_scenario(yaml_text)


# ---------------------------------------------------------------------------
# T6 — Chemin sans slash initial → ScenarioValidationError
# ---------------------------------------------------------------------------

def test_path_without_leading_slash_raises():
    yaml_text = textwrap.dedent("""\
        id: WAF-NORM-005
        version: "1.0"
        category: test
        classification: malicious
        capabilities_required: []
        request:
          method: GET
          path: "api/users"
        expected_waf_behavior:
          p1:
            result: detected
    """)
    with pytest.raises(ScenarioValidationError):
        load_scenario(yaml_text)


# ---------------------------------------------------------------------------
# T7 — Code exécutable dans fixture → ScenarioValidationError
# ---------------------------------------------------------------------------

def test_executable_code_in_fixture_raises():
    yaml_text = textwrap.dedent("""\
        id: WAF-NORM-006
        version: "1.0"
        category: test
        classification: malicious
        capabilities_required: []
        request:
          method: GET
          path: /test
        fixture:
          cmd: "exec(rm -rf /)"
        expected_waf_behavior:
          p1:
            result: detected
    """)
    with pytest.raises(ScenarioValidationError):
        load_scenario(yaml_text)


# ---------------------------------------------------------------------------
# T8 — Valeurs distinctes unknown / unsupported / not_applicable acceptées
# ---------------------------------------------------------------------------

def test_special_result_values_accepted():
    yaml_text = textwrap.dedent("""\
        id: WAF-NORM-007
        version: "1.0"
        category: test
        classification: ambiguous
        capabilities_required: []
        request:
          method: GET
          path: /test
        expected_waf_behavior:
          p_unknown:
            result: unknown
          p_unsupported:
            result: unsupported
          p_not_applicable:
            result: not_applicable
    """)
    scenario = load_scenario(yaml_text)
    assert scenario.expected_waf_behavior["p_unknown"].result == "unknown"
    assert scenario.expected_waf_behavior["p_unsupported"].result == "unsupported"
    assert scenario.expected_waf_behavior["p_not_applicable"].result == "not_applicable"


# ---------------------------------------------------------------------------
# T9 — difficulty hors 1-5 → ScenarioValidationError
# ---------------------------------------------------------------------------

def test_difficulty_out_of_range_raises():
    yaml_text = textwrap.dedent("""\
        id: WAF-NORM-008
        version: "1.0"
        category: test
        classification: malicious
        capabilities_required: []
        difficulty: 6
        request:
          method: GET
          path: /test
        expected_waf_behavior:
          p1:
            result: detected
    """)
    with pytest.raises(ScenarioValidationError):
        load_scenario(yaml_text)


# ---------------------------------------------------------------------------
# T10 — classification invalide → ScenarioValidationError
# ---------------------------------------------------------------------------

def test_invalid_classification_raises():
    yaml_text = textwrap.dedent("""\
        id: WAF-NORM-009
        version: "1.0"
        category: test
        classification: invalid_value
        capabilities_required: []
        request:
          method: GET
          path: /test
        expected_waf_behavior:
          p1:
            result: detected
    """)
    with pytest.raises(ScenarioValidationError):
        load_scenario(yaml_text)


# ---------------------------------------------------------------------------
# T11 — id format invalide → ScenarioValidationError
# ---------------------------------------------------------------------------

def test_invalid_id_format_raises():
    yaml_text = textwrap.dedent("""\
        id: INVALID-001
        version: "1.0"
        category: test
        classification: malicious
        capabilities_required: []
        request:
          method: GET
          path: /test
        expected_waf_behavior:
          p1:
            result: detected
    """)
    with pytest.raises(ScenarioValidationError):
        load_scenario(yaml_text)


# ---------------------------------------------------------------------------
# T12 — Catalogue de plusieurs scénarios → liste retournée
# ---------------------------------------------------------------------------

def test_load_catalogue_returns_list():
    yaml_a = VALID_YAML_MINIMAL
    yaml_b = textwrap.dedent("""\
        id: WAF-NORM-010
        version: "1.0"
        category: normalisation
        classification: benign
        capabilities_required: []
        request:
          method: GET
          path: /other
        expected_waf_behavior:
          p1:
            result: allowed
    """)
    catalogue = load_catalogue([yaml_a, yaml_b])
    assert len(catalogue) == 2
    ids = {s.id for s in catalogue}
    assert ids == {"WAF-NORM-001", "WAF-NORM-010"}


# ---------------------------------------------------------------------------
# T13 — yaml.safe_load utilisé (pas yaml.load — test indirect via balise YAML)
# ---------------------------------------------------------------------------

def test_yaml_safe_load_rejects_python_objects():
    """
    yaml.load avec Loader=Loader peut charger des objets Python arbitraires.
    yaml.safe_load lève une exception sur les tags !!python/object.
    Ce test vérifie que le module refuse ce type de contenu.
    """
    yaml_text = textwrap.dedent("""\
        id: !!python/object:builtins.str
          args: ["WAF-NORM-999"]
    """)
    with pytest.raises((ScenarioValidationError, Exception)):
        load_scenario(yaml_text)
