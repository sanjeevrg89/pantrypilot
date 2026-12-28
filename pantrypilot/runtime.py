"""Runtime factories for ADK SessionService, MemoryService, ArtifactService, and Runner."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from google.adk.apps.app import App
from google.adk.artifacts import BaseArtifactService, GcsArtifactService, InMemoryArtifactService
from google.adk.memory import BaseMemoryService, InMemoryMemoryService, VertexAiMemoryBankService
from google.adk.runners import Runner
from google.adk.sessions import BaseSessionService, InMemorySessionService, VertexAiSessionService
from google.adk.sessions.sqlite_session_service import SqliteSessionService

from pantrypilot.config import Settings, get_settings


@dataclass(frozen=True)
class RuntimeServices:
    """Bundle of pluggable ADK persistence services."""

    session_service: BaseSessionService
    memory_service: BaseMemoryService
    artifact_service: BaseArtifactService


def _sqlite_path_from_url(url: str) -> str:
    for prefix in ("sqlite+aiosqlite:///", "sqlite:///"):
        if url.startswith(prefix):
            return url[len(prefix) :]
    return url


def build_session_service(settings: Settings) -> BaseSessionService:
    """Instantiate the configured ADK SessionService."""
    backend = settings.session_backend
    if backend == "in_memory":
        return InMemorySessionService()
    if backend == "sqlite":
        db_file = Path(_sqlite_path_from_url(settings.session_db_url))
        db_file.parent.mkdir(parents=True, exist_ok=True)
        return SqliteSessionService(db_path=str(db_file))
    if backend == "database":
        from google.adk.sessions import DatabaseSessionService

        return DatabaseSessionService(db_url=settings.session_db_url)
    if backend == "vertex":
        project = os.environ.get("GOOGLE_CLOUD_PROJECT")
        location = os.environ.get("GOOGLE_CLOUD_LOCATION", "us-central1")
        return VertexAiSessionService(project=project, location=location)
    msg = f"Unsupported session backend: {backend}"
    raise ValueError(msg)


def build_memory_service(settings: Settings) -> BaseMemoryService:
    """Instantiate the configured ADK MemoryService for cross-session recall."""
    if settings.memory_backend == "in_memory":
        return InMemoryMemoryService()
    if settings.memory_backend == "vertex":
        project = os.environ.get("GOOGLE_CLOUD_PROJECT")
        location = os.environ.get("GOOGLE_CLOUD_LOCATION", "us-central1")
        return VertexAiMemoryBankService(
            project=project,
            location=location,
            agent_engine_id=settings.vertex_agent_engine_id,
        )
    msg = f"Unsupported memory backend: {settings.memory_backend}"
    raise ValueError(msg)


def build_artifact_service(settings: Settings) -> BaseArtifactService:
    """Instantiate the configured ADK ArtifactService for exported meal plans."""
    if settings.artifact_backend == "in_memory":
        return InMemoryArtifactService()
    if settings.artifact_backend == "gcs":
        if not settings.artifact_gcs_bucket:
            msg = "PANTRYPILOT_ARTIFACT_GCS_BUCKET is required when artifact_backend='gcs'"
            raise ValueError(msg)
        return GcsArtifactService(bucket_name=settings.artifact_gcs_bucket)
    msg = f"Unsupported artifact backend: {settings.artifact_backend}"
    raise ValueError(msg)


def build_services(settings: Settings | None = None) -> RuntimeServices:
    """Construct all three ADK runtime services from settings."""
    cfg = settings or get_settings()
    return RuntimeServices(
        session_service=build_session_service(cfg),
        memory_service=build_memory_service(cfg),
        artifact_service=build_artifact_service(cfg),
    )


def build_runner(
    *,
    app: App,
    services: RuntimeServices | None = None,
    settings: Settings | None = None,
    auto_create_session: bool = False,
) -> Runner:
    """Create an ADK `Runner` wired to the provided `App` and storage services."""
    svc = services or build_services(settings)
    return Runner(
        app=app,
        session_service=svc.session_service,
        memory_service=svc.memory_service,
        artifact_service=svc.artifact_service,
        auto_create_session=auto_create_session,
    )
