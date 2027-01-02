"""Module partagé de lecture et d'interprétation de l'état du watchdog.

Lit le fichier watchdog-state.json produit par watchdog-guest.py.
Ne prend aucune décision applicative — chaque consommateur garde ses propres responsabilités.
"""
from __future__ import annotations

import calendar
import json
import os
import pathlib
import time
from dataclasses import dataclass
from typing import Optional

# Chemin du fichier watchdog (configurable via env pour les tests)
WATCHDOG_STATE_FILE = pathlib.Path(
    os.environ.get("WATCHDOG_STATE_FILE", "/run/waf-watchdog-state.json")
)

# Seuil de péremption : si le heartbeat est plus vieux que N secondes, état = STALE
STALE_THRESHOLD_S: int = 180

# États valides produits par le watchdog (+ états synthétiques STALE/UNKNOWN)
VALID_STATES = frozenset({"HEALTHY", "DEGRADED", "FAILED", "STALE", "UNKNOWN"})


@dataclass(frozen=True)
class WatchdogState:
    """Représentation de l'état publié par le watchdog.

    `state` : état courant ("HEALTHY"|"DEGRADED"|"FAILED"|"STALE"|"UNKNOWN")
    `heartbeat_at` : timestamp ISO du dernier heartbeat, ou None
    `actions_taken` : liste des actions prises par le watchdog lors du dernier cycle
    `controls` : résultats des contrôles GV (dict name→"PASS"|"FAIL"|"UNKNOWN")
    `updated_at` : timestamp ISO de la dernière mise à jour du fichier, ou None

    `is_fresh` est une propriété calculée depuis `state` — jamais incohérente.
    """

    state: str
    heartbeat_at: Optional[str]
    actions_taken: list
    controls: dict
    updated_at: Optional[str]

    @property
    def is_fresh(self) -> bool:
        """True si l'état est suffisamment récent pour être exploitable."""
        return self.state in ("HEALTHY", "DEGRADED", "FAILED")


def read_watchdog_state(
    state_file: Optional[pathlib.Path] = None,
    stale_threshold_s: int = STALE_THRESHOLD_S,
) -> Optional[WatchdogState]:
    """Lit et interprète l'état du watchdog.

    Retourne None si le fichier est absent (watchdog non configuré).
    Retourne WatchdogState(state="UNKNOWN") si le fichier est illisible/corrompu.
    Retourne WatchdogState(state="STALE") si le heartbeat est périmé.
    Retourne WatchdogState avec l'état réel sinon.

    Args:
        state_file: chemin alternatif (tests). Utilise WATCHDOG_STATE_FILE par défaut.
        stale_threshold_s: seuil de péremption en secondes. Ne modifier qu'avec justification.
    """
    path = state_file or WATCHDOG_STATE_FILE

    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except (PermissionError, OSError):
        return WatchdogState(
            state="UNKNOWN",
            heartbeat_at=None,
            actions_taken=["Fichier watchdog illisible"],
            controls={},
            updated_at=None,
        )

    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return WatchdogState(
            state="UNKNOWN",
            heartbeat_at=None,
            actions_taken=["Fichier watchdog corrompu (JSON invalide)"],
            controls={},
            updated_at=None,
        )

    if not isinstance(data, dict):
        return WatchdogState(
            state="UNKNOWN",
            heartbeat_at=None,
            actions_taken=["Fichier watchdog corrompu (structure invalide)"],
            controls={},
            updated_at=None,
        )

    heartbeat_at = (
        data.get("heartbeat_at")
        if isinstance(data.get("heartbeat_at"), str)
        else None
    )

    # Détection de péremption : basée sur heartbeat_at, indépendamment du cycle de contrôle.
    if heartbeat_at:
        try:
            # calendar.timegm interprète le tuple comme UTC, contrairement à time.mktime
            # qui utilise le fuseau horaire local — essentiel pour les timestamps ISO avec Z.
            ts = calendar.timegm(time.strptime(heartbeat_at, "%Y-%m-%dT%H:%M:%SZ"))
            if time.time() - ts > stale_threshold_s:
                return WatchdogState(
                    state="STALE",
                    heartbeat_at=heartbeat_at,
                    actions_taken=["Heartbeat périmé"],
                    controls={},
                    updated_at=(
                        data.get("updated_at")
                        if isinstance(data.get("updated_at"), str)
                        else None
                    ),
                )
        except (ValueError, OverflowError):
            pass

    raw_state = data.get("state", "UNKNOWN")
    state = raw_state if raw_state in VALID_STATES else "UNKNOWN"

    controls = data.get("controls", {})
    if not isinstance(controls, dict):
        controls = {}
    # Normalise les valeurs — seules "PASS", "FAIL", "UNKNOWN" sont valides
    controls = {
        k: v if v in ("PASS", "FAIL", "UNKNOWN") else "UNKNOWN"
        for k, v in controls.items()
        if isinstance(k, str) and isinstance(v, str)
    }

    actions_taken = data.get("actions_taken", [])
    if not isinstance(actions_taken, list):
        actions_taken = []
    actions_taken = [str(a) for a in actions_taken if isinstance(a, str)]

    updated_at = (
        data.get("updated_at") if isinstance(data.get("updated_at"), str) else None
    )

    return WatchdogState(
        state=state,
        heartbeat_at=heartbeat_at,
        actions_taken=actions_taken,
        controls=controls,
        updated_at=updated_at,
    )
