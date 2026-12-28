"""Production FastAPI entrypoint for PantryPilot (Cloud Run & local dev).

Wraps Google ADK's `get_fast_api_app` and adds standard operational endpoints:
- `GET /healthz`  — liveness probe
- `GET /readyz`   — readiness probe verifying synthetic SQLite store connectivity
- `GET /metrics`  — in-process counters and latency snapshot (tokens, tools, guardrails)
- `GET /api/v1/info` — non-sensitive runtime metadata (model, backends, flags)
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, status
from fastapi.responses import JSONResponse
from google.adk.cli.fast_api import get_fast_api_app

from pantrypilot import __version__
from pantrypilot.config import Settings, get_settings
from pantrypilot.observability.telemetry import configure_telemetry, metrics_registry
from pantrypilot.store import get_store

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent


def _resolve_session_uri(settings: Settings) -> str:
    if settings.session_backend == "in_memory":
        return "memory://"
    if settings.session_backend == "sqlite":
        uri = settings.session_db_url.replace("sqlite+aiosqlite:///", "sqlite:///")
        if uri.startswith("sqlite:///"):
            db_path = Path(uri.removeprefix("sqlite:///"))
            db_path.parent.mkdir(parents=True, exist_ok=True)
        return uri
    if settings.session_backend == "vertex" and settings.vertex_agent_engine_id:
        return f"agentengine://{settings.vertex_agent_engine_id}"
    return settings.session_db_url


def _resolve_memory_uri(settings: Settings) -> str | None:
    if settings.memory_backend == "vertex" and settings.vertex_agent_engine_id:
        return f"agentengine://{settings.vertex_agent_engine_id}"
    return None


def _resolve_artifact_uri(settings: Settings) -> str | None:
    if settings.artifact_backend == "gcs" and settings.artifact_gcs_bucket:
        return f"gs://{settings.artifact_gcs_bucket}"
    return None


def create_server(settings: Settings | None = None) -> FastAPI:
    """Build and configure the FastAPI application."""
    cfg = settings or get_settings()
    configure_telemetry(cfg)
    get_store()

    # Telemetry (including CloudTraceSpanExporter when otel_exporter='gcp_trace')
    # is already registered by configure_telemetry(); keep trace_to_cloud=False
    # here to avoid attaching duplicate span processors.
    fast_api_app: FastAPI = get_fast_api_app(
        agents_dir=str(BASE_DIR),
        session_service_uri=_resolve_session_uri(cfg),
        memory_service_uri=_resolve_memory_uri(cfg),
        artifact_service_uri=_resolve_artifact_uri(cfg),
        use_local_storage=False,
        allow_origins=cfg.cors_origin_list,
        web=cfg.enable_web_ui,
        a2a=False,
        trace_to_cloud=False,
    )

    @fast_api_app.get("/healthz", tags=["ops"])
    async def healthz() -> dict[str, str]:
        return {"status": "ok", "service": "pantrypilot", "version": __version__}

    @fast_api_app.get("/readyz", tags=["ops"])
    async def readyz() -> JSONResponse:
        try:
            ok = get_store().ping()
        except Exception as exc:
            return JSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content={"status": "unhealthy", "error": str(exc)},
            )
        if not ok:
            return JSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content={"status": "unhealthy"},
            )
        return JSONResponse(content={"status": "ready", "store": "sqlite"})

    @fast_api_app.get("/metrics", tags=["ops"])
    async def metrics_endpoint() -> dict[str, Any]:
        return {"service": cfg.otel_service_name, **metrics_registry.snapshot()}

    @fast_api_app.get("/api/v1/info", tags=["ops"])
    async def runtime_info() -> dict[str, Any]:
        return {
            "service": "pantrypilot",
            "version": __version__,
            "synthetic_data_only": True,
            "env": cfg.env,
            "default_model": cfg.default_model,
            "session_backend": cfg.session_backend,
            "memory_backend": cfg.memory_backend,
            "artifact_backend": cfg.artifact_backend,
            "mcp_enabled": cfg.enable_mcp,
            "otel_exporter": cfg.otel_exporter,
            "hitl_order_threshold_usd": cfg.hitl_order_threshold_usd,
        }

    return fast_api_app


app: FastAPI = create_server()


if __name__ == "__main__":
    import uvicorn

    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8080"))
    uvicorn.run("server:app", host=host, port=port, proxy_headers=True)
