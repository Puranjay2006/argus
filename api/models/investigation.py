from pydantic import BaseModel
from typing import Any, Optional


class InvestigationRequest(BaseModel):
    task: str  # "fleet_scan" | "incident P-xxx" | "benchmark A B" | "cost_audit" | "self_reflect"


class InvestigationResponse(BaseModel):
    investigation_id: str
    task: str
    report: str
    reasoning_steps: list[str]
    tool_calls: list[dict[str, Any]]
    severity: str
    confidence: int
    duration_ms: Optional[float] = None
    warning: Optional[str] = None
