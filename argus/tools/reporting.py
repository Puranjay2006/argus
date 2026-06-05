"""
Report generation helpers.

Argus's final answer is free-text from Gemini, but for incidents we render a
consistent boxed report so the dashboard (and the demo) always look the same.
"""

from __future__ import annotations

import textwrap
from dataclasses import dataclass, field
from typing import Optional

_WIDTH = 63


def _line(text: str = "") -> str:
    return "│ " + text.ljust(_WIDTH - 2) + "│"


def _rule(char: str = "─") -> str:
    return "├" + char * (_WIDTH - 1) + "┤"


def _wrap(text: str, indent: str = "") -> list[str]:
    out: list[str] = []
    for raw in text.splitlines() or [""]:
        wrapped = textwrap.wrap(raw, width=_WIDTH - 3 - len(indent)) or [""]
        out.extend(_line(indent + chunk) for chunk in wrapped)
    return out


@dataclass
class IncidentReport:
    investigation_id: str
    severity: str = "INFO"  # P1 | P2 | P3 | INFO
    confidence: int = 0  # 0-100
    summary: str = ""
    root_cause: str = ""
    evidence: list[str] = field(default_factory=list)
    actions: list[str] = field(default_factory=list)
    affected_requests: Optional[int] = None
    cost_implication: Optional[str] = None

    def render(self) -> str:
        rows: list[str] = []
        rows.append("┌" + "─" * (_WIDTH - 1) + "┐")
        rows.append(_line("ARGUS INVESTIGATION REPORT"))
        rows.append(_line(f"ID: {self.investigation_id}"))
        rows.append(_line(f"Severity: {self.severity}"))
        rows.append(_line(f"Confidence: {self.confidence}%"))
        rows.append(_rule())
        rows.append(_line("SUMMARY"))
        rows.extend(_wrap(self.summary or "—"))
        rows.append(_rule())
        rows.append(_line("ROOT CAUSE"))
        rows.extend(_wrap(self.root_cause or "—"))
        if self.evidence:
            rows.append(_line("Evidence:"))
            for item in self.evidence:
                rows.extend(_wrap(f"- {item}"))
        rows.append(_rule())
        rows.append(_line("RECOMMENDED ACTIONS"))
        for idx, action in enumerate(self.actions, 1):
            rows.extend(_wrap(f"{idx}. {action}"))
        if not self.actions:
            rows.append(_line("—"))
        rows.append(_rule())
        rows.append(_line("IMPACT"))
        rows.extend(
            _wrap(f"Estimated affected requests: {self.affected_requests if self.affected_requests is not None else '—'}")
        )
        rows.extend(_wrap(f"Cost implication: {self.cost_implication or '—'}"))
        rows.append("└" + "─" * (_WIDTH - 1) + "┘")
        return "\n".join(rows)


def render_incident(**kwargs) -> str:
    """Convenience: build and render an IncidentReport from keyword fields."""
    return IncidentReport(**kwargs).render()
