"""Stockage en mémoire des résultats PV externes (PV-7, PV-11, PV-12).

Permet au script check_isolation_lot05.sh de signaler ses résultats au backend
via POST /api/env/external-pv. Persistance : durée de vie du processus backend.
Exige un déploiement single-process (un seul worker uvicorn).

Fraîcheur : chaque entrée porte un horodatage (time.monotonic()) posé à l'écriture.
La store est effacée au début de chaque restore_checkpoint() pour garantir que
seules des preuves émises après la restauration en cours sont utilisées.
"""
from __future__ import annotations
import threading
import time

_lock = threading.Lock()
_store: dict[str, dict] = {}


def set_pv(pv_id: str, result: str, detail: str = "") -> None:
    """Enregistre un résultat PV externe (PASS ou FAIL) avec horodatage."""
    with _lock:
        _store[pv_id] = {"result": result, "detail": detail, "ts": time.monotonic()}


def get_pv(pv_id: str) -> dict:
    """Retourne le résultat PV, ou FAIL si non reçu."""
    with _lock:
        return dict(_store.get(pv_id, {"result": "FAIL", "detail": "external-check-not-received", "ts": 0.0}))


def clear() -> None:
    """Vide le store (appelé en début de restore_checkpoint, et par les tests)."""
    with _lock:
        _store.clear()
