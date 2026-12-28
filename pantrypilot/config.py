"""Application configuration loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Populate process env (including OTEL_* and GOOGLE_*) before telemetry initializes.
load_dotenv()


class Settings(BaseSettings):
    """Typed runtime settings for PantryPilot.

    All defaults are safe for strictly local, synthetic development without
    requiring external cloud credentials or secrets.
    """

    model_config = SettingsConfigDict(
        env_prefix="PANTRYPILOT_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Models
    default_model: str = Field(
        default="gemini-2.5-flash",
        description="Primary Gemini model used for coordinator and specialist agents.",
    )
    critic_model: str = Field(
        default="gemini-2.5-flash",
        description="Model used for critic and refinement stages.",
    )

    # Persistence
    db_path: Path = Field(
        default=Path("./data/pantrypilot.db"),
        description="SQLite database file for synthetic pantry inventory and orders.",
    )
    session_backend: Literal["in_memory", "sqlite", "database", "vertex"] = Field(
        default="sqlite",
        description="ADK SessionService backend.",
    )
    session_db_url: str = Field(
        default="sqlite:///./data/sessions.db",
        description="SQLite or SQLAlchemy URL for persistent ADK sessions.",
    )
    memory_backend: Literal["in_memory", "vertex"] = Field(
        default="in_memory",
        description="ADK MemoryService backend for cross-session long-term recall.",
    )
    artifact_backend: Literal["in_memory", "gcs"] = Field(
        default="in_memory",
        description="ADK ArtifactService backend for exported meal plans.",
    )
    artifact_gcs_bucket: str | None = Field(
        default=None,
        description="GCS bucket name when artifact_backend='gcs'.",
    )
    vertex_agent_engine_id: str | None = Field(
        default=None,
        description="Vertex AI Agent Engine ID for managed session/memory backends.",
    )

    # Context engineering
    compaction_interval: int = Field(
        default=6,
        ge=2,
        le=50,
        description="Number of invocations between ADK sliding-window event compactions.",
    )
    compaction_overlap: int = Field(
        default=2,
        ge=0,
        le=10,
        description="Number of trailing turns kept verbatim during compaction.",
    )
    context_cache_min_tokens: int = Field(
        default=2048,
        ge=0,
        description="Minimum prompt prefix tokens to enable Gemini context caching.",
    )
    context_cache_ttl_seconds: int = Field(
        default=1800,
        ge=60,
        description="TTL for cached static instruction prefixes.",
    )
    enable_context_cache: bool = Field(
        default=False,
        description="Enable explicit ADK ContextCacheConfig (recommended in live Vertex/Gemini).",
    )

    # Tools & MCP
    enable_mcp: bool = Field(
        default=True,
        description="Attach the local stdio FastMCP pantry server to PantryManagerAgent.",
    )
    mcp_timeout_seconds: float = Field(
        default=10.0,
        gt=0.5,
        le=60.0,
        description="Timeout in seconds for MCP stdio tool execution.",
    )

    # Orchestration & guardrails
    hitl_order_threshold_usd: float = Field(
        default=35.0,
        ge=0.0,
        description="Grocery order subtotal (USD) requiring human-in-the-loop confirmation.",
    )
    default_weekly_budget_usd: float = Field(
        default=75.0,
        gt=0.0,
        description="Default household weekly grocery budget when not set in user preferences.",
    )
    max_plan_iterations: int = Field(
        default=3,
        ge=1,
        le=10,
        description="Maximum draft-critique-refine loop iterations.",
    )

    # Observability
    env: str = Field(default="local", description="Deployment environment label.")
    log_level: str = Field(default="INFO", description="Root logging level.")
    log_format: Literal["json", "text"] = Field(
        default="json",
        description="Structured JSON or human-readable console logs.",
    )
    otel_exporter: Literal["none", "console", "otlp", "gcp_trace"] = Field(
        default="none",
        description="OpenTelemetry span exporter backend.",
    )
    otel_service_name: str = Field(
        default="pantrypilot",
        description="OpenTelemetry service.name resource attribute.",
    )

    # Server
    enable_web_ui: bool = Field(
        default=True,
        description="Serve the built-in ADK Web UI from server.py.",
    )
    cors_origins: str = Field(
        default="http://localhost:8080,http://127.0.0.1:8080",
        description="Comma-separated list of allowed CORS origins.",
    )

    @field_validator("compaction_overlap")
    @classmethod
    def _validate_overlap(cls, value: int, info: object) -> int:
        data = getattr(info, "data", {})
        interval = data.get("compaction_interval", 6)
        if value >= interval:
            msg = "compaction_overlap must be strictly less than compaction_interval"
            raise ValueError(msg)
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        """Parse comma-separated CORS origins into a clean list."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached runtime settings."""
    return Settings()


def reset_settings_cache() -> None:
    """Clear the cached Settings instance (used in tests)."""
    get_settings.cache_clear()
