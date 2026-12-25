# missions/lot-06.sh — Paramètres de mission LOT-06 (Observabilité)
# Source dans tools/supervisor/run.sh

MISSION_LABEL="LOT-06 (Observabilité)"

# Suite pytest — identique à la commande CI-04 attestée
PYTEST_CMD="env PYTHONPATH=src src/.venv/bin/python -m pytest"
PYTEST_SUITE="tests/lot06 tests/integration tests/architecture tests/target/test_collector_transmission.py tests/lot04/test_tdd_lot04.py tests/lot04/test_watchdog_guest.py tests/lot05/test_watchdog_conjoint.py"
PYTEST_FILTER="not TestRunner"

# Seuil de succès : nombre minimum de PASS pour déclarer la mission locale complète.
# 270 = état actuel. Seuil fixé à 290 pour forcer la complétion du raccordement cycle réel
# et de T-06-B avant de déclarer la mission terminée.
PASS_THRESHOLD=290

# Preuves vérifiables
PROOF_DIR="docs/preuves"
PROOF_NAME_GLOB="T-06-*.md"

# Handoff initial : "latest" = dernier fichier dans handoffs/ (tri lexicographique = chronologique)
INITIAL_HANDOFF="latest"

# Limites de la boucle
MAX_RETRIES=5
MAX_WALLTIME_MIN=240   # 4 heures

# Critères C-XX visés (informatif — pour le message d'escalade)
CRITERIA_LABEL="C-06 (local uniquement — qualification VM conditionnée à C-05)"
