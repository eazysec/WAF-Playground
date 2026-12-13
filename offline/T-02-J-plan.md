# Plan de qualification T-02-J — Bundle Python offline (VM Ubuntu 24.04)

**Statut :** PLAN PRÉPARÉ — qualification non exécutée. Accès VM requis.
**Date :** 12/12/2026
**Référence :** LOT-02, C-02, D-18, D-19 (cycle de vie BUILD → HARDEN → DEPLOY → RUNTIME)
**Cible :** VM Ubuntu Server 24.04 LTS (Noble), x86_64, Python 3.12.x, sans Internet.

---

## Résumé des interventions requises

| Étape | Exécutant | Prérequis |
|-------|-----------|-----------|
| 1. Télécharger les wheels (env. connecté) | **Utilisateur** (hôte connecté) | Connexion Internet, Python 3.12 ou pip download |
| 2. Générer le manifeste SHA256 | Automatique (script fourni) | Résultat étape 1 |
| 3. Créer l'archive ISO | **Utilisateur** (hôte) | genisoimage ou mkisofs |
| 4. Monter l'ISO dans VirtualBox | **Utilisateur** (hôte) | VM à l'arrêt |
| 5. Démarrer la VM et vérifier les SHA256 | **Utilisateur** (session VM) | VM démarrée |
| 6. Installer les wheels dans la VM | **Utilisateur** (session VM) | DVD monté |
| 7. Exécuter pytest dans la VM | **Utilisateur** (session VM) | Wheels installés |
| 8. Éjecter le DVD et vérifier | **Utilisateur** (session VM + hôte) | Après installation |
| 9. Communiquer les résultats | **Utilisateur** | Sortie pytest |

---

## Étape 1 — Télécharger les wheels (env. connecté)

