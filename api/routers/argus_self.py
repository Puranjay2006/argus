from fastapi import APIRouter
from argus.engines.self_improver import reflect
from argus.memory.investigation_store import accuracy_stats, list_recent

router = APIRouter()


@router.get("/stats")
async def argus_stats():
    """Argus's own accuracy and efficiency statistics."""
    return accuracy_stats()


@router.get("/history")
async def argus_history(limit: int = 20):
    """Recent Argus investigation history."""
    return [vars(i) for i in list_recent(limit)]


@router.post("/reflect")
async def argus_reflect(limit: int = 20):
    """
    Trigger a self-reflection cycle. Argus reads its own Dynatrace traces
    and produces a concrete improvement plan.
    """
    return await reflect(limit=limit)
