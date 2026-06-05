"""Central configuration for Argus.

Loads from environment variables (and a local .env if python-dotenv is
installed). Everything degrades gracefully: missing credentials never crash
an import — the relevant subsystem just reports that it isn't configured.
"""

from __future__ import annotations

import os

try:  # optional convenience for local dev
    from dotenv import load_dotenv

    load_dotenv()
except Exception:  # pragma: no cover - dotenv is optional
    pass


def _get(key: str, default: str = "") -> str:
    return os.environ.get(key, default)


def _bool(key: str, default: bool = False) -> bool:
    val = os.environ.get(key)
    if val is None:
        return default
    return val.strip().lower() in ("1", "true", "yes", "on")


# --------------------------------------------------------------------------
# Dynatrace
# --------------------------------------------------------------------------
DYNATRACE_ENV_ID = _get("DYNATRACE_ENV_ID")
DYNATRACE_API_TOKEN = _get("DYNATRACE_API_TOKEN")

# Full OTLP *traces* endpoint. When you pass `endpoint=` directly to the OTLP
# HTTP exporter constructor it is used verbatim, so this must include the
# `/v1/traces` signal path. Derived from the env id when not set explicitly.
DYNATRACE_OTLP_ENDPOINT = _get("DYNATRACE_OTLP_ENDPOINT") or (
    f"https://{DYNATRACE_ENV_ID}.live.dynatrace.com/api/v2/otlp/v1/traces"
    if DYNATRACE_ENV_ID
    else ""
)

# REST API v2 base used by the Dynatrace tool functions.
DYNATRACE_API_BASE = _get("DYNATRACE_API_BASE") or (
    f"https://{DYNATRACE_ENV_ID}.live.dynatrace.com/api/v2"
    if DYNATRACE_ENV_ID
    else ""
)


# --------------------------------------------------------------------------
# Gemini / Google Cloud
# --------------------------------------------------------------------------
# NOTE: set GEMINI_MODEL to your Gemini 3 model id when you have access.
# Defaults to a known-good model so the loop runs out of the box.
GEMINI_MODEL = _get("GEMINI_MODEL", "gemini-2.5-pro")
GOOGLE_CLOUD_PROJECT = _get("GOOGLE_CLOUD_PROJECT")
GOOGLE_CLOUD_LOCATION = _get("GOOGLE_CLOUD_LOCATION", "us-central1")
GOOGLE_API_KEY = _get("GOOGLE_API_KEY") or _get("GEMINI_API_KEY")

# Use Vertex AI when explicitly requested, or when a project is set and no API
# key is available. Otherwise use the Gemini Developer API (api key).
USE_VERTEX = _bool("GOOGLE_GENAI_USE_VERTEXAI") or bool(
    GOOGLE_CLOUD_PROJECT and not GOOGLE_API_KEY
)


# --------------------------------------------------------------------------
# Argus runtime
# --------------------------------------------------------------------------
ARGUS_SERVICE_NAME = _get("ARGUS_SERVICE_NAME", "argus-core")
ARGUS_MAX_ITERATIONS = int(_get("ARGUS_MAX_ITERATIONS", "12"))
OTEL_CONSOLE_FALLBACK = _bool("OTEL_CONSOLE_FALLBACK", True)
INVESTIGATION_STORE_PATH = _get(
    "INVESTIGATION_STORE_PATH",
    os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "investigations.json"),
)
AGENT_REGISTRY_PATH = _get(
    "AGENT_REGISTRY_PATH",
    os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "agents.json"),
)


def dynatrace_configured() -> bool:
    """True when Argus can both export traces to and query Dynatrace."""
    return bool(DYNATRACE_OTLP_ENDPOINT and DYNATRACE_API_TOKEN)


def dynatrace_api_configured() -> bool:
    """True when the REST API v2 tool calls can run."""
    return bool(DYNATRACE_API_BASE and DYNATRACE_API_TOKEN)


def gemini_configured() -> bool:
    return bool(GOOGLE_API_KEY or (USE_VERTEX and GOOGLE_CLOUD_PROJECT))
