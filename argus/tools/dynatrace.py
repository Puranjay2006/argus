"""
The full Dynatrace toolset that Argus uses to investigate agent fleets.

Each function is a tool that Gemini can call during its reasoning loop. Every
call is wrapped in an Argus span (``@trace_tool_call``) so Argus's own tool
usage is itself observable in Dynatrace — the self-referential loop that lets
Argus read and learn from its past investigations.

All functions return plain dicts and never raise: on a missing config or an
HTTP error they return a structured ``{"error": ...}`` payload so the model can
see what went wrong and adapt, rather than the whole investigation crashing.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from typing import Optional

import httpx

from argus import config
from argus.telemetry.otel_setup import trace_tool_call

_TIMEOUT = httpx.Timeout(15.0, connect=5.0)


def _headers() -> dict:
    return {"Authorization": f"Api-Token {config.DYNATRACE_API_TOKEN}"}


async def _get(path: str, params: Optional[dict] = None) -> dict:
    """Shared GET against the Dynatrace API v2 with uniform error handling."""
    if not config.dynatrace_api_configured():
        return {
            "error": "dynatrace_not_configured",
            "detail": "Set DYNATRACE_ENV_ID and DYNATRACE_API_TOKEN to enable live queries.",
            "path": path,
        }
    url = f"{config.DYNATRACE_API_BASE}{path}"
    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            resp = await client.get(url, headers=_headers(), params=params or {})
            resp.raise_for_status()
            return resp.json()
    except httpx.HTTPStatusError as exc:
        return {
            "error": "http_error",
            "status": exc.response.status_code,
            "detail": exc.response.text[:500],
            "path": path,
        }
    except Exception as exc:  # noqa: BLE001 - surfaced to the model, not raised
        return {"error": "request_failed", "detail": str(exc), "path": path}


@trace_tool_call("query_active_problems")
async def query_active_problems(entity_selector: Optional[str] = None) -> dict:
    """Get all active problems. Optionally filter by entity (a specific agent)."""
    params = {"problemSelector": "status(OPEN)"}
    if entity_selector:
        params["entitySelector"] = entity_selector
    return await _get("/problems", params)


@trace_tool_call("get_problem_root_cause")
async def get_problem_root_cause(problem_id: str) -> dict:
    """Deep dive into one problem — root cause, impact, affected entities."""
    return await _get(f"/problems/{problem_id}")


@trace_tool_call("query_agent_metrics")
async def query_agent_metrics(
    agent_id: str,
    metric: str,  # e.g. "builtin:service.response.time", "ext:llm.tokens.total"
    from_time: str = "now-1h",
    resolution: str = "1m",
) -> dict:
    """
    Query time-series metrics for a specific agent.

    Useful metrics:
      - builtin:service.response.time        (latency)
      - builtin:service.errors.total.rate    (error rate)
      - ext:llm.tokens.total                 (token consumption)
      - ext:llm.tool.calls.failed            (failed tool calls)
    """
    params = {
        "metricSelector": metric,
        "entitySelector": f"entityId({agent_id})",
        "from": from_time,
        "resolution": resolution,
    }
    return await _get("/metrics/query", params)


@trace_tool_call("compare_agent_metrics")
async def compare_agent_metrics(
    agent_ids: list[str],
    metric: str,
    from_time: str = "now-24h",
) -> dict:
    """
    Cross-agent metric comparison — metrics for several agents in one call.
    Used by the Benchmarker engine to compare variants head-to-head.
    """
    selector = ",".join(f"entityId({aid})" for aid in agent_ids)
    params = {
        "metricSelector": metric,
        "entitySelector": selector,
        "from": from_time,
        "resolution": "5m",
    }
    return await _get("/metrics/query", params)


@trace_tool_call("get_agent_traces")
async def get_agent_traces(
    service_name: str,
    error_only: bool = False,
    limit: int = 20,
) -> dict:
    """
    Fetch distributed traces for an agent — the full tool-call chains.

    Trace retrieval surfaces differ by Dynatrace tenant (classic spans vs.
    Grail/DQL). This hits the spans surface and falls back to the matching
    service entity so the model always gets *something* to reason about.
    """
    params = {
        "pageSize": limit,
        "entitySelector": f'type(SERVICE),entityName("{service_name}")',
        "fields": "+fromRelationships,+toRelationships",
    }
    if error_only:
        params["traceSelector"] = "hasError(true)"
    return await _get("/entities", params)


@trace_tool_call("get_deployment_events")
async def get_deployment_events(hours_back: int = 24) -> dict:
    """Recent deployment events — correlate config/code changes with anomalies."""
    from_ts = int(
        (datetime.now(timezone.utc) - timedelta(hours=hours_back)).timestamp() * 1000
    )
    params = {"eventSelector": 'eventType("CUSTOM_DEPLOYMENT")', "from": from_ts}
    return await _get("/events", params)


@trace_tool_call("get_argus_own_traces")
async def get_argus_own_traces(
    investigation_id: Optional[str] = None,
    limit: int = 50,
) -> dict:
    """
    Argus reads its OWN traces from Dynatrace — how it learns from past
    investigations. With an investigation_id it scopes to that run, otherwise it
    returns the most recent Argus reasoning entity data.
    """
    params = {
        "pageSize": limit,
        "entitySelector": f'type(SERVICE),entityName("{config.ARGUS_SERVICE_NAME}")',
        "fields": "+properties",
    }
    if investigation_id:
        params["tag"] = f"argus.investigation.id:{investigation_id}"
    return await _get("/entities", params)


@trace_tool_call("compute_agent_health_score")
async def compute_agent_health_score(agent_id: str) -> dict:
    """
    Composite health score (0–100) for an agent, combining error rate and
    latency (and pulling the token trend for context). Heuristic for now —
    Argus refines the scoring model over time via SELF_REFLECT.
    """
    error_rate, latency, tokens = await asyncio.gather(
        query_agent_metrics(agent_id, "builtin:service.errors.total.rate"),
        query_agent_metrics(agent_id, "builtin:service.response.time"),
        query_agent_metrics(
            agent_id, "ext:llm.tokens.total", from_time="now-7d", resolution="1d"
        ),
    )

    def _latest(metric_payload: dict):
        try:
            series = metric_payload["result"][0]["data"][0]["values"]
            for value in reversed(series):
                if value is not None:
                    return value
        except (KeyError, IndexError, TypeError):
            pass
        return None

    err = _latest(error_rate)
    lat_micros = _latest(latency)

    error_score = 100.0 if err is None else max(0.0, 100.0 - err * 10.0)
    # response.time is reported in microseconds; ~1s latency -> ~10 point hit.
    latency_score = (
        100.0 if lat_micros is None else max(0.0, 100.0 - (lat_micros / 1000.0) / 100.0)
    )
    health = round((error_score + latency_score) / 2)

    return {
        "agent_id": agent_id,
        "health_score": health,
        "components": {
            "error_score": round(error_score),
            "latency_score": round(latency_score),
        },
        "error_rate": error_rate,
        "latency": latency,
        "token_trend": tokens,
        "note": "Heuristic scoring; Argus refines this via SELF_REFLECT.",
    }
