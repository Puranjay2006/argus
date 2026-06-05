"""
The main Argus agent loop.

Gemini reasons across all five engines using Dynatrace as its eyes. Each
investigation is a self-contained agentic loop: Gemini calls tools, gets
results, forms hypotheses, calls more tools, and produces a final report.

The entire loop is traced in Dynatrace, so Argus can read its own traces later.
"""

from __future__ import annotations

import asyncio
import logging
import os
from typing import AsyncIterator, Optional

from google import genai
from google.genai import types

from argus import config
from argus.memory.investigation_store import Investigation, save
from argus.telemetry.otel_setup import get_tracer
from argus.tools import dynatrace

log = logging.getLogger("argus.agent")

# ---------------------------------------------------------------------------
# Gemini client
# ---------------------------------------------------------------------------

def _build_client() -> genai.Client:
    if config.USE_VERTEX:
        return genai.Client(
            vertexai=True,
            project=config.GOOGLE_CLOUD_PROJECT,
            location=config.GOOGLE_CLOUD_LOCATION,
        )
    # Developer API — uses GOOGLE_API_KEY / GEMINI_API_KEY from env
    return genai.Client(api_key=config.GOOGLE_API_KEY or os.environ.get("GEMINI_API_KEY"))


_client: Optional[genai.Client] = None


def get_client() -> genai.Client:
    global _client
    if _client is None:
        _client = _build_client()
    return _client


# ---------------------------------------------------------------------------
# Tool definitions (what Gemini sees)
# ---------------------------------------------------------------------------

TOOL_DECLARATIONS = types.Tool(
    function_declarations=[
        types.FunctionDeclaration(
            name="query_active_problems",
            description=(
                "Get all active problems detected by Dynatrace across all monitored agents. "
                "Always call this first on FLEET_SCAN and INCIDENT tasks."
            ),
            parameters=types.Schema(
                type="OBJECT",
                properties={
                    "entity_selector": types.Schema(
                        type="STRING",
                        description="Optional: filter to a specific agent service entity.",
                    )
                },
            ),
        ),
        types.FunctionDeclaration(
            name="get_problem_root_cause",
            description="Get deep root cause analysis for a specific Dynatrace problem ID.",
            parameters=types.Schema(
                type="OBJECT",
                properties={
                    "problem_id": types.Schema(type="STRING", description="Dynatrace problem ID, e.g. P-1234567890.")
                },
                required=["problem_id"],
            ),
        ),
        types.FunctionDeclaration(
            name="query_agent_metrics",
            description=(
                "Query time-series metrics for a specific agent. "
                "Key metrics: builtin:service.response.time (latency), "
                "builtin:service.errors.total.rate (error rate), "
                "ext:llm.tokens.total (token usage)."
            ),
            parameters=types.Schema(
                type="OBJECT",
                properties={
                    "agent_id": types.Schema(type="STRING"),
                    "metric": types.Schema(type="STRING"),
                    "from_time": types.Schema(type="STRING", description="e.g. 'now-1h', 'now-24h'"),
                    "resolution": types.Schema(type="STRING", description="e.g. '1m', '5m', '1h'"),
                },
                required=["agent_id", "metric"],
            ),
        ),
        types.FunctionDeclaration(
            name="compare_agent_metrics",
            description=(
                "Compare a metric across multiple agents simultaneously. "
                "Used by the Benchmarker engine."
            ),
            parameters=types.Schema(
                type="OBJECT",
                properties={
                    "agent_ids": types.Schema(
                        type="ARRAY",
                        items=types.Schema(type="STRING"),
                        description="List of Dynatrace entity IDs to compare.",
                    ),
                    "metric": types.Schema(type="STRING"),
                    "from_time": types.Schema(type="STRING"),
                },
                required=["agent_ids", "metric"],
            ),
        ),
        types.FunctionDeclaration(
            name="get_agent_traces",
            description="Fetch distributed traces showing full tool call chains for an agent.",
            parameters=types.Schema(
                type="OBJECT",
                properties={
                    "service_name": types.Schema(type="STRING"),
                    "error_only": types.Schema(type="BOOLEAN"),
                    "limit": types.Schema(type="INTEGER"),
                },
                required=["service_name"],
            ),
        ),
        types.FunctionDeclaration(
            name="get_deployment_events",
            description=(
                "Get recent deployment events to correlate with anomalies. "
                "Always check this when a latency spike or error rate increase is detected."
            ),
            parameters=types.Schema(
                type="OBJECT",
                properties={
                    "hours_back": types.Schema(type="INTEGER", description="How far back to look, e.g. 24.")
                },
            ),
        ),
        types.FunctionDeclaration(
            name="get_argus_own_traces",
            description=(
                "Read Argus's own past investigation traces from Dynatrace. "
                "Use this in SELF_REFLECT mode to analyse past reasoning quality."
            ),
            parameters=types.Schema(
                type="OBJECT",
                properties={
                    "investigation_id": types.Schema(type="STRING", description="Optional: scope to one investigation."),
                    "limit": types.Schema(type="INTEGER"),
                },
            ),
        ),
        types.FunctionDeclaration(
            name="compute_agent_health_score",
            description=(
                "Compute a 0-100 composite health score for an agent combining "
                "error rate, latency, and token cost trends."
            ),
            parameters=types.Schema(
                type="OBJECT",
                properties={
                    "agent_id": types.Schema(type="STRING", description="Dynatrace entity ID or service name.")
                },
                required=["agent_id"],
            ),
        ),
    ]
)

