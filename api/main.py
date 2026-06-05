"""
Argus API — FastAPI backend.

Exposes five router groups:
  /agents          — register and list monitored agents
  /investigations  — trigger and stream investigations
  /benchmarks      — run and retrieve benchmark results
  /costs           — cost analytics
  /argus           — Argus's own performance and self-reflection data

Run locally:
    uvicorn api.main:app --reload --port 8000
"""

from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routers import agents, argus_self, benchmarks, costs, investigations

logging.basicConfig(level=logging.INFO)

app = FastAPI(
    title="Argus API",
    description="The all-seeing AI agent observatory — Gemini + Dynatrace",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # tighten before production
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(agents.router, prefix="/agents", tags=["agents"])
app.include_router(investigations.router, prefix="/investigations", tags=["investigations"])
app.include_router(benchmarks.router, prefix="/benchmarks", tags=["benchmarks"])
app.include_router(costs.router, prefix="/costs", tags=["costs"])
app.include_router(argus_self.router, prefix="/argus", tags=["argus-self"])


@app.get("/health")
async def health():
    from argus import config
    return {
        "status": "ok",
        "dynatrace_configured": config.dynatrace_configured(),
        "gemini_configured": config.gemini_configured(),
        "model": config.GEMINI_MODEL,
    }
