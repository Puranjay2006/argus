"""Convenience re-exports for Argus's tracing decorators.

The real implementations live in ``otel_setup`` so the tracer provider is set
up exactly once. Import from whichever module reads more clearly:

    from argus.telemetry.decorators import trace_reasoning, trace_tool_call
"""

from argus.telemetry.otel_setup import trace_reasoning, trace_tool_call  # noqa: F401

__all__ = ["trace_reasoning", "trace_tool_call"]
