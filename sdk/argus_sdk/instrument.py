"""
ArgusWatcher — the one-line instrumentation wrapper.

Usage:
    from argus_sdk import argus
    argus.watch(my_agent, name="customer-support-agent")
"""

from __future__ import annotations

import inspect
import os
import time
from functools import wraps
from typing import Optional

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.trace import Status, StatusCode


class ArgusWatcher:
    """Wraps any agent function with full Argus/Dynatrace observability."""

    def __init__(self):
        self._tracers: dict[str, trace.Tracer] = {}

    def _get_tracer(self, agent_name: str, version: str = "1.0.0") -> trace.Tracer:
        if agent_name not in self._tracers:
            resource = Resource.create(
                {
                    "service.name": agent_name,
                    "service.version": version,
                    "argus.monitored": "true",
                }
            )
            provider = TracerProvider(resource=resource)

            dt_endpoint = os.environ.get("DYNATRACE_OTLP_ENDPOINT", "")
            dt_token = os.environ.get("DYNATRACE_API_TOKEN", "")

            if dt_endpoint and dt_token:
                from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
                    OTLPSpanExporter,
                )

                exporter = OTLPSpanExporter(
                    endpoint=dt_endpoint,
                    headers={"Authorization": f"Api-Token {dt_token}"},
                )
            else:
                from opentelemetry.sdk.trace.export import ConsoleSpanExporter

                exporter = ConsoleSpanExporter()

            provider.add_span_processor(BatchSpanProcessor(exporter))
            trace.set_tracer_provider(provider)
            self._tracers[agent_name] = trace.get_tracer(agent_name)

        return self._tracers[agent_name]

    def watch(self, agent_func, name: str, version: str = "1.0.0"):
        """
        Wrap an agent function with Argus observability.

        Works for both sync and async agent functions.

        Parameters
        ----------
        agent_func:  the callable to instrument
        name:        the service name that appears in Dynatrace
        version:     optional semantic version string
        """
        agent_tracer = self._get_tracer(name, version)

        if inspect.iscoroutinefunction(agent_func):
            @wraps(agent_func)
            async def async_wrapper(*args, **kwargs):
                input_str = str(kwargs.get("prompt", kwargs.get("query", kwargs.get("task", ""))))
                with agent_tracer.start_as_current_span(
                    f"{name}.invocation",
                    attributes={
                        "agent.name": name,
                        "agent.version": version,
                        "agent.input.length": len(input_str),
                    },
                ) as span:
                    start = time.time()
                    try:
                        result = await agent_func(*args, **kwargs)
                        span.set_attribute("agent.success", True)
                        span.set_attribute("agent.output.length", len(str(result)))
                        return result
                    except Exception as exc:  # noqa: BLE001
                        span.set_attribute("agent.success", False)
                        span.set_attribute("agent.error", str(exc))
                        span.set_status(Status(StatusCode.ERROR, str(exc)))
                        span.record_exception(exc)
                        raise
                    finally:
                        span.set_attribute("agent.duration_ms", (time.time() - start) * 1000)

            return async_wrapper

        @wraps(agent_func)
        def sync_wrapper(*args, **kwargs):
            input_str = str(kwargs.get("prompt", kwargs.get("query", kwargs.get("task", ""))))
            with agent_tracer.start_as_current_span(
                f"{name}.invocation",
                attributes={
                    "agent.name": name,
                    "agent.version": version,
                    "agent.input.length": len(input_str),
                },
            ) as span:
                start = time.time()
                try:
                    result = agent_func(*args, **kwargs)
                    span.set_attribute("agent.success", True)
                    span.set_attribute("agent.output.length", len(str(result)))
                    return result
                except Exception as exc:  # noqa: BLE001
                    span.set_attribute("agent.success", False)
                    span.set_attribute("agent.error", str(exc))
                    span.set_status(Status(StatusCode.ERROR, str(exc)))
                    span.record_exception(exc)
                    raise
                finally:
                    span.set_attribute("agent.duration_ms", (time.time() - start) * 1000)

        return sync_wrapper
