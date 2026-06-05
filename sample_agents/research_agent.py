"""
Demo agent: Research Agent

Answers research questions using a Gemini loop with simulated web-search and
summarisation tools. Instruments itself with OTel → Dynatrace.

Run standalone:
    python sample_agents/research_agent.py

Inject high token usage for the Cost Analyst demo:
    INJECT_HIGH_TOKENS=1 python sample_agents/research_agent.py
"""

from __future__ import annotations

import asyncio
import logging
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.trace import Status, StatusCode

from argus import config

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("research-agent")

INJECT_HIGH_TOKENS = os.environ.get("INJECT_HIGH_TOKENS", "0") == "1"


def _setup_telemetry():
    resource = Resource.create(
        {
            "service.name": "research-agent",
            "service.version": "v2",
            "argus.monitored": "true",
        }
    )
    provider = TracerProvider(resource=resource)
    if config.dynatrace_configured():
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

        exporter = OTLPSpanExporter(
            endpoint=config.DYNATRACE_OTLP_ENDPOINT,
            headers={"Authorization": f"Api-Token {config.DYNATRACE_API_TOKEN}"},
        )
        provider.add_span_processor(BatchSpanProcessor(exporter))
    else:
        from opentelemetry.sdk.trace.export import ConsoleSpanExporter
        provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))

    trace.set_tracer_provider(provider)
    return trace.get_tracer("research-agent")


tracer = _setup_telemetry()


async def _web_search(query: str) -> list[str]:
    """Simulated web search — returns a list of snippet strings."""
    with tracer.start_as_current_span(
        "tool.web_search", attributes={"query": query}
    ) as span:
        # Bloated context when failure mode is active
        latency = 0.5 if INJECT_HIGH_TOKENS else 0.1
        await asyncio.sleep(latency)
        results = [
            f"Result {i}: A relevant snippet about '{query}'." for i in range(3 if not INJECT_HIGH_TOKENS else 20)
        ]
        span.set_attribute("results.count", len(results))
        return results


async def _summarise(snippets: list[str], question: str) -> str:
    """Simulated Gemini summarisation call."""
    with tracer.start_as_current_span(
        "tool.summarise",
        attributes={
            "input_tokens": len(" ".join(snippets)) // 4,  # rough estimate
            "inject_high_tokens": INJECT_HIGH_TOKENS,
        },
    ) as span:
        await asyncio.sleep(0.15)
        summary = f"Based on {len(snippets)} sources, here is a summary answering '{question}': [...]"
        span.set_attribute("output_tokens", len(summary) // 4)
        return summary


async def research(question: str) -> dict:
    start = time.time()
    with tracer.start_as_current_span(
        "research-agent.invocation",
        attributes={
            "agent.name": "research-agent",
            "question.length": len(question),
            "inject_high_tokens": INJECT_HIGH_TOKENS,
        },
    ) as span:
        try:
            snippets = await _web_search(question)
            answer = await _summarise(snippets, question)
            duration_ms = (time.time() - start) * 1000
            span.set_attribute("agent.success", True)
            span.set_attribute("duration_ms", duration_ms)
            span.set_attribute(
                "total_tokens_estimate",
                sum(len(s) for s in snippets) // 4 + len(answer) // 4,
            )
            return {"question": question, "answer": answer, "duration_ms": round(duration_ms)}
        except Exception as exc:  # noqa: BLE001
            span.set_attribute("agent.success", False)
            span.set_status(Status(StatusCode.ERROR, str(exc)))
            span.record_exception(exc)
            return {"question": question, "error": str(exc)}


async def _main():
    questions = [
        "What are the latest developments in AI agent observability?",
        "How does OpenTelemetry work with Dynatrace?",
        "What is the best way to reduce LLM token costs in production?",
    ]
    for q in questions:
        result = await research(q)
        log.info("Research result: %s\n", result)


if __name__ == "__main__":
    asyncio.run(_main())
