"""Standalone Agent2Agent (A2A) protocol server for PantryPilot.

Exposes the ADK coordinator over the open A2A protocol with an auto-generated
Agent Card at `/.well-known/agent-card.json` (and `/.well-known/agent.json`).

Run locally:
    uv run --extra a2a python a2a_server.py
"""

from __future__ import annotations

import os
from typing import cast

from dotenv import load_dotenv
from google.adk.a2a.utils.agent_to_a2a import to_a2a
from starlette.applications import Starlette

from pantrypilot.agent import app as adk_app
from pantrypilot.config import Settings, get_settings
from pantrypilot.observability.telemetry import configure_telemetry
from pantrypilot.runtime import build_runner

load_dotenv()


def create_a2a_app(
    *,
    host: str = "127.0.0.1",
    port: int = 8001,
    protocol: str = "http",
    settings: Settings | None = None,
) -> Starlette:
    """Wrap PantryPilot's root agent and Runner in an A2A-compliant Starlette app."""
    cfg = settings or get_settings()
    configure_telemetry(cfg)
    runner = build_runner(app=adk_app, settings=cfg, auto_create_session=True)
    return cast(
        Starlette,
        to_a2a(
            adk_app.root_agent,
            host=host,
            port=port,
            protocol=protocol,
            runner=runner,
        ),
    )


def main() -> None:
    """Launch the A2A server with uvicorn."""
    import uvicorn

    host = os.environ.get("A2A_HOST", "127.0.0.1")
    port = int(os.environ.get("A2A_PORT", "8001"))
    protocol = os.environ.get("A2A_PROTOCOL", "http")
    starlette_app = create_a2a_app(host=host, port=port, protocol=protocol)
    uvicorn.run(starlette_app, host=host, port=port)


if __name__ == "__main__":
    main()
