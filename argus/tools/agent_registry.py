"""
Agent registry — the set of AI agents Argus monitors.

A monitored agent is just a name plus the Dynatrace service identity it reports
under, with optional config metadata (model, prompt version, cost-per-1k-tokens)
that the Benchmarker and Cost Analyst reason about. Backed by a small JSON file
so the registry survives restarts without standing up Firestore for the demo.
"""

from __future__ import annotations

import json
import os
import threading
from dataclasses import asdict, dataclass, field
from typing import Optional

from argus import config

_LOCK = threading.Lock()


@dataclass
class MonitoredAgent:
    name: str
    service_name: str
    entity_id: Optional[str] = None
    kind: str = "custom"  # gemini | langchain | custom | argus
    model: Optional[str] = None
    prompt_version: Optional[str] = None
    cost_per_1k_tokens: float = 0.0
    tags: list[str] = field(default_factory=list)


def _path() -> str:
    return config.AGENT_REGISTRY_PATH


def _load_raw() -> dict:
    path = _path()
    if not os.path.exists(path):
        return {}
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, json.JSONDecodeError):
        return {}


def _save_raw(data: dict) -> None:
    path = _path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)


def register(agent: MonitoredAgent) -> MonitoredAgent:
    """Add or update a monitored agent."""
    with _LOCK:
        data = _load_raw()
        data[agent.name] = asdict(agent)
        _save_raw(data)
    return agent


def unregister(name: str) -> bool:
    with _LOCK:
        data = _load_raw()
        existed = data.pop(name, None) is not None
        if existed:
            _save_raw(data)
    return existed


def get(name: str) -> Optional[MonitoredAgent]:
    raw = _load_raw().get(name)
    return MonitoredAgent(**raw) if raw else None


def list_agents() -> list[MonitoredAgent]:
    return [MonitoredAgent(**raw) for raw in _load_raw().values()]


def seed_demo_fleet() -> list[MonitoredAgent]:
    """Register the three demo agents used in the hackathon walkthrough."""
    fleet = [
        MonitoredAgent(
            name="customer-support-agent",
            service_name="customer-support-agent",
            kind="gemini",
            model="gemini-2.5-flash",
            prompt_version="v3",
            cost_per_1k_tokens=0.000125,
            tags=["demo", "support"],
        ),
        MonitoredAgent(
            name="data-pipeline-agent",
            service_name="data-pipeline-agent",
            kind="custom",
            model="gemini-2.5-flash",
            prompt_version="v1",
            cost_per_1k_tokens=0.000125,
            tags=["demo", "pipeline"],
        ),
        MonitoredAgent(
            name="research-agent",
            service_name="research-agent",
            kind="langchain",
            model="gemini-2.5-pro",
            prompt_version="v2",
            cost_per_1k_tokens=0.00125,
            tags=["demo", "research"],
        ),
    ]
    for agent in fleet:
        register(agent)
    return fleet


if __name__ == "__main__":
    for a in seed_demo_fleet():
        print(f"registered {a.name} ({a.kind}, model={a.model})")
