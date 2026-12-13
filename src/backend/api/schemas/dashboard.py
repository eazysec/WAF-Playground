from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class DashboardResponse(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)
    total_campaigns: int
    total_adapters: int
    total_waf_instances: int
    app_version: str
    schema_version: str
