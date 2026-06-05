from pydantic import BaseModel
from typing import Optional


class AgentCreate(BaseModel):
    name: str
    service_name: str
    entity_id: Optional[str] = None
    kind: str = "custom"
    model: Optional[str] = None
    prompt_version: Optional[str] = None
    cost_per_1k_tokens: float = 0.0
    tags: list[str] = []


class AgentResponse(BaseModel):
    name: str
    service_name: str
    entity_id: Optional[str] = None
    kind: str
    model: Optional[str] = None
    prompt_version: Optional[str] = None
    cost_per_1k_tokens: float
    tags: list[str]