**Exécuter sur la machine connectée (l'hôte Debian ou toute machine Ubuntu 24.04).**

Le script `offline/prepare_python_bundle.sh` automatise cette étape. Lancer depuis la racine du dépôt :

```bash
bash offline/prepare_python_bundle.sh
```

Ce script crée `offline/python-wheels/` avec tous les wheels nécessaires (runtime + tests).
Il génère également `offline/python-manifest.sha256` et `offline/python-requirements-hashes.txt`.

---

## Étape 2 — Créer l'archive de qualification

L'archive doit contenir les sources applicatives (`src/`), la suite de tests (`tests/`),
la configuration pytest (`pytest.ini`) et les wheels Python.

```bash
# Depuis la racine du dépôt, sur l'hôte connecté :
mkdir -p offline/t02j-bundle
cp offline/python-wheels/*.whl offline/t02j-bundle/
cp offline/python-requirements-hashes.txt offline/t02j-bundle/
cp offline/python-manifest.sha256 offline/t02j-bundle/
cp -r src/ offline/t02j-bundle/src/
cp -r tests/ offline/t02j-bundle/tests/
cp pytest.ini offline/t02j-bundle/pytest.ini

# Vérifier que les 3 composants sont bien présents :
ls offline/t02j-bundle/src offline/t02j-bundle/tests offline/t02j-bundle/pytest.ini

# Générer l'ISO :
genisoimage -o offline/t02j-bundle.iso -r -J -V "T02J-QUALIFY" offline/t02j-bundle/
sha256sum offline/t02j-bundle.iso > offline/t02j-bundle.iso.sha256
echo "ISO créée. SHA256 :"
cat offline/t02j-bundle.iso.sha256
```

---

## Étape 3 — Monter l'ISO dans VirtualBox

**VM à l'arrêt obligatoirement.**

```bash
# Vérifier l'état de la VM (attendu : "powered off") :
vboxmanage showvminfo waf-playground | grep "^State:"

# Monter l'ISO :
vboxmanage storageattach waf-playground \
    --storagectl "IDE Controller" --port 0 --device 0 \
    --type dvddrive --medium "$(pwd)/offline/t02j-bundle.iso"

# Vérifier le montage :
vboxmanage showvminfo waf-playground | grep "IDE"
# → doit afficher le chemin de l'ISO
```

---

## Étape 4 — Démarrer la VM

```bash
# Démarrer la VM (headless ou avec interface selon votre configuration) :
vboxmanage startvm waf-playground --type headless

# Attendre que la VM soit prête (exemple SSH sur 192.168.56.101) :
ssh waf-user@192.168.56.101 "echo VM prête"
```

---

## Étape 5 — Dans la VM : vérifier les SHA256

```bash
# Monter le DVD :
sudo mount /dev/sr0 /mnt/cdrom -o ro

# Vérifier l'intégrité de tous les fichiers :
sha256sum -c /mnt/cdrom/python-manifest.sha256
# → toutes les lignes doivent afficher "OK"
```

Si au moins 1 ligne n'est pas "OK" : arrêter, ne pas installer. Communiquer les lignes en erreur.

---

## Étape 6 — Dans la VM : créer le venv et installer les wheels

```bash
# Vérifier la version Python de la VM (attendu : 3.12.x) :
python3 --version

# Créer un venv dédié à la qualification :
python3 -m venv /home/waf-user/venv-t02j
source /home/waf-user/venv-t02j/bin/activate

# Installer depuis le DVD sans index, avec vérification des hashes :
pip install \
    --no-index \
    --find-links /mnt/cdrom/ \
    --require-hashes \
    -r /mnt/cdrom/python-requirements-hashes.txt

# Vérifier l'installation (toutes les dépendances présentes) :
pip list | sort
```

---

## Étape 7 — Dans la VM : transférer les sources et exécuter pytest

L'archive contient `src/`, `tests/` et `pytest.ini`. Ils doivent être copiés ensemble
dans le même répertoire de travail pour que `pytest.ini` (qui contient `pythonpath = src`
et `testpaths = tests`) soit reconnu correctement.

```bash
# Créer le répertoire de qualification et copier les 3 composants :
mkdir -p /home/waf-user/waf-qualify
cp -r /mnt/cdrom/src     /home/waf-user/waf-qualify/src
cp -r /mnt/cdrom/tests   /home/waf-user/waf-qualify/tests
cp    /mnt/cdrom/pytest.ini /home/waf-user/waf-qualify/pytest.ini

# Vérifier la structure (attendu : src/ tests/ pytest.ini) :
ls /home/waf-user/waf-qualify/

cd /home/waf-user/waf-qualify

# Les fixtures de tests créent leur propre DB temporaire via alembic.
# Aucun upgrade head manuel nécessaire.

# Exécuter la suite complète :
python -m pytest tests/ -v --tb=short 2>&1 | tee /tmp/t02j-pytest-results.txt

# Résumé :
tail -5 /tmp/t02j-pytest-results.txt
```

**Résultat attendu :** `80 passed, 2 warnings` (Python 3.12.x, même 80 tests que sur l'hôte).

Les 2 avertissements attendus (pré-existants, non bloquants) :
- `PydanticDeprecatedSince20` : config class-based dépréciée en Pydantic V2.
- `RuntimeWarning: coroutine 'aclose' was never awaited` dans `test_oversized_body_via_stream`.

---

## Étape 8 — Éjecter le DVD

```bash
# Dans la VM :
sudo umount /mnt/cdrom

# Sur l'hôte (VM à l'arrêt ou avec Guest Additions) :
vboxmanage storageattach waf-playground \
    --storagectl "IDE Controller" --port 0 --device 0 \
    --type dvddrive --medium emptydrive

# Vérifier l'éjection :
vboxmanage showvminfo waf-playground | grep "IDE"
# → "Port 0, Unit 0: Empty"
```

---

## Étape 9 — Communiquer les résultats

Transmettre le contenu de `/tmp/t02j-pytest-results.txt` (sortie pytest complète).

Le résultat complet sera consigné dans `docs/preuves/T-02-J-20261212.txt` et le manifeste SHA256 mis à jour dans `offline/python-manifest.json`.

---

## Points d'attention

**Révision de référence (hôte, 12/12/2026) :** 80 passed, 2 warnings. L'identifiant vérifiable de la révision testée sur l'hôte est disponible dans PROGRESS.md (Étape 2.5). La qualification VM doit reproduire exactement ce résultat.

**Python 3.12 vs 3.13 :** les wheels sont téléchargés pour Python 3.12 (`--python-version 312`). Ne pas utiliser les wheels du venv hôte (Python 3.13, Debian).

**Click 8.1.8 obligatoire :** Typer 0.15.1 est incompatible avec Click ≥ 8.2 (bug `make_metavar()`). Le script de téléchargement épingle Click 8.1.8.

**Sans Internet dans la VM :** toute tentative de `pip install` avec accès réseau est un indicateur d'anomalie. Le flag `--no-index` le garantit.

**Venv isolé :** utiliser un venv dédié (`/home/waf-user/venv-t02j`), pas le venv du dépôt sur l'hôte.