# Map tool name → async function
TOOL_MAP = {
    "query_active_problems": dynatrace.query_active_problems,
    "get_problem_root_cause": dynatrace.get_problem_root_cause,
    "query_agent_metrics": dynatrace.query_agent_metrics,
    "compare_agent_metrics": dynatrace.compare_agent_metrics,
    "get_agent_traces": dynatrace.get_agent_traces,
    "get_deployment_events": dynatrace.get_deployment_events,
    "get_argus_own_traces": dynatrace.get_argus_own_traces,
    "compute_agent_health_score": dynatrace.compute_agent_health_score,
}

# ---------------------------------------------------------------------------
# System prompt
# ---------------------------------------------------------------------------

def _load_system_prompt() -> str:
    path = os.path.join(os.path.dirname(__file__), "prompts", "system.txt")
    try:
        return open(path, encoding="utf-8").read()
    except OSError:
        return "You are Argus, an autonomous AI agent observatory. Investigate AI agent fleets using Dynatrace."


# ---------------------------------------------------------------------------
# Core agent loop
# ---------------------------------------------------------------------------

async def run(task: str, investigation_id: Optional[str] = None) -> dict:
    """
    Run a full Argus investigation.

    task:              what to investigate — e.g.
                       "fleet_scan",
                       "incident P-1234567890",
                       "benchmark SERVICE_A SERVICE_B",
                       "cost_audit",
                       "self_reflect"
    investigation_id:  auto-generated if not provided.

    Returns a dict with the final report, reasoning steps, and tool call log.
    """
    inv = Investigation.new(task)
    if investigation_id:
        inv.investigation_id = investigation_id

    tracer = get_tracer()

    messages: list[types.Content] = [
        types.Content(
            role="user",
            parts=[
                types.Part(
                    text=f"Investigation ID: {inv.investigation_id}\nTask: {task}"
                )
            ],
        )
    ]

    reasoning_steps: list[str] = []
    tool_calls_made: list[dict] = []
    max_iterations = config.ARGUS_MAX_ITERATIONS

    with tracer.start_as_current_span(
        "argus.investigation",
        attributes={
            "argus.investigation.id": inv.investigation_id,
            "argus.task": task,
        },
    ):
        for iteration in range(max_iterations):
            log.debug("Argus iteration %d/%d", iteration + 1, max_iterations)

            response = get_client().models.generate_content(
                model=config.GEMINI_MODEL,
                contents=messages,
                config=types.GenerateContentConfig(
                    system_instruction=_load_system_prompt(),
                    tools=[TOOL_DECLARATIONS],
                    temperature=0.1,
                ),
            )

            candidate = response.candidates[0]
            messages.append(
                types.Content(role="model", parts=candidate.content.parts)
            )

            # Collect text reasoning steps
            for part in candidate.content.parts:
                if hasattr(part, "text") and part.text:
                    reasoning_steps.append(part.text)

            # Check for tool calls
            tool_calls = [
                p for p in candidate.content.parts
                if hasattr(p, "function_call") and p.function_call
            ]

            if not tool_calls:
                # Gemini has stopped calling tools — extract the final report
                final_text = next(
                    (p.text for p in candidate.content.parts if hasattr(p, "text") and p.text),
                    "Investigation complete — no summary produced.",
                )
                inv.complete(final_text, tool_calls_made, reasoning_steps)
                save(inv)
                return {
                    "investigation_id": inv.investigation_id,
                    "task": task,
                    "report": final_text,
                    "reasoning_steps": reasoning_steps,
                    "tool_calls": tool_calls_made,
                    "severity": inv.severity,
                    "confidence": inv.confidence,
                    "duration_ms": inv.duration_ms,
                }

            # Execute all tool calls, then feed results back
            results: list[types.Part] = []
            for part in tool_calls:
                fn = part.function_call
                fn_args = dict(fn.args) if fn.args else {}
                tool_calls_made.append({"tool": fn.name, "args": fn_args})
                log.info("Tool call: %s(%s)", fn.name, fn_args)

                func = TOOL_MAP.get(fn.name)
                if func is None:
                    result = {"error": f"Unknown tool: {fn.name}"}
                else:
                    try:
                        result = await func(**fn_args)
                    except Exception as exc:  # noqa: BLE001
                        log.exception("Tool %s raised: %s", fn.name, exc)
                        result = {"error": str(exc)}

                results.append(
                    types.Part(
                        function_response=types.FunctionResponse(
                            name=fn.name,
                            response={"result": result},
                        )
                    )
                )

            messages.append(types.Content(role="user", parts=results))

    # Hit the iteration cap — force a conclusion
    log.warning("Argus hit max iterations (%d) for task: %s", max_iterations, task)
    forced_report = (
        f"Investigation reached the {max_iterations}-iteration limit. "
        "Partial findings:\n\n" + "\n".join(reasoning_steps[-3:])
    )
    inv.complete(forced_report, tool_calls_made, reasoning_steps)
    save(inv)
    return {
        "investigation_id": inv.investigation_id,
        "task": task,
        "report": forced_report,
        "reasoning_steps": reasoning_steps,
        "tool_calls": tool_calls_made,
        "severity": inv.severity,
        "confidence": inv.confidence,
        "duration_ms": inv.duration_ms,
        "warning": "max_iterations_reached",
    }


