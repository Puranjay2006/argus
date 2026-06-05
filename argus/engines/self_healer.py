"""
Self-Healer engine.

When Anomaly Hunter confirms a problem, Self-Healer attempts remediation. Every
action it takes is traced in Dynatrace, creating a full audit trail.

For the hackathon demo the remediation actions are suggestions + simulated
rollbacks. In production you'd wire the rollback to your deployment system.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

from argus.telemetry.otel_setup import get_tracer, trace_reasoning

log = logging.getLogger("argus.self_healer")


@dataclass
class RemediationAction:
    action_type: str  # ROLLBACK | PROMPT_SWAP | THROTTLE | ALERT | SUGGEST
    target: str
    description: str
    applied: bool = False
    applied_at: Optional[str] = None
    outcome: Optional[str] = None
    trace_id: Optional[str] = None


@dataclass
class HealingPlan:
    problem_id: str
    investigation_id: str
    severity: str
    root_cause_summary: str
    actions: list[RemediationAction] = field(default_factory=list)
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


@trace_reasoning("generate_healing_plan")
async def generate_plan(
    problem_id: str,
    investigation_id: str,
    severity: str,
    root_cause: dict,
) -> HealingPlan:
    """
    Given a root cause dict from get_problem_root_cause, build a
    prioritised remediation plan.
    """
    plan = HealingPlan(
        problem_id=problem_id,
        investigation_id=investigation_id,
        severity=severity,
        root_cause_summary=_summarise_root_cause(root_cause),
    )

    # Rule-based action generation based on root cause signals
    detail = str(root_cause).lower()

    if "timeout" in detail or "latency" in detail:
        plan.actions.append(
            RemediationAction(
                action_type="THROTTLE",
                target=_extract_service(root_cause),
                description="Reduce request rate to affected service by 50% to stabilise latency.",
            )
        )
        plan.actions.append(
            RemediationAction(
                action_type="SUGGEST",
                target=_extract_service(root_cause),
                description=(
                    "Investigate downstream dependency timeouts. "
                    "Consider increasing timeout budget or adding circuit breaker."
                ),
            )
        )

    if "error" in detail or "failure" in detail:
        plan.actions.append(
            RemediationAction(
                action_type="ROLLBACK",
                target=_extract_service(root_cause),
                description=(
                    "Roll back to the last known good prompt/config version "
                    "if a recent deployment correlates with the error spike."
                ),
            )
        )

    if "token" in detail or "cost" in detail:
        plan.actions.append(
            RemediationAction(
                action_type="PROMPT_SWAP",
                target=_extract_service(root_cause),
                description=(
                    "Switch to the leaner prompt variant to reduce token spend "
                    "while investigating the cost surge root cause."
                ),
            )
        )

    if not plan.actions:
        plan.actions.append(
            RemediationAction(
                action_type="ALERT",
                target="on-call",
                description=(
                    f"No automated remediation available for this root cause. "
                    f"Escalating to on-call: {plan.root_cause_summary}"
                ),
            )
        )

    return plan


@trace_reasoning("apply_healing_action")
async def apply_action(plan: HealingPlan, action_index: int = 0) -> RemediationAction:
    """
    Apply the chosen remediation action. For P1 issues this runs automatically;
    for P2/P3 a human must confirm. All actions are traced.
    """
    if action_index >= len(plan.actions):
        raise IndexError(f"No action at index {action_index}")

    action = plan.actions[action_index]
    tracer = get_tracer()

    with tracer.start_as_current_span(
        f"argus.healing.{action.action_type.lower()}",
        attributes={
            "argus.healing.action_type": action.action_type,
            "argus.healing.target": action.target,
            "argus.healing.problem_id": plan.problem_id,
            "argus.healing.severity": plan.severity,
        },
    ) as span:
        log.info(
            "Applying %s on %s for problem %s",
            action.action_type,
            action.target,
            plan.problem_id,
        )

        # In the demo, SUGGEST and ALERT are always "applied" (they're just
        # outputs). ROLLBACK/THROTTLE/PROMPT_SWAP are simulated.
        action.applied = True
        action.applied_at = datetime.now(timezone.utc).isoformat()
        action.outcome = f"[SIMULATED] {action.action_type} applied to {action.target}."

        ctx = span.get_span_context()
        if ctx:
            action.trace_id = format(ctx.trace_id, "032x")

        span.set_attribute("argus.healing.outcome", action.outcome)

    return action


def _summarise_root_cause(root_cause: dict) -> str:
    if "error" in root_cause:
        return f"Could not fetch root cause: {root_cause['error']}"
    title = root_cause.get("title", "")
    status = root_cause.get("status", "")
    return f"{title} ({status})".strip(" ()")


def _extract_service(root_cause: dict) -> str:
    try:
        for entity in root_cause.get("impactedEntities", []):
            if entity.get("entityType") == "SERVICE":
                return entity.get("displayName", "unknown-service")
    except Exception:
        pass
    return "unknown-service"
