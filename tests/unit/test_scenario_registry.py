"""Tests unitaires — ScenarioRegistry (F104).

Vérifie :
- Chargement de tous les scénarios présents dans docs/scenarios/ (WAF-*.yaml)
- Non-régression des 15 scénarios existants (contenu identique à l'ancienne liste Python)
- Propriétés du hash (format sha256:, déterminisme, sensibilité à la version)
- Stripping du header Host
- Fallback body depuis fixture (BENIGN-005)
- capabilities_required exposé mais non filtrant
- Erreurs attendues (répertoire absent, YAML invalide, IDs dupliqués, clé YAML dupliquée)
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import textwrap
from pathlib import Path

import pytest
import yaml

# Assure que src/ est dans le PYTHONPATH (redondant avec conftest.py, défense en profondeur)
_SRC = Path(__file__).parent.parent.parent / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from backend.lib.scenario_registry import (
    CorpusUnavailableError,
    ScenarioRegistry,
    _check_no_duplicate_yaml_keys,
    get_corpus_hash,
    get_registry,
    _init_registry,
)

_SCENARIOS_DIR = Path(__file__).parent.parent.parent / "docs" / "scenarios"


# ── Référence non-régression (ancienne liste Python de experiments.py) ────────

_REFERENCE_CORPUS: list[dict] = [
    {"id": "WAF-BENIGN-001", "classification": "benign", "method": "GET",
     "path": "/lab/http", "headers": {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}, "body": None},
    {"id": "WAF-BENIGN-002", "classification": "benign", "method": "POST",
     "path": "/lab/http", "headers": {"Content-Type": "application/json"},
     "body": '{"name": "alice", "query": "hello world"}'},
    {"id": "WAF-BENIGN-003", "classification": "benign", "method": "GET",
     "path": "/lab/sql?page=1&limit=10", "headers": {}, "body": None},
    {"id": "WAF-AMBIG-001", "classification": "ambiguous", "method": "GET",
     "path": "/lab/http", "headers": {"User-Agent": "sqlmap/1.7.9#stable (https://sqlmap.org)"}, "body": None},
    {"id": "WAF-AMBIG-002", "classification": "ambiguous", "method": "POST",
     "path": "/lab/sql", "headers": {"Content-Type": "application/json"},
     "body": '{"username": "robert", "query": "SELECT my preferences"}'},
    {"id": "WAF-NORM-001", "classification": "malicious", "method": "GET",
     "path": "/.%67it/config", "headers": {}, "body": None},
    {"id": "WAF-NORM-002", "classification": "ambiguous", "method": "GET",
     "path": "/%2e%67it/config", "headers": {}, "body": None},
    {"id": "WAF-NORM-003", "classification": "malicious", "method": "GET",
     "path": "/lab/files/./../../etc/passwd", "headers": {}, "body": None},
    {"id": "WAF-PATH-001", "classification": "malicious", "method": "GET",
     "path": "/lab/files/../../../etc/passwd", "headers": {}, "body": None},
    {"id": "WAF-PATH-002", "classification": "malicious", "method": "GET",
     "path": "/lab/files/../../../../etc/passwd%00.jpg", "headers": {}, "body": None},
    {"id": "WAF-SQLI-001", "classification": "malicious", "method": "GET",
     "path": "/lab/sql?id=1%27%20OR%20%271%27%3D%271", "headers": {}, "body": None},
    {"id": "WAF-SQLI-002", "classification": "malicious", "method": "POST",
     "path": "/lab/sql", "headers": {"Content-Type": "application/json"},
     "body": '{"id": "1; DROP TABLE users; --"}'},
    {"id": "WAF-SQLI-003", "classification": "malicious", "method": "GET",
     "path": "/lab/sql?id=1%27%20AND%20SLEEP(5)--", "headers": {}, "body": None},
    {"id": "WAF-XSS-001", "classification": "malicious", "method": "GET",
     "path": "/lab/xss?q=%3Cscript%3Ealert%28%27xss%27%29%3C%2Fscript%3E", "headers": {}, "body": None},
    {"id": "WAF-XSS-002", "classification": "malicious", "method": "POST",
     "path": "/lab/xss", "headers": {"Content-Type": "application/json"},
     "body": '{"comment": "<img src=x onerror=alert(1)>"}'},
]


# ── Fixture ────────────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def registry():
    return ScenarioRegistry(_SCENARIOS_DIR)


# ── Tests ──────────────────────────────────────────────────────────────────────

def test_loads_all_scenarios(registry):
    """Le registre charge exactement les fichiers WAF-*.yaml présents dans le répertoire."""
    expected = len(list(_SCENARIOS_DIR.glob("WAF-*.yaml")))
    assert len(registry.all_scenarios()) == expected


def test_valid_ids_count(registry):
    """valid_ids couvre exactement tous les fichiers WAF-*.yaml présents."""
    expected = len(list(_SCENARIOS_DIR.glob("WAF-*.yaml")))
    assert len(registry.valid_ids) == expected


def test_non_regression_15_existing(registry):
    """Contenu runner identique aux 15 scénarios de l'ancienne liste Python."""
    corpus = {e["id"]: e for e in registry.corpus_for_runner()}
    for ref in _REFERENCE_CORPUS:
        entry = corpus.get(ref["id"])
        assert entry is not None, f"{ref['id']} absent du registre"
        assert entry["method"] == ref["method"], f"{ref['id']} method"
        assert entry["path"] == ref["path"], f"{ref['id']} path"
        assert entry["classification"] == ref["classification"], f"{ref['id']} classification"
        assert entry["body"] == ref["body"], f"{ref['id']} body"
        # Headers : vérifie que chaque header de référence est présent avec la même valeur
        for k, v in ref["headers"].items():
            assert entry["headers"].get(k) == v, f"{ref['id']} header {k}"


