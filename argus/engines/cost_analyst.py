"""
Cost Analyst engine.

Tracks token spend and infrastructure costs across every agent in real-time.
Identifies expensive agents and surfaces optimisation opportunities.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Optional

from argus.telemetry.otel_setup import trace_reasoning
from argus.tools import dynatrace
from argus.tools.agent_registry import MonitoredAgent, list_agents

log = logging.getLogger("argus.cost_analyst")

# Conservative token cost fallback (USD per 1k tokens) when not set on the agent.
_DEFAULT_COST_PER_1K = 0.000125


def _tokens_to_usd(tokens: Optional[float], cost_per_1k: float) -> Optional[float]:
    if tokens is None:
        return None
    return round(tokens / 1000.0 * cost_per_1k, 6)


def _extract_total(metric_payload: dict) -> Optional[float]:
    try:
        values = metric_payload["result"][0]["data"][0]["values"]
        valid = [v for v in values if v is not None]
        return sum(valid) if valid else None
    except (KeyError, IndexError, TypeError):
        return None


@trace_reasoning("cost_audit")
async def audit_fleet(days: int = 7) -> dict:
    """
    Full cost audit across all registered agents for the last N days.
    Returns per-agent spend, a fleet total, and optimisation recommendations.
    """
    agents = list_agents()
    if not agents:
        return {"error": "no_agents_registered", "total_usd": 0.0, "agents": []}

    log.info("Auditing costs for %d agents over %d days", len(agents), days)
    from_time = f"now-{days}d"

    # Fetch token metrics for all agents in parallel
    token_tasks = [
        dynatrace.query_agent_metrics(
            a.entity_id or a.service_name,
            "ext:llm.tokens.total",
            from_time=from_time,
            resolution="1d",
        )
        for a in agents
    ]
    results = await asyncio.gather(*token_tasks)

    agent_costs = []
    for agent, token_data in zip(agents, results):
        total_tokens = _extract_total(token_data)
        cpt = agent.cost_per_1k_tokens or _DEFAULT_COST_PER_1K
        usd = _tokens_to_usd(total_tokens, cpt)
        agent_costs.append(
            {
                "name": agent.name,
                "model": agent.model,
                "tokens": total_tokens,
                "cost_usd": usd,
                "cost_per_1k_tokens": cpt,
                "days": days,
            }
        )

    total_usd = sum(a["cost_usd"] or 0.0 for a in agent_costs)
    # Sort most expensive first
    agent_costs.sort(key=lambda x: x["cost_usd"] or 0.0, reverse=True)

    recommendations = _generate_recommendations(agent_costs)

    return {
        "period_days": days,
        "total_usd": round(total_usd, 4),
        "projected_monthly_usd": round(total_usd / days * 30, 4),
        "agents": agent_costs,
        "recommendations": recommendations,
    }


def _generate_recommendations(agent_costs: list[dict]) -> list[str]:
    recs: list[str] = []
    if len(agent_costs) < 2:
        return recs

    most_expensive = agent_costs[0]
    cheapest = agent_costs[-1]

    if (
        most_expensive["cost_usd"]
        and cheapest["cost_usd"]
        and most_expensive["cost_usd"] > cheapest["cost_usd"] * 3
    ):
        recs.append(
            f"{most_expensive['name']} costs {most_expensive['cost_usd']:.4f} USD "
            f"vs {cheapest['name']} at {cheapest['cost_usd']:.4f} USD for the same period. "
            f"Investigate whether the expensive agent can adopt the cheaper agent's prompt strategy."
        )

    for a in agent_costs:
        if a.get("model") and "pro" in (a["model"] or "").lower() and a.get("cost_usd", 0) and a["cost_usd"] > 1.0:
            recs.append(
                f"{a['name']} uses {a['model']} — consider switching to a Flash/Haiku tier "
                f"model for tasks where full-scale reasoning isn't required."
            )
            break

    if not recs:
        recs.append("No major cost anomalies detected. Fleet spend looks reasonable.")

    return recs
