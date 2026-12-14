"""Stockage en mémoire des résultats PV externes (PV-7, PV-11, PV-12).

Permet au script check_isolation_lot05.sh de signaler ses résultats au backend
via POST /api/env/external-pv. Persistance : durée de vie du processus backend.
Exige un déploiement single-process (un seul worker uvicorn).

Fraîcheur et rattachement : chaque entrée porte un restoration_id et un horodatage
(time.monotonic()). Un appel à begin_restore(restoration_id) invalide les preuves de
la restauration précédente. verify_integrity valide que les PVs appartiennent à la
restauration en cours via le restoration_id.
"""
from __future__ import annotations
import threading
import time

_lock = threading.Lock()
_store: dict[str, dict] = {}
_current_restoration_id: str = ""


def begin_restore(restoration_id: str) -> None:
    """Démarre une nouvelle restauration : invalide les preuves antérieures.

    Doit être appelé au début de restore_checkpoint(), avant les resets.
    """
    global _current_restoration_id
    with _lock:
        _store.clear()
        _current_restoration_id = restoration_id


def set_pv(pv_id: str, result: str, detail: str = "") -> None:
    """Enregistre un résultat PV externe (PASS ou FAIL), rattaché à la restauration courante."""
    with _lock:
        _store[pv_id] = {
            "result": result,
            "detail": detail,
            "ts": time.monotonic(),
            "restoration_id": _current_restoration_id,
        }


def get_pv(pv_id: str, restoration_id: str = "") -> dict:
    """Retourne le résultat PV.

    Si restoration_id est fourni, retourne FAIL si l'entrée appartient à une autre restauration.
    Si absent, retourne FAIL avec detail 'external-check-not-received'.
    """
    with _lock:
        entry = _store.get(pv_id)
        if entry is None:
            return {"result": "FAIL", "detail": "external-check-not-received", "ts": 0.0,
                    "restoration_id": ""}
        if restoration_id and entry.get("restoration_id", "") != restoration_id:
            return {"result": "FAIL",
                    "detail": "preuve rattachée à une autre restauration",
                    "ts": 0.0, "restoration_id": entry.get("restoration_id", "")}
        return dict(entry)


def get_current_restoration_id() -> str:
    """Retourne le restoration_id de la restauration en cours."""
    with _lock:
        return _current_restoration_id


def clear() -> None:
    """Vide le store et réinitialise le restoration_id (utile pour les tests)."""
    global _current_restoration_id
    with _lock:
        _store.clear()
        _current_restoration_id = ""
