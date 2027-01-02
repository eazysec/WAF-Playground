from dataclasses import dataclass, field
from typing import Optional
import uuid
from datetime import datetime, timezone


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _uuid() -> str:
    return str(uuid.uuid4())


@dataclass
class Campaign:
    id: str = field(default_factory=_uuid)
    name: str = ""
    description: Optional[str] = None
    status: str = "draft"
    type: str = "technical"
    corpus_scenario_ids: Optional[str] = None  # JSON list of selected scenario IDs
    corpus_snapshot_json: Optional[str] = None  # F104 : snapshot runner figé à la création
    created_at: str = field(default_factory=_utcnow)
    updated_at: str = field(default_factory=_utcnow)


@dataclass
class Adapter:
    id: str = field(default_factory=_uuid)
    name: str = ""
    adapter_type: str = ""
    version: Optional[str] = None
    contract_version: str = ""
    is_active: bool = False
    switch_requested: bool = False
    switch_engaged: bool = False
    switch_requested_at: Optional[str] = None
    switch_failed: bool = False
    created_at: str = field(default_factory=_utcnow)
    updated_at: str = field(default_factory=_utcnow)


@dataclass
class WafInstance:
    id: str = field(default_factory=_uuid)
    adapter_id: str = ""
    name: str = ""
    container_name: Optional[str] = None
    internal_endpoint: Optional[str] = None
    status: str = "unknown"
    created_at: str = field(default_factory=_utcnow)
    updated_at: str = field(default_factory=_utcnow)


@dataclass
class Run:
    id: str = field(default_factory=_uuid)
    campaign_id: str = ""
    execution_path: Optional[str] = None
    adapter_type: str = ""
    status: str = "PENDING"
    execution_id: str = field(default_factory=_uuid)
    heartbeat_at: Optional[str] = None
    reserved_at: Optional[str] = None
    completed_at: Optional[str] = None
    created_at: str = field(default_factory=_utcnow)
    run_snapshot_id: Optional[str] = None
    experiment_id: Optional[str] = None
    experiment_order: Optional[int] = None
    target_mode: Optional[str] = None
    corpus_hash: Optional[str] = None
    hidden: bool = False


@dataclass
class RunSnapshot:
    id: str = field(default_factory=_uuid)
    run_id: str = ""
    adapter_type: str = ""
    adapter_version: Optional[str] = None
    crs_version: Optional[str] = None
    waf_image_digest: Optional[str] = None
    target_image_digest: Optional[str] = None
    scenario_corpus_hash: Optional[str] = None
    runtime_profile: Optional[str] = None
    config_data: Optional[str] = None
    target_mode: Optional[str] = None
    created_at: str = field(default_factory=_utcnow)


@dataclass
class Experiment:
    id: str = field(default_factory=_uuid)
    name: str = ""
    description: Optional[str] = None
    status: str = "PENDING"
    created_at: str = field(default_factory=_utcnow)
    updated_at: str = field(default_factory=_utcnow)


@dataclass
class ScenarioResult:
    id: str = field(default_factory=_uuid)
    run_id: str = ""
    scenario_id: str = ""
    execution_id: str = ""
    scenario_classification: Optional[str] = None
    waf_decision_observed: Optional[str] = None
    target_behavior_observed: Optional[str] = None
    observation_provenance: Optional[str] = None
    baseline_comparison: Optional[str] = None
    sequence_number: Optional[int] = None
    recorded_at: str = field(default_factory=_utcnow)


@dataclass
class ConfigurationSnapshot:
    id: str = field(default_factory=_uuid)
    waf_instance_id: str = ""
    snapshot_hash: str = ""
    config_data: str = ""
    paranoia_level: Optional[int] = None
    mode: Optional[str] = None
    exclusions: Optional[str] = None
    created_at: str = field(default_factory=_utcnow)
