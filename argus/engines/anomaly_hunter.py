"""
Anomaly Hunter engine.

Continuously polls Dynatrace for anomalies across monitored agents. When it
detects something unusual, it wakes up, investigates autonomously, and produces
a root cause hypothesis. It does not wait to be asked.
"""

from __future__ import annotations

import asyncio
import logging
from typing import AsyncIterator

from argus.telemetry.otel_setup import trace_reasoning
from argus.tools import dynatrace
from argus.tools.agent_registry import list_agents

log = logging.getLogger("argus.anomaly_hunter")

SEVERITY_RANK = {"P1": 3, "P2": 2, "P3": 1, "INFO": 0}


@trace_reasoning("anomaly_scan")
async def scan_fleet() -> dict:
    """
    Run a full anomaly scan across all registered agents.
    Returns a ranked list of active problems with health scores.
    """
    agents = list_agents()
    log.info("Scanning %d registered agents for anomalies", len(agents))

    # Fetch active problems and deployment events in parallel
    problems_result, events_result = await asyncio.gather(
        dynatrace.query_active_problems(),
        dynatrace.get_deployment_events(hours_back=24),
    )

    # Compute health scores for known agents
    health_tasks = {
        a.name: dynatrace.compute_agent_health_score(a.entity_id or a.service_name)
        for a in agents
        if a.entity_id or a.service_name
    }
    health_results = dict(
        zip(health_tasks.keys(), await asyncio.gather(*health_tasks.values()))
    )

    problems = problems_result.get("problems", [])
    ranked = sorted(
        problems,
        key=lambda p: SEVERITY_RANK.get(p.get("severityLevel", "INFO"), 0),
        reverse=True,
    )

    return {
        "problems": ranked,
        "health_scores": health_results,
        "deployment_events": events_result.get("events", []),
        "agent_count": len(agents),
        "open_problem_count": len(problems),
    }


@trace_reasoning("anomaly_investigate")
async def investigate(problem_id: str) -> dict:
    """
    Deep-dive into a specific anomaly: fetch root cause and correlate with
    deployments and agent health.
    """
    root_cause, events = await asyncio.gather(
        dynatrace.get_problem_root_cause(problem_id),
        dynatrace.get_deployment_events(hours_back=2),
    )

    # Try to identify which registered agent is affected
    affected_services = []
    try:
        for entity in root_cause.get("impactedEntities", []):
            if entity.get("entityType") == "SERVICE":
                affected_services.append(entity.get("entityId"))
    except Exception:
        pass

    health = {}
    if affected_services:
        scores = await asyncio.gather(
            *[dynatrace.compute_agent_health_score(eid) for eid in affected_services]
        )
        health = dict(zip(affected_services, scores))

    return {
        "problem_id": problem_id,
        "root_cause": root_cause,
        "deployment_events": events.get("events", []),
        "affected_agent_health": health,
    }
