# Argus — The All-Seeing AI Agent Observatory

> Google Cloud Rapid Agent Hackathon · Dynatrace Track · 2026

**"Your AI agents are running. You have no idea what they're doing. Argus does."**

Argus is a Gemini-powered meta-intelligence platform that monitors, benchmarks,
diagnoses, and autonomously optimises every AI agent in your stack —
using Dynatrace as the universal observability backbone.

The audacious part: **Argus monitors itself.** Every reasoning step is traced in Dynatrace.
Argus reads its own traces to improve its future investigations.

## Live Demo

🔗 [argus.yourdomain.com](https://argus.yourdomain.com) *(update after deploy)*  
📹 [Watch the 3-minute demo](https://youtube.com/YOUR_LINK) *(update after recording)*

## Architecture

![Architecture Diagram](docs/architecture.png)

## What Argus Does

- 🔍 **Anomaly Hunter** — Detects problems across your AI fleet before users do
- 📊 **Benchmarker** — Statistically compares agent variants (model, prompt, config)
- 🔧 **Self-Healer** — Attempts autonomous remediation of detected issues
- 💰 **Cost Analyst** — Tracks token spend and surfaces optimisation opportunities
- 🪞 **Self-Improvement Loop** — Reads its own Dynatrace traces to improve reasoning

## Stack

| Layer | Technology |
|---|---|
| **AI Agent** | Gemini 2.5 Pro · Google Gen AI SDK |
| **Observability** | Dynatrace · OpenTelemetry |
| **Backend** | FastAPI · Python 3.11 |
| **Frontend** | React · Vite · Tailwind CSS |
| **Hosting** | Google Cloud Run |

## Quick Start

### 1. Clone and configure

```bash
git clone https://github.com/YOUR_USERNAME/argus
cd argus
cp .env.example .env
# Fill in DYNATRACE_ENV_ID, DYNATRACE_API_TOKEN, GOOGLE_API_KEY
```

### 2. Install and run locally

```bash
pip install -r requirements.txt
uvicorn api.main:app --reload --port 8000
```

API docs at http://localhost:8000/docs

### 3. Seed the demo fleet

```bash
curl -X POST http://localhost:8000/agents/seed/demo
```

### 4. Run the sample agents

```bash
# Normal operation
python sample_agents/customer_support_agent.py
python sample_agents/data_pipeline_agent.py
python sample_agents/research_agent.py

# Inject a failure (triggers Argus's Anomaly Hunter in the demo)
INJECT_FAILURE=1 python sample_agents/customer_support_agent.py
```

### 5. Trigger an investigation

```bash
# Fleet scan
curl -X POST http://localhost:8000/investigations/ \
  -H "Content-Type: application/json" \
  -d '{"task": "fleet_scan"}'

# Live streaming (for the dashboard)
curl -N "http://localhost:8000/investigations/stream?task=fleet_scan"
```

### 6. Deploy to Cloud Run

```bash
export GOOGLE_CLOUD_PROJECT=your-project-id
export DYNATRACE_API_TOKEN=dt0c01.your.token
export DYNATRACE_ENV_ID=your-env-id
export GOOGLE_API_KEY=your-gemini-key
./infra/deploy.sh
```

## Instrument Your Own Agent

```python
from argus_sdk import argus

@argus.watch(name="my-agent")
async def my_agent(prompt: str) -> str:
    # ... your existing code unchanged ...
    return response
```

One line. Any agent. Full Dynatrace observability.

## Repo Structure

```
argus/
├── argus/               # Core Argus agent
│   ├── agent.py         # Main Gemini reasoning loop
│   ├── config.py        # Configuration
│   ├── engines/         # Five intelligence engines
│   ├── tools/           # Dynatrace tool functions
│   ├── telemetry/       # Argus's own OTel instrumentation
│   ├── memory/          # Cross-session investigation store
│   └── prompts/         # System prompts
├── sdk/argus_sdk/       # One-line instrumentation SDK
├── api/                 # FastAPI backend
├── frontend/            # React dashboard
├── sample_agents/       # Demo agents (instrumented with OTel)
└── infra/               # Cloud Run deploy scripts
```

## Licence

MIT
