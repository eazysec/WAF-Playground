from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel
from typing import Optional


class CampaignBase(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel, populate_by_name=False, extra="forbid"
    )


class CampaignCreate(CampaignBase):
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None


class CampaignResponse(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)
    id: str
    name: str
    description: Optional[str]
    status: str
    created_at: str
    updated_at: str


class CampaignListResponse(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)
    items: list[CampaignResponse]
    total: int
    limit: int
    offset: int
