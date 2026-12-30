from pydantic import BaseModel, ConfigDict, Field, model_validator
from pydantic.alias_generators import to_camel
from typing import Optional, Literal


class _Base(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


# ── Runs ────────────────────────────────────────────────────────────────────

class RunResponse(_Base):
    id: str
    campaign_id: str
    execution_path: Optional[str]
    adapter_type: str
    status: str
    execution_id: str
    heartbeat_at: Optional[str]
    reserved_at: Optional[str]
    completed_at: Optional[str]
    created_at: str
    run_snapshot_id: Optional[str]
    experiment_id: Optional[str]
    experiment_order: Optional[int]
    target_mode: Optional[str] = None


class RunSnapshotResponse(_Base):
    id: str
    run_id: str
    adapter_type: str
    adapter_version: Optional[str]
    crs_version: Optional[str]
    waf_image_digest: Optional[str]
    target_image_digest: Optional[str]
    scenario_corpus_hash: Optional[str]
    runtime_profile: Optional[str]
    config_data: Optional[str]
    target_mode: Optional[str] = None
    created_at: str


# ── Campaigns (LOT-05 extensions) ───────────────────────────────────────────

class CampaignCreateV2(_Base):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=False, extra="forbid")
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    scenario_ids: list[str] = Field(default_factory=list)
    type: Literal["technical", "pedagogical"] = "technical"


class CampaignRunsResponse(_Base):
    id: str
    name: str
    description: Optional[str]
    status: str
    created_at: str
    updated_at: str


class ScenarioResultIn(_Base):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=False, extra="forbid")
    scenario_id: str
    execution_id: str
    scenario_classification: Optional[str] = None
    waf_decision_observed: Optional[str] = None
    target_behavior_observed: Optional[str] = None
    observation_provenance: Optional[str] = None
    baseline_comparison: Optional[str] = None
    sequence_number: Optional[int] = None


class ScenarioResultResponse(_Base):
    id: str
    run_id: str
    scenario_id: str
    execution_id: str
    scenario_classification: Optional[str]
    waf_decision_observed: Optional[str]
    target_behavior_observed: Optional[str]
    observation_provenance: Optional[str]
    baseline_comparison: Optional[str]
    sequence_number: Optional[int]
    recorded_at: str


class ScenarioResultsPage(_Base):
    items: list[ScenarioResultResponse]
    total: int
    page: int
    page_size: int


# ── Experiments ─────────────────────────────────────────────────────────────

class RunSpec(_Base):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=False, extra="forbid")
    adapter_type: Optional[Literal["modsecurity-crs", "coraza-crs", "no-waf", "generic-http"]] = None
    execution_path: Optional[Literal["A", "B", "C"]] = None
    target_mode: Optional[Literal["simulate", "observe", "secure"]] = None

    @model_validator(mode='after')
    def validate_adapter_path_combination(self) -> 'RunSpec':
        path = self.execution_path
        adapter = self.adapter_type
        if path == "A":
            if adapter not in {"modsecurity-crs", "coraza-crs"}:
                raise ValueError(
                    f"Chemin A requiert modsecurity-crs ou coraza-crs, reçu : {adapter!r}"
                )
        elif path == "B":
            if adapter not in {"no-waf", "generic-http"}:
                raise ValueError(
                    f"Chemin B requiert no-waf ou generic-http, reçu : {adapter!r}"
                )
        elif path == "C":
            if adapter is not None:
                raise ValueError(
                    f"Chemin C (baseline directe) ne doit pas avoir d'adaptateur, reçu : {adapter!r}"
                )
        elif path is None and adapter is None:
            raise ValueError("adapter_type est requis quand execution_path n'est pas spécifié")
        return self


class ExperimentCreate(_Base):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=False, extra="forbid")
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    campaign_id: str
    runs: list[RunSpec] = Field(..., min_length=1)


class ExperimentResponse(_Base):
    id: str
    name: str
    description: Optional[str]
    status: str
    created_at: str
    updated_at: str


class ExperimentDetailResponse(_Base):
    id: str
    name: str
    description: Optional[str]
    status: str
    created_at: str
    updated_at: str
    runs: list[RunResponse]


class ExperimentResultsResponse(_Base):
    experiment_id: str
    comparisons: dict
    evaluated_results: list = []
