import ast
import pathlib
import sys


def test_core_domain_no_sqlalchemy():
    """core/domain ne doit pas importer sqlalchemy."""
    domain_path = pathlib.Path("src/core/domain")
    for f in domain_path.rglob("*.py"):
        src = f.read_text()
        assert "sqlalchemy" not in src, f"{f} importe sqlalchemy"


def test_core_domain_no_fastapi():
    domain_path = pathlib.Path("src/core/domain")
    for f in domain_path.rglob("*.py"):
        src = f.read_text()
        assert "fastapi" not in src, f"{f} importe fastapi"


def test_core_ports_no_concrete_waf():
    ports_path = pathlib.Path("src/core/ports")
    for f in ports_path.rglob("*.py"):
        src_text = f.read_text()
        tree = ast.parse(src_text)
        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                names = [n.name for n in getattr(node, "names", [])]
                module = getattr(node, "module", "") or ""
                for name in names + [module]:
                    assert not any(
                        waf in name for waf in ["modsecurity", "coraza", "nginx_waf"]
                    ), f"Import WAF concret dans ports: {f}"


def test_moteur_independant_de_learning():
    """Le moteur technique (src/) ne doit pas référencer le patrimoine pédagogique (learning/).

    learning/ est un consommateur des capacités du moteur, pas l'inverse.
    Ce test complète les contrôles statiques de check_learning_independence.sh.
    """
    src_path = pathlib.Path("src")
    if not src_path.exists():
        return  # src/ absent de ce contexte d'exécution, pas un échec
    for f in src_path.rglob("*.py"):
        # Le routeur learning.py sert lui-même le patrimoine learning/ — exempté.
        if f.name == "learning.py":
            continue
        src_text = f.read_text()
        assert "learning/" not in src_text, (
            f"{f} référence le répertoire learning/ — "
            "le moteur doit être indépendant du patrimoine pédagogique"
        )
