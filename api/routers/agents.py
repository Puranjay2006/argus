from fastapi import APIRouter, HTTPException
from api.models.agent import AgentCreate, AgentResponse
from argus.tools.agent_registry import MonitoredAgent, get, list_agents, register, unregister, seed_demo_fleet

router = APIRouter()


@router.get("/", response_model=list[AgentResponse])
async def get_agents():
    return [AgentResponse(**vars(a)) for a in list_agents()]


@router.post("/", response_model=AgentResponse, status_code=201)
async def create_agent(body: AgentCreate):
    agent = MonitoredAgent(**body.model_dump())
    register(agent)
    return AgentResponse(**vars(agent))


@router.get("/{name}", response_model=AgentResponse)
async def get_agent(name: str):
    agent = get(name)
    if not agent:
        raise HTTPException(status_code=404, detail=f"Agent '{name}' not found")
    return AgentResponse(**vars(agent))


@router.delete("/{name}", status_code=204)
async def delete_agent(name: str):
    if not unregister(name):
        raise HTTPException(status_code=404, detail=f"Agent '{name}' not found")


@router.post("/seed/demo", status_code=201)
async def seed_demo():
    """Register the three hackathon demo agents."""
    fleet = seed_demo_fleet()
    return {"seeded": [a.name for a in fleet]}
