# PantryPilot — Zero-Waste Meal Planner & Grocery Concierge

> **Synthetic / Toy Project Notice:** PantryPilot was built for the **AI in 5 Days** capstone assessment (Track: **Concierge Agents / Agents for Good — Sustainability**). All pantry items, recipes, prices, orders, and user profiles are **strictly synthetic toy data**. Zero internal code, real customer data, internal URLs, or credentials are included.

[![CI](https://img.shields.io/badge/CI-GitHub%20Actions-blue)](#infrastructure--cicd)
[![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-blue)](#quickstart)
[![Google ADK](https://img.shields.io/badge/Google-ADK%201.x-4285F4)](https://google.github.io/adk-docs/)
[![License](https://img.shields.io/badge/license-Apache--2.0-green)](LICENSE)

---

## Problem & Solution

**Problem:** Households routinely discard 30–40% of purchased groceries because perishable ingredients expire unnoticed, weekly meal planning ignores what is already on hand, and balancing allergies, nutrition targets, and grocery budgets manually is tedious and error-prone.

**Solution:** **PantryPilot** is a production-structured multi-agent system built with **Google ADK (Python)** that:
1. Tracks a synthetic SQLite pantry via both typed `FunctionTool`s and a real standalone **FastMCP** stdio server (`McpToolset`).
2. Persists household allergies, dietary preferences, budgets, and calorie/protein targets across sessions using ADK `user:` state, `SqliteSessionService`, `MemoryService` (`preload_memory` / `load_memory`), `EventsCompactionConfig`, and versioned artifacts (`meal_plan.md`).
3. Orchestrates a **Parallel → Loop → Sequential** multi-agent pipeline:
   - **Parallel fan-out** (`ParallelAgent`): expiry audit + allergy-safe recipe search + price lookup.
   - **Critic-refiner loop** (`LoopAgent`, `max_iterations=3`): drafts a plan, runs deterministic allergen, budget, and macro checks, and exits cleanly via `exit_loop` (`escalate=True`) once approved.
   - **Sequential fulfillment** (`SequentialAgent`): builds the final aisle-grouped shopping list and exports a versioned `meal_plan.md` artifact.
4. Enforces **deterministic guardrails** (prompt-injection blocking, secret/PII redaction, allergen tool-call gate) and **Human-in-the-Loop (HITL)** confirmation (`tool_context.request_confirmation`) whenever a synthetic grocery order exceeds the configured threshold (`$35` default).
5. Ships ready to operate with **OpenTelemetry** tracing/metrics, structured JSON logs with `trace_id`, a custom ADK `BasePlugin`, `ReflectAndRetryToolPlugin`, FastAPI (`get_fast_api_app` + `/healthz`, `/readyz`, `/metrics`), **A2A** (`to_a2a`), ADK evaluations, hardened multi-stage **Docker**, **Terraform** for Cloud Run + GCS + Artifact Registry, a **Vertex AI Agent Engine** deploy script, and **GitHub Actions** CI/CD.

---

## Architecture

```mermaid
flowchart TD
    User["User / Client / A2A Peer"]
    API["FastAPI (server.py) or A2A (a2a_server.py)"]
    App["ADK App (EventsCompactionConfig, ResumabilityConfig, Plugins)"]
    Root["pantrypilot_coordinator (LlmAgent)"]

    User --> API --> App --> Root

    Root -->|"transfer"| PM["pantry_manager (LlmAgent)"]
    Root -->|"transfer"| PC["preference_coach (LlmAgent)"]
    Root -->|"AgentTool"| Pipe["meal_planning_pipeline (SequentialAgent)"]
    Root -->|"HITL tool"| Order["submit_grocery_order"]

    PM -->|"McpToolset (stdio)"| MCP["pantry_mcp.py (FastMCP)"]
    MCP --> DB[("Synthetic SQLite DB")]
    PM --> DB

    PC --> State["user: Session State"]
    PC --> Mem["MemoryService (load/preload_memory)"]

    subgraph Pipe["meal_planning_pipeline (SequentialAgent)"]
        direction TB
        Par["parallel_meal_research (ParallelAgent)"]
        P1["expiry_auditor"]
        P2["recipe_scout"]
        P3["price_estimator"]
        Par --> P1 & P2 & P3

        Loop["meal_plan_refinement_loop (LoopAgent)"]
        D["meal_plan_drafter"] --> C["plan_critic"] --> R["plan_refiner (exit_loop)"]
        R -.->|"REVISE"| D

        Ful["fulfillment_pipeline (SequentialAgent)"]
        F1["shopping_list_builder"] --> F2["artifact_publisher (meal_plan.md)"]

        P1 & P2 & P3 --> Loop --> Ful
    end

    App --- Obs["PantryPilotObservabilityPlugin (OTel + JSON logs + /metrics)"]
    App --- Retry["ReflectAndRetryToolPlugin"]
```

---

## Evaluation Criteria Coverage (AI in 5 Days)

| Criterion | Implementation Highlights | Key Files |
| :--- | :--- | :--- |
| **1. Tool & Interface Design** | Typed `FunctionTool`s with Pydantic v2 validation, docstrings, structured `{"status": "ok" \| "error"}` responses, explicit `ToolContext`, standalone **FastMCP** stdio server (`mcp_list_pantry`, `mcp_get_expiring`, `mcp_upsert_pantry_item`, `pantry://summary` resource) connected via `McpToolset` with allow-list `tool_filter` & timeout, HITL `request_confirmation`, and **A2A** (`to_a2a`). | [models.py](pantrypilot/models.py), [pantry_mcp.py](pantrypilot/mcp_server/pantry_mcp.py), [pantry_tools.py](pantrypilot/tools/pantry_tools.py), [recipe_tools.py](pantrypilot/tools/recipe_tools.py), [grocery_tools.py](pantrypilot/tools/grocery_tools.py), [a2a_server.py](a2a_server.py) |
| **2. Context & Memory** | Persistent `SqliteSessionService` (pluggable with `DatabaseSessionService` / `VertexAiSessionService`), `user:`-scoped cross-session household preferences, `temp:` scratch keys, `EventsCompactionConfig` sliding-window compaction, optional `ContextCacheConfig`, `MemoryService` with `preload_memory` + `load_memory` + `after_agent_callback` auto-save, and versioned `ArtifactService` exports (`save_artifact` / `load_artifact`). | [runtime.py](pantrypilot/runtime.py), [memory_tools.py](pantrypilot/tools/memory_tools.py), [agent.py](pantrypilot/agent.py) |
| **3. Orchestration & Logic** | Coordinator `LlmAgent` routing to `pantry_manager` and `preference_coach`, delegating meal planning via `AgentTool(meal_planning_pipeline)` (`SequentialAgent` composing `ParallelAgent` → `LoopAgent` critic-refiner with `exit_loop` escalation → `SequentialAgent` fulfillment), plus `ResumabilityConfig`, `before_model_callback` prompt-injection/PII guardrails, and `before_tool_callback` allergen gate. | [agent.py](pantrypilot/agent.py), [research.py](pantrypilot/agents/research.py), [planning.py](pantrypilot/agents/planning.py), [fulfillment.py](pantrypilot/agents/fulfillment.py), [sub_agents.py](pantrypilot/agents/sub_agents.py), [guardrails.py](pantrypilot/callbacks/guardrails.py) |
| **4. Observability & Tracing** | OpenTelemetry `TracerProvider` & `MeterProvider` (`none`, `console`, `otlp`, `gcp_trace`), structured JSON logging with `trace_id`/`span_id` correlation, custom `PantryPilotObservabilityPlugin` (`BasePlugin`) capturing run/agent/LLM/tool spans, latencies (avg/p95/max), token counts, tool errors, and HITL pauses, `/metrics` endpoint, `ReflectAndRetryToolPlugin`, plus ADK `evalset.json` + `run_evals.py`. | [telemetry.py](pantrypilot/observability/telemetry.py), [logging_config.py](pantrypilot/observability/logging_config.py), [plugin.py](pantrypilot/observability/plugin.py), [pantrypilot.evalset.json](evals/pantrypilot.evalset.json), [run_evals.py](evals/run_evals.py) |
| **5. Infrastructure & CI/CD** | `pyproject.toml` (`uv` / `hatchling`), strict `ruff` + `mypy` + `pytest --cov` (>=80%), multi-stage non-root `Dockerfile` with `HEALTHCHECK`, `docker-compose.yml` (with optional Jaeger OTLP profile), **Terraform** (`infra/terraform/`) for Artifact Registry, GCS artifacts bucket, least-privilege IAM, and Cloud Run v2, **Vertex AI Agent Engine** deploy script, Cloud Run deploy script, GitHub Actions CI + WIF deploy workflow + Dependabot. | [Dockerfile](Dockerfile), [docker-compose.yml](docker-compose.yml), [main.tf](infra/terraform/main.tf), [deploy_agent_engine.py](deployment/deploy_agent_engine.py), [ci.yml](.github/workflows/ci.yml), [deploy.yml](.github/workflows/deploy.yml) |

---

## Quickstart

### Prerequisites
- Python 3.11+
- [`uv`](https://docs.astral.sh/uv/) (`curl -LsSf https://astral.sh/uv/install.sh | sh`)
- For live Gemini runs: a `GOOGLE_API_KEY` from Google AI Studio **or** Vertex AI credentials (`GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

### 1. Clone & install
```bash
git clone https://github.com/<your-username>/pantrypilot.git
cd pantrypilot
cp .env.example .env
uv sync --extra a2a
```

### 2. Run offline tests, checks, & deterministic demo (no API key required)
```bash
make lint          # ruff check + format check
make typecheck     # mypy
make test-cov      # unit, MCP, guardrails, memory, FakeLlm orchestration, FastAPI & A2A tests
make eval          # validates ADK EvalSet schema + golden policy checks
make demo          # deterministic offline walkthrough (expiry rescue, audit, HITL, guardrails)
```

### 3. Run live with Gemini
Add your `GOOGLE_API_KEY` to `.env` (never commit `.env`), then choose any entrypoint:

```bash
# Built-in ADK Web UI
make web

# Production FastAPI server (/healthz, /readyz, /metrics, /run_sse, ADK UI)
make run

# Standalone A2A server (/.well-known/agent-card.json)
make run-a2a

# Scripted multi-session CLI demo
uv run python scripts/demo.py

# Live ADK evaluation
uv sync --extra eval
make eval-live
```

### 4. Local Docker + Jaeger tracing
```bash
docker compose --profile observability up --build
# App:    http://localhost:8080/healthz
# Jaeger: http://localhost:16686
```

---

## Suggested 3-Minute Demo Script (Optional Video)

1. **0:00–0:30 — Problem & Synthetic Scope:** Introduce food waste + meal-planning friction; note all inventory/recipes/orders are strictly synthetic.
2. **0:30–1:15 — Architecture & Code:** Walk through the Mermaid diagram, `pantrypilot/agent.py` (`ParallelAgent` → `LoopAgent` → `SequentialAgent`), `pantrypilot/mcp_server/pantry_mcp.py`, `callbacks/guardrails.py`, and `observability/plugin.py`.
3. **1:15–2:15 — Live/CLI Demo:**
   - Session 1: Save peanut allergy + vegetarian + `$45` budget; audit expiring items (`baby spinach`, `cherry tomatoes`, `greek yogurt`); run the meal-planning pipeline and inspect saved `meal_plan.md` artifact.
   - Trigger the HITL confirmation on an expensive synthetic order (`$35+`) and show prompt-injection blocking.
   - Session 2: Verify allergies and budget persist across sessions.
4. **2:15–3:00 — Quality & Production:** Show `/metrics`, Jaeger trace, `make test-cov`, `make eval`, `infra/terraform/main.tf`, and `.github/workflows/ci.yml`.

---

## Deployment

### Cloud Run (Terraform)
```bash
cd infra/terraform
cp terraform.tfvars.example terraform.tfvars
# Edit terraform.tfvars with your own GCP project ID and image URI
terraform init
terraform plan
terraform apply
```

### Cloud Run (Script)
```bash
export GOOGLE_CLOUD_PROJECT=your-gcp-project-id
export GOOGLE_CLOUD_LOCATION=us-central1
./deployment/deploy_cloud_run.sh
```

### Vertex AI Agent Engine
```bash
export GOOGLE_CLOUD_PROJECT=your-gcp-project-id
export GOOGLE_CLOUD_LOCATION=us-central1
export STAGING_BUCKET=gs://your-staging-bucket
uv run --extra gcp python deployment/deploy_agent_engine.py
```

---

## Security

See [SECURITY.md](SECURITY.md) for the synthetic-data guarantee, secret hygiene guidelines, runtime guardrails, and vulnerability reporting instructions.

## License

Apache 2.0 — see [LICENSE](LICENSE).
