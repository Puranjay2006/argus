"""
Self-Improver engine.

Reads Argus's own past investigation traces from Dynatrace, identifies
inefficiencies and reasoning errors, and outputs a concrete improvement plan.

This is the self-referential loop that makes Argus genuinely novel: it uses
the same observability stack it provides to others to make itself smarter.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from argus.memory.investigation_store import accuracy_stats, list_recent
from argus.telemetry.otel_setup import trace_reasoning
from argus.tools import dynatrace

log = logging.getLogger("argus.self_improver")


@trace_reasoning("self_reflect")
async def reflect(limit: int = 20) -> dict:
    """
    Run a full self-reflection cycle:
    1. Read Argus's own Dynatrace traces.
    2. Pull the local investigation history.
    3. Identify patterns in reasoning quality.
    4. Return a concrete improvement plan.
    """
    # Read own traces from Dynatrace
    trace_data = await dynatrace.get_argus_own_traces(limit=limit)

    # Pull stored investigations for richer context
    recent = list_recent(limit=limit)
    stats = accuracy_stats()

    issues = _detect_issues(recent)
    plan = _build_plan(issues, stats)

    return {
        "date": datetime.now(timezone.utc).isoformat(),
        "investigations_analysed": len(recent),
        "dynatrace_traces": trace_data,
        "accuracy_stats": stats,
        "issues_found": issues,
        "improvement_plan": plan,
        "efficiency_rating": _efficiency_rating(stats, issues),
    }


def _detect_issues(recent) -> list[dict]:
    """Scan investigation history for reasoning anti-patterns."""
    issues = []

    for inv in recent:
        tools_used = [t["tool"] for t in inv.tool_calls]

        # Detect redundant tool calls
        seen: dict[str, int] = {}
        for tool_call in inv.tool_calls:
            key = f"{tool_call['tool']}:{str(sorted(tool_call.get('args', {}).items()))}"
            seen[key] = seen.get(key, 0) + 1
        redundant = {k: v for k, v in seen.items() if v > 1}
        if redundant:
            issues.append(
                {
                    "investigation_id": inv.investigation_id,
                    "type": "redundant_tool_calls",
                    "detail": f"Called same tool+args {redundant} times.",
                    "fix": "Cache tool results within an investigation session.",
                }
            )

        # Detect over-tooling (too many calls for simple conclusions)
        if len(tools_used) > 8:
            issues.append(
                {
                    "investigation_id": inv.investigation_id,
                    "type": "excessive_tool_calls",
                    "detail": f"{len(tools_used)} tool calls — likely over-investigating.",
                    "fix": "Set a stricter budget of 6 tool calls before forcing a conclusion.",
                }
            )

        # Detect low confidence despite many tool calls
        if inv.confidence < 50 and len(tools_used) > 4:
            issues.append(
                {
                    "investigation_id": inv.investigation_id,
                    "type": "low_confidence_with_data",
                    "detail": f"Confidence {inv.confidence}% despite {len(tools_used)} tool calls.",
                    "fix": "Improve hypothesis update logic — confidence should rise with each corroborating data point.",
                }
            )

    return issues


def _build_plan(issues: list[dict], stats: dict) -> list[str]:
    plan: list[str] = []

    types = [i["type"] for i in issues]

    if "redundant_tool_calls" in types:
        plan.append(
            "Introduce within-session memoisation for tool calls with identical arguments."
        )

    if "excessive_tool_calls" in types:
        plan.append(
            "Add a hard cap of 8 tool calls per investigation; force a best-effort conclusion at the limit."
        )

    if "low_confidence_with_data" in types:
        plan.append(
            "Revise confidence calibration: each corroborating data point should add at least 10 confidence points."
        )

    if stats.get("accuracy") is not None and stats["accuracy"] < 70:
        plan.append(
            f"Root cause accuracy is {stats['accuracy']}% — review the most recent incorrect "
            "investigations and identify which Dynatrace signals were misleading."
        )

    if not plan:
        plan.append("No significant inefficiencies detected in the recent investigation window. Maintain current strategy.")

    return plan


def _efficiency_rating(stats: dict, issues: list[dict]) -> int:
    """Heuristic efficiency score out of 10."""
    score = 10
    score -= min(len(issues) // 2, 4)  # lose up to 4 pts for detected issues
    if stats.get("accuracy") is not None:
        if stats["accuracy"] < 60:
            score -= 3
        elif stats["accuracy"] < 80:
            score -= 1
    avg_calls = stats.get("avg_tool_calls", 0)
    if avg_calls > 8:
        score -= 2
    elif avg_calls > 5:
        score -= 1
    return max(1, score)
