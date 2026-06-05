from fastapi import APIRouter
from api.models.benchmark import BenchmarkRequest, BenchmarkResponse
from argus.engines.benchmarker import compare

router = APIRouter()


@router.post("/", response_model=BenchmarkResponse)
async def run_benchmark(body: BenchmarkRequest):
    """Compare agent variants via Dynatrace metrics."""
    result = await compare(body.agent_ids, from_time=body.from_time)
    return BenchmarkResponse(**result)
