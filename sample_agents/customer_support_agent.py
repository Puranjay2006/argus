"""
Demo agent: Customer Support

Handles customer queries using a simple Gemini loop. Instruments itself with
the Argus SDK so all invocations show up in Dynatrace — this is one of the
agents Argus monitors in the hackathon demo.

Run standalone:
    python sample_agents/customer_support_agent.py

In the demo: deliberately inject a timeout failure via the INJECT_FAILURE env
var to trigger Argus's Anomaly Hunter:
    INJECT_FAILURE=1 python sample_agents/customer_support_agent.py
"""

from __future__ import annotations

import asyncio
import logging
import os
import sys

# Make sure the project root is on the path when run standalone
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.trace import Status, StatusCode

from argus import config

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("customer-support-agent")

# ---------------------------------------------------------------------------
# Set up OTel → Dynatrace for this agent
# ---------------------------------------------------------------------------

def _setup_telemetry():
    resource = Resource.create(
        {
            "service.name": "customer-support-agent",
            "service.version": "v3",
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
        log.info("Tracing → Dynatrace")
    else:
        from opentelemetry.sdk.trace.export import ConsoleSpanExporter
        provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
        log.warning("Dynatrace not configured — traces go to console")

    trace.set_tracer_provider(provider)
    return trace.get_tracer("customer-support-agent")


tracer = _setup_telemetry()

# ---------------------------------------------------------------------------
# Simulated knowledge base lookup (the tool that "times out" in the demo)
# ---------------------------------------------------------------------------

async def lookup_customer_history(customer_id: str) -> dict:
    """Look up a customer's order history. Injects a timeout in demo failure mode."""
    inject_failure = os.environ.get("INJECT_FAILURE", "0") == "1"

    with tracer.start_as_current_span(
        "tool.lookup_customer_history",
        attributes={"customer.id": customer_id, "inject_failure": inject_failure},
    ) as span:
        if inject_failure:
            # Simulate a 3-second timeout — exactly what the demo script triggers
            await asyncio.sleep(3.1)
            span.set_status(Status(StatusCode.ERROR, "Database timeout after 3000ms"))
            span.set_attribute("error", True)
            raise TimeoutError("Database timeout after 3000ms")

        await asyncio.sleep(0.05)  # normal latency
        span.set_attribute("records_found", 3)
        return {
            "customer_id": customer_id,
            "orders": [
                {"order_id": "ORD-001", "status": "delivered"},
                {"order_id": "ORD-002", "status": "in_transit"},
                {"order_id": "ORD-003", "status": "processing"},
            ],
        }


# ---------------------------------------------------------------------------
# Agent logic
# ---------------------------------------------------------------------------

async def handle_query(query: str, customer_id: str = "C-42") -> str:
    """Process one customer support query end-to-end."""
    with tracer.start_as_current_span(
        "customer-support-agent.invocation",
        attributes={
            "agent.name": "customer-support-agent",
            "input.length": len(query),
            "customer.id": customer_id,
        },
    ) as span:
        try:
            history = await lookup_customer_history(customer_id)
            response = (
                f"Hello! I found {len(history['orders'])} orders for customer {customer_id}. "
                f"Your most recent order ({history['orders'][0]['order_id']}) is "
                f"{history['orders'][0]['status']}. "
                f"How can I help with: '{query}'?"
            )
            span.set_attribute("agent.success", True)
            span.set_attribute("output.length", len(response))
            return response
        except TimeoutError as exc:
            span.set_status(Status(StatusCode.ERROR, str(exc)))
            span.set_attribute("agent.success", False)
            span.record_exception(exc)
            return f"I'm sorry, I'm having trouble looking up your account right now. Please try again shortly."


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

async def _main():
    queries = [
        "Where is my order?",
        "I want to return something.",
        "Can you update my address?",
    ]
    for q in queries:
        log.info("Query: %s", q)
        reply = await handle_query(q)
        log.info("Reply: %s\n", reply)


if __name__ == "__main__":
    asyncio.run(_main())
