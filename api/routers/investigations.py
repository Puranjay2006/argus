import asyncio
import json
from typing import AsyncIterator

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from api.models.investigation import InvestigationRequest, InvestigationResponse
from argus.agent import run, run_streaming
from argus.memory.investigation_store import list_recent, validate_root_cause

router = APIRouter()


@router.post("/", response_model=InvestigationResponse)
async def trigger_investigation(body: InvestigationRequest):
    """Trigger a full Argus investigation and wait for the result."""
    result = await run(body.task)
    return InvestigationResponse(**result)


@router.get("/stream")
async def stream_investigation(task: str):
    """
    Stream an investigation in real time via Server-Sent Events.
    The dashboard's live reasoning feed consumes this endpoint.
    """
    async def event_stream() -> AsyncIterator[str]:
        async for event in run_streaming(task):
            yield f"data: {json.dumps(event)}\n\n"
        yield "data: {\"type\": \"stream_end\"}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/")
async def list_investigations(limit: int = 20):
    items = list_recent(limit)
    return [vars(i) for i in items]


@router.post("/{investigation_id}/validate")
async def validate_investigation(investigation_id: str, correct: bool):
    """Mark whether Argus's root cause hypothesis was correct."""
    ok = validate_root_cause(investigation_id, correct)
    if not ok:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Investigation not found")
    return {"validated": True, "correct": correct}
