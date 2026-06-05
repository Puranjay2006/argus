"""
Argus instruments itself. Every reasoning step and tool call is traced in
Dynatrace via OpenTelemetry — making Argus fully observable, exactly like the
agents it monitors.

Degrades gracefully: if Dynatrace isn't configured, spans go to the console
(or are dropped) so Argus still runs locally without any credentials.
"""

from __future__ import annotations

import functools
import inspect
import logging

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
from opentelemetry.trace import Status, StatusCode

from argus import config

log = logging.getLogger("argus.telemetry")

_TRACER = None


def setup_argus_telemetry():
    """Configure the global tracer provider for Argus. Idempotent."""
    global _TRACER
    if _TRACER is not None:
        return _TRACER

    resource = Resource.create(
        {
            "service.name": config.ARGUS_SERVICE_NAME,
            "service.version": "1.0.0",
            "argus.component": "self-monitoring",
        }
    )
    provider = TracerProvider(resource=resource)

    if config.dynatrace_configured():
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
            OTLPSpanExporter,
        )

        exporter = OTLPSpanExporter(
            endpoint=config.DYNATRACE_OTLP_ENDPOINT,
            headers={"Authorization": f"Api-Token {config.DYNATRACE_API_TOKEN}"},
        )
        provider.add_span_processor(BatchSpanProcessor(exporter))
        log.info("Argus telemetry -> Dynatrace (%s)", config.DYNATRACE_OTLP_ENDPOINT)
    elif config.OTEL_CONSOLE_FALLBACK:
        provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
        log.warning("Dynatrace not configured — Argus spans go to the console.")
    else:
        log.warning("Dynatrace not configured and console fallback off — spans dropped.")

    trace.set_tracer_provider(provider)
    _TRACER = trace.get_tracer("argus.core")
    return _TRACER


def get_tracer():
    return setup_argus_telemetry()


def _wrap(span_name: str, base_attrs: dict, func):
    """Wrap a sync or async function in an Argus span."""

    if inspect.iscoroutinefunction(func):

        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            tracer = get_tracer()
            with tracer.start_as_current_span(span_name, attributes=dict(base_attrs)) as span:
                try:
                    result = await func(*args, **kwargs)
                    span.set_attribute("argus.success", True)
                    return result
                except Exception as exc:  # noqa: BLE001 - re-raised below
                    span.set_attribute("argus.success", False)
                    span.record_exception(exc)
                    span.set_status(Status(StatusCode.ERROR, str(exc)))
                    raise

        return async_wrapper

    @functools.wraps(func)
    def sync_wrapper(*args, **kwargs):
        tracer = get_tracer()
        with tracer.start_as_current_span(span_name, attributes=dict(base_attrs)) as span:
            try:
                result = func(*args, **kwargs)
                span.set_attribute("argus.success", True)
                return result
            except Exception as exc:  # noqa: BLE001 - re-raised below
                span.set_attribute("argus.success", False)
                span.record_exception(exc)
                span.set_status(Status(StatusCode.ERROR, str(exc)))
                raise

    return sync_wrapper


def trace_reasoning(reasoning_type: str):
    """Decorator: wrap an Argus reasoning step in a Dynatrace span."""

    def decorator(func):
        return _wrap(
            f"argus.reasoning.{reasoning_type}",
            {"argus.reasoning.type": reasoning_type, "argus.engine": func.__name__},
            func,
        )

    return decorator


def trace_tool_call(tool_name: str):
    """Decorator: wrap an Argus tool call in a Dynatrace span."""

    def decorator(func):
        return _wrap(
            f"argus.tool.{tool_name}",
            {"argus.tool.name": tool_name},
            func,
        )

    return decorator


# Initialise on import so `from argus.telemetry.otel_setup import tracer` works.
tracer = setup_argus_telemetry()
