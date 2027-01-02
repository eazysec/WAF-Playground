"""SQLAlchemy ORM models — WAF Playground V1"""
import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    Text,
    Integer,
    Boolean,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    UniqueConstraint,
    CheckConstraint,
    text,
)
from sqlalchemy.orm import DeclarativeBase, relationship


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_uuid() -> str:
    return str(uuid.uuid4())


class Base(DeclarativeBase):
    pass


class Adapter(Base):
    __tablename__ = "adapters"
    id = Column(Text(36), primary_key=True, default=new_uuid)
    name = Column(Text, nullable=False, unique=True)
    adapter_type = Column(Text, nullable=False)  # modsecurity-crs | coraza-crs | no-waf
    version = Column(Text)
    contract_version = Column(Text, nullable=False)
    is_active = Column(Boolean, nullable=False, default=False)
    switch_requested = Column(Boolean, nullable=False, default=False, server_default=text("0"))
    switch_engaged = Column(Boolean, nullable=False, default=False, server_default=text("0"))
    switch_requested_at = Column(Text, nullable=True)
    switch_failed = Column(Boolean, nullable=False, default=False, server_default=text("0"))
    created_at = Column(Text, nullable=False, default=utcnow)
    updated_at = Column(Text, nullable=False, default=utcnow, onupdate=utcnow)
    waf_instances = relationship("WafInstance", back_populates="adapter")


class WafInstance(Base):
    __tablename__ = "waf_instances"
    id = Column(Text(36), primary_key=True, default=new_uuid)
    adapter_id = Column(
        Text(36), ForeignKey("adapters.id", ondelete="RESTRICT"), nullable=False
    )
    name = Column(Text, nullable=False, unique=True)
    container_name = Column(Text)
    internal_endpoint = Column(Text)
    status = Column(Text, nullable=False, default="unknown")
    created_at = Column(Text, nullable=False, default=utcnow)
    updated_at = Column(Text, nullable=False, default=utcnow, onupdate=utcnow)
    adapter = relationship("Adapter", back_populates="waf_instances")
    capabilities = relationship("Capability", back_populates="waf_instance")
    configuration_snapshots = relationship(
        "ConfigurationSnapshot", back_populates="waf_instance"
    )


class Capability(Base):
    __tablename__ = "capabilities"
    id = Column(Text(36), primary_key=True, default=new_uuid)
    waf_instance_id = Column(
        Text(36), ForeignKey("waf_instances.id", ondelete="CASCADE"), nullable=False
    )
    capability_name = Column(Text, nullable=False)
    supported = Column(Boolean, nullable=False)
    metadata_ = Column("metadata", Text)
    declared_at = Column(Text, nullable=False, default=utcnow)
    __table_args__ = (UniqueConstraint("waf_instance_id", "capability_name"),)
    waf_instance = relationship("WafInstance", back_populates="capabilities")


class ConfigurationSnapshot(Base):
    __tablename__ = "configuration_snapshots"
    id = Column(Text(36), primary_key=True, default=new_uuid)
    waf_instance_id = Column(
        Text(36), ForeignKey("waf_instances.id", ondelete="RESTRICT"), nullable=False
    )
    snapshot_hash = Column(Text, nullable=False, unique=True)
    paranoia_level = Column(Integer)
    mode = Column(Text)
    exclusions = Column(Text)
    config_data = Column(Text, nullable=False)
    created_at = Column(Text, nullable=False, default=utcnow)
    waf_instance = relationship("WafInstance", back_populates="configuration_snapshots")
    campaign_runs = relationship("CampaignRun", back_populates="configuration_snapshot")


class TargetInstance(Base):
    __tablename__ = "target_instances"
    id = Column(Text(36), primary_key=True, default=new_uuid)
    name = Column(Text, nullable=False, unique=True)
    target_type = Column(Text, nullable=False)
    internal_endpoint = Column(Text, nullable=False)
    is_active = Column(Boolean, nullable=False, default=False)
    created_at = Column(Text, nullable=False, default=utcnow)
    updated_at = Column(Text, nullable=False, default=utcnow, onupdate=utcnow)
    campaign_runs = relationship("CampaignRun", back_populates="target_instance")


