"""
Investigation store — persistent memory across Argus sessions.

Stores the record of every investigation (task, tools called, final report,
whether the root cause was validated correct). This is what the Self-Improver
reads to find patterns in Argus's own reasoning history.

Backed by a local JSON file for the demo. In production you'd swap in Firestore.
"""

from __future__ import annotations

import json
import os
import threading
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

from argus import config

_LOCK = threading.Lock()


@dataclass
class Investigation:
    investigation_id: str
    task: str
    started_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    completed_at: Optional[str] = None
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    reasoning_steps: list[str] = field(default_factory=list)
    report: str = ""
    severity: str = "INFO"
    confidence: int = 0
    root_cause_validated: Optional[bool] = None  # set by user after the fact
    duration_ms: Optional[float] = None

    @classmethod
    def new(cls, task: str) -> "Investigation":
        return cls(
            investigation_id=str(uuid.uuid4())[:8].upper(),
            task=task,
        )

    def complete(self, report: str, tool_calls: list, reasoning_steps: list) -> None:
        self.completed_at = datetime.now(timezone.utc).isoformat()
        self.report = report
        self.tool_calls = tool_calls
        self.reasoning_steps = reasoning_steps

        # parse severity / confidence out of the structured report if present
        for line in report.splitlines():
            if "Severity:" in line:
                for sev in ("P1", "P2", "P3", "INFO"):
                    if sev in line:
                        self.severity = sev
                        break
            if "Confidence:" in line:
                import re

                m = re.search(r"(\d+)%", line)
                if m:
                    self.confidence = int(m.group(1))

        if self.started_at:
            try:
                start = datetime.fromisoformat(self.started_at)
                end = datetime.fromisoformat(self.completed_at)
                self.duration_ms = (end - start).total_seconds() * 1000
            except Exception:
                pass


def _path() -> str:
    return config.INVESTIGATION_STORE_PATH


def _load() -> dict:
    path = _path()
    if not os.path.exists(path):
        return {}
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, json.JSONDecodeError):
        return {}


def _save(data: dict) -> None:
    path = _path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, default=str)


def save(inv: Investigation) -> None:
    with _LOCK:
        data = _load()
        data[inv.investigation_id] = asdict(inv)
        _save(data)


def get(investigation_id: str) -> Optional[Investigation]:
    raw = _load().get(investigation_id)
    return Investigation(**raw) if raw else None


def list_recent(limit: int = 20) -> list[Investigation]:
    data = _load()
    items = sorted(data.values(), key=lambda x: x.get("started_at", ""), reverse=True)
    return [Investigation(**item) for item in items[:limit]]


def validate_root_cause(investigation_id: str, correct: bool) -> bool:
    """Let a human mark whether Argus's root cause was right."""
    with _LOCK:
        data = _load()
        if investigation_id not in data:
            return False
        data[investigation_id]["root_cause_validated"] = correct
        _save(data)
    return True


def accuracy_stats() -> dict:
    """Return Argus's accuracy rate based on human-validated investigations."""
    items = list_recent(limit=1000)
    validated = [i for i in items if i.root_cause_validated is not None]
    if not validated:
        return {"validated": 0, "correct": 0, "accuracy": None}
    correct = sum(1 for i in validated if i.root_cause_validated)
    return {
        "validated": len(validated),
        "correct": correct,
        "accuracy": round(correct / len(validated) * 100, 1),
        "avg_tool_calls": round(
            sum(len(i.tool_calls) for i in items) / max(len(items), 1), 1
        ),
        "avg_duration_ms": round(
            sum(i.duration_ms or 0 for i in items) / max(len(items), 1), 0
        ),
    }
