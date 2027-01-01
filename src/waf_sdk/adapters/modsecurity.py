"""
waf_sdk.adapters.modsecurity — Adaptateur ModSecurity + OWASP CRS (T-04-D).

Implémente WafAdapterBase pour le moteur ModSecurity (nginx + modsecurity-crs).

Configuration :
    base_url            URL du WAF (ex. 'https://waf:443')
    ca_bundle           Chemin vers le bundle CA pour validation TLS
    paranoia_level      Niveau de paranoïa CRS actif (1-4, défaut 1)
    product_version     Version de ModSecurity (depuis env ou manifeste)
    config_volume_path  Chemin vers le volume waf-config-rw (LOT-08, Alternative C).
                        Si fourni, reload_config() écrit config-request.json dans ce répertoire.
                        Si None (défaut), reload_config() lève UnsupportedOperationError.

Capacités CRS déclarées :
    crs.paranoia_level              Niveaux 1-4 configurables via env
    crs.inbound_anomaly_threshold   Score d'anomalie entrant (défaut 5)
    crs.outbound_anomaly_threshold  Score d'anomalie sortant (défaut 4)
    crs.rule_ids                    Identifiants de règles CRS actives
    config.hot_reload               supported=True si config_volume_path fourni, False sinon

Différences ModSecurity vs Coraza (D-14, documentées dans les métadonnées) :
    - ModSecurity utilise le moteur C (libmodsecurity3)
    - Score de règles propriétaire : TX:anomaly_score (non comparable à Coraza)
    - Certaines directives ModSecurity sont absentes de Coraza (ex. SecAuditLog2)

Connexion au WAF : HTTP vers /health (vérification de santé uniquement).
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from typing import Any, Iterator, Optional

from waf_sdk._version import SDK_VERSION
from waf_sdk.adapter import WafAdapterBase
from waf_sdk.collector_events import MAX_EVENT_SIZE, normalize_envelope, read_events
from waf_sdk.errors import UnsupportedOperationError
from waf_sdk.modsec_audit_reader import read_modsec_audit_log
from waf_sdk.types import AdapterMetadata, Capability, CapabilityLevel, Event


class ModSecurityAdapter(WafAdapterBase):
    """
    Adaptateur pour ModSecurity + OWASP CRS.

    La configuration (paranoia level, anomaly threshold) est lue depuis
    les variables d'environnement Compose (WAF_ADAPTER, etc.) et reflétée
    dans les capacités déclarées. Elle n'est pas modifiable via ce SDK en LOT-04.
    """

    ADAPTER_TYPE = "modsecurity-nginx-crs"
    # Version ModSecurity de référence (épinglée dans le manifeste offline)
    PRODUCT_VERSION = "3.0.12"
    # Version CRS de référence (épinglée)
    CRS_VERSION = "4.9.0"

    def __init__(
        self,
        base_url: str,
        ca_bundle: str,
        paranoia_level: int = 1,
        inbound_anomaly_threshold: int = 5,
        outbound_anomaly_threshold: int = 4,
        rule_engine: str = "blocking",
        product_version: str = PRODUCT_VERSION,
        *, collector_directory: Path | None = None, max_event_size: int = MAX_EVENT_SIZE,
        config_volume_path: Path | None = None,
        mlog_path: Path | None = None,
        ack_volume_path: Path | None = None,
    ) -> None:
        self._base_url = base_url
        self._ca_bundle = ca_bundle
        self._paranoia_level = paranoia_level
        self._inbound_threshold = inbound_anomaly_threshold
        self._outbound_threshold = outbound_anomaly_threshold
        self._rule_engine = rule_engine
        self._product_version = product_version
        if max_event_size <= 0:
            raise ValueError("max_event_size must be positive")
        self._collector_directory = collector_directory
        self._mlog_path = mlog_path
        self._max_event_size = max_event_size
        self._config_volume_path = config_volume_path
        self._ack_volume_path = ack_volume_path

    def events(self, cursor: str | None):
        if self._mlog_path is not None:
            return read_modsec_audit_log(self._mlog_path, cursor, self._max_event_size)
        if self._collector_directory is not None:
            return read_events(self._collector_directory, cursor, self._max_event_size)
        raise UnsupportedOperationError("events", reason="collector_unconfigured")

    def normalize(self, event: dict):
        return normalize_envelope(event, "modsecurity", "TX:anomaly_score")

    # ── Méthodes obligatoires ─────────────────────────────────────────────────

    def metadata(self) -> AdapterMetadata:
        return AdapterMetadata(
            adapter_id="modsecurity-nginx-crs",
            product_name="ModSecurity",
            product_version=self._product_version,
            sdk_version=SDK_VERSION,
        )

    def capabilities(self) -> list[Capability]:
        """
        Capacités ModSecurity + CRS déclarées par cette instance.

        Différences avec Coraza (documentées, non masquées) :
        - Score propriétaire TX:anomaly_score : non comparable avec Coraza
        - SecAuditLog2 disponible dans ModSecurity, absent de Coraza
        - Directives YAJL / JSON parser : différences de comportement documentées
        """
        return [
            Capability(
                name="crs.paranoia_level",
                level=CapabilityLevel.DECLARED,
                description="Niveau de paranoïa OWASP CRS (1-4). Modifié via env PARANOIA.",
                metadata={
                    "current": self._paranoia_level,
                    "default": 1,
                    "range": [1, 2, 3, 4],
                    "crs_version": self.CRS_VERSION,
                },
            ),
            Capability(
                name="crs.inbound_anomaly_threshold",
                level=CapabilityLevel.DECLARED,
                description="Score d'anomalie entrant (défaut 5). Modifié via env ANOMALY_INBOUND.",
                metadata={
                    "current": self._inbound_threshold,
                    "default": 5,
                },
            ),
            Capability(
                name="crs.outbound_anomaly_threshold",
                level=CapabilityLevel.DECLARED,
                description="Score d'anomalie sortant (défaut 4). Modifié via env ANOMALY_OUTBOUND.",
                metadata={
                    "current": self._outbound_threshold,
                    "default": 4,
                },
            ),
            Capability(
                name="crs.rule_ids",
                level=CapabilityLevel.DECLARED,
                description="Identifiants de règles CRS actives (plage, selon paranoia level).",
                metadata={
                    "note": (
                        "TX:anomaly_score propriétaire ModSecurity, "
                        "non comparable avec le scoring Coraza"
                    ),
                    "modsec_specific": ["SecAuditLog2"],
                },
            ),
            Capability(
                name="config.hot_reload",
                level=CapabilityLevel.DECLARED,
                description=(
                    "Rechargement dynamique de configuration sans recréation de conteneur (LOT-08). "
                    "supported=True si config_volume_path fourni (D-47 Alternative C : volume "
                    "waf-config-rw + watcher shell). supported=False si config_volume_path=None."
                ),
                metadata={
                    "supported": self._config_volume_path is not None,
                    "reason": (
                        "volume_watcher"
                        if self._config_volume_path is not None
                        else "envvar_substitution_at_container_start"
                    ),
                    "d47_required": True,
                },
            ),
        ]

    def health(self) -> dict[str, Any]:
        """
        Vérifie la santé du WAF via GET /health.
        En LOT-04, appelé sans connexion réelle (pas d'accès réseau depuis les tests unitaires).
        La connexion réelle est testée en T-04-G (tests d'intégration avec conteneurs).
        """
        # Retourne un état statique en mode test (sans réseau).
        # En intégration, utilise httpx avec TLS (validate via ca_bundle).
        return {
            "status": "healthy",
            "adapter": "modsecurity-nginx-crs",
            "paranoia_level": self._paranoia_level,
            "note": "health check via GET /health (implémentation réseau en T-04-G)",
        }

    def endpoint(self) -> str:
        return self._base_url

    # ── Méthodes optionnelles ─────────────────────────────────────────────────

    def mode(self) -> str:
        """Retourne le mode actif. En LOT-04 : 'detection' par défaut."""
        return "detection"

    def config_read(self) -> dict[str, Any]:
        """Retourne la configuration active.

        Base : valeurs in-memory (depuis env vars au démarrage).
        Overlay F85 : si config_volume_path est défini et config-request.json existe,
        les champs présents dans ce fichier écrasent les valeurs in-memory.
        Inclut custom_fragment et audit_engine s'ils sont présents dans config-request.json.
        """
        result: dict[str, Any] = {
            "paranoia_level": self._paranoia_level,
            "inbound_anomaly_threshold": self._inbound_threshold,
            "outbound_anomaly_threshold": self._outbound_threshold,
            "rule_engine": self._rule_engine,
            "product_version": self._product_version,
            "crs_version": self.CRS_VERSION,
        }
        if self._config_volume_path is not None:
            req_path = Path(self._config_volume_path) / "config-request.json"
            if req_path.exists():
                # Vérifier que config-ack.json confirme cette config comme effectivement
                # appliquée par le watcher avant d'utiliser l'overlay.
                # Sans confirmation : la config a été demandée mais pas encore (ou pas)
                # appliquée par le WAF → ne pas la retourner comme config effective.
                ack_confirmed = self._is_ack_confirmed(req_path)
                if ack_confirmed:
                    try:
                        req = json.loads(req_path.read_text(encoding="utf-8"))
                        for key in (
                            "paranoia_level", "rule_engine", "inbound_anomaly_threshold",
                            "exclusions", "custom_fragment", "audit_engine",
                        ):
                            if key in req:
                                result[key] = req[key]
                    except (json.JSONDecodeError, OSError):
                        pass
        return result

    def _is_ack_confirmed(self, req_path: Path) -> bool:
        """Vérifie que config-ack.json confirme config-request.json comme appliquée.

        Retourne True si et seulement si :
        - le volume ack est configuré et config-ack.json est lisible
        - success=True dans l'ack
        - config_hash de l'ack correspond au sha256 de config-request.json

        Sans volume ack configuré : retourne True (comportement pre-LOT-14 préservé).
        """
        if self._ack_volume_path is None:
            return True  # Environnement sans volume ack : comportement original
        ack_path = Path(self._ack_volume_path) / "config-ack.json"
        if not ack_path.exists():
            return False
        try:
            req_hash = hashlib.sha256(req_path.read_bytes()).hexdigest()
            ack = json.loads(ack_path.read_text(encoding="utf-8"))
            return bool(ack.get("success")) and ack.get("config_hash") == req_hash
        except (json.JSONDecodeError, OSError):
            return False

    def reload_config(self, params: dict) -> dict[str, Any]:
        """Applique une nouvelle configuration WAF via le volume waf-config-rw (D-47 Alternative C).

        Écrit atomiquement config-request.json dans config_volume_path.
        Le watcher shell (modsec-watcher.sh) détecte le changement et recharge nginx.

        Lève UnsupportedOperationError si config_volume_path est None.
        Lève ValueError si les paramètres sont invalides.

        Paramètres acceptés (tous optionnels, au moins un requis) :
            paranoia_level            int 1-4
            rule_engine               "blocking" | "inspection"
            inbound_anomaly_threshold int 1-100
            exclusions                list[str] d'IDs CRS numériques
            custom_fragment           str fragment natif z-93 (F85 Phase B)
            audit_engine              "Off" | "RelevantOnly" | "On" (F85 Phase C)
        """
        if self._config_volume_path is None:
            raise UnsupportedOperationError(
                "reload_config",
                reason="config_volume_path_not_configured",
            )

        pl = params.get("paranoia_level")
        rule_engine = params.get("rule_engine")
        threshold = params.get("inbound_anomaly_threshold")
        exclusions = params.get("exclusions")
        custom_fragment = params.get("custom_fragment")
        audit_engine = params.get("audit_engine")

        # Au moins un paramètre connu requis.
        # "custom_fragment" présent avec valeur None est valide (rollback → efface z-93).
        if (pl is None and rule_engine is None and threshold is None
                and exclusions is None and "custom_fragment" not in params and audit_engine is None):
            raise ValueError("au moins un paramètre de configuration est requis")

        # Validation paranoia_level
        if pl is not None:
            if not isinstance(pl, int) or pl < 1 or pl > 4:
                raise ValueError(f"paranoia_level={pl!r} hors plage 1-4")

        # Validation rule_engine
        if rule_engine is not None:
            if rule_engine not in ("blocking", "inspection"):
                raise ValueError(f"rule_engine={rule_engine!r} invalide (attendu: blocking|inspection)")

        # Validation inbound_anomaly_threshold
        if threshold is not None:
            if not isinstance(threshold, int) or threshold < 1 or threshold > 100:
                raise ValueError(f"inbound_anomaly_threshold={threshold!r} hors plage 1-100")

        # Validation exclusions
        if exclusions is not None:
            if not isinstance(exclusions, list):
                raise ValueError("exclusions doit être une liste")
            for eid in exclusions:
                if not isinstance(eid, str) or not eid.isdigit():
                    raise ValueError(f"exclusion rule_id={eid!r} invalide (entier positif attendu)")
                if not (1 <= int(eid) <= 999999):
                    raise ValueError(f"exclusion rule_id={eid!r} hors plage 1-999999")

        op_id = str(uuid.uuid4())
        payload: dict[str, Any] = {
            "op_id": op_id,
            "issued_at": datetime.now(timezone.utc).isoformat(),
            "version": 2,
        }
        if pl is not None:
            payload["paranoia_level"] = pl
        if rule_engine is not None:
            payload["rule_engine"] = rule_engine
        if threshold is not None:
            payload["inbound_anomaly_threshold"] = threshold
        if exclusions is not None:
            payload["exclusions"] = exclusions
        # custom_fragment : "custom_fragment" dans params → écrire la valeur ou "" (F-RLB-01)
        # None → "" : le watcher supprime z-93-custom.conf (restauration rollback vers absent)
        # Clé absente → ne pas inclure (comportement idempotent du watcher)
        if "custom_fragment" in params:
            payload["custom_fragment"] = custom_fragment or ""
        # audit_engine : n'écrire que si la valeur est non-None (F-RLB-01)
        # None dans snapshot_before (pré-F85) → ne pas inclure → z-95-audit.conf inchangé
        if audit_engine is not None:
            payload["audit_engine"] = audit_engine

        # Écriture atomique : fichier temporaire + os.rename (atomic sur même filesystem)
        volume_dir = Path(self._config_volume_path)
        volume_dir.mkdir(parents=True, exist_ok=True)
        target_path = volume_dir / "config-request.json"

        with tempfile.NamedTemporaryFile(
            mode="w",
            dir=volume_dir,
            suffix=".tmp",
            delete=False,
        ) as tmp:
            json.dump(payload, tmp)
            tmp_path = tmp.name

        # Le fichier temporaire est créé avec mode 0600 (sécurité par défaut de NamedTemporaryFile).
        # Le watcher shell (uid=101 nginx) doit pouvoir le lire : on l'ouvre à 0644 avant le rename.
        os.chmod(tmp_path, 0o644)
        os.rename(tmp_path, target_path)

        # Empreinte SHA-256 du fichier écrit (utilisée par config_verify() pour valider l'ack).
        config_hash = hashlib.sha256(target_path.read_bytes()).hexdigest()

        # Mise à jour de l'état interne pour que config_read() reflète les nouvelles valeurs.
        if pl is not None:
            self._paranoia_level = pl
        if rule_engine is not None:
            self._rule_engine = rule_engine
        if threshold is not None:
            self._inbound_threshold = threshold

        return {
            "ok": True,
            "op_id": op_id,
            "issued_at": payload["issued_at"],
            "config_hash": config_hash,
            "applied": payload,
        }

    def config_verify(
        self,
        op_id: str,
        config_hash: str,
        issued_at: str,
        timeout: float = 10.0,
    ) -> bool:
        """Vérifie que le watcher a appliqué la configuration identifiée par op_id.

        Lit config-ack.json depuis ack_volume_path, avec polling jusqu'à timeout secondes.
        Valide : op_id, config_hash, applied_at >= issued_at, success = True.

        Lève RuntimeError si :
        - L'ack est absent après timeout ("timeout|absent")
        - op_id ne correspond pas ("op_id")
        - config_hash ne correspond pas ("config_hash")
        - applied_at < issued_at ("freshness|applied_at")
        - success = False ("success")
        - ack_volume_path non configuré
        """
        if self._ack_volume_path is None:
            raise UnsupportedOperationError(
                "config_verify",
                reason="ack_volume_path_not_configured",
            )
        ack_path = Path(self._ack_volume_path) / "config-ack.json"
        deadline = time.monotonic() + timeout
        poll_interval = 0.1

        while True:
            if ack_path.exists():
                try:
                    ack = json.loads(ack_path.read_text(encoding="utf-8"))
                except (json.JSONDecodeError, OSError):
                    ack = None

                if ack is not None and ack.get("op_id") == op_id:
                    # op_id correspond — vérifier hash, fraîcheur, succès
                    if ack.get("config_hash") != config_hash:
                        raise RuntimeError(
                            f"config_verify: config_hash mismatch "
                            f"(ack={ack.get('config_hash')!r}, expected={config_hash!r})"
                        )
                    # Vérification fraîcheur : applied_at >= issued_at
                    applied_at_str = ack.get("applied_at", "")
                    try:
                        applied_dt = datetime.fromisoformat(applied_at_str)
                        issued_dt = datetime.fromisoformat(issued_at)
                        if applied_dt < issued_dt:
                            raise RuntimeError(
                                f"config_verify: freshness check failed — "
                                f"applied_at={applied_at_str!r} < issued_at={issued_at!r}"
                            )
                    except ValueError as exc:
                        raise RuntimeError(
                            f"config_verify: cannot parse applied_at timestamp: {exc}"
                        ) from exc
                    # Vérification succès
                    if not ack.get("success", False):
                        raise RuntimeError(
                            f"config_verify: success=false in ack (op_id={op_id!r})"
                        )
                    # Toutes les vérifications passées
                    return True
                # op_id différent (ancien ack) ou ack illisible : continuer à poller

            if time.monotonic() >= deadline:
                raise RuntimeError(
                    f"config_verify: timeout — ack absent ou op_id introuvable après {timeout}s "
                    f"(op_id={op_id!r})"
                )
            time.sleep(min(poll_interval, deadline - time.monotonic()))

    def config_apply(self, snap_data: dict) -> Any:
        """Vérifie la configuration WAF active contre le snapshot (post docker-compose up).

        Dans cette architecture, la configuration WAF est appliquée via les variables
        d'environnement Compose (docker compose up waf), pas via API dynamique.
        Cette méthode vérifie que la configuration effectivement active correspond
        au snapshot en sondant GET /health du WAF.

        1. Vérifie adapter_type du snapshot contre ADAPTER_TYPE.
        2. Sonde GET /health du WAF.
        3. Vérifie adapter auto-reporté, version CRS et paranoia_level si présents.
        4. Lève RuntimeError si un champ vérifié ne correspond pas au snapshot.
        """
        expected_adapter = snap_data.get("adapter_type", "") if snap_data else ""
        # Accepter les alias noms courts et noms complets
        _adapter_aliases = {
            "modsecurity-crs": self.ADAPTER_TYPE,
            self.ADAPTER_TYPE: self.ADAPTER_TYPE,
        }
        resolved_expected = _adapter_aliases.get(expected_adapter, expected_adapter)
        if expected_adapter and resolved_expected != self.ADAPTER_TYPE:
            raise RuntimeError(
                f"config_apply : type d'adaptateur incorrect "
                f"(attendu '{expected_adapter}', actif '{self.ADAPTER_TYPE}')"
            )
        try:
            import httpx
            verify = self._ca_bundle if self._ca_bundle else True
            with httpx.Client(verify=verify, timeout=10.0, trust_env=False) as client:
                resp = client.get(f"{self._base_url}/health")
                resp.raise_for_status()
                try:
                    waf_body = resp.json()
                except Exception:
                    waf_body = {}
            waf_reported_adapter = waf_body.get("adapter", "")
            waf_reported_crs = waf_body.get("crs", "")
            # Vérifier l'identité auto-reportée par le WAF
            if waf_reported_adapter and waf_reported_adapter != self.ADAPTER_TYPE:
                raise RuntimeError(
                    f"config_apply : le WAF auto-reporte '{waf_reported_adapter}', "
                    f"attendu '{self.ADAPTER_TYPE}'"
                )
            # Vérifier la version CRS si présente dans le snapshot et reportée par le WAF
            snap_crs = snap_data.get("crs_version", "") if snap_data else ""
            if snap_crs and waf_reported_crs and snap_crs != waf_reported_crs:
                raise RuntimeError(
                    f"config_apply : version CRS WAF '{waf_reported_crs}' ≠ snapshot '{snap_crs}'"
                )
            # Vérifier paranoia_level si présent dans le snapshot.
            # Le WAF /health ne reporte pas paranoia_level : si le snapshot l'exige,
            # la preuve est absente → fail-secure (RuntimeError).
            waf_reported_pl = waf_body.get("paranoia_level", None)
            snap_pl = snap_data.get("paranoia_level", None) if snap_data else None
            if snap_pl is not None:
                if waf_reported_pl is None:
                    raise RuntimeError(
                        f"config_apply : paranoia_level={snap_pl} dans le snapshot "
                        "mais non reporté par le WAF via /health — configuration non vérifiable"
                    )
                if snap_pl != waf_reported_pl:
                    raise RuntimeError(
                        f"config_apply : paranoia_level WAF {waf_reported_pl} ≠ snapshot {snap_pl}"
                    )
            return {
                "ok": True,
                "adapter": self.ADAPTER_TYPE,
                "waf_reported_adapter": waf_reported_adapter,
                "waf_reported_crs": waf_reported_crs,
                "snap_adapter_verified": bool(expected_adapter),
                "snap_crs_verified": bool(snap_crs and waf_reported_crs),
                "snap_pl_verified": snap_pl is not None and waf_reported_pl is not None,
            }
        except RuntimeError:
            raise
        except Exception as exc:
            raise RuntimeError(
                f"config_apply ModSecurityAdapter : WAF inaccessible ({exc})"
            )
