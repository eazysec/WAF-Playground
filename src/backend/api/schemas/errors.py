from pydantic import BaseModel, ConfigDict
from typing import Optional


class ProblemDetail(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: str = "about:blank"
    title: str
    status: int
    detail: Optional[str] = None
    instance: Optional[str] = None
