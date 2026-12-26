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
    created_at: str
    updated_at: str


class AdapterActivate(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=False, extra="forbid")
    adapter_type: str = Field(..., pattern=r"^(modsecurity-crs|coraza-crs|no-waf)$")


class AdapterListResponse(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)
    items: list[AdapterResponse]
    total: int
