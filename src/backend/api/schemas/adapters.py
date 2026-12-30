from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel
from typing import Optional


class AdapterCreate(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel, populate_by_name=False, extra="forbid"
    )
    name: str = Field(..., min_length=1, max_length=255)
    adapter_type: str = Field(..., pattern=r"^(modsecurity-crs|coraza-crs|no-waf)$")
    version: Optional[str] = None
    contract_version: str = Field(..., min_length=1)


class AdapterResponse(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)
    id: str
    name: str
    adapter_type: str
    version: Optional[str]
    contract_version: str
    is_active: bool
    switch_requested: bool = False
    switch_engaged: bool = False
    switch_requested_at: Optional[str] = None
    switch_failed: bool = False
    created_at: str
    updated_at: str


class AdapterActivate(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=False, extra="forbid")
    adapter_type: str = Field(..., pattern=r"^(modsecurity-crs|coraza-crs|no-waf)$")


class AdapterListResponse(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)
    items: list[AdapterResponse]
    total: int


class AdapterSwitchRequest(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=False, extra="forbid")
    adapter_type: str = Field(..., pattern=r"^(modsecurity-crs|coraza-crs|no-waf)$")


class AdapterSwitchFailedRequest(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=False, extra="forbid")
    adapter_type: str = Field(..., pattern=r"^(modsecurity-crs|coraza-crs|no-waf)$")
    error: str = Field(..., min_length=1)


class SwitchPendingResponse(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)
    pending: bool
    adapter_type: Optional[str] = None
    adapter_id: Optional[str] = None
    requested_at: Optional[str] = None
