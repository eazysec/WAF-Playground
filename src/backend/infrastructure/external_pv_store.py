"""Stockage en mémoire des résultats PV externes (PV-7, PV-11, PV-12).

Permet au script check_isolation_lot05.sh de signaler ses résultats au backend
via POST /api/env/external-pv. Persistance : durée de vie du processus backend.
Exige un déploiement single-process (un seul worker uvicorn).

Fraîcheur et rattachement : chaque entrée porte un restoration_id et un horodatage
(time.monotonic()). Un appel à begin_restore(restoration_id, checkpoint_id) invalide
les preuves de la restauration précédente. verify_integrity valide que les PVs
appartiennent à la restauration en cours via le restoration_id ET le checkpoint_id.
"""
from __future__ import annotations
import threading
import time

_lock = threading.Lock()
_store: dict[str, dict] = {}
_current_restoration_id: str = ""
_current_checkpoint_id: str = ""
_resets_done: bool = False


def begin_restore(restoration_id: str, checkpoint_id: str = "") -> None:
    """Démarre une nouvelle restauration : invalide les preuves antérieures.

    Doit être appelé au début de restore_checkpoint(), avant les resets.
    checkpoint_id : identifiant du checkpoint en cours de restauration.
    Les PVs externes ne seront acceptées qu'après mark_resets_done().
    """
    global _current_restoration_id, _current_checkpoint_id, _resets_done
    with _lock:
        _store.clear()
        _current_restoration_id = restoration_id
        _current_checkpoint_id = checkpoint_id
        _resets_done = False


def mark_resets_done() -> None:
    """Marque la phase de reset comme terminée.

    Doit être appelé après reset_target() et reset_waf() dans restore_checkpoint().
    Les PVs externes ne sont acceptées qu'après cet appel.
    """
    global _resets_done
    with _lock:
        _resets_done = True


def are_resets_done() -> bool:
    """Retourne True si la phase de reset de la restauration en cours est terminée."""
    with _lock:
        return _resets_done


def set_pv(pv_id: str, result: str, detail: str = "") -> None:
    """Enregistre un résultat PV externe (PASS ou FAIL), rattaché à la restauration courante."""
    with _lock:
        _store[pv_id] = {
            "result": result,
            "detail": detail,
            "ts": time.monotonic(),
            "restoration_id": _current_restoration_id,
            "checkpoint_id": _current_checkpoint_id,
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
                    "restoration_id": "", "checkpoint_id": ""}
        if restoration_id and entry.get("restoration_id", "") != restoration_id:
            return {"result": "FAIL",
                    "detail": "preuve rattachée à une autre restauration",
                    "ts": 0.0, "restoration_id": entry.get("restoration_id", ""),
                    "checkpoint_id": entry.get("checkpoint_id", "")}
        return dict(entry)


def get_current_restoration_id() -> str:
    """Retourne le restoration_id de la restauration en cours."""
    with _lock:
        return _current_restoration_id


def get_current_checkpoint_id() -> str:
    """Retourne le checkpoint_id de la restauration en cours."""
    with _lock:
        return _current_checkpoint_id


def clear() -> None:
    """Vide le store et réinitialise les IDs (utile pour les tests)."""
    global _current_restoration_id, _current_checkpoint_id, _resets_done
    with _lock:
        _store.clear()
        _current_restoration_id = ""
        _current_checkpoint_id = ""
        _resets_done = False
