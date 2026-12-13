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
