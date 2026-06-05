"""
Decorators for custom function tracing within instrumented agents.

Usage:
    from argus_sdk.decorators import argus_trace

    @argus_trace("my_custom_step")
    async def process_document(doc):
        ...
"""

from __future__ import annotations

import inspect
import time
from functools import wraps

from opentelemetry import trace
from opentelemetry.trace import Status, StatusCode


def argus_trace(span_name: str, **extra_attrs):
    """Decorator: wrap any function in an Argus-compatible OTel span."""

    def decorator(func):
        if inspect.iscoroutinefunction(func):
            @wraps(func)
            async def async_wrapper(*args, **kwargs):
                tracer = trace.get_tracer("argus_sdk")
                with tracer.start_as_current_span(span_name, attributes=dict(extra_attrs)) as span:
                    start = time.time()
                    try:
                        result = await func(*args, **kwargs)
                        span.set_attribute("success", True)
                        return result
                    except Exception as exc:  # noqa: BLE001
                        span.set_attribute("success", False)
                        span.set_status(Status(StatusCode.ERROR, str(exc)))
                        span.record_exception(exc)
                        raise
                    finally:
                        span.set_attribute("duration_ms", (time.time() - start) * 1000)
            return async_wrapper

        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            tracer = trace.get_tracer("argus_sdk")
            with tracer.start_as_current_span(span_name, attributes=dict(extra_attrs)) as span:
                start = time.time()
                try:
                    result = func(*args, **kwargs)
                    span.set_attribute("success", True)
                    return result
                except Exception as exc:  # noqa: BLE001
                    span.set_attribute("success", False)
                    span.set_status(Status(StatusCode.ERROR, str(exc)))
                    span.record_exception(exc)
                    raise
                finally:
                    span.set_attribute("duration_ms", (time.time() - start) * 1000)
        return sync_wrapper

    return decorator