# ---------------------------------------------------------------------------
# Streaming variant (for the live reasoning feed in the dashboard)
# ---------------------------------------------------------------------------

async def run_streaming(task: str) -> AsyncIterator[dict]:
    """
    Same as ``run()`` but yields events as they happen so the dashboard can
    stream Argus's reasoning in real time via Server-Sent Events.

    Yields dicts with a ``type`` key:
      - {"type": "tool_call", "tool": ..., "args": ...}
      - {"type": "reasoning", "text": ...}
      - {"type": "done", "report": ..., "investigation_id": ...}
      - {"type": "error", "detail": ...}
    """
    inv = Investigation.new(task)
    messages: list[types.Content] = [
        types.Content(
            role="user",
            parts=[types.Part(text=f"Investigation ID: {inv.investigation_id}\nTask: {task}")],
        )
    ]
    reasoning_steps: list[str] = []
    tool_calls_made: list[dict] = []

    try:
        for iteration in range(config.ARGUS_MAX_ITERATIONS):
            response = get_client().models.generate_content(
                model=config.GEMINI_MODEL,
                contents=messages,
                config=types.GenerateContentConfig(
                    system_instruction=_load_system_prompt(),
                    tools=[TOOL_DECLARATIONS],
                    temperature=0.1,
                ),
            )
            candidate = response.candidates[0]
            messages.append(types.Content(role="model", parts=candidate.content.parts))

            for part in candidate.content.parts:
                if hasattr(part, "text") and part.text:
                    reasoning_steps.append(part.text)
                    yield {"type": "reasoning", "text": part.text}

            tool_calls = [
                p for p in candidate.content.parts
                if hasattr(p, "function_call") and p.function_call
            ]

            if not tool_calls:
                final_text = next(
                    (p.text for p in candidate.content.parts if hasattr(p, "text") and p.text),
                    "",
                )
                inv.complete(final_text, tool_calls_made, reasoning_steps)
                save(inv)
                yield {
                    "type": "done",
                    "investigation_id": inv.investigation_id,
                    "report": final_text,
                    "tool_calls": tool_calls_made,
                    "severity": inv.severity,
                    "confidence": inv.confidence,
                }
                return

            results: list[types.Part] = []
            for part in tool_calls:
                fn = part.function_call
                fn_args = dict(fn.args) if fn.args else {}
                tool_calls_made.append({"tool": fn.name, "args": fn_args})
                yield {"type": "tool_call", "tool": fn.name, "args": fn_args}

                func = TOOL_MAP.get(fn.name)
                if func is None:
                    result = {"error": f"Unknown tool: {fn.name}"}
                else:
                    try:
                        result = await func(**fn_args)
                    except Exception as exc:  # noqa: BLE001
                        result = {"error": str(exc)}

                results.append(
                    types.Part(
                        function_response=types.FunctionResponse(
                            name=fn.name, response={"result": result}
                        )
                    )
                )
            messages.append(types.Content(role="user", parts=results))

    except Exception as exc:  # noqa: BLE001
        log.exception("Streaming investigation failed: %s", exc)
        yield {"type": "error", "detail": str(exc)}
