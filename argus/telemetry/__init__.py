"""Argus's own OpenTelemetry instrumentation.

Argus traces every reasoning step and tool call it makes, exporting to the
same Dynatrace backend it uses to watch other agents. This is what makes the
self-improvement loop possible: Argus can read its own traces.
"""

from argus.telemetry.otel_setup import (  # noqa: F401
    get_tracer,
    setup_argus_telemetry,
    trace_reasoning,
    trace_tool_call,
    tracer,
)
