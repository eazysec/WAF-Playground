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
class ConfigurationSnapshot:
    id: str = field(default_factory=_uuid)
    waf_instance_id: str = ""
    snapshot_hash: str = ""
    config_data: str = ""
    paranoia_level: Optional[int] = None
    mode: Optional[str] = None
    exclusions: Optional[str] = None
    created_at: str = field(default_factory=_utcnow)
