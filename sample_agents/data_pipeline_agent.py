"""
Demo agent: Data Pipeline

Processes data records through a multi-step pipeline. Instruments itself with
OTel → Dynatrace so Argus can monitor it.

Run standalone:
    python sample_agents/data_pipeline_agent.py

Inject a high error rate for the demo:
    INJECT_FAILURE=1 python sample_agents/data_pipeline_agent.py
"""

from __future__ import annotations

import asyncio
import logging
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.trace import Status, StatusCode

from argus import config

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("data-pipeline-agent")


def _setup_telemetry():
    resource = Resource.create(
        {
            "service.name": "data-pipeline-agent",
            "service.version": "v1",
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
    return trace.get_tracer("data-pipeline-agent")


tracer = _setup_telemetry()
INJECT_FAILURE = os.environ.get("INJECT_FAILURE", "0") == "1"


async def _fetch_records(batch_id: str) -> list[dict]:
    with tracer.start_as_current_span(
        "pipeline.fetch_records", attributes={"batch.id": batch_id}
    ) as span:
        await asyncio.sleep(0.03)
        records = [{"id": f"rec-{i}", "value": random.randint(1, 100)} for i in range(10)]
        span.set_attribute("records.fetched", len(records))
        return records


async def _transform(records: list[dict]) -> list[dict]:
    with tracer.start_as_current_span("pipeline.transform") as span:
        if INJECT_FAILURE and random.random() < 0.4:
            span.set_status(Status(StatusCode.ERROR, "Schema validation failed"))
            span.set_attribute("error", True)
            raise ValueError("Schema validation failed: unexpected null in 'value' field")
        await asyncio.sleep(0.02)
        transformed = [{"id": r["id"], "value_doubled": r["value"] * 2} for r in records]
        span.set_attribute("records.transformed", len(transformed))
        return transformed


async def _load(records: list[dict], destination: str = "warehouse") -> int:
    with tracer.start_as_current_span(
        "pipeline.load", attributes={"destination": destination}
    ) as span:
        await asyncio.sleep(0.04)
        span.set_attribute("records.loaded", len(records))
        return len(records)


async def run_pipeline(batch_id: str) -> dict:
    with tracer.start_as_current_span(
        "data-pipeline-agent.invocation",
        attributes={"batch.id": batch_id, "inject_failure": INJECT_FAILURE},
    ) as span:
        try:
            records = await _fetch_records(batch_id)
            transformed = await _transform(records)
            loaded = await _load(transformed)
            span.set_attribute("agent.success", True)
            return {"batch_id": batch_id, "records_loaded": loaded, "status": "ok"}
        except Exception as exc:  # noqa: BLE001
            span.set_attribute("agent.success", False)
            span.set_status(Status(StatusCode.ERROR, str(exc)))
            span.record_exception(exc)
            return {"batch_id": batch_id, "status": "error", "error": str(exc)}


async def _main():
    for i in range(5):
        result = await run_pipeline(f"batch-{i:03d}")
        log.info("Pipeline result: %s", result)


if __name__ == "__main__":
    asyncio.run(_main())
