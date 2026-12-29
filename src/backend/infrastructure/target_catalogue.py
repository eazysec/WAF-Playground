"""
Catalogue des applications cibles du Playground.

Charge targets.yml au démarrage et fournit une interface de lookup.
Le catalogue est chargé une seule fois (immuable pendant l'exécution).
Pour le rechargement : redémarrage du backend.
"""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import NamedTuple

try:
    import yaml
    _YAML_AVAILABLE = True
except ImportError:
    _YAML_AVAILABLE = False


_VALID_ID = re.compile(r'^[a-z0-9-]+$')
_VALID_VHOST = re.compile(r'^[a-z0-9-]+$')
_SHELL_META = re.compile(r'[`$;|&<>()\n\\]')


class TargetEntry(NamedTuple):
    id: str
    name: str
    waf_vhost: str
    waf_backend_url: str
    baseline_url: str
    tls_backend: bool
    image: str
    version: str
    default_path: str
    enabled: bool


class TargetCatalogue:
    def __init__(self, path: Path | None = None) -> None:
        if path is None:
            path = Path(os.environ.get("WAF_TARGETS_FILE", "targets.yml"))
        self._targets: dict[str, TargetEntry] = {}
        self._load(path)

    def _load(self, path: Path) -> None:
        if not path.exists():
            # Pas de catalogue : mode rétrocompatible (target default uniquement)
            self._targets = {}
            return
        if not _YAML_AVAILABLE:
            raise RuntimeError("PyYAML requis pour charger targets.yml")
        with path.open(encoding="utf-8") as f:
            data = yaml.safe_load(f)
        for entry in (data or {}).get("targets", []):
            t = self._validate(entry)
            self._targets[t.id] = t

    def _validate(self, raw: dict) -> TargetEntry:
        def require(key: str) -> str:
            v = raw.get(key)
            if not v or not isinstance(v, str):
                raise ValueError(
                    f"target[{raw.get('id', '?')}].{key} manquant ou invalide"
                )
            if _SHELL_META.search(v):
                raise ValueError(
                    f"target[{raw.get('id', '?')}].{key} contient un caractère interdit : {v!r}"
                )
            return v

        tid = require("id")
        if not _VALID_ID.match(tid):
            raise ValueError(f"id invalide : {tid!r} (attendu [a-z0-9-]+)")
        vhost = require("waf_vhost")
        if not _VALID_VHOST.match(vhost):
            raise ValueError(f"waf_vhost invalide : {vhost!r}")
        waf_backend = require("waf_backend_url")
        if not (waf_backend.startswith("http://") or waf_backend.startswith("https://")):
            raise ValueError(
                f"waf_backend_url doit commencer par http:// ou https://"
            )
        baseline = require("baseline_url")
        if not (baseline.startswith("http://") or baseline.startswith("https://")):
            raise ValueError(
                f"baseline_url doit commencer par http:// ou https://"
            )

        raw_path = str(raw.get("default_path", "/"))
        if not raw_path.startswith("/"):
            raise ValueError(
                f"target[{tid}].default_path doit commencer par '/' (reçu : {raw_path!r})"
            )
        if _SHELL_META.search(raw_path):
            raise ValueError(
                f"target[{tid}].default_path contient un caractère interdit : {raw_path!r}"
            )

        return TargetEntry(
            id=tid,
            name=str(raw.get("name", tid)),
            waf_vhost=vhost,
            waf_backend_url=waf_backend,
            baseline_url=baseline,
            tls_backend=bool(raw.get("tls_backend", True)),
            image=str(raw.get("image", "")),
            version=str(raw.get("version", "")),
            default_path=raw_path,
            enabled=bool(raw.get("enabled", False)),
        )

    def get(self, target_id: str) -> TargetEntry | None:
        return self._targets.get(target_id)

    def list_enabled(self) -> list[TargetEntry]:
        return [t for t in self._targets.values() if t.enabled]

    def list_all(self) -> list[TargetEntry]:
        """Toutes les targets déclarées, indépendamment de enabled."""
        return list(self._targets.values())

    def allowed_baseline_urls(self) -> set[str]:
        return {t.baseline_url for t in self._targets.values() if t.enabled}
