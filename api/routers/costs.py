from fastapi import APIRouter
from argus.engines.cost_analyst import audit_fleet

router = APIRouter()


@router.get("/")
async def get_cost_audit(days: int = 7):
    """Full fleet cost audit for the last N days."""
    return await audit_fleet(days=days)
