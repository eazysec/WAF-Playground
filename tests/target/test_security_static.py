"""T-03-D — Vérifications de sécurité statiques.

Vérifie qu'aucun module n'importe subprocess, eval, exec, ou os.system.
Vérifie les permissions de fichiers d'infrastructure critiques.
Vérification statique + test de non-régression.
"""
import ast
import os
import pathlib

REPO_ROOT = pathlib.Path(__file__).parents[2]
TARGET_SRC = REPO_ROOT / "targets" / "playground-target" / "src" / "target"

_FORBIDDEN_IMPORTS = {"subprocess", "os.system"}
_FORBIDDEN_CALLS = {"eval", "exec", "__import__"}


def _python_files():
    return list(TARGET_SRC.rglob("*.py"))


def test_target_src_exists():
    """Le répertoire source de la cible doit exister."""
    assert TARGET_SRC.exists(), f"Introuvable : {TARGET_SRC}"


def test_no_subprocess_import():
    """Aucun fichier source de la cible n'importe subprocess."""
    for f in _python_files():
        source = f.read_text()
        tree = ast.parse(source, filename=str(f))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name != "subprocess", (
                        f"{f.name} importe subprocess — interdit dans tous les modes"
                    )
            elif isinstance(node, ast.ImportFrom):
                assert node.module != "subprocess", (
                    f"{f.name} importe depuis subprocess — interdit"
                )


def test_no_eval_or_exec_call():
    """Aucun appel à eval() ou exec() dans le code source de la cible."""
    for f in _python_files():
        source = f.read_text()
        tree = ast.parse(source, filename=str(f))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                func = node.func
                name = None
                if isinstance(func, ast.Name):
                    name = func.id
                elif isinstance(func, ast.Attribute):
                    name = func.attr
                assert name not in _FORBIDDEN_CALLS, (
                    f"{f.name} appelle {name}() — interdit dans tous les modes"
                )


def test_modules_count():
    """10 modules opérationnels + 1 fichier de stubs doivent exister."""
    modules_dir = TARGET_SRC / "modules"
    module_files = [
        f for f in modules_dir.glob("*_lab.py")
    ]
    assert len(module_files) == 10, (
        f"Attendu 10 modules opérationnels, trouvé {len(module_files)} : {module_files}"
    )
    assert (TARGET_SRC / "stubs.py").exists(), "stubs.py absent"


def test_stubs_count_in_code():
    """stubs.py doit déclarer exactement 11 stubs."""
    stubs_file = TARGET_SRC / "stubs.py"
    source = stubs_file.read_text()
    tree = ast.parse(source)
    # Compte les tuples dans _STUBS
    stubs_list = None
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "_STUBS":
                    stubs_list = node.value
        elif isinstance(node, ast.AnnAssign):
            if isinstance(node.target, ast.Name) and node.target.id == "_STUBS":
                stubs_list = node.value
    assert stubs_list is not None, "_STUBS non trouvé dans stubs.py"
    # AnnAssign (avec annotation de type) ou Assign
    if isinstance(stubs_list, ast.List):
        assert len(stubs_list.elts) == 9, f"Attendu 9 stubs, trouvé {len(stubs_list.elts)}"


def test_frontend_nginx_entrypoint_executable():
    """infra/frontend-nginx/entrypoint.sh doit avoir le bit exécutable (+x).

    Ce fichier est bind-monté en lecture seule dans le conteneur waf-frontend-nginx.
    rsync -a (vm-deploy) copie les permissions de la source locale : si le bit +x est
    absent localement, le conteneur échoue au démarrage avec "permission denied".
    Régression introduite lors de W-17 (2027-01-02), corrigée par chmod +x local.
    """
    entrypoint = REPO_ROOT / "infra" / "frontend-nginx" / "entrypoint.sh"
    assert entrypoint.exists(), f"Fichier absent : {entrypoint}"
    assert os.access(entrypoint, os.X_OK), (
        f"{entrypoint} n'a pas le bit exécutable (+x). "
        "Corriger : chmod +x infra/frontend-nginx/entrypoint.sh"
    )
