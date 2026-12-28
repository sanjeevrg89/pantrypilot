"""Smoke tests for FastAPI (`server.py`) and A2A (`a2a_server.py`) servers."""

from __future__ import annotations

from fastapi.testclient import TestClient

from a2a_server import create_a2a_app
from pantrypilot.config import Settings
from server import create_server


def test_fastapi_ops_endpoints(isolated_env: Settings) -> None:
    app = create_server(isolated_env)
    with TestClient(app) as client:
        assert client.get("/healthz").status_code == 200
        assert client.get("/readyz").json()["status"] == "ready"

        info = client.get("/api/v1/info").json()
        assert info["synthetic_data_only"] is True
        assert info["service"] == "pantrypilot"

        metrics = client.get("/metrics").json()
        assert "counters" in metrics and "latencies_ms" in metrics

        apps = client.get("/list-apps")
        assert apps.status_code == 200
        assert "pantrypilot" in apps.json()


def test_a2a_agent_card_exposed(isolated_env: Settings) -> None:
    starlette_app = create_a2a_app(settings=isolated_env, host="127.0.0.1", port=8001)
    with TestClient(starlette_app) as client:
        resp = client.get("/.well-known/agent-card.json")
        if resp.status_code == 404:
            resp = client.get("/.well-known/agent.json")
        assert resp.status_code == 200
        card = resp.json()
        assert "name" in card
        assert "url" in card
