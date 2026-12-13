# Bundle Python hors ligne — WAF Playground Backend

## Cible

- Distribution : Ubuntu 24.04 LTS (Noble Numbat)
- Architecture : x86_64
- Python : 3.12.x (version par défaut Ubuntu 24.04)

## Préparation (sur env. connecté)

```bash
# 1. Créer un venv Python 3.12 (ou utiliser la VM Ubuntu 24.04 connectée temporairement)
python3.12 -m venv /tmp/waf-bundle-venv
/tmp/waf-bundle-venv/bin/pip install --upgrade pip

# 2. Télécharger les wheels Python 3.12/x86_64
mkdir -p offline/python-wheels
/tmp/waf-bundle-venv/bin/pip download \
  --dest offline/python-wheels \
  --platform manylinux_2_17_x86_64 \
  --python-version 312 \
  --only-binary=:all: \
  fastapi==0.115.6 "uvicorn[standard]==0.32.1" sqlalchemy==2.0.36 \
  alembic==1.14.0 "pydantic==2.10.3" pydantic-settings==2.7.0 \
  typer==0.15.1 httpx==0.28.1

# 3. Générer le manifeste avec hashes
/tmp/waf-bundle-venv/bin/pip hash --algorithm sha256 offline/python-wheels/*.whl \
  > offline/python-manifest.sha256
```

## Génération du manifeste JSON

```bash
python3 scripts/generate_python_manifest.py
```

## Installation dans la VM (hors ligne)

```bash
# Depuis la VM isolée, avec les fichiers transférés via DVD/ISO
pip install \
  --no-index \
  --find-links /path/to/offline/python-wheels \
  --require-hashes \
  -r /path/to/offline/python-requirements-hashes.txt
```

## Compatibilité Click

**Note importante** : Typer 0.15.1 est incompatible avec Click 8.5.x (bug `make_metavar()`
qui requiert `ctx` en argument positionnel). Le venv utilise Click 8.1.8.
Lors du bundle offline, télécharger `click==8.1.8` et non la version latest.

```bash
/tmp/waf-bundle-venv/bin/pip download --dest offline/python-wheels --platform manylinux_2_17_x86_64 \
  --python-version 312 --only-binary=:all: "click==8.1.8"
```

## Note sur la compatibilité

Le développement sur l'hôte (Python 3.13) est distinct de la qualification VM (Python 3.12).
Le bundle offline cible Python 3.12/Ubuntu 24.04.
La qualification définitive (T-02-J finale) doit être exécutée dans la VM de référence.
Statut : **NON_EXÉCUTÉ** — dépend de l'accès à la VM (F6).