class ScenarioVersion(Base):
    __tablename__ = "scenario_versions"
    id = Column(Text(36), primary_key=True, default=new_uuid)
    scenario_id = Column(Text, nullable=False)
    version = Column(Text, nullable=False)
    content_hash = Column(Text, nullable=False)
    category = Column(Text, nullable=False)
    difficulty = Column(Integer)
    objective = Column(Text, nullable=False)
    expected_behavior = Column(Text, nullable=False)
    payload_data = Column(Text, nullable=False)
    owasp_ref = Column(Text)
    created_at = Column(Text, nullable=False, default=utcnow)
    __table_args__ = (UniqueConstraint("scenario_id", "version"),)
    campaign_runs = relationship("CampaignRun", back_populates="scenario_version")


class Campaign(Base):
    __tablename__ = "campaigns"
    id = Column(Text(36), primary_key=True, default=new_uuid)
    name = Column(Text, nullable=False, unique=True)
    description = Column(Text)
    status = Column(Text, nullable=False, default="draft", server_default="draft")
    type = Column(Text, nullable=False, default="technical", server_default="technical")
    corpus_scenario_ids = Column(Text, nullable=True)  # JSON list of selected scenario IDs
    corpus_snapshot_json = Column(Text, nullable=True)  # F104 : snapshot runner figé à la création
    created_at = Column(Text, nullable=False, default=utcnow)
    updated_at = Column(Text, nullable=False, default=utcnow, onupdate=utcnow)
    runs = relationship("CampaignRun", back_populates="campaign")
    reports = relationship("Report", back_populates="campaign")


class CampaignRun(Base):
    __tablename__ = "campaign_runs"
    id = Column(Text(36), primary_key=True, default=new_uuid)
    campaign_id = Column(
        Text(36), ForeignKey("campaigns.id", ondelete="RESTRICT"), nullable=False
    )
    configuration_snapshot_id = Column(
        Text(36),
        ForeignKey("configuration_snapshots.id", ondelete="RESTRICT"),
        nullable=False,
    )
    scenario_version_id = Column(
        Text(36), ForeignKey("scenario_versions.id", ondelete="RESTRICT"), nullable=False
    )
    target_instance_id = Column(
        Text(36), ForeignKey("target_instances.id", ondelete="RESTRICT"), nullable=False
    )
    adapter_engine_version = Column(Text, nullable=False)
    runner_version = Column(Text, nullable=False)
    status = Column(Text, nullable=False, default="pending")
    started_at = Column(Text)
    completed_at = Column(Text)
    created_at = Column(Text, nullable=False, default=utcnow)
    campaign = relationship("Campaign", back_populates="runs")
    configuration_snapshot = relationship(
        "ConfigurationSnapshot", back_populates="campaign_runs"
    )
    scenario_version = relationship("ScenarioVersion", back_populates="campaign_runs")
    target_instance = relationship("TargetInstance", back_populates="campaign_runs")
    test_executions = relationship("TestExecution", back_populates="campaign_run")