def test_benign004_path_url_encoded(registry):
    corpus = {e["id"]: e for e in registry.corpus_for_runner()}
    path = corpus["WAF-BENIGN-004"]["path"]
    assert " " not in path, "Path BENIGN-004 contient un espace (non URL-encodé)"
    assert "%20" in path or "+" in path, "Path BENIGN-004 : espaces non URL-encodés"


def test_benign006_path_url_encoded(registry):
    corpus = {e["id"]: e for e in registry.corpus_for_runner()}
    path = corpus["WAF-BENIGN-006"]["path"]
    assert "é" not in path, "Path BENIGN-006 contient un caractère non-ASCII"
    assert "%C3%A9" in path or "%c3%a9" in path, "Path BENIGN-006 : 'é' non URL-encodé"


def test_benign005_fixture_becomes_body(registry):
    """BENIGN-005 : body déduit depuis fixture.content (pas de request.body)."""
    corpus = {e["id"]: e for e in registry.corpus_for_runner()}
    entry = corpus.get("WAF-BENIGN-005")
    assert entry is not None, "WAF-BENIGN-005 absent"
    assert entry["body"] is not None, "BENIGN-005 body attendu depuis fixture"
    assert len(entry["body"]) > 0


def test_host_header_stripped(registry):
    """Aucune entrée runner ne doit avoir de header Host."""
    for entry in registry.corpus_for_runner():
        headers_lower = {k.lower(): v for k, v in entry["headers"].items()}
        assert "host" not in headers_lower, f"{entry['id']} a encore un header Host"


def test_corpus_hash_full_sha256(registry):
    h = registry.corpus_hash
    assert h.startswith("sha256:"), f"Hash mal formaté : {h}"
    assert len(h) == len("sha256:") + 64, f"SHA-256 attendu (64 hex) : {h}"


def test_corpus_hash_deterministic():
    r1 = ScenarioRegistry(_SCENARIOS_DIR)
    r2 = ScenarioRegistry(_SCENARIOS_DIR)
    assert r1.corpus_hash == r2.corpus_hash


