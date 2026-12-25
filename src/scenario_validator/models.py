"""
Modèles Pydantic pour les scénarios WAF.
Schéma strict : extra='forbid', toutes les valeurs énumérées.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Literal, Optional, Union

from pydantic import BaseModel, Field, field_validator, model_validator

# Regex pour l'identifiant stable de scénario
_ID_PATTERN = re.compile(r"^WAF-[A-Z]+-[0-9]+$")

# Patterns interdits dans les fixtures (code exécutable)
_FORBIDDEN_FIXTURE_PATTERNS = [
    "exec(",
    "eval(",
    "__import__",
    "subprocess.",
    "os.system(",
]

ResultEnum = Literal[
    "detected",
    "blocked",
    "allowed",
    "unknown",
    "not_applicable",
    "unsupported",
]

SignalEnum = Literal["log", "block", "none", "unknown"]

ClassificationEnum = Literal["malicious", "benign", "ambiguous"]


class WafBehaviorProfile(BaseModel):
    model_config = {"extra": "forbid"}

    result: ResultEnum
    signal: Optional[SignalEnum] = None


class RequestModel(BaseModel):
    model_config = {"extra": "forbid"}

    method: str
    path: str
    headers: Optional[Dict[str, str]] = None
    body: Optional[str] = None

    @field_validator("method")
    @classmethod
    def method_not_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("request.method ne peut pas être vide")
        return v

    @field_validator("path")
    @classmethod
    def path_must_be_relative(cls, v: str) -> str:
        if "://" in v:
            raise ValueError(
                f"request.path ne doit pas contenir de schéma réseau : {v!r}"
            )
        if not v.startswith("/"):
            raise ValueError(
                f"request.path doit commencer par '/' : {v!r}"
            )
        return v


class MetaModel(BaseModel):
    model_config = {"extra": "forbid"}

    title: Optional[str] = None
    description: Optional[str] = None


def _check_fixture_values(value: Any, path: str = "fixture") -> None:
    """Parcourt récursivement fixture et lève ValueError si du code exécutable est trouvé."""
    if isinstance(value, str):
        for pattern in _FORBIDDEN_FIXTURE_PATTERNS:
            if pattern in value:
                raise ValueError(
                    f"fixture contient un pattern interdit {pattern!r} dans {path}"
                )
    elif isinstance(value, dict):
        for k, v in value.items():
            _check_fixture_values(v, path=f"{path}.{k}")
    elif isinstance(value, list):
        for i, item in enumerate(value):
            _check_fixture_values(item, path=f"{path}[{i}]")


class ScenarioModel(BaseModel):
    model_config = {"extra": "forbid"}

    id: str
    version: str
    category: str
    classification: ClassificationEnum
    capabilities_required: List[str] = Field(default_factory=list)
    request: RequestModel
    expected_waf_behavior: Dict[str, WafBehaviorProfile]

    # Optionnels
    owasp_top10: Optional[str] = None
    cwe: Optional[str] = None
    difficulty: Optional[int] = None
    meta: Optional[MetaModel] = None
    objective: Optional[str] = None
    preconditions: Optional[List[Any]] = None
    fixture: Optional[Any] = None
    expected_backend_behavior: Optional[str] = None
    notes: Optional[str] = None

    @field_validator("id")
    @classmethod
    def id_format(cls, v: str) -> str:
        if not _ID_PATTERN.match(v):
            raise ValueError(
                f"id doit respecter le format WAF-[A-Z]+-[0-9]+ : {v!r}"
            )
        return v

    @field_validator("category")
    @classmethod
    def category_not_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("category ne peut pas être vide")
        return v

    @field_validator("difficulty")
    @classmethod
    def difficulty_range(cls, v: Optional[int]) -> Optional[int]:
        if v is not None and not (1 <= v <= 5):
            raise ValueError(f"difficulty doit être entre 1 et 5 : {v}")
        return v

    @model_validator(mode="after")
    def validate_fixture(self) -> "ScenarioModel":
        if self.fixture is not None:
            _check_fixture_values(self.fixture)
        return self