class TestExecution(Base):
    __tablename__ = "test_executions"
    __table_args__ = (
        CheckConstraint("campaign_run_id IS NOT NULL OR run_id IS NOT NULL",
                        name="ck_test_executions_parent"),
        CheckConstraint("scenario_result_id IS NULL OR run_id IS NOT NULL",
                        name="ck_test_executions_result_run"),
        UniqueConstraint("scenario_result_id", name="uq_test_executions_scenario_result"),
        Index("uq_test_executions_id_run_id", "id", "run_id", unique=True),
    )
    run_id = Column(Text(36), ForeignKey("runs.id", ondelete="RESTRICT"), index=True)
    scenario_result_id = Column(
        Text(36), ForeignKey("scenario_results.id", name="fk_test_executions_scenario_result",
                             ondelete="RESTRICT"), nullable=True,
    )
    id = Column(Text(36), primary_key=True, default=new_uuid)
    campaign_run_id = Column(
        Text(36), ForeignKey("campaign_runs.id", ondelete="RESTRICT"), nullable=True
    )
    correlation_id = Column(Text, nullable=False, unique=True)
    sequence_number = Column(Integer, nullable=False)
    status = Column(Text, nullable=False, default="pending")
    started_at = Column(Text, nullable=False)
    completed_at = Column(Text)
    duration_ms = Column(Integer)
    campaign_run = relationship("CampaignRun", back_populates="test_executions")
    observations = relationship("Observation", back_populates="test_execution")
    ground_truth_events = relationship("GroundTruthEvent", back_populates="test_execution")
    raw_waf_events = relationship("RawWafEvent", back_populates="test_execution")
    normalized_events = relationship("NormalizedEvent", back_populates="test_execution",
                                     foreign_keys="NormalizedEvent.test_execution_id")
    evaluation_result = relationship(
        "EvaluationResult", back_populates="test_execution", uselist=False
    )


class Observation(Base):
    __tablename__ = "observations"
    id = Column(Text(36), primary_key=True, default=new_uuid)
    test_execution_id = Column(
        Text(36), ForeignKey("test_executions.id", ondelete="RESTRICT"), nullable=False
    )
    observer_type = Column(Text, nullable=False)
    http_status = Column(Integer)
    response_body_hash = Column(Text)
    headers = Column(Text)
    observed_at = Column(Text, nullable=False)
    metadata_ = Column("metadata", Text)
    test_execution = relationship("TestExecution", back_populates="observations")


class GroundTruthEvent(Base):
    __tablename__ = "ground_truth_events"
    id = Column(Text(36), primary_key=True, default=new_uuid)
    test_execution_id = Column(
        Text(36), ForeignKey("test_executions.id", ondelete="RESTRICT"), nullable=False
    )
    expected_outcome = Column(Text, nullable=False)
    expected_status_range = Column(Text)
    rationale = Column(Text)
    created_at = Column(Text, nullable=False, default=utcnow)
    test_execution = relationship("TestExecution", back_populates="ground_truth_events")


class RawWafEvent(Base):
    __tablename__ = "raw_waf_events"
    id = Column(Text(36), primary_key=True, default=new_uuid)
    test_execution_id = Column(
        Text(36), ForeignKey("test_executions.id", ondelete="RESTRICT"), nullable=False
    )
    event_type = Column(Text, nullable=False)
    rule_id = Column(Text)
    severity = Column(Text)
    raw_data = Column(Text, nullable=False)
    received_at = Column(Text, nullable=False)
    test_execution = relationship("TestExecution", back_populates="raw_waf_events")
    normalized_events = relationship("NormalizedEvent", back_populates="raw_waf_event")


class NormalizedEvent(Base):
    __tablename__ = "normalized_events"
    __table_args__ = (
        ForeignKeyConstraint(
            ["test_execution_id", "run_id"], ["test_executions.id", "test_executions.run_id"],
            name="fk_normalized_events_execution_run", ondelete="RESTRICT",
        ),
    )
    id = Column(Text(36), primary_key=True, default=new_uuid)
    test_execution_id = Column(
        Text(36), ForeignKey("test_executions.id", ondelete="RESTRICT"), nullable=False
    )
    run_id = Column(Text(36))
    raw_waf_event_id = Column(
        Text(36), ForeignKey("raw_waf_events.id", ondelete="SET NULL"), nullable=True
    )
    event_type = Column(Text, nullable=False)
    verdict = Column(Text, nullable=False)
    rule_id_normalized = Column(Text)
    severity_normalized = Column(Text)
    normalized_at = Column(Text, nullable=False)
    schema_version = Column(Text)
    adapter_id = Column(Text)
    engine_version = Column(Text)
    detection_status = Column(Text)
    action = Column(Text)
    provenance = Column(Text)
    correlation_quality = Column(Text)
    waf_mode = Column(Text)
    masked_at = Column(Text)
    impact_simulated = Column(Boolean)
    test_execution = relationship("TestExecution", back_populates="normalized_events",
                                  foreign_keys=[test_execution_id])
    raw_waf_event = relationship("RawWafEvent", back_populates="normalized_events")


