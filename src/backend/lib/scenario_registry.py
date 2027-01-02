"""Registre déclaratif du corpus de scénarios WAF (F104).

Source de vérité unique : charge les fichiers YAML de docs/scenarios/ au démarrage,
valide chaque scénario via ScenarioModel, expose les vues runner et API.

Comportement en cas d'indisponibilité :
- Le backend démarre quand même.
- Les routes corpus-dépendantes (GET /api/scenarios, POST /api/campaigns/v2, GET /api/jobs)
  retournent 503 si get_registry() est appelé et que le corpus est indisponible.
- Les routes indépendantes (health, reports, benchmark, Rule Lab, HTTP Playground) ne sont
  pas affectées.

get_corpus_hash() :
- Priorité 1 : variable d'environnement SCENARIO_CORPUS_HASH si définie
  (utilisée par les tests et les environnements legacy).
- Priorité 2 : hash calculé depuis le registre chargé.
- Sinon : lève CorpusUnavailableError.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
from pathlib import Path
from typing import Optional

import yaml
from pydantic import ValidationError

logger = logging.getLogger(__name__)


class CorpusUnavailableError(Exception):
    """Levée quand le répertoire est absent ou le corpus invalide."""


class ScenarioRegistry:
    """Source de vérité unique du corpus, chargée une fois au démarrage."""

    def __init__(self, scenarios_dir: Path) -> None:
        self._scenarios: list[dict] = []
        self._runner_entries: list[dict] = []
        self._valid_ids: frozenset[str] = frozenset()
        self._corpus_hash: str = ""
        self._load(scenarios_dir)

    @property
    def valid_ids(self) -> frozenset[str]:
        return self._valid_ids

    def all_scenarios(self) -> list[dict]:
        """Vue ScenarioItem pour GET /api/scenarios."""
        return list(self._scenarios)

    def corpus_for_runner(self) -> list[dict]:
        """Vue HTTP pour GET /api/jobs."""
        return list(self._runner_entries)

    @property
    def corpus_hash(self) -> str:
        return self._corpus_hash

    # ── Chargement ─────────────────────────────────────────────────────────────

    def _load(self, d: Path) -> None:
        from scenario_validator.models import ScenarioModel

        if not d.is_dir():
            raise CorpusUnavailableError(f"Répertoire corpus introuvable : {d}")

        docs: list[ScenarioModel] = []
        for f in sorted(d.glob("WAF-*.yaml")):
            raw_text = f.read_text(encoding="utf-8")
            _check_no_duplicate_yaml_keys(raw_text, f.name)
            raw = yaml.safe_load(raw_text)
            try:
                scenario = ScenarioModel.model_validate(raw)
            except ValidationError as e:
                raise CorpusUnavailableError(f"Scénario invalide {f.name}: {e}") from e
            docs.append(scenario)

        if not docs:
            raise CorpusUnavailableError(f"Corpus vide : aucun WAF-*.yaml dans {d}")

        ids = [s.id for s in docs]
        duplicates = {i for i in ids if ids.count(i) > 1}
        if duplicates:
            raise CorpusUnavailableError(f"IDs dupliqués dans le corpus : {duplicates}")

        self._scenarios = [self._to_item(s) for s in docs]
        self._runner_entries = [self._to_runner_entry(s) for s in docs]
        self._valid_ids = frozenset(s.id for s in docs)
        self._corpus_hash = self._compute_hash(docs)

    def _to_item(self, s) -> dict:
        return {
            "id": s.id,
            "name": s.id,
            "classification": s.classification,
            "validated": True,
            "description": s.meta.title if s.meta else None,
            "capabilities_required": list(s.capabilities_required),
        }

    def _to_runner_entry(self, s) -> dict:
        req = s.request
        # Host retiré : le runner l'injecte depuis waf_vhost (F38)
        headers = {k: v for k, v in (req.headers or {}).items() if k.lower() != "host"}
        # body : request.body prioritaire, sinon fixture.content (BENIGN-005)
        body: Optional[str] = req.body
        if body is None and s.fixture is not None:
            if isinstance(s.fixture, dict):
                body = s.fixture.get("content")
            elif isinstance(s.fixture, str):
                body = s.fixture
        return {
            "id": s.id,
            "classification": s.classification,
            "method": req.method.upper(),
            "path": req.path,
            "headers": headers,
            "body": body,
        }

    def _compute_hash(self, docs: list) -> str:
        # Couvre id, version, contenu runner entries — détecte les bumps de version YAML
        canonical = json.dumps(
            sorted(
                [{"id": s.id, "version": s.version, **self._to_runner_entry(s)} for s in docs],
                key=lambda e: e["id"],
            ),
            sort_keys=True,
            separators=(",", ":"),
        )
        return "sha256:" + hashlib.sha256(canonical.encode()).hexdigest()


def _check_no_duplicate_yaml_keys(text: str, filename: str) -> None:
    """PyYAML écrase silencieusement les clés dupliquées — détection explicite."""
    seen: dict[str, int] = {}
    for lineno, line in enumerate(text.splitlines(), 1):
        m = re.match(r"^([a-zA-Z_][a-zA-Z0-9_]*):", line)
        if m:
            key = m.group(1)
            if key in seen:
                raise CorpusUnavailableError(
                    f"{filename}:{lineno} clé dupliquée '{key}' "
                    f"(première occurrence ligne {seen[key]})"
                )
            seen[key] = lineno


# ── Singleton ──────────────────────────────────────────────────────────────────

_registry: Optional[ScenarioRegistry] = None
_corpus_error: Optional[str] = None


def _init_registry(scenarios_dir: Optional[str] = None) -> None:
    """Initialise le registre depuis le répertoire YAML.

    Appelé dans le lifespan FastAPI. En cas d'erreur, le serveur démarre quand même :
    les routes corpus-dépendantes retournent 503.
    """
    global _registry, _corpus_error
    dir_path = scenarios_dir or os.environ.get(
        "SCENARIO_CORPUS_DIR", "/app/docs/scenarios"
    )
    d = Path(dir_path)
    try:
        _registry = ScenarioRegistry(d)
        _corpus_error = None
        logger.info(
            "Corpus chargé : %d scénarios, hash=%s",
            len(_registry.valid_ids),
            _registry.corpus_hash,
        )
    except CorpusUnavailableError as e:
        _registry = None
        _corpus_error = str(e)
        logger.error("Corpus indisponible : %s", e)
    except Exception as e:
        _registry = None
        _corpus_error = str(e)
        logger.error("Corpus indisponible (erreur inattendue) : %s", e)


def get_registry() -> ScenarioRegistry:
    """Retourne le registre initialisé ou lève CorpusUnavailableError."""
    if _registry is None:
        raise CorpusUnavailableError(_corpus_error or "Corpus non initialisé")
    return _registry


def get_corpus_hash() -> str:
    """Retourne le hash du corpus actif.

    Priorité 1 : SCENARIO_CORPUS_HASH env var (tests / legacy).
    Priorité 2 : registre chargé.
    Sinon : CorpusUnavailableError.
    """
    env_hash = os.environ.get("SCENARIO_CORPUS_HASH")
    if env_hash:
        return env_hash
    if _registry is not None:
        return _registry.corpus_hash
    raise CorpusUnavailableError(_corpus_error or "Corpus non initialisé")
