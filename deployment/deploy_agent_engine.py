"""Deploy PantryPilot to Vertex AI Agent Engine using `AdkApp`.

Usage (requires the optional `gcp` extra):
    GOOGLE_CLOUD_PROJECT=your-project-id \
    GOOGLE_CLOUD_LOCATION=us-central1 \
    STAGING_BUCKET=gs://your-staging-bucket \
    uv run --extra gcp python deployment/deploy_agent_engine.py
"""

from __future__ import annotations

import os
import sys


def main() -> int:
    """Wrap the PantryPilot ADK `app` in `AdkApp` and deploy to Agent Engine."""
    project = os.environ.get("GOOGLE_CLOUD_PROJECT")
    location = os.environ.get("GOOGLE_CLOUD_LOCATION", "us-central1")
    staging_bucket = os.environ.get("STAGING_BUCKET")

    if not project or not staging_bucket:
        print(
            "Error: set GOOGLE_CLOUD_PROJECT and STAGING_BUCKET (gs://...) before running.",
            file=sys.stderr,
        )
        return 1

    import vertexai
    from vertexai import agent_engines
    from vertexai.preview.reasoning_engines import AdkApp

    from pantrypilot.agent import app

    vertexai.init(project=project, location=location, staging_bucket=staging_bucket)

    adk_app = AdkApp(app=app, enable_tracing=True)
    remote_agent = agent_engines.create(
        agent_engine=adk_app,
        display_name="pantrypilot-synthetic-agent",
        description="Synthetic zero-waste meal planner & grocery concierge (Google ADK).",
        requirements=[
            "google-adk>=1.25.0,<2.0.0",
            "pydantic-settings>=2.6.0",
            "mcp>=1.6.0",
            "aiosqlite>=0.20.0",
        ],
        extra_packages=["./pantrypilot"],
        env_vars={
            "PANTRYPILOT_ENV": "production",
            "PANTRYPILOT_SESSION_BACKEND": "in_memory",
            "PANTRYPILOT_ENABLE_MCP": "false",
            "PANTRYPILOT_OTEL_EXPORTER": "gcp_trace",
        },
    )
    print(f"Deployed Agent Engine resource: {remote_agent.resource_name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
