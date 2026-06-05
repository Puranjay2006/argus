from pydantic import BaseModel
from typing import Any, Optional


class BenchmarkRequest(BaseModel):
    agent_ids: list[str]
    from_time: str = "now-24h"


class BenchmarkResponse(BaseModel):
    agents: list[str]
    metrics: dict[str, Any]
    scores: dict[str, Any]
    winner: Optional[str]
    winner_score: Optional[float]
    from_time: str