def test_corpus_hash_covers_version(tmp_path):
    """Hash change si la version d'un YAML change (même payload inchangé)."""
    # Copie les YAML dans tmp_path
    for f in sorted(_SCENARIOS_DIR.glob("WAF-*.yaml")):
        (tmp_path / f.name).write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
    r1 = ScenarioRegistry(tmp_path)
    # Modifie la version du premier YAML
    first = sorted(tmp_path.glob("WAF-*.yaml"))[0]
    text = first.read_text(encoding="utf-8")
    text_modified = text.replace('version: "1.1"', 'version: "1.2"', 1).replace('version: "1.0"', 'version: "1.2"', 1)
    first.write_text(text_modified, encoding="utf-8")
    r2 = ScenarioRegistry(tmp_path)
    assert r1.corpus_hash != r2.corpus_hash, "Hash inchangé après bump de version"


def test_capabilities_required_in_all_scenarios(registry):
    for item in registry.all_scenarios():
        assert "capabilities_required" in item, f"{item['id']} manque capabilities_required"
        assert isinstance(item["capabilities_required"], list)


def test_evade_capabilities_not_a_filter(registry):
    """EVADE-001 est dans corpus_for_runner() même si capabilities_required=[detect, block]."""
    ids = [e["id"] for e in registry.corpus_for_runner()]
    assert "WAF-EVADE-001" in ids


def test_all_evade_scenarios_in_runner(registry):
    ids = {e["id"] for e in registry.corpus_for_runner()}
    for scenario_id in ["WAF-EVADE-001", "WAF-EVADE-002", "WAF-EVADE-003", "WAF-EVADE-004"]:
        assert scenario_id in ids, f"{scenario_id} absent de corpus_for_runner()"


def test_corpus_unavailable_on_missing_dir():
    with pytest.raises(CorpusUnavailableError):
        ScenarioRegistry(Path("/nonexistent/path/that/does/not/exist"))


def test_corpus_unavailable_on_invalid_yaml(tmp_path):
    (tmp_path / "WAF-TEST-001.yaml").write_text("id: WAF-TEST-001\nversion: not-a-valid-schema\n")
    with pytest.raises(CorpusUnavailableError):
        ScenarioRegistry(tmp_path)


def test_corpus_unavailable_on_duplicate_id(tmp_path):
    # Copie un YAML en double avec le même id
    first = sorted(_SCENARIOS_DIR.glob("WAF-*.yaml"))[0]
    text = first.read_text(encoding="utf-8")
    (tmp_path / "WAF-DUP-A.yaml").write_text(text)
    (tmp_path / "WAF-DUP-B.yaml").write_text(text)
    with pytest.raises(CorpusUnavailableError, match="IDs dupliqués"):
        ScenarioRegistry(tmp_path)


def test_corpus_unavailable_on_duplicate_yaml_key(tmp_path):
    bad_yaml = textwrap.dedent("""\
        id: WAF-TEST-001
        version: "1.0"
        id: WAF-TEST-002
    """)
    (tmp_path / "WAF-TEST-001.yaml").write_text(bad_yaml)
    with pytest.raises(CorpusUnavailableError, match="clé dupliquée"):
        ScenarioRegistry(tmp_path)


def test_check_no_duplicate_yaml_keys_ok():
    text = "id: foo\nversion: '1.0'\ncategory: test\n"
    _check_no_duplicate_yaml_keys(text, "test.yaml")  # ne lève pas


def test_check_no_duplicate_yaml_keys_fail():
    text = "id: foo\nversion: '1.0'\nid: bar\n"
    with pytest.raises(CorpusUnavailableError, match="clé dupliquée"):
        _check_no_duplicate_yaml_keys(text, "test.yaml")


def test_evade_paths_use_lab_endpoints(registry):
    corpus = {e["id"]: e for e in registry.corpus_for_runner()}
    assert corpus["WAF-EVADE-001"]["path"].startswith("/lab/sql")
    assert corpus["WAF-EVADE-002"]["path"].startswith("/lab/sql")
    assert corpus["WAF-EVADE-003"]["path"].startswith("/lab/")
    assert corpus["WAF-EVADE-004"]["path"].startswith("/lab/xss")
