"""
Benchmarker engine.

Runs controlled comparisons across agent variants. Pulls metrics from Dynatrace
for each agent, computes a simple multi-metric score, and produces a winner
recommendation with evidence.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Optional

from argus.telemetry.otel_setup import trace_reasoning
from argus.tools import dynatrace

log = logging.getLogger("argus.benchmarker")

METRICS = {
    "latency": "builtin:service.response.time",
    "error_rate": "builtin:service.errors.total.rate",
    "tokens": "ext:llm.tokens.total",
}


def _extract_mean(metric_payload: dict) -> Optional[float]:
    """Pull the mean of a metric series from the Dynatrace response shape."""
    try:
        values = metric_payload["result"][0]["data"][0]["values"]
        valid = [v for v in values if v is not None]
        return sum(valid) / len(valid) if valid else None
    except (KeyError, IndexError, TypeError, ZeroDivisionError):
        return None


@trace_reasoning("benchmark_run")
async def compare(agent_ids: list[str], from_time: str = "now-24h") -> dict:
    """
    Compare a list of agents across latency, error rate, and token usage.
    Returns a structured comparison and a winner recommendation.
    """
    log.info("Benchmarking %d agents: %s", len(agent_ids), agent_ids)

    # Fetch all three metrics for all agents in parallel
    lat, err, tok = await asyncio.gather(
        dynatrace.compare_agent_metrics(agent_ids, METRICS["latency"], from_time),
        dynatrace.compare_agent_metrics(agent_ids, METRICS["error_rate"], from_time),
        dynatrace.compare_agent_metrics(agent_ids, METRICS["tokens"], from_time),
    )

    scores: dict[str, dict] = {aid: {} for aid in agent_ids}

    def _fill(payload: dict, key: str) -> None:
        try:
            for series in payload.get("result", []):
                for data in series.get("data", []):
                    aid = data.get("dimensionMap", {}).get("dt.entity.service", "")
                    if aid in scores:
                        values = [v for v in data.get("values", []) if v is not None]
                        scores[aid][key] = sum(values) / len(values) if values else None
        except Exception:
            pass

    _fill(lat, "latency_us")
    _fill(err, "error_rate_pct")
    _fill(tok, "tokens_per_period")

    # Score each agent: lower = better for all three metrics
    def _rank(d: dict, key: str) -> dict[str, Optional[float]]:
        values = {aid: scores[aid].get(key) for aid in agent_ids}
        valid = {k: v for k, v in values.items() if v is not None}
        if not valid:
            return {aid: None for aid in agent_ids}
        min_val = min(valid.values())
        max_val = max(valid.values())
        spread = max_val - min_val
        if spread == 0:
            return {aid: 100.0 for aid in agent_ids}
        return {
            aid: round(100.0 - (v - min_val) / spread * 100, 1) if v is not None else None
            for aid, v in values.items()
        }

    lat_rank = _rank(scores, "latency_us")
    err_rank = _rank(scores, "error_rate_pct")
    tok_rank = _rank(scores, "tokens_per_period")

    composite: dict[str, float] = {}
    for aid in agent_ids:
        parts = [lat_rank.get(aid), err_rank.get(aid), tok_rank.get(aid)]
        valid_parts = [p for p in parts if p is not None]
        composite[aid] = round(sum(valid_parts) / len(valid_parts), 1) if valid_parts else 0.0

    winner = max(composite, key=lambda k: composite[k]) if composite else None

    return {
        "agents": agent_ids,
        "metrics": scores,
        "scores": {
            "latency": lat_rank,
            "error_rate": err_rank,
            "tokens": tok_rank,
            "composite": composite,
        },
        "winner": winner,
        "winner_score": composite.get(winner) if winner else None,
        "from_time": from_time,
    }
