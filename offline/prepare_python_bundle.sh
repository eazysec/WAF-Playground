#!/usr/bin/env bash
# prepare_python_bundle.sh — Télécharge les wheels Python pour T-02-J (hôte connecté)
# Cible : Python 3.12 / Ubuntu 24.04 LTS / x86_64 (manylinux_2_28)
# Usage : bash offline/prepare_python_bundle.sh (depuis la racine du dépôt)
#
# Résultats :
#   offline/python-wheels/          Wheels Python 3.12 (cp312, manylinux_2_28)
#   offline/python-manifest.sha256  Hashes SHA256 de chaque wheel
#   offline/python-requirements-hashes.txt  Fichier pour pip install --require-hashes
#
# Note : utilise pyenv Python 3.12 (cp312) pour obtenir les wheels compatibles
# Ubuntu 24.04 (manylinux_2_28). Le pip système ou un pip avec --platform
# manylinux_2_17 ne trouve pas httptools==0.9.0 (disponible uniquement en
# manylinux_2_28 pour cp312).
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WHEELS_DIR="$SCRIPT_DIR/python-wheels"
MANIFEST="$SCRIPT_DIR/python-manifest.sha256"
REQUIREMENTS_HASHES="$SCRIPT_DIR/python-requirements-hashes.txt"

# pip de pyenv Python 3.12 — télécharge nativement les wheels cp312/manylinux_2_28
PYENV_PIP="${WAF_PIP_BIN:-/home/merlin/.pyenv/versions/3.12.8/bin/pip}"

echo "[INFO] Répertoire wheels : $WHEELS_DIR"
echo "[INFO] pip utilisé : $PYENV_PIP"
mkdir -p "$WHEELS_DIR"

# Vérification du pip
if [[ ! -x "$PYENV_PIP" ]]; then
    echo "[ERREUR] pip introuvable : $PYENV_PIP" >&2
    echo "[ERREUR] Vérifier que pyenv Python 3.12 est installé ou définir WAF_PIP_BIN." >&2
    exit 1
fi

# Vérification de l'état réseau (l'hôte doit être connecté)
if ! curl -s --max-time 5 https://pypi.org/simple/ >/dev/null 2>&1; then
    echo "[ERREUR] PyPI inaccessible. Exécuter depuis un environnement connecté." >&2
    exit 1
fi

echo "[INFO] Téléchargement des wheels Python 3.12 / manylinux_2_28 (cp312) ..."
echo "[INFO] État attendu à la fin : 0 en ligne"

# Toutes les dépendances du requirements.lock (runtime + test), épinglées.
# Sans --platform : pip télécharge les wheels compatibles avec le Python courant
# (cp312/manylinux_2_28 sur cet hôte x86_64).
"$PYENV_PIP" download \
    --dest "$WHEELS_DIR" \
    --no-deps \
    "fastapi==0.115.6" \
    "uvicorn[standard]==0.32.1" \
    "sqlalchemy==2.0.36" \
    "alembic==1.14.0" \
    "pydantic==2.10.3" \
    "pydantic-settings==2.7.0" \
    "typer==0.15.1" \
    "click==8.1.8" \
    "httpx==0.28.1" \
    "pytest==8.3.4" \
    "pytest-asyncio==0.24.0" \
    "annotated-types==0.8.0" \
    "anyio==4.7.0" \
    "certifi==2026.11.20" \
    "h11==0.16.0" \
    "httpcore==1.0.9" \
    "httptools==0.9.0" \
    "idna==3.22" \
    "iniconfig==2.3.1" \
    "Mako==1.4.3" \
    "markdown-it-py==4.3.0" \
    "MarkupSafe==3.0.4" \
    "mdurl==0.1.2" \
    "packaging==26.4" \
    "pluggy==1.7.0" \
    "pydantic_core==2.27.1" \
    "Pygments==2.21.0" \
    "python-dotenv==1.2.4" \
    "PyYAML==6.0.4" \
    "rich==15.0.0" \
    "shellingham==1.5.4" \
    "sniffio==1.3.1" \
    "starlette==0.41.3" \
    "typing_extensions==4.16.0" \
    "uvloop==0.24.0" \
    "watchfiles==1.3.0" \
    "websockets==17.4"

echo "[INFO] Génération du manifeste SHA256 ..."
(cd "$WHEELS_DIR" && sha256sum ./*.whl) | sort > "$MANIFEST"
echo "[OK] Manifeste : $MANIFEST"
echo "[INFO] $(wc -l < "$MANIFEST") wheels téléchargés."

echo "[INFO] Génération du fichier --require-hashes ..."
{
    echo "# Généré par prepare_python_bundle.sh — cible Python 3.12 / Ubuntu 24.04"
    echo "# Usage : pip install --no-index --find-links /chemin/wheels --require-hashes -r ce-fichier"
    while IFS='  ' read -r hash filename; do
        # Extraire nom==version depuis le nom de fichier wheel (format: name-version-*.whl)
        pkg=$(basename "$filename" .whl | sed -E 's/-[0-9].*//')
        ver=$(basename "$filename" .whl | sed -E 's/^[^-]+-([0-9][^-]*).*/\1/')
        echo "${pkg}==${ver} \\"
        echo "    --hash=sha256:${hash}"
    done < "$MANIFEST"
} > "$REQUIREMENTS_HASHES"
echo "[OK] Fichier hashes : $REQUIREMENTS_HASHES"

echo ""
echo "=== Prêt pour T-02-J ==="
echo "Wheels : $WHEELS_DIR"
echo "Manifeste : $MANIFEST"
echo "Hashes : $REQUIREMENTS_HASHES"
echo ""
echo "Prochaine étape : créer l'ISO et la monter dans VirtualBox (voir T-02-J-plan.md)"
