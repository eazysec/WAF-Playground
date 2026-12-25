"""Schemas Pydantic — LabCheckpoint + resets."""
from __future__ import annotations

from typing import Optional
from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class _Base(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class CheckpointCreate(_Base):
    name: str
    description: Optional[str] = None
    role: str = "user"
    target_mode: str
    target_config_snapshot: str
    target_image_digest: str
    scenario_corpus_hash: str
    waf_image_digest: Optional[str] = None
    configuration_snapshot_id: Optional[str] = None


class CheckpointResponse(_Base):
    id: str
    name: str
    description: Optional[str]
    role: str
    protected: bool
    configuration_snapshot_id: Optional[str]
    target_mode: str
    target_config_snapshot: str
    target_image_digest: str
    scenario_corpus_hash: str
    waf_image_digest: Optional[str] = None
    created_at: str


class ResetLabRequest(_Base):
    confirmation_token: str
    checkpoint_id: Optional[str] = None


class ResetWafRequest(_Base):
    checkpoint_id: Optional[str] = None


class RestorationStatusResponse(_Base):
    restoration_id: str = ""
    checkpoint_id: str = ""


class ResetStatusResponse(_Base):
    status: str           # 'idle' | 'healthy'
    active_runs: int


class RestoreResponse(_Base):
    ok: bool
    checkpoint_id: str
    target: dict
    waf: dict