class EvaluationResult(Base):
    __tablename__ = "evaluation_results"
    id = Column(Text(36), primary_key=True, default=new_uuid)
    test_execution_id = Column(
        Text(36),
        ForeignKey("test_executions.id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
    )
    verdict = Column(Text, nullable=False)
    evaluator_version = Column(Text, nullable=False)
    evaluated_at = Column(Text, nullable=False)
    notes = Column(Text)
    test_execution = relationship("TestExecution", back_populates="evaluation_result")
    metric_results = relationship("MetricResult", back_populates="evaluation_result")


class MetricResult(Base):
    __tablename__ = "metric_results"
    id = Column(Text(36), primary_key=True, default=new_uuid)
    evaluation_result_id = Column(
        Text(36), ForeignKey("evaluation_results.id", ondelete="RESTRICT"), nullable=False
    )
    metric_name = Column(Text, nullable=False)
    metric_value = Column(Float)
    na_reason = Column(Text)
    numerator = Column(Integer)
    denominator = Column(Integer)
    metric_category = Column(Text)
    unit = Column(Text)
    computed_at = Column(Text, nullable=False)
    __table_args__ = (
        UniqueConstraint("evaluation_result_id", "metric_name"),
        CheckConstraint("metric_value IS NOT NULL OR na_reason IS NOT NULL",
                        name="ck_metric_results_value_or_reason"),
    )
    evaluation_result = relationship("EvaluationResult", back_populates="metric_results")


class CollectorCursor(Base):
    __tablename__ = "collector_cursors"
    id = Column(Text(36), primary_key=True, default=new_uuid)
    run_id = Column(Text(36), ForeignKey("runs.id", ondelete="RESTRICT"), nullable=False)
    adapter_instance_id = Column(Text, nullable=False)
    source_name = Column(Text, nullable=False)
    cursor_value = Column(Text, nullable=False)
    dropped_count = Column(Integer, nullable=False, server_default=text("0"))
    drop_reason = Column(Text)
    updated_at = Column(Text, nullable=False, default=utcnow)
    finalized = Column(Boolean, nullable=False, server_default=text("0"))
    source_done = Column(Boolean, nullable=False, server_default=text("0"))
    __table_args__ = (
        UniqueConstraint("run_id", "adapter_instance_id", "source_name", name="uq_collector_cursor_source"),
    )


class Report(Base):
    __tablename__ = "reports"
    id = Column(Text(36), primary_key=True, default=new_uuid)
    campaign_id = Column(
        Text(36), ForeignKey("campaigns.id", ondelete="RESTRICT"), nullable=False
    )
    format = Column(Text, nullable=False)
    content_hash = Column(Text, nullable=False)
    storage_path = Column(Text, nullable=False)
    created_at = Column(Text, nullable=False, default=utcnow)
    campaign = relationship("Campaign", back_populates="reports")


class Experiment(Base):
    __tablename__ = "experiments"
    id = Column(Text(36), primary_key=True, default=new_uuid)
    name = Column(Text, nullable=False)
    description = Column(Text)
    status = Column(Text, nullable=False, default="PENDING")
    created_at = Column(Text, nullable=False, default=utcnow)
    updated_at = Column(Text, nullable=False, default=utcnow, onupdate=utcnow)
    runs = relationship("Run", back_populates="experiment")


class Run(Base):
    __tablename__ = "runs"
    id = Column(Text(36), primary_key=True, default=new_uuid)
    campaign_id = Column(
        Text(36), ForeignKey("campaigns.id", ondelete="RESTRICT"), nullable=False
    )
    execution_path = Column(Text)  # A | B | C
    adapter_type = Column(Text, nullable=False)
    status = Column(
        Text, nullable=False, default="PENDING"
    )  # PENDING|ADAPTER_READY|RUNNING|COMPLETED|FAILED|CANCELLED|INTERRUPTED
    execution_id = Column(Text, nullable=False, unique=True, default=new_uuid)
    collector_frozen = Column(Boolean, nullable=False, server_default=text("0"))
    heartbeat_at = Column(Text)
    reserved_at = Column(Text)
    completed_at = Column(Text)
    created_at = Column(Text, nullable=False, default=utcnow)
    run_snapshot_id = Column(
        Text(36), ForeignKey("run_snapshots.id", ondelete="SET NULL"), nullable=True
    )
    experiment_id = Column(
        Text(36), ForeignKey("experiments.id", ondelete="SET NULL"), nullable=True
    )
    experiment_order = Column(Integer)
    source_run_id = Column(
        Text(36), ForeignKey("runs.id", ondelete="SET NULL"), nullable=True
    )
    corpus_hash = Column(Text, nullable=True)
    target_mode = Column(Text, nullable=True)  # observe | simulate | secure
    hidden = Column(Boolean, nullable=False, default=False, server_default=text("0"))
    fuzzer_job_id = Column(Text(36), nullable=True)
    experiment = relationship("Experiment", back_populates="runs")
    run_snapshot = relationship(
        "RunSnapshot",
        primaryjoin="Run.run_snapshot_id == RunSnapshot.id",
        foreign_keys="[Run.run_snapshot_id]",
        uselist=False,
    )
    scenario_results = relationship("ScenarioResult", back_populates="run")


class RunSnapshot(Base):
    __tablename__ = "run_snapshots"
    id = Column(Text(36), primary_key=True, default=new_uuid)
    run_id = Column(
        Text(36), ForeignKey("runs.id", ondelete="RESTRICT"), nullable=False, unique=True
    )
    adapter_type = Column(Text, nullable=False)
    adapter_version = Column(Text)
    crs_version = Column(Text)
    waf_image_digest = Column(Text)
    target_image_digest = Column(Text)
    scenario_corpus_hash = Column(Text)
    runtime_profile = Column(Text)
    config_data = Column(Text)
    target_mode = Column(Text, nullable=True)  # observe | simulate | secure
    created_at = Column(Text, nullable=False, default=utcnow)
    run = relationship(
        "Run",
        primaryjoin="RunSnapshot.run_id == Run.id",
        foreign_keys="[RunSnapshot.run_id]",
        back_populates=None,
    )


class ScenarioResult(Base):
    __tablename__ = "scenario_results"
    id = Column(Text(36), primary_key=True, default=new_uuid)
    run_id = Column(
        Text(36), ForeignKey("runs.id", ondelete="RESTRICT"), nullable=False
    )
    scenario_id = Column(Text, nullable=False)
    execution_id = Column(Text, nullable=False)
    scenario_classification = Column(Text)  # malicious|benign|ambiguous
    waf_decision_observed = Column(Text)  # blocked|allowed|detected|unknown
    target_behavior_observed = Column(Text)  # JSON
    observation_provenance = Column(
        Text
    )  # waf-native|collecteur|runner-inferred|unknown
    baseline_comparison = Column(Text)  # JSON
    sequence_number = Column(Integer)
    recorded_at = Column(Text, nullable=False, default=utcnow)
    __table_args__ = (UniqueConstraint("run_id", "execution_id"),)
    run = relationship("Run", back_populates="scenario_results")


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id = Column(Text(36), primary_key=True, default=new_uuid)
    event_id = Column(Text, nullable=False, unique=True)
    timestamp_utc = Column(Text, nullable=False)
    correlation_id = Column(Text)
    action = Column(Text, nullable=False)
    http_method = Column(Text)
    route = Column(Text)
    entity_type = Column(Text)
    entity_id = Column(Text)
    outcome = Column(Text, nullable=False)  # attempted | success | rejected | error
    http_status = Column(Integer)
    actor = Column(Text)  # NULL en V1


class LabCheckpoint(Base):
    __tablename__ = "lab_checkpoints"
    id = Column(Text(36), primary_key=True, default=new_uuid)
    name = Column(Text, nullable=False, unique=True)
    description = Column(Text, nullable=True)
    role = Column(Text, nullable=False)  # factory | instructor | user
    protected = Column(Boolean, nullable=False, default=False)
    configuration_snapshot_id = Column(
        Text(36), ForeignKey("configuration_snapshots.id", ondelete="RESTRICT"), nullable=True
    )
    target_mode = Column(Text, nullable=False)  # observe | simulate | secure
    target_config_snapshot = Column(Text, nullable=False)  # JSON
    target_image_digest = Column(Text, nullable=False)
    waf_image_digest = Column(Text, nullable=True)
    scenario_corpus_hash = Column(Text, nullable=False)
    created_at = Column(Text, nullable=False, default=utcnow)
    __table_args__ = (
        CheckConstraint("role IN ('factory', 'instructor', 'user')", name="ck_lab_checkpoints_role"),
        CheckConstraint("target_mode IN ('observe', 'simulate', 'secure')", name="ck_lab_checkpoints_target_mode"),
    )
    configuration_snapshot = relationship("ConfigurationSnapshot")


class FuzzerJob(Base):
    __tablename__ = "fuzzer_jobs"
    id = Column(Text(36), primary_key=True, default=new_uuid)
    strategy = Column(Text, nullable=False)  # "sniper" | "pitchfork"
    template_method = Column(Text, nullable=False)
    template_path = Column(Text, nullable=False)
    template_headers = Column(Text, nullable=True)   # JSON
    template_body = Column(Text, nullable=True)
    positions = Column(Text, nullable=False)         # JSON list
    payload_lists = Column(Text, nullable=False)     # JSON list of lists
    status = Column(Text, nullable=False, default="PENDING")
    created_at = Column(Text, nullable=False, default=utcnow)


class ShotAnnotation(Base):
    __tablename__ = "shot_annotations"
    run_id = Column(Text(36), ForeignKey("runs.id", ondelete="CASCADE"), primary_key=True)
    tag = Column(Text, nullable=True)
    note = Column(Text, nullable=True)
    bookmarked = Column(Integer, nullable=False, default=0, server_default=text("0"))
    created_at = Column(Text, nullable=False, default=utcnow)
    updated_at = Column(Text, nullable=False, default=utcnow, onupdate=utcnow)
    __table_args__ = (
        CheckConstraint("tag IS NULL OR tag IN ('red','yellow','green')", name="ck_shot_annotations_tag"),
    )


class WafTuningOperation(Base):
    """Saga de modification de configuration WAF (LOT-08).

    Chaque appel POST /api/waf/config crée une entrée. Les transitions de statut
    tracent la saga : INTENT → APPLIED | FAILED_APPLICATION → COMPENSATED |
    COMPENSATION_FAILED. REFUSED si validation ou état préalable échoue.
    ROLLBACK_APPLIED pour les rollbacks explicites.
    """
    __tablename__ = "waf_tuning_operations"
    id = Column(Text(36), primary_key=True, default=new_uuid)
    status = Column(
        Text, nullable=False
    )  # INTENT|APPLIED|FAILED_APPLICATION|COMPENSATED|COMPENSATION_FAILED|REFUSED|ROLLBACK_APPLIED
    adapter_type = Column(Text, nullable=False)
    params = Column(Text, nullable=False)           # JSON: config_params demandés
    snapshot_before = Column(Text, nullable=True)   # JSON: config_read() avant
    snapshot_after = Column(Text, nullable=True)    # JSON: config_read() après
    error = Column(Text, nullable=True)
    created_at = Column(Text, nullable=False, default=utcnow)
    updated_at = Column(Text, nullable=False, default=utcnow, onupdate=utcnow)
